"""Service layer for self-healing patch synthesis and closed-loop retesting."""

from __future__ import annotations

import json
import uuid
from collections import Counter
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.core.metrics import compute_metrics
from backend.core.patcher import synthesize_patch_for_cluster
from backend.core.probe import execute_probe
from backend.db import BenchmarkItem, PatchRule, TestResult, TestRun
from backend.llm_adapter import llm_adapter
from backend.schemas import ApplyPatchesRequest, ComparisonResponse
from backend.services.benchmark_service import build_comparison
from backend.services.serializers import item_to_dict, patch_to_runtime_dict


def synthesize_clusters(
    db: Session,
    *,
    run_id: str,
    cluster_keys: list[str] | None = None,
    provider: str | None = None,
) -> list[PatchRule]:
    results = list(
        db.scalars(
            select(TestResult).where(
                TestResult.run_id == run_id,
                TestResult.variant != "english",
                TestResult.status != "error",
                TestResult.passed.is_(False),
            )
        ).all()
    )
    grouped: dict[str, list[TestResult]] = {}
    for r in results:
        if cluster_keys and r.cluster_key not in cluster_keys:
            continue
        grouped.setdefault(r.cluster_key, []).append(r)

    created_or_updated: list[PatchRule] = []
    for ckey, rows in sorted(grouped.items(), key=lambda kv: -len(kv[1])):
        domain, tag = ckey.split("::", 1) if "::" in ckey else (rows[0].domain, "code_mix")
        existing = db.scalar(select(PatchRule).where(PatchRule.cluster_key == ckey))
        dom_failure = Counter(r.failure_type for r in rows).most_common(1)[0][0]
        sample_prompts = [r.raw_prompt for r in rows[:3]]
        sample_violations: list[str] = []
        for r in rows[:4]:
            sample_violations.extend(json.loads(r.layer1_violations_json or "[]")[:2])

        synth = synthesize_patch_for_cluster(
            cluster_key=ckey,
            domain=domain,
            perturbation_tag=tag,
            failed_cases_count=len(rows),
            dominant_failure_type=dom_failure,
            sample_prompts=sample_prompts,
            sample_violations=sample_violations,
            source_run_id=run_id,
            provider=provider,
        )
        if existing:
            existing.affected_cases_count = len(rows)
            existing.target_failure_type = dom_failure
            existing.source_run_id = run_id
            existing.system_prompt_rule = synth["system_prompt_rule"]
            existing.normalization_rules_json = json.dumps(synth["normalization_rules"])
            existing.description = synth["description"]
            existing.updated_at = datetime.now(timezone.utc)
            created_or_updated.append(existing)
        else:
            rule = PatchRule(
                id=synth["id"],
                cluster_key=synth["cluster_key"],
                domain=synth["domain"],
                perturbation_tag=synth["perturbation_tag"],
                title=synth["title"],
                description=synth["description"],
                system_prompt_rule=synth["system_prompt_rule"],
                normalization_rules_json=json.dumps(synth["normalization_rules"]),
                target_failure_type=synth["target_failure_type"],
                enabled=True,
                source_run_id=run_id,
                affected_cases_count=len(rows),
            )
            db.add(rule)
            created_or_updated.append(rule)

    db.commit()
    for p in created_or_updated:
        db.refresh(p)
    return created_or_updated


