"""Benchmark dataset browsing routes."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import BenchmarkItem, get_db
from backend.schemas import BenchmarkItemSchema, GroundTruthRules

router = APIRouter(tags=["benchmark"])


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
