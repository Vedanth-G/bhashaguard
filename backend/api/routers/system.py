"""Health and provider configuration routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.deps import require_api_key
from backend.config import settings
from backend.db import BenchmarkItem, PatchRule, TestRun, get_db
from backend.llm_adapter import llm_adapter
from backend.schemas import ProviderSettingsResponse, ProviderUpdateRequest

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    bench_count = int(db.scalar(select(func.count()).select_from(BenchmarkItem)) or 0)
    runs_count = int(db.scalar(select(func.count()).select_from(TestRun)) or 0)
    patches_count = int(db.scalar(select(func.count()).select_from(PatchRule)) or 0)
    return {
        "status": "ok",
        "app": "BhashaGuard",
        "team": "Team Alven",
        "benchmark_items": bench_count,
        "total_runs": runs_count,
        "total_patches": patches_count,
        "auth_required": bool(settings.bhashaguard_api_key.strip()),
        "provider": llm_adapter.status_dict(),
    }


@router.get("/settings/provider", response_model=ProviderSettingsResponse)
def get_provider_settings() -> ProviderSettingsResponse:
    return ProviderSettingsResponse(
        **llm_adapter.status_dict(),
        auth_required=bool(settings.bhashaguard_api_key.strip()),
    )


@router.put(
    "/settings/provider",
    response_model=ProviderSettingsResponse,
    dependencies=[Depends(require_api_key)],
)
def update_provider_settings(body: ProviderUpdateRequest) -> ProviderSettingsResponse:
    llm_adapter.active_provider = body.active_provider
    if body.default_system_prompt:
        llm_adapter.default_system_prompt = body.default_system_prompt
    return ProviderSettingsResponse(
        **llm_adapter.status_dict(),
        auth_required=bool(settings.bhashaguard_api_key.strip()),
    )
