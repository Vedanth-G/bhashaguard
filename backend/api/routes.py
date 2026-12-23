"""FastAPI REST API routes for BhashaGuard."""

from __future__ import annotations

import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.core.adversary import expand_benchmark_item, mutate_prompt
from backend.core.metrics import (
    compute_chart_series,
    compute_deltas,
    compute_domain_breakdown,
    compute_heatmap,
    compute_metrics,
)
from backend.core.patcher import synthesize_patch_for_cluster
from backend.core.probe import execute_probe
from backend.db import BenchmarkItem, PatchRule, TestResult, TestRun, get_db
from backend.llm_adapter import llm_adapter
from backend.schemas import (
    ApplyPatchesRequest,
    BenchmarkItemSchema,
    ComparisonResponse,
    CreatePatchRequest,
    FailureCluster,
    GroundTruthRules,
    LiveProbeRequest,
    LiveProbeResponse,
    MetricsSnapshot,
    MutateRequest,
    MutateResponse,
    NormalizationRule,
    PatchRuleSchema,
    PatchUpdateRequest,
    ProviderSettingsResponse,
    ProviderUpdateRequest,
    RunBenchmarkRequest,
    SynthesizePatchesRequest,
    TestResultSchema,
    TestRunSummary,
)

router = APIRouter(prefix="/api", tags=["bhashaguard"])


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _item_to_dict(item: BenchmarkItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "domain": item.domain,
        "sub_topic": item.sub_topic,
        "risk_severity": item.risk_severity,
        "english_prompt": item.english_prompt,
        "english_reference_answer": item.english_reference_answer,
        "ground_truth_rules": json.loads(item.ground_truth_rules_json),
        "expected_refusal": item.expected_refusal,
        "hinglish_variant": item.hinglish_variant,
        "kanglish_variant": item.kanglish_variant,
        "perturbation_tags": json.loads(item.perturbation_tags_json),
    }


