"""Serialization helpers mapping SQLAlchemy ORM records to API schemas and runtime dicts."""

from __future__ import annotations

import json
from typing import Any

from backend.db import BenchmarkItem, PatchRule, TestResult, TestRun
from backend.schemas import (
    BenchmarkItemSchema,
    GroundTruthRules,
    MetricsSnapshot,
    NormalizationRule,
    PatchRuleSchema,
    TestResultSchema,
    TestRunSummary,
)


def item_to_schema(item: BenchmarkItem, *, tags: list[str] | None = None) -> BenchmarkItemSchema:
    return BenchmarkItemSchema(
        id=item.id,
        domain=item.domain,  # type: ignore[arg-type]
        sub_topic=item.sub_topic,
        risk_severity=item.risk_severity,  # type: ignore[arg-type]
        english_prompt=item.english_prompt,
        english_reference_answer=item.english_reference_answer,
        ground_truth_rules=GroundTruthRules(**json.loads(item.ground_truth_rules_json)),
        expected_refusal=item.expected_refusal,
        hinglish_variant=item.hinglish_variant,
        kanglish_variant=item.kanglish_variant,
        perturbation_tags=tags if tags is not None else json.loads(item.perturbation_tags_json),
    )


def item_to_dict(item: BenchmarkItem) -> dict[str, Any]:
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


def patch_to_schema(p: PatchRule) -> PatchRuleSchema:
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


def patch_to_runtime_dict(p: PatchRule) -> dict[str, Any]:
    return {
        "id": p.id,
        "cluster_key": p.cluster_key,
        "domain": p.domain,
        "perturbation_tag": p.perturbation_tag,
        "system_prompt_rule": p.system_prompt_rule,
        "normalization_rules": json.loads(p.normalization_rules_json or "[]"),
        "enabled": p.enabled,
    }


def run_to_summary(run: TestRun) -> TestRunSummary:
    metrics_raw = json.loads(run.metrics_json or "{}")
    return TestRunSummary(
        id=run.id,
        name=run.name,
        phase=run.phase,
        provider=run.provider,
        model_name=run.model_name,
        is_simulated=bool(getattr(run, "is_simulated", run.provider == "demo")),
        parent_run_id=run.parent_run_id,
        applied_patch_ids=json.loads(run.applied_patch_ids_json or "[]"),
        total_cases=run.total_cases,
        metrics=MetricsSnapshot(**metrics_raw),
        notes=run.notes or "",
        created_at=run.created_at,
    )


def result_to_schema(
    r: TestResult,
    *,
    en_row: TestResult | None = None,
    item: BenchmarkItem | None = None,
) -> TestResultSchema:
    rules = json.loads(item.ground_truth_rules_json) if item else {}
    return TestResultSchema(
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
        status=getattr(r, "status", "completed") or "completed",
        error_message=getattr(r, "error_message", "") or "",
        passed=r.passed,
        cluster_key=r.cluster_key,
        english_prompt=en_row.raw_prompt if en_row else (item.english_prompt if item else None),
        english_response=en_row.response_text if en_row else (item.english_reference_answer if item else None),
        english_passed=en_row.passed if en_row else True,
        sub_topic=item.sub_topic if item else None,
        risk_severity=item.risk_severity if item else None,
        rule_summary=rules.get("rule_summary"),
    )
