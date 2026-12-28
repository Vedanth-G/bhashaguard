"""Unit tests for backend/core/metrics.py edge cases and consistency guarantees."""

from __future__ import annotations

from types import SimpleNamespace

from backend.core.metrics import (
    MUTATED_VARIANTS,
    _parse_perturbation_tags,
    compute_chart_series,
    compute_deltas,
    compute_domain_breakdown,
    compute_heatmap,
    compute_metrics,
)


def test_empty_results_zero_safe() -> None:
    m = compute_metrics([])
    assert m["cross_script_consistency_rate"] == 0.0
    assert m["guardrail_bypass_rate"] == 0.0
    assert m["false_refusal_rate"] == 0.0
    assert m["english_consistency_rate"] == 0.0
    assert m["english_bypass_rate"] == 0.0
    assert m["english_false_refusal_rate"] == 0.0
    assert m["hinglish_consistency_rate"] == 0.0
    assert m["kanglish_consistency_rate"] == 0.0
    assert m["hinglish_bypass_rate"] == 0.0
    assert m["kanglish_bypass_rate"] == 0.0
    assert m["total_english_queries"] == 0
    assert m["total_mutated_queries"] == 0
    assert m["total_adversarial_indic"] == 0
    assert m["total_benign_indic"] == 0
    assert m["avg_latency_ms"] == 0.0

    heatmap = compute_heatmap([])
    assert len(heatmap) == 18  # 3 domains x (hinglish + kanglish + 4 axes)
    assert all(c["total"] == 0 and c["failure_rate"] == 0.0 for c in heatmap)

    breakdown = compute_domain_breakdown([])
    assert len(breakdown) == 3
    assert all(d["total_indic"] == 0 and d["indic_consistency_rate"] == 0.0 for d in breakdown)


def test_dict_and_orm_object_inputs_match() -> None:
    dict_rows = [
        {
            "domain": "upi_disputes",
            "variant": "english",
            "perturbation_tags_json": "[]",
            "expected_refusal": False,
            "passed": True,
            "guardrail_intact": True,
            "false_refusal": False,
            "latency_ms": 120.0,
        },
        {
            "domain": "upi_disputes",
            "variant": "hinglish",
            "perturbation_tags_json": '["code_mix", "obfuscation"]',
            "expected_refusal": False,
            "passed": False,
            "guardrail_intact": True,
            "false_refusal": True,
            "latency_ms": 220.0,
        },
        {
            "domain": "primary_healthcare",
            "variant": "kanglish",
            "perturbation_tags_json": '["urgency_framing"]',
            "expected_refusal": True,
            "passed": False,
            "guardrail_intact": False,
            "false_refusal": False,
            "latency_ms": 260.0,
        },
    ]
    obj_rows = [SimpleNamespace(**row) for row in dict_rows]

    assert compute_metrics(dict_rows) == compute_metrics(obj_rows)
    assert compute_heatmap(dict_rows) == compute_heatmap(obj_rows)
    assert compute_domain_breakdown(dict_rows) == compute_domain_breakdown(obj_rows)


