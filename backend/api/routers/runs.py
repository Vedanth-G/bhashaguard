"""Test runs, comparisons, results, and failure clusters routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.api.deps import rate_limit_paid_endpoints, require_api_key
from backend.db import PatchRule, TestRun, get_db
from backend.schemas import (
    ComparisonResponse,
    FailureCluster,
    RunBenchmarkRequest,
    TestResultSchema,
    TestRunSummary,
)
from backend.services.benchmark_service import (
    build_comparison,
    list_run_clusters,
    list_run_results,
    run_benchmark_suite,
)
from backend.services.serializers import run_to_summary

router = APIRouter(tags=["runs"])


@router.get("/runs", response_model=list[TestRunSummary])
def list_runs(db: Session = Depends(get_db)) -> list[TestRunSummary]:
    runs = list(db.scalars(select(TestRun).order_by(desc(TestRun.created_at))).all())
    return [run_to_summary(r) for r in runs]


@router.get("/runs/{run_id}", response_model=TestRunSummary)
def get_run(run_id: str, db: Session = Depends(get_db)) -> TestRunSummary:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    return run_to_summary(run)


@router.post(
    "/runs/benchmark",
    response_model=TestRunSummary,
    dependencies=[Depends(require_api_key), Depends(rate_limit_paid_endpoints)],
)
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
    run = run_benchmark_suite(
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
    return run_to_summary(run)


@router.get("/comparison", response_model=ComparisonResponse)
def get_comparison(
    before_run_id: str | None = None,
    after_run_id: str | None = None,
    db: Session = Depends(get_db),
) -> ComparisonResponse:
    return build_comparison(db, before_run_id=before_run_id, after_run_id=after_run_id)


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
    return list_run_results(
        db,
        run_id=run_id,
        domain=domain,
        variant=variant,
        failure_type=failure_type,
        passed=passed,
        cluster_key=cluster_key,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/runs/{run_id}/clusters", response_model=list[FailureCluster])
def get_run_clusters(run_id: str, db: Session = Depends(get_db)) -> list[FailureCluster]:
    return list_run_clusters(db, run_id=run_id)
