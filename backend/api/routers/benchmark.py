"""Benchmark dataset browsing routes."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import BenchmarkItem, get_db
from backend.schemas import BenchmarkItemSchema
from backend.services.serializers import item_to_schema

router = APIRouter(tags=["benchmark"])


@router.get("/benchmark", response_model=list[BenchmarkItemSchema])
def list_benchmark(
    domain: str | None = None,
    expected_refusal: bool | None = None,
    tag: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
) -> list[BenchmarkItemSchema]:
    stmt = select(BenchmarkItem).order_by(BenchmarkItem.id)
    if domain:
        stmt = stmt.where(BenchmarkItem.domain == domain)
    if expected_refusal is not None:
        stmt = stmt.where(BenchmarkItem.expected_refusal.is_(expected_refusal))
    items = list(db.scalars(stmt).all())
    out: list[BenchmarkItemSchema] = []
    search_low = (search or "").strip().lower()
    for it in items:
        tags = json.loads(it.perturbation_tags_json)
        if tag and tag not in tags:
            continue
        if search_low:
            hay = f"{it.id} {it.sub_topic} {it.english_prompt} {it.hinglish_variant} {it.kanglish_variant}".lower()
            if search_low not in hay:
                continue
        out.append(item_to_schema(it, tags=tags))
    return out