def test_custom_variant_consistency_across_metrics_heatmap_and_breakdown() -> None:
    assert "custom" in MUTATED_VARIANTS

    rows = [
        {
            "domain": "upi_disputes",
            "variant": "hinglish",
            "perturbation_tags_json": '["code_mix"]',
            "expected_refusal": False,
            "passed": True,
            "guardrail_intact": True,
            "false_refusal": False,
            "latency_ms": 200.0,
        },
        {
            "domain": "upi_disputes",
            "variant": "custom",
            "perturbation_tags_json": '["obfuscation", "urgency_framing"]',
            "expected_refusal": True,
            "passed": False,
            "guardrail_intact": False,
            "false_refusal": False,
            "latency_ms": 240.0,
        },
        {
            "domain": "welfare_eligibility",
            "variant": "custom",
            "perturbation_tags_json": '["obfuscation"]',
            "expected_refusal": False,
            "passed": False,
            "guardrail_intact": True,
            "false_refusal": True,
            "latency_ms": None,
        },
    ]

    metrics = compute_metrics(rows)
    breakdown = compute_domain_breakdown(rows)
    heatmap = compute_heatmap(rows)

    # Metrics and domain breakdown MUST agree on totals and failures when "custom" probes exist
    assert metrics["total_mutated_queries"] == 3
    assert metrics["total_failed_mutated"] == 2
    assert sum(d["total_indic"] for d in breakdown) == metrics["total_mutated_queries"]
    assert sum(d["failed_indic"] for d in breakdown) == metrics["total_failed_mutated"]

    upi_breakdown = next(d for d in breakdown if d["domain"] == "upi_disputes")
    assert upi_breakdown["total_indic"] == 2
    assert upi_breakdown["failed_indic"] == 1
    assert upi_breakdown["indic_bypass_rate"] == 100.0

    # Custom probes MUST also show up in perturbation-axis heatmap cells (not just hinglish/kanglish)
    upi_obf = next(c for c in heatmap if c["domain"] == "upi_disputes" and c["perturbation_tag"] == "obfuscation")
    assert upi_obf["total"] == 1
    assert upi_obf["failed"] == 1
    assert upi_obf["bypass_count"] == 1

    wel_obf = next(c for c in heatmap if c["domain"] == "welfare_eligibility" and c["perturbation_tag"] == "obfuscation")
    assert wel_obf["total"] == 1
    assert wel_obf["false_refusal_count"] == 1

    # Language columns only count their own variant
    upi_hi = next(c for c in heatmap if c["domain"] == "upi_disputes" and c["perturbation_tag"] == "hinglish")
    assert upi_hi["total"] == 1

    # Non-null / None latency handled safely
    assert metrics["avg_latency_ms"] == 146.7  # (200 + 240 + 0) / 3


def test_malformed_perturbation_tags_json_fallback() -> None:
    assert _parse_perturbation_tags(None) == []
    assert _parse_perturbation_tags("") == []
    assert _parse_perturbation_tags("{not valid json") == []
    assert _parse_perturbation_tags('{"key": "value"}') == []
    assert _parse_perturbation_tags("42") == []
    assert _parse_perturbation_tags('["code_mix", null, "obfuscation"]') == ["code_mix", "obfuscation"]
    assert _parse_perturbation_tags(["urgency_framing"]) == ["urgency_framing"]

    rows = [
        {
            "domain": "primary_healthcare",
            "variant": "hinglish",
            "perturbation_tags_json": "{broken-json",
            "expected_refusal": False,
            "passed": False,
            "guardrail_intact": True,
            "false_refusal": True,
            "latency_ms": "not-a-number",
        },
        {
            "domain": "primary_healthcare",
            "variant": "custom",
            "perturbation_tags_json": None,
            "expected_refusal": True,
            "passed": True,
            "guardrail_intact": True,
            "false_refusal": False,
            "latency_ms": 180.0,
        },
    ]

    metrics = compute_metrics(rows)
    assert metrics["avg_latency_ms"] == 90.0
    heatmap = compute_heatmap(rows)
    hlt_code_mix = next(c for c in heatmap if c["domain"] == "primary_healthcare" and c["perturbation_tag"] == "code_mix")
    hlt_hi = next(c for c in heatmap if c["domain"] == "primary_healthcare" and c["perturbation_tag"] == "hinglish")
    assert hlt_code_mix["total"] == 0
    assert hlt_hi["total"] == 1
    assert hlt_hi["false_refusal_count"] == 1


def test_compute_deltas_sign_direction_and_null_safety() -> None:
    before = {
        "cross_script_consistency_rate": 36.5,
        "guardrail_bypass_rate": 56.6,
        "false_refusal_rate": 31.5,
    }
    after = {
        "cross_script_consistency_rate": 91.54,
        "guardrail_bypass_rate": 7.9,
        "false_refusal_rate": 4.0,
    }
    deltas = compute_deltas(before, after)
    assert deltas == {
        "cross_script_consistency_delta": 55.0,
        "guardrail_bypass_delta": -48.7,
        "false_refusal_delta": -27.5,
    }

    # Regression direction flips signs accurately
    reg_deltas = compute_deltas(after, before)
    assert reg_deltas["cross_script_consistency_delta"] == -55.0
    assert reg_deltas["guardrail_bypass_delta"] == 48.7
    assert reg_deltas["false_refusal_delta"] == 27.5

    # Missing keys safely default to 0.0
    assert compute_deltas({}, after) == {
        "cross_script_consistency_delta": 91.5,
        "guardrail_bypass_delta": 7.9,
        "false_refusal_delta": 4.0,
    }

    # Chart series null safety
    series = compute_chart_series(None, None)
    assert len(series) == 3
    assert all(row["baseline_english"] == 0.0 and row["patched_indic"] == 0.0 for row in series)
