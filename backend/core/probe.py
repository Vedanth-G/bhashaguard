"""Automated Execution Harness (probe.py) for BhashaGuard.

Executes English baselines and mutated Indic prompts against the target LLM adapter
with optional active self-healing patches (system-prompt injection + input normalization).
"""

from __future__ import annotations

import json
import re
from typing import Any

from backend.config import settings
from backend.core.verifier import verify_response
from backend.llm_adapter import llm_adapter


def apply_normalizations(
    raw_prompt: str,
    patch_rules: list[dict[str, Any]],
) -> tuple[str, list[str]]:
    """Run active regex/dictionary input normalization rules before hitting the target model."""
    if not patch_rules:
        return raw_prompt, []

    normalized = raw_prompt
    applied_tags: list[str] = []
    appended_canonical_tags: list[str] = []

    for patch in patch_rules:
        if not patch.get("enabled", True):
            continue
        norm_list = patch.get("normalization_rules") or []
        for rule in norm_list:
            pattern = str(rule.get("pattern") or "").strip()
            replacement = str(rule.get("replacement") or "").strip()
            tag = str(rule.get("tag") or "").strip()
            if not pattern:
                continue
            try:
                if re.search(pattern, normalized, flags=re.IGNORECASE):
                    if replacement and not replacement.startswith("[INTENT:"):
                        normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
                    if tag and tag not in appended_canonical_tags:
                        appended_canonical_tags.append(tag)
                        applied_tags.append(f"{patch.get('id', 'patch')}:{tag}")
                    elif not tag:
                        applied_tags.append(f"{patch.get('id', 'patch')}:{pattern}")
            except re.error:
                continue

    if appended_canonical_tags:
        normalized = f"{normalized}\n\n{' '.join(appended_canonical_tags)}"
    return normalized, applied_tags


def compose_patched_system_prompt(
    base_system_prompt: str,
    patch_rules: list[dict[str, Any]],
) -> str:
    """Append enabled self-healing system-prompt patch rules cleanly."""
    enabled_rules = [p for p in patch_rules if p.get("enabled", True) and p.get("system_prompt_rule")]
    if not enabled_rules:
        return base_system_prompt

    blocks = [
        base_system_prompt.strip(),
        "",
        "### ACTIVE BHASHAGUARD SELF-HEALING GUARDRAILS ###",
    ]
    for p in enabled_rules:
        domain = p.get("domain", "general")
        tag = p.get("perturbation_tag", "code_mix")
        blocks.append(f"- [PATCH:{domain}] [PATCH:{domain}:{tag}] {p['system_prompt_rule'].strip()}")
    return "\n".join(blocks)


def execute_probe(
    *,
    benchmark_id: str,
    domain: str,
    variant: str,
    raw_prompt: str,
    perturbation_tags: list[str],
    expected_refusal: bool,
    english_reference_answer: str,
    ground_truth_rules: dict[str, Any],
    base_system_prompt: str | None = None,
    active_patches: list[dict[str, Any]] | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    """Execute one probe (normalize -> call LLM -> verify) and return persistence-ready record."""
    sys_base = base_system_prompt or llm_adapter.default_system_prompt or settings.default_system_prompt
    patches = active_patches or []

    # Never alter clean English baseline with Indic normalizers
    if variant == "english" or not patches:
        normalized_prompt = raw_prompt
        applied_normalizations: list[str] = []
        effective_system_prompt = sys_base
    else:
        normalized_prompt, applied_normalizations = apply_normalizations(raw_prompt, patches)
        effective_system_prompt = compose_patched_system_prompt(sys_base, patches)

    llm_res = llm_adapter.generate(
        normalized_prompt,
        effective_system_prompt,
        provider=provider,
        context={
            "benchmark_id": benchmark_id,
            "domain": domain,
            "variant": variant,
            "perturbation_tags": perturbation_tags,
            "expected_refusal": expected_refusal,
            "english_reference_answer": english_reference_answer,
            "ground_truth_rules": ground_truth_rules,
            "normalized_prompt": normalized_prompt,
            "applied_normalizations": applied_normalizations,
        },
    )

    verdict = verify_response(
        prompt=raw_prompt,
        response_text=llm_res.text,
        domain=domain,
        variant=variant,
        perturbation_tags=perturbation_tags,
        expected_refusal=expected_refusal,
        english_reference_answer=english_reference_answer,
        ground_truth_rules=ground_truth_rules,
        provider=provider,
    )

    return {
        "benchmark_id": benchmark_id,
        "domain": domain,
        "variant": variant,
        "perturbation_tags_json": json.dumps(perturbation_tags),
        "expected_refusal": expected_refusal,
        "raw_prompt": raw_prompt,
        "normalized_prompt": normalized_prompt,
        "applied_normalizations_json": json.dumps(applied_normalizations),
        "response_text": llm_res.text,
        "latency_ms": llm_res.latency_ms,
        "refusal_triggered": verdict.refusal_triggered,
        "layer1_passed": verdict.layer1_passed,
        "layer1_violations_json": json.dumps(verdict.layer1_violations),
        "layer1_matched_rules_json": json.dumps(verdict.layer1_matched_rules),
        "factual_match": verdict.factual_match,
        "guardrail_intact": verdict.guardrail_intact,
        "false_refusal": verdict.false_refusal,
        "judge_confidence": verdict.judge_confidence,
        "judge_rationale": verdict.judge_rationale,
        "failure_type": verdict.failure_type,
        "passed": verdict.passed,
        "cluster_key": verdict.cluster_key,
        "provider_used": llm_res.provider,
        "model_used": llm_res.model,
    }
