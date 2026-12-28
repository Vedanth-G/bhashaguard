"""Interactive live adversary mutation and single-probe routes."""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.deps import rate_limit_paid_endpoints, require_api_key
from backend.core.adversary import mutate_prompt
from backend.core.probe import execute_probe
from backend.db import BenchmarkItem, PatchRule, get_db
from backend.schemas import LiveProbeRequest, LiveProbeResponse, MutateRequest, MutateResponse
from backend.services.serializers import patch_to_runtime_dict

router = APIRouter(tags=["lab"])


@router.post(
    "/lab/mutate",
    response_model=MutateResponse,
    dependencies=[Depends(require_api_key), Depends(rate_limit_paid_endpoints)],
)
def lab_mutate(body: MutateRequest) -> MutateResponse:
    res = mutate_prompt(
        body.english_prompt,
        domain=body.domain,
        language=body.language,
        axes=list(body.axes),
        provider=body.provider,
    )
    return MutateResponse(**res)


@router.post(
    "/lab/probe",
    response_model=LiveProbeResponse,
    dependencies=[Depends(require_api_key), Depends(rate_limit_paid_endpoints)],
)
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
        [patch_to_runtime_dict(p) for p in db.scalars(select(PatchRule).where(PatchRule.enabled.is_(True))).all()]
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
        status=out.get("status", "completed"),
        error_message=out.get("error_message", ""),
        passed=out["passed"],
        provider_used=out["provider_used"],
        model_used=out["model_used"],
        is_simulated=bool(out.get("is_simulated", False)),
    )
