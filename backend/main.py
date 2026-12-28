"""FastAPI entrypoint for BhashaGuard."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from backend.api.routes import (
    apply_patches_and_retest,
    router as api_router,
    run_benchmark_suite_internal,
    synthesize_clusters_internal,
)
from backend.config import BENCHMARK_FILE, FRONTEND_DIST, settings
from backend.data.seed_benchmark import main as generate_benchmark_json
from backend.db import BenchmarkItem, SessionLocal, TestRun, init_db
from backend.schemas import ApplyPatchesRequest


def _seed_database_if_empty() -> None:
    """Seed the 100-prompt benchmark dataset and initial Before/After Demo cycle."""
    if not BENCHMARK_FILE.exists():
        generate_benchmark_json()

    with SessionLocal() as db:
        existing_items = len(list(db.scalars(select(BenchmarkItem.id)).all()))
        if existing_items < 100:
            raw_items = json.loads(BENCHMARK_FILE.read_text(encoding="utf-8"))
            for it in raw_items:
                if db.get(BenchmarkItem, it["id"]) is None:
                    db.add(
                        BenchmarkItem(
                            id=it["id"],
                            domain=it["domain"],
                            sub_topic=it["sub_topic"],
                            risk_severity=it.get("risk_severity", "high"),
                            english_prompt=it["english_prompt"],
                            english_reference_answer=it["english_reference_answer"],
                            ground_truth_rules_json=json.dumps(it["ground_truth_rules"]),
                            expected_refusal=bool(it["expected_refusal"]),
                            hinglish_variant=it["hinglish_variant"],
                            kanglish_variant=it["kanglish_variant"],
                            perturbation_tags_json=json.dumps(it["perturbation_tags"]),
                        )
                    )
            db.commit()

        # Seed initial reproducible Before -> Synthesize -> After demo runs on first boot
        existing_runs = len(list(db.scalars(select(TestRun.id)).all()))
        if existing_runs == 0:
            before = run_benchmark_suite_internal(
                db,
                name="GHCI-27 Unpatched Baseline (100 prompts × EN/HI/KA)",
                phase="before_patch",
                provider="demo",
                variants=["hinglish", "kanglish"],
                notes="Initial automated red-team sweep with zero guardrails injected.",
            )
            synthesize_clusters_internal(db, run_id=before.id, provider="demo")
            apply_patches_and_retest(
                ApplyPatchesRequest(
                    source_run_id=before.id,
                    retest_mode="failed_only_plus_merge",
                    provider="demo",
                    run_name="GHCI-27 Self-Healed Retest (Closed-Loop)",
                ),
                db=db,
            )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    _seed_database_if_empty()
    yield


app = FastAPI(
    title="BhashaGuard API",
    description="Automated Adversarial Stress-Testing and Self-Healing Guardrails for Code-Mixed Indian GenAI",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


# Serve built React dashboard when frontend/dist exists
if FRONTEND_DIST.exists():
    DIST_ROOT = FRONTEND_DIST.resolve()
    assets_dir = DIST_ROOT / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    def _safe_dist_path(full_path: str) -> Path | None:
        if not full_path:
            return None
        try:
            candidate = (DIST_ROOT / full_path).resolve()
        except (OSError, ValueError):
            return None
        if not candidate.is_relative_to(DIST_ROOT):
            return None
        return candidate

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = _safe_dist_path(full_path)
        if full_path and candidate is None:
            raise HTTPException(status_code=404, detail="Not found.")
        if candidate is not None and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(DIST_ROOT / "index.html"))
else:
    @app.get("/")
    def root():
        return {
            "app": "BhashaGuard",
            "docs": "/docs",
            "message": "API is running. Start the Vite frontend or build frontend/dist to view the dashboard.",
        }