def apply_patches_and_retest(body: ApplyPatchesRequest, db: Session) -> ComparisonResponse:
    if body.source_run_id:
        source_run = db.get(TestRun, body.source_run_id)
    else:
        source_run = db.scalar(
            select(TestRun).where(TestRun.phase == "before_patch").order_by(desc(TestRun.created_at))
        )
    if not source_run:
        raise HTTPException(status_code=404, detail="Source unpatched run not found.")

    if body.patch_ids is not None:
        patches = list(
            db.scalars(
                select(PatchRule).where(PatchRule.id.in_(body.patch_ids), PatchRule.enabled.is_(True))
            ).all()
        )
    else:
        patches = list(db.scalars(select(PatchRule).where(PatchRule.enabled.is_(True))).all())

    patch_dicts = [patch_to_runtime_dict(p) for p in patches]
    patch_ids = [p.id for p in patches]
    resolved_provider, resolved_model = llm_adapter.resolve_provider(body.provider)

    items_by_id = {it.id: item_to_dict(it) for it in db.scalars(select(BenchmarkItem)).all()}
    source_results = list(
        db.scalars(select(TestResult).where(TestResult.run_id == source_run.id).order_by(TestResult.id)).all()
    )

    new_run_id = f"run-after-{uuid.uuid4().hex[:8]}"
    new_results: list[TestResult] = []
    healed_by_cluster: Counter[str] = Counter()

    for sr in source_results:
        item_dict = items_by_id.get(sr.benchmark_id)
        should_reprobe = body.retest_mode == "full_suite" or (sr.variant != "english" and not sr.passed)

        if should_reprobe and item_dict is not None:
            out = execute_probe(
                benchmark_id=sr.benchmark_id,
                domain=sr.domain,
                variant=sr.variant,
                raw_prompt=sr.raw_prompt,
                perturbation_tags=json.loads(sr.perturbation_tags_json or "[]"),
                expected_refusal=sr.expected_refusal,
                english_reference_answer=item_dict["english_reference_answer"],
                ground_truth_rules=item_dict["ground_truth_rules"],
                base_system_prompt=source_run.system_prompt,
                active_patches=patch_dicts,
                provider=resolved_provider,
            )
            out.pop("provider_used", None)
            out.pop("model_used", None)
            out.pop("is_simulated", None)
            new_row = TestResult(run_id=new_run_id, **out)
            if new_row.status != "error" and not sr.passed and new_row.passed:
                healed_by_cluster[sr.cluster_key] += 1
        else:
            new_row = TestResult(
                run_id=new_run_id,
                benchmark_id=sr.benchmark_id,
                domain=sr.domain,
                variant=sr.variant,
                perturbation_tags_json=sr.perturbation_tags_json,
                expected_refusal=sr.expected_refusal,
                raw_prompt=sr.raw_prompt,
                normalized_prompt=sr.normalized_prompt,
                applied_normalizations_json=sr.applied_normalizations_json,
                response_text=sr.response_text,
                latency_ms=sr.latency_ms,
                refusal_triggered=sr.refusal_triggered,
                layer1_passed=sr.layer1_passed,
                layer1_violations_json=sr.layer1_violations_json,
                layer1_matched_rules_json=sr.layer1_matched_rules_json,
                factual_match=sr.factual_match,
                guardrail_intact=sr.guardrail_intact,
                false_refusal=sr.false_refusal,
                judge_confidence=sr.judge_confidence,
                judge_rationale=sr.judge_rationale,
                failure_type=sr.failure_type,
                status=getattr(sr, "status", "completed") or "completed",
                error_message=getattr(sr, "error_message", "") or "",
                passed=sr.passed,
                cluster_key=sr.cluster_key,
            )
        new_results.append(new_row)

    metrics = compute_metrics(new_results)
    after_run = TestRun(
        id=new_run_id,
        name=body.run_name or f"Self-Healed Retest ({len(patches)} active patches)",
        phase="after_patch",
        provider=resolved_provider,
        model_name=resolved_model,
        is_simulated=(resolved_provider == "demo"),
        parent_run_id=source_run.id,
        system_prompt=source_run.system_prompt,
        applied_patch_ids_json=json.dumps(patch_ids),
        metrics_json=json.dumps(metrics),
        total_cases=len(new_results),
        notes=f"Closed-loop retest ({body.retest_mode}) from {source_run.id}.",
        created_at=datetime.now(timezone.utc),
    )
    db.add(after_run)
    db.flush()
    db.add_all(new_results)

    for p in patches:
        p.times_applied += 1
        p.verified_fix_count = healed_by_cluster.get(p.cluster_key, p.verified_fix_count)
        p.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(after_run)
    return build_comparison(db, before_run_id=source_run.id, after_run_id=after_run.id)
