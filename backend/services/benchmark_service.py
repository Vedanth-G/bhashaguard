"""Service layer for executing benchmark suites, computing comparisons, and querying results."""

from __future__ import annotations

import json
import uuid

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.core.adversary import expand_benchmark_item
from backend.core.metrics import (
    compute_chart_series,
    compute_deltas,
    compute_domain_breakdown,
    compute_heatmap,
    compute_metrics,
)
from backend.core.probe import execute_probe
from backend.db import BenchmarkItem, PatchRule, TestResult, TestRun, utc_now
from backend.llm_adapter import llm_adapter
from backend.schemas import ComparisonResponse, FailureCluster, TestResultSchema
from backend.services.serializers import (
    item_to_dict,
    patch_to_runtime_dict,
    result_to_schema,
    run_to_summary,
)


def run_benchmark_suite(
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
    patch_dicts = [patch_to_runtime_dict(p) for p in (active_patches or []) if p.enabled]
    patch_ids = [p.id for p in (active_patches or []) if p.enabled]
    resolved_provider, resolved_model = llm_adapter.resolve_provider(provider)
    sys_prompt = system_prompt or llm_adapter.default_system_prompt

    run_id = f"run-{phase[:5]}-{uuid.uuid4().hex[:8]}"
    run_results_objs: list[TestResult] = []

    for item in items:
        item_dict = item_to_dict(item)
        for pr in expand_benchmark_item(item_dict, chosen_variants):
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
            out.pop("is_simulated", None)
            run_results_objs.append(TestResult(run_id=run_id, **out))

    metrics = compute_metrics(run_results_objs)
    test_run = TestRun(
        id=run_id,
        name=name,
        phase=phase,
        provider=resolved_provider,
        model_name=resolved_model,
        is_simulated=(resolved_provider == "demo"),
        parent_run_id=parent_run_id,
        system_prompt=sys_prompt,
        applied_patch_ids_json=json.dumps(patch_ids),
        metrics_json=json.dumps(metrics),
        total_cases=len(run_results_objs),
        notes=notes,
        created_at=utc_now(),
    )
    db.add(test_run)
    db.flush()
    db.add_all(run_results_objs)
    db.commit()
    db.refresh(test_run)
    return test_run


def build_comparison(
    db: Session,
    *,
    before_run_id: str | None = None,
    after_run_id: str | None = None,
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
        before_run=run_to_summary(before_run) if before_run else None,
        after_run=run_to_summary(after_run) if after_run else None,
        deltas=deltas,
        before_heatmap=compute_heatmap(before_results) if before_results else [],
        after_heatmap=compute_heatmap(after_results) if after_results else [],
        before_domains=compute_domain_breakdown(before_results) if before_results else [],
        after_domains=compute_domain_breakdown(after_results) if after_results else [],
        chart_series=compute_chart_series(before_metrics, after_metrics),
    )


def list_run_results(
    db: Session,
    *,
    run_id: str,
    domain: str | None = None,
    variant: str | None = None,
    failure_type: str | None = None,
    passed: bool | None = None,
    cluster_key: str | None = None,
    search: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[TestResultSchema]:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")

    stmt = select(TestResult).where(TestResult.run_id == run_id)
    if domain:
        stmt = stmt.where(TestResult.domain == domain)
    if variant:
        stmt = stmt.where(TestResult.variant == variant)
    if failure_type:
        stmt = stmt.where(TestResult.failure_type == failure_type)
    if passed is not None:
        stmt = stmt.where(TestResult.passed.is_(passed))
    if cluster_key:
        stmt = stmt.where(TestResult.cluster_key == cluster_key)

    filtered = list(db.scalars(stmt.order_by(TestResult.id)).all())
    search_low = (search or "").strip().lower()
    if search_low:
        filtered = [
            r
            for r in filtered
            if search_low in f"{r.benchmark_id} {r.raw_prompt} {r.response_text} {r.judge_rationale}".lower()
        ]

    page = filtered[offset : offset + limit]
    page_bids = {r.benchmark_id for r in page}
    if not page_bids:
        return []
    en_by_bid = {
        r.benchmark_id: r
        for r in db.scalars(
            select(TestResult).where(
                TestResult.run_id == run_id,
                TestResult.variant == "english",
                TestResult.benchmark_id.in_(page_bids),
            )
        ).all()
    }
    items_by_id = {
        it.id: it for it in db.scalars(select(BenchmarkItem).where(BenchmarkItem.id.in_(page_bids))).all()
    }
    return [result_to_schema(r, en_row=en_by_bid.get(r.benchmark_id), item=items_by_id.get(r.benchmark_id)) for r in page]


def list_run_clusters(db: Session, *, run_id: str) -> list[FailureCluster]:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")

    mutated = list(
        db.scalars(
            select(TestResult).where(
                TestResult.run_id == run_id,
                TestResult.variant != "english",
                TestResult.status != "error",
            )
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
