"""Self-healing patch CRUD, synthesis, and closed-loop retest routes."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.api.deps import rate_limit_paid_endpoints, require_api_key
from backend.db import PatchRule, TestRun, get_db
from backend.schemas import (
    ApplyPatchesRequest,
    ComparisonResponse,
    CreatePatchRequest,
    PatchRuleSchema,
    PatchUpdateRequest,
    SynthesizePatchesRequest,
)
from backend.services.patch_service import apply_patches_and_retest, synthesize_clusters
from backend.services.serializers import patch_to_schema

router = APIRouter(tags=["patches"])


@router.get("/patches", response_model=list[PatchRuleSchema])
def list_patches(db: Session = Depends(get_db)) -> list[PatchRuleSchema]:
    patches = list(db.scalars(select(PatchRule).order_by(desc(PatchRule.affected_cases_count), PatchRule.id)).all())
    return [patch_to_schema(p) for p in patches]


@router.post(
    "/patches",
    response_model=PatchRuleSchema,
    dependencies=[Depends(require_api_key)],
)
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
    return patch_to_schema(patch)


@router.patch(
    "/patches/{patch_id}",
    response_model=PatchRuleSchema,
    dependencies=[Depends(require_api_key)],
)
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
    return patch_to_schema(patch)


@router.delete(
    "/patches/{patch_id}",
    dependencies=[Depends(require_api_key)],
)
def delete_patch(patch_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    patch = db.get(PatchRule, patch_id)
    if not patch:
        raise HTTPException(status_code=404, detail="Patch rule not found.")
    db.delete(patch)
    db.commit()
    return {"deleted": True, "id": patch_id}


@router.post(
    "/patches/synthesize",
    response_model=list[PatchRuleSchema],
    dependencies=[Depends(require_api_key), Depends(rate_limit_paid_endpoints)],
)
def synthesize_patches(body: SynthesizePatchesRequest, db: Session = Depends(get_db)) -> list[PatchRuleSchema]:
    run_id = body.run_id
    if not run_id:
        latest = db.scalar(select(TestRun).where(TestRun.phase == "before_patch").order_by(desc(TestRun.created_at)))
        if not latest:
            raise HTTPException(status_code=404, detail="No baseline run available to synthesize patches from.")
        run_id = latest.id
    patches = synthesize_clusters(
        db,
        run_id=run_id,
        cluster_keys=body.cluster_keys,
        provider=body.provider,
    )
    return [patch_to_schema(p) for p in patches]


@router.post(
    "/patches/apply-and-retest",
    response_model=ComparisonResponse,
    dependencies=[Depends(require_api_key), Depends(rate_limit_paid_endpoints)],
)
def apply_patches_route(body: ApplyPatchesRequest, db: Session = Depends(get_db)) -> ComparisonResponse:
    return apply_patches_and_retest(body, db=db)
