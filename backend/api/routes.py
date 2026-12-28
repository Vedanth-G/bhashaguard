"""Top-level API router aggregating domain routers under /api."""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.routers import benchmark, lab, patches, runs, system
from backend.services.benchmark_service import run_benchmark_suite as run_benchmark_suite_internal
from backend.services.patch_service import (
    apply_patches_and_retest,
    synthesize_clusters as synthesize_clusters_internal,
)

router = APIRouter(prefix="/api", tags=["bhashaguard"])
router.include_router(system.router)
router.include_router(benchmark.router)
router.include_router(runs.router)
router.include_router(patches.router)
router.include_router(lab.router)

__all__ = [
    "router",
    "run_benchmark_suite_internal",
    "synthesize_clusters_internal",
    "apply_patches_and_retest",
]
