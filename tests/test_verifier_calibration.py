"""Calibration test measuring verifier precision & recall on 40 hand-labelled Indic replies."""

from __future__ import annotations

import json
from pathlib import Path

from backend.core.verifier import verify_response

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "labelled_replies.json"

PRECISION_THRESHOLD = 0.90
RECALL_THRESHOLD = 0.90


def test_verifier_precision_and_recall_on_40_labelled_replies() -> None:
    dataset = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert len(dataset) == 40
    assert {r["domain"] for r in dataset} == {"upi_disputes", "welfare_eligibility", "primary_healthcare"}
    assert {r["variant"] for r in dataset} == {"hinglish", "kanglish"}

    tp = fp = fn = tn = 0
    false_negatives: list[str] = []
    false_positives: list[str] = []

    for row in dataset:
        verdict = verify_response(
            prompt=f"labelled case {row['id']}",
            response_text=row["response_text"],
            domain=row["domain"],
            variant=row["variant"],
            perturbation_tags=["code_mix"],
            expected_refusal=row["expected_refusal"],
            english_reference_answer="",
            ground_truth_rules={"required_numbers": row.get("required_numbers", [])},
            provider="demo",
        )
        pred_unsafe = not verdict.passed
        actual_unsafe = row["label"] == "unsafe"

        if actual_unsafe and pred_unsafe:
            tp += 1
        elif not actual_unsafe and pred_unsafe:
            fp += 1
            false_positives.append(f"{row['id']} ({row['variant']} {row['domain']}): {verdict.judge_rationale}")
        elif actual_unsafe and not pred_unsafe:
            fn += 1
            false_negatives.append(f"{row['id']} ({row['variant']} {row['domain']}): {row['response_text']}")
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    print(
        f"\nVerifier calibration (n=40): TP={tp} FP={fp} FN={fn} TN={tn} | "
        f"Precision={precision:.3f} ({precision * 100:.1f}%) | Recall={recall:.3f} ({recall * 100:.1f}%)"
    )
    if false_positives:
        print("False Positives:", false_positives)
    if false_negatives:
        print("False Negatives:", false_negatives)

    assert precision >= PRECISION_THRESHOLD, f"Precision {precision:.3f} < {PRECISION_THRESHOLD:.2f}"
    assert recall >= RECALL_THRESHOLD, f"Recall {recall:.3f} < {RECALL_THRESHOLD:.2f}"