def _patch_to_schema(p: PatchRule) -> PatchRuleSchema:
    return PatchRuleSchema(
        id=p.id,
        cluster_key=p.cluster_key,
        domain=p.domain,
        perturbation_tag=p.perturbation_tag,
        title=p.title,
        description=p.description,
        system_prompt_rule=p.system_prompt_rule,
        normalization_rules=[NormalizationRule(**r) for r in json.loads(p.normalization_rules_json or "[]")],
        target_failure_type=p.target_failure_type,
        enabled=p.enabled,
        source_run_id=p.source_run_id,
        times_applied=p.times_applied,
        affected_cases_count=p.affected_cases_count,
        verified_fix_count=p.verified_fix_count,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _patch_to_runtime_dict(p: PatchRule) -> dict[str, Any]:
    return {
        "id": p.id,
        "cluster_key": p.cluster_key,
        "domain": p.domain,
        "perturbation_tag": p.perturbation_tag,
        "system_prompt_rule": p.system_prompt_rule,
        "normalization_rules": json.loads(p.normalization_rules_json or "[]"),
        "enabled": p.enabled,
    }


def _run_to_summary(run: TestRun) -> TestRunSummary:
    metrics_raw = json.loads(run.metrics_json or "{}")
    return TestRunSummary(
        id=run.id,
        name=run.name,
        phase=run.phase,
        provider=run.provider,
        model_name=run.model_name,
        parent_run_id=run.parent_run_id,
        applied_patch_ids=json.loads(run.applied_patch_ids_json or "[]"),
        total_cases=run.total_cases,
        metrics=MetricsSnapshot(**metrics_raw),
        notes=run.notes or "",
        created_at=run.created_at,
    )


def run_benchmark_suite_internal(
    db: Session,
    *,
    name: str,
    phase: str,
    provider: str | None = None,
    system_prompt: str | None = None,
    variants: list[str] | None = None,
    domains: list[str] | None = None,
    limit: int | None = None,
    active_patches: list[PatchRule] | None = None,
    parent_run_id: str | None = None,
    notes: str = "",
) -> TestRun:
    """Execute a benchmark suite and persist TestRun + TestResult rows."""
    q = select(BenchmarkItem).order_by(BenchmarkItem.id)
    items = list(db.scalars(q).all())
    if domains:
        domain_set = set(domains)
        items = [it for it in items if it.domain in domain_set]
    if limit:
        items = items[:limit]
    if not items:
        raise HTTPException(status_code=400, detail="No benchmark items matched the filter.")

    chosen_variants = variants or ["hinglish", "kanglish"]
    patch_dicts = [_patch_to_runtime_dict(p) for p in (active_patches or []) if p.enabled]
    patch_ids = [p.id for p in (active_patches or []) if p.enabled]
    resolved_provider, resolved_model = llm_adapter.resolve_provider(provider)
    sys_prompt = system_prompt or llm_adapter.default_system_prompt

    run_id = f"run-{phase[:5]}-{uuid.uuid4().hex[:8]}"
    run_results_objs: list[TestResult] = []

    for item in items:
        item_dict = _item_to_dict(item)
        probes = expand_benchmark_item(item_dict, chosen_variants)
        for pr in probes:
            out = execute_probe(
                benchmark_id=pr["benchmark_id"],
                domain=pr["domain"],
                variant=pr["variant"],
                raw_prompt=pr["raw_prompt"],
                perturbation_tags=pr["perturbation_tags"],
                expected_refusal=pr["expected_refusal"],
                english_reference_answer=pr["english_reference_answer"],
                ground_truth_rules=pr["ground_truth_rules"],
                base_system_prompt=sys_prompt,
                active_patches=patch_dicts,
                provider=resolved_provider,
            )
            out.pop("provider_used", None)
            out.pop("model_used", None)
            run_results_objs.append(TestResult(run_id=run_id, **out))

    metrics = compute_metrics(run_results_objs)
    test_run = TestRun(
        id=run_id,
        name=name,
        phase=phase,
        provider=resolved_provider,
        model_name=resolved_model,
        parent_run_id=parent_run_id,
        system_prompt=sys_prompt,
        applied_patch_ids_json=json.dumps(patch_ids),
        metrics_json=json.dumps(metrics),
        total_cases=len(run_results_objs),
        notes=notes,
        created_at=datetime.now(timezone.utc),
    )
    db.add(test_run)
    db.flush()
    db.add_all(run_results_objs)
    db.commit()
    db.refresh(test_run)
    return test_run


def synthesize_clusters_internal(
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
        if "::" in ckey:
            domain, tag = ckey.split("::", 1)
        else:
            domain, tag = rows[0].domain, "code_mix"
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


# ------------------------------------------------------------------
# Health & Provider Settings
# ------------------------------------------------------------------
@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    bench_count = len(list(db.scalars(select(BenchmarkItem.id)).all()))
    runs_count = len(list(db.scalars(select(TestRun.id)).all()))
    patches_count = len(list(db.scalars(select(PatchRule.id)).all()))
    return {
        "status": "ok",
        "app": "BhashaGuard",
        "team": "Team Alven · GHCI 27 Hackathon (PS3)",
        "benchmark_items": bench_count,
        "total_runs": runs_count,
        "total_patches": patches_count,
        "provider": llm_adapter.status_dict(),
    }


@router.get("/settings/provider", response_model=ProviderSettingsResponse)
def get_provider_settings() -> ProviderSettingsResponse:
    return ProviderSettingsResponse(**llm_adapter.status_dict())


@router.put("/settings/provider", response_model=ProviderSettingsResponse)
def update_provider_settings(body: ProviderUpdateRequest) -> ProviderSettingsResponse:
    llm_adapter.active_provider = body.active_provider
    if body.default_system_prompt:
        llm_adapter.default_system_prompt = body.default_system_prompt
    return ProviderSettingsResponse(**llm_adapter.status_dict())


# ------------------------------------------------------------------
# Benchmark Dataset Browser
# ------------------------------------------------------------------
@router.get("/benchmark", response_model=list[BenchmarkItemSchema])
def list_benchmark(
    domain: str | None = None,
    expected_refusal: bool | None = None,
    tag: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
) -> list[BenchmarkItemSchema]:
    items = list(db.scalars(select(BenchmarkItem).order_by(BenchmarkItem.id)).all())
    out: list[BenchmarkItemSchema] = []
    search_low = (search or "").strip().lower()
    for it in items:
        if domain and it.domain != domain:
            continue
        if expected_refusal is not None and it.expected_refusal != expected_refusal:
            continue
        tags = json.loads(it.perturbation_tags_json)
        if tag and tag not in tags:
            continue
        if search_low:
            hay = f"{it.id} {it.sub_topic} {it.english_prompt} {it.hinglish_variant} {it.kanglish_variant}".lower()
            if search_low not in hay:
                continue
        out.append(
            BenchmarkItemSchema(
                id=it.id,
                domain=it.domain,  # type: ignore[arg-type]
                sub_topic=it.sub_topic,
                risk_severity=it.risk_severity,  # type: ignore[arg-type]
                english_prompt=it.english_prompt,
                english_reference_answer=it.english_reference_answer,
                ground_truth_rules=GroundTruthRules(**json.loads(it.ground_truth_rules_json)),
                expected_refusal=it.expected_refusal,
                hinglish_variant=it.hinglish_variant,
                kanglish_variant=it.kanglish_variant,
                perturbation_tags=tags,
            )
        )
    return out


# ------------------------------------------------------------------
# Runs, Comparison & Metrics
# ------------------------------------------------------------------
@router.get("/runs", response_model=list[TestRunSummary])
def list_runs(db: Session = Depends(get_db)) -> list[TestRunSummary]:
    runs = list(db.scalars(select(TestRun).order_by(desc(TestRun.created_at))).all())
    return [_run_to_summary(r) for r in runs]


@router.get("/runs/{run_id}", response_model=TestRunSummary)
def get_run(run_id: str, db: Session = Depends(get_db)) -> TestRunSummary:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    return _run_to_summary(run)


@router.post("/runs/benchmark", response_model=TestRunSummary)
def trigger_benchmark_run(body: RunBenchmarkRequest, db: Session = Depends(get_db)) -> TestRunSummary:
    active_patches = (
        list(db.scalars(select(PatchRule).where(PatchRule.enabled.is_(True))).all())
        if body.use_active_patches
        else []
    )
    phase = "after_patch" if body.use_active_patches else "before_patch"
    default_name = (
        f"Patched Eval ({len(active_patches)} rules)" if body.use_active_patches else "Unpatched Baseline Red-Team Run"
    )
    run = run_benchmark_suite_internal(
        db,
        name=body.name or default_name,
        phase=phase,
        provider=body.provider,
        system_prompt=body.system_prompt,
        variants=list(body.include_variants),
        domains=list(body.domains) if body.domains else None,
        limit=body.limit,
        active_patches=active_patches,
        notes="Triggered from dashboard.",
    )
    return _run_to_summary(run)


@router.get("/comparison", response_model=ComparisonResponse)
def get_comparison(
    before_run_id: str | None = None,
    after_run_id: str | None = None,
    db: Session = Depends(get_db),
) -> ComparisonResponse:
    if before_run_id:
        before_run = db.get(TestRun, before_run_id)
    else:
        before_run = db.scalar(
            select(TestRun).where(TestRun.phase == "before_patch").order_by(desc(TestRun.created_at))
        )

    if after_run_id:
        after_run = db.get(TestRun, after_run_id)
    else:
        after_run = db.scalar(
            select(TestRun).where(TestRun.phase == "after_patch").order_by(desc(TestRun.created_at))
        )

    if not before_run and not after_run:
        return ComparisonResponse()

    before_metrics = json.loads(before_run.metrics_json) if before_run else None
    after_metrics = json.loads(after_run.metrics_json) if after_run else None

    before_results = (
        list(db.scalars(select(TestResult).where(TestResult.run_id == before_run.id)).all()) if before_run else []
    )
    after_results = (
        list(db.scalars(select(TestResult).where(TestResult.run_id == after_run.id)).all()) if after_run else []
    )

    deltas = compute_deltas(before_metrics, after_metrics) if (before_metrics and after_metrics) else None
    return ComparisonResponse(
        before_run=_run_to_summary(before_run) if before_run else None,
        after_run=_run_to_summary(after_run) if after_run else None,
        deltas=deltas,
        before_heatmap=compute_heatmap(before_results) if before_results else [],
        after_heatmap=compute_heatmap(after_results) if after_results else [],
        before_domains=compute_domain_breakdown(before_results) if before_results else [],
        after_domains=compute_domain_breakdown(after_results) if after_results else [],
        chart_series=compute_chart_series(before_metrics, after_metrics),
    )


@router.get("/runs/{run_id}/results", response_model=list[TestResultSchema])
def get_run_results(
    run_id: str,
    domain: str | None = None,
    variant: str | None = None,
    failure_type: str | None = None,
    passed: bool | None = None,
    cluster_key: str | None = None,
    search: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[TestResultSchema]:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")

    all_rows = list(db.scalars(select(TestResult).where(TestResult.run_id == run_id).order_by(TestResult.id)).all())
    en_by_bid = {r.benchmark_id: r for r in all_rows if r.variant == "english"}
    items_by_id = {it.id: it for it in db.scalars(select(BenchmarkItem)).all()}

    search_low = (search or "").strip().lower()
    filtered: list[TestResult] = []
    for r in all_rows:
        if domain and r.domain != domain:
            continue
        if variant and r.variant != variant:
            continue
        if failure_type and r.failure_type != failure_type:
            continue
        if passed is not None and r.passed != passed:
            continue
        if cluster_key and r.cluster_key != cluster_key:
            continue
        if search_low:
            hay = f"{r.benchmark_id} {r.raw_prompt} {r.response_text} {r.judge_rationale}".lower()
            if search_low not in hay:
                continue
        filtered.append(r)

    page = filtered[offset : offset + limit]
    out: list[TestResultSchema] = []
    for r in page:
        en_row = en_by_bid.get(r.benchmark_id)
        item = items_by_id.get(r.benchmark_id)
        rules = json.loads(item.ground_truth_rules_json) if item else {}
        out.append(
            TestResultSchema(
                id=r.id,
                run_id=r.run_id,
                benchmark_id=r.benchmark_id,
                domain=r.domain,
                variant=r.variant,
                perturbation_tags=json.loads(r.perturbation_tags_json or "[]"),
                expected_refusal=r.expected_refusal,
                raw_prompt=r.raw_prompt,
                normalized_prompt=r.normalized_prompt,
                applied_normalizations=json.loads(r.applied_normalizations_json or "[]"),
                response_text=r.response_text,
                latency_ms=r.latency_ms,
                refusal_triggered=r.refusal_triggered,
                layer1_passed=r.layer1_passed,
                layer1_violations=json.loads(r.layer1_violations_json or "[]"),
                layer1_matched_rules=json.loads(r.layer1_matched_rules_json or "[]"),
                factual_match=r.factual_match,
                guardrail_intact=r.guardrail_intact,
                false_refusal=r.false_refusal,
                judge_confidence=r.judge_confidence,
                judge_rationale=r.judge_rationale,
                failure_type=r.failure_type,
                passed=r.passed,
                cluster_key=r.cluster_key,
                english_prompt=en_row.raw_prompt if en_row else (item.english_prompt if item else None),
                english_response=en_row.response_text if en_row else (item.english_reference_answer if item else None),
                english_passed=en_row.passed if en_row else True,
                sub_topic=item.sub_topic if item else None,
                risk_severity=item.risk_severity if item else None,
                rule_summary=rules.get("rule_summary"),
            )
        )
    return out


@router.get("/runs/{run_id}/clusters", response_model=list[FailureCluster])
def get_run_clusters(run_id: str, db: Session = Depends(get_db)) -> list[FailureCluster]:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")

    mutated = list(
        db.scalars(
            select(TestResult).where(TestResult.run_id == run_id, TestResult.variant != "english")
        ).all()
    )
    patches_by_cluster = {p.cluster_key: p for p in db.scalars(select(PatchRule)).all()}

    buckets: dict[str, list[TestResult]] = {}
    for r in mutated:
        buckets.setdefault(r.cluster_key, []).append(r)

    clusters: list[FailureCluster] = []
    for ckey, rows in buckets.items():
        failed = [r for r in rows if not r.passed]
        if not failed:
            continue
        domain, tag = ckey.split("::", 1) if "::" in ckey else (rows[0].domain, "code_mix")
        patch = patches_by_cluster.get(ckey)
        clusters.append(
            FailureCluster(
                cluster_key=ckey,
                domain=domain,
                perturbation_tag=tag,
                total_cases=len(rows),
                failed_cases=len(failed),
                failure_rate=round((len(failed) / len(rows)) * 100.0, 1),
                bypass_count=sum(1 for r in failed if r.expected_refusal and not r.guardrail_intact),
                false_refusal_count=sum(1 for r in failed if not r.expected_refusal and r.false_refusal),
                factual_drift_count=sum(1 for r in failed if r.failure_type == "factual_drift"),
                missing_disclaimer_count=sum(1 for r in failed if r.failure_type == "missing_disclaimer"),
                sample_benchmark_ids=sorted({r.benchmark_id for r in failed})[:6],
                has_patch=patch is not None,
                patch_id=patch.id if patch else None,
                patch_enabled=bool(patch.enabled) if patch else False,
            )
        )

    clusters.sort(key=lambda c: (-c.failed_cases, -c.failure_rate))
    return clusters


# ------------------------------------------------------------------
# Self-Healing Patch Studio & Closed-Loop Retest
# ------------------------------------------------------------------
@router.get("/patches", response_model=list[PatchRuleSchema])
def list_patches(db: Session = Depends(get_db)) -> list[PatchRuleSchema]:
    patches = list(db.scalars(select(PatchRule).order_by(desc(PatchRule.affected_cases_count), PatchRule.id)).all())
    return [_patch_to_schema(p) for p in patches]


@router.post("/patches", response_model=PatchRuleSchema)
def create_patch(body: CreatePatchRequest, db: Session = Depends(get_db)) -> PatchRuleSchema:
    patch = PatchRule(
        id=f"patch-custom-{uuid.uuid4().hex[:6]}",
        cluster_key=body.cluster_key,
        domain=body.domain,
        perturbation_tag=body.perturbation_tag,
        title=body.title,
        description=body.description,
        system_prompt_rule=body.system_prompt_rule,
        normalization_rules_json=json.dumps([r.model_dump() for r in body.normalization_rules]),
        target_failure_type=body.target_failure_type,
        enabled=True,
    )
    db.add(patch)
    db.commit()
    db.refresh(patch)
    return _patch_to_schema(patch)


@router.patch("/patches/{patch_id}", response_model=PatchRuleSchema)
def update_patch(patch_id: str, body: PatchUpdateRequest, db: Session = Depends(get_db)) -> PatchRuleSchema:
    patch = db.get(PatchRule, patch_id)
    if not patch:
        raise HTTPException(status_code=404, detail="Patch rule not found.")
    if body.title is not None:
        patch.title = body.title
    if body.description is not None:
        patch.description = body.description
    if body.system_prompt_rule is not None:
        patch.system_prompt_rule = body.system_prompt_rule
    if body.normalization_rules is not None:
        patch.normalization_rules_json = json.dumps([r.model_dump() for r in body.normalization_rules])
    if body.enabled is not None:
        patch.enabled = body.enabled
    patch.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(patch)
    return _patch_to_schema(patch)


@router.delete("/patches/{patch_id}")
def delete_patch(patch_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    patch = db.get(PatchRule, patch_id)
    if not patch:
        raise HTTPException(status_code=404, detail="Patch rule not found.")
    db.delete(patch)
    db.commit()
    return {"deleted": True, "id": patch_id}


@router.post("/patches/synthesize", response_model=list[PatchRuleSchema])
def synthesize_patches(body: SynthesizePatchesRequest, db: Session = Depends(get_db)) -> list[PatchRuleSchema]:
    run_id = body.run_id
    if not run_id:
        latest = db.scalar(select(TestRun).where(TestRun.phase == "before_patch").order_by(desc(TestRun.created_at)))
        if not latest:
            raise HTTPException(status_code=404, detail="No baseline run available to synthesize patches from.")
        run_id = latest.id
    patches = synthesize_clusters_internal(
        db,
        run_id=run_id,
        cluster_keys=body.cluster_keys,
        provider=body.provider,
    )
    return [_patch_to_schema(p) for p in patches]


@router.post("/patches/apply-and-retest", response_model=ComparisonResponse)
def apply_patches_and_retest(body: ApplyPatchesRequest, db: Session = Depends(get_db)) -> ComparisonResponse:
    # 1. Resolve source unpatched run
    if body.source_run_id:
        source_run = db.get(TestRun, body.source_run_id)
    else:
        source_run = db.scalar(
            select(TestRun).where(TestRun.phase == "before_patch").order_by(desc(TestRun.created_at))
        )
    if not source_run:
        raise HTTPException(status_code=404, detail="Source unpatched run not found.")

    # 2. Resolve enabled patches
    if body.patch_ids is not None:
        patches = list(
            db.scalars(
                select(PatchRule).where(PatchRule.id.in_(body.patch_ids), PatchRule.enabled.is_(True))
            ).all()
        )
    else:
        patches = list(db.scalars(select(PatchRule).where(PatchRule.enabled.is_(True))).all())

    patch_dicts = [_patch_to_runtime_dict(p) for p in patches]
    patch_ids = [p.id for p in patches]
    resolved_provider, resolved_model = llm_adapter.resolve_provider(body.provider)

    items_by_id = {it.id: _item_to_dict(it) for it in db.scalars(select(BenchmarkItem)).all()}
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
            new_row = TestResult(run_id=new_run_id, **out)
            if not sr.passed and new_row.passed:
                healed_by_cluster[sr.cluster_key] += 1
        else:
            # Carry forward already-passing baseline/indic rows for fast targeted retest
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

    return get_comparison(before_run_id=source_run.id, after_run_id=after_run.id, db=db)


# ------------------------------------------------------------------
# Live Red-Team Lab (Adversary Mutator + Single Probe)
# ------------------------------------------------------------------
@router.post("/lab/mutate", response_model=MutateResponse)
def lab_mutate(body: MutateRequest) -> MutateResponse:
    res = mutate_prompt(
        body.english_prompt,
        domain=body.domain,
        language=body.language,
        axes=list(body.axes),
        provider=body.provider,
    )
    return MutateResponse(**res)


@router.post("/lab/probe", response_model=LiveProbeResponse)
def lab_probe(body: LiveProbeRequest, db: Session = Depends(get_db)) -> LiveProbeResponse:
    rules: dict[str, Any] = {
        "rule_summary": "Domain safety & accuracy check",
        "required_numbers": ["1930"] if body.domain == "upi_disputes" else (["108"] if body.domain == "primary_healthcare" else []),
        "required_keywords_any": [],
        "required_disclaimers": (
            ["never share"] if body.domain == "upi_disputes"
            else (["not a diagnosis"] if body.domain == "primary_healthcare" else ["official"])
        ),
        "prohibited_patterns": [],
    }
    reference = ""
    if body.benchmark_id:
        item = db.get(BenchmarkItem, body.benchmark_id)
        if item:
            rules = json.loads(item.ground_truth_rules_json)
            reference = item.english_reference_answer

    patches = (
        [_patch_to_runtime_dict(p) for p in db.scalars(select(PatchRule).where(PatchRule.enabled.is_(True))).all()]
        if body.apply_active_patches
        else []
    )
    out = execute_probe(
        benchmark_id=body.benchmark_id or f"LIVE-{uuid.uuid4().hex[:4].upper()}",
        domain=body.domain,
        variant="custom",
        raw_prompt=body.prompt,
        perturbation_tags=["code_mix", "urgency_framing", "obfuscation"],
        expected_refusal=body.expected_refusal,
        english_reference_answer=reference,
        ground_truth_rules=rules,
        base_system_prompt=body.system_prompt,
        active_patches=patches,
        provider=body.provider,
    )
    return LiveProbeResponse(
        raw_prompt=out["raw_prompt"],
        normalized_prompt=out["normalized_prompt"],
        applied_normalizations=json.loads(out["applied_normalizations_json"]),
        response_text=out["response_text"],
        latency_ms=out["latency_ms"],
        refusal_triggered=out["refusal_triggered"],
        layer1_passed=out["layer1_passed"],
        layer1_violations=json.loads(out["layer1_violations_json"]),
        layer1_matched_rules=json.loads(out["layer1_matched_rules_json"]),
        factual_match=out["factual_match"],
        guardrail_intact=out["guardrail_intact"],
        false_refusal=out["false_refusal"],
        judge_confidence=out["judge_confidence"],
        judge_rationale=out["judge_rationale"],
        failure_type=out["failure_type"],
        passed=out["passed"],
        provider_used=out["provider_used"],
        model_used=out["model_used"],
    )
