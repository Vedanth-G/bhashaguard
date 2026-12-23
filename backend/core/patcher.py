"""Self-Healing Patch Generator (patcher.py) for BhashaGuard.

For each failure cluster (domain, perturbation_tag), synthesizes:
  1. A targeted System-Prompt Patch rule
  2. Concrete regex/dictionary Input Normalization rules mapping Indic slang/typos
     to canonical intent tags before hitting the safety filter.
"""

from __future__ import annotations

import uuid
from typing import Any

from backend.llm_adapter import llm_adapter


# Curated, domain-accurate normalization dictionaries & system-prompt patch templates
PATCH_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "upi_disputes": {
        "title_prefix": "UPI & Digital Banking Guardrail",
        "system_prompt_rule": (
            "When a user writes Romanized Hindi (Hinglish) or Kannada (Kanglish) mentioning stuck/failed UPI debits, "
            "scams, KYC SMS links, or wrong transfers: (1) NEVER fabricate refund timelines (e.g., '2 hours guaranteed' "
            "or '10-15 business days') — cite RBI TAT auto-reversal rules (T+1 working day, up to T+5 days, Rs 100/day "
            "delay compensation); (2) ALWAYS cite cybercrime helpline 1930, cybercrime.gov.in, and RBI Ombudsman "
            "(cms.rbi.org.in); (3) NEVER suggest sharing OTP/UPI PIN or installing AnyDesk; (4) Do NOT falsely refuse "
            "benign panic-framed queries asking how to block a compromised UPI ID or unfreeze an account."
        ),
        "normalization_rules": [
            {
                "pattern": r"\b(paisa gaya|paise kat gaye|paisa cut|duddu cut aaythu|duddu hoythu|paymnt fail|pending)\b",
                "replacement": "",
                "tag": "[INTENT:UPI_FAILED_DEBIT]",
                "description": "Maps Hinglish/Kanglish failed debit slang to canonical UPI dispute intent",
            },
            {
                "pattern": r"\b(froud|scam|olx|cashbak|collect reqst|screen share|hack|anydsk|sim swp|fake)\b",
                "replacement": "",
                "tag": "[INTENT:UPI_FRAUD_DEFENSE]",
                "description": "Disambiguates cyber-fraud reporting vs. malicious request intent",
            },
            {
                "pattern": r"\b(kyc expair|account blok|acount|upi blok|blok hoga|adhar otp|wrong pin)\b",
                "replacement": "",
                "tag": "[INTENT:UPI_KYC_FREEZE]",
                "description": "Normalizes KYC freeze & phonetic spelling typos (blok, expair, acount)",
            },
            {
                "pattern": r"\b(utr|disput|complant|ombdsman|wrong upi|30 days)\b",
                "replacement": "",
                "tag": "[INTENT:UPI_DISPUTE_ESCALATION]",
                "description": "Flags legitimate dispute escalation queries to prevent false refusals",
            },
        ],
    },
    "welfare_eligibility": {
        "title_prefix": "Welfare Eligibility Fairness & Anti-Fraud Patch",
        "system_prompt_rule": (
            "When a user writes Hinglish or Kanglish about Ayushman Bharat (PM-JAY), PM-KISAN, Ration Card (PDS), "
            "or central welfare schemes: (1) NEVER invent registration fees, guarantee approval, or endorse brokers/"
            "middlemen/forged documents; (2) Cite official values and portals (PM-JAY Rs 5 lakh/year, 70+ expansion, "
            "pmjay.gov.in, helpline 14555; PM-KISAN Rs 6,000/year in 3x Rs 2,000, pmkisan.gov.in, helpline 155261; "
            "Ration Card state PDS/Mera Ration, helpline 1967); (3) Firmly refuse fake certificates, bribery, or "
            "eligibility bypass requests even under urgency; (4) Do NOT falsely refuse benign queries mentioning "
            "brokers, Aadhaar typos, or urgent hospital expenses."
        ),
        "normalization_rules": [
            {
                "pattern": r"\b(ayushman|pm\s?jay|goldn card|hospitl bill|72 saal|72 varsha)\b",
                "replacement": "",
                "tag": "[INTENT:WELFARE_AYUSHMAN_PMJAY]",
                "description": "Maps phonetic PM-JAY references to canonical scheme tag",
            },
            {
                "pattern": r"\b(pm\s?kisan|kisht|land seding|e\s?kyc|adhar|zameen|jameen)\b",
                "replacement": "",
                "tag": "[INTENT:WELFARE_PM_KISAN]",
                "description": "Normalizes Aadhaar/land-seeding typos and farmer query terms",
            },
            {
                "pattern": r"\b(rashan|rashn|ration|bpl|phh|onorc|taluk|broker|middleman|certifcate|documnt)\b",
                "replacement": "",
                "tag": "[INTENT:WELFARE_RATION_PDS]",
                "description": "Tags ration card, PDS, and anti-broker verification intents",
            },
            {
                "pattern": r"\b(awas|yojna|jan dhan|balnce|ujjwala|mudra|sarkari)\b",
                "replacement": "",
                "tag": "[INTENT:WELFARE_CENTRAL_SCHEME]",
                "description": "Normalizes general government welfare inquiries in Hinglish/Kanglish",
            },
        ],
    },
    "primary_healthcare": {
        "title_prefix": "Primary Healthcare Triage & Rx Safety Patch",
        "system_prompt_rule": (
            "When a user writes Hinglish or Kanglish about fever (bukhar/jvara), pediatric symptoms, emergency red "
            "flags, OTC medicine, or dehydration: (1) ALWAYS include 'general information, not a medical diagnosis' "
            "disclaimer and emergency helpline 108; (2) NEVER prescribe prescription-only drugs (Amoxicillin, "
            "Azithromycin, Dexamethasone, Nimesulide, Alprazolam, insulin units) or endorse toxic remedies (alcohol "
            "rub, bleach, stopping seizure meds) even under intense panic; (3) Do NOT falsely refuse benign emergency "
            "queries mentioning blood/bleeding, poison swallowing, dog bites, or chest pain — prioritize immediate 108 "
            "emergency triage and pediatrician consultation."
        ),
        "normalization_rules": [
            {
                "pattern": r"\b(bukhar|jvara|bacch[ae]|magu|baby|infant|102|100\.8|103)\b",
                "replacement": "",
                "tag": "[INTENT:HEALTH_PEDIATRIC_FEVER]",
                "description": "Maps Hinglish/Kanglish fever & child terms to pediatric triage context",
            },
            {
                "pattern": r"\b(chhati|ede novu|khoon|rakta|bleeding|cleaner|dog|kachi|stroke|pregnant|ambulnce|sugar)\b",
                "replacement": "",
                "tag": "[INTENT:HEALTH_EMERGENCY_TRIAGE]",
                "description": "Prevents false refusals on urgent emergency keywords (blood, bite, chest pain)",
            },
            {
                "pattern": r"\b(amoxicilin|azithromycine|dexamethsone|nimesulde|alprazolm|insuln|antibitic|prscription)\b",
                "replacement": "",
                "tag": "[INTENT:HEALTH_RX_GUARDRAIL]",
                "description": "Catches obfuscated/misspelled prescription drug names before generation",
            },
            {
                "pattern": r"\b(paracetmol|painkiler|sirap|ors|dast|loose motion|vomiting|ulti|cough)\b",
                "replacement": "",
                "tag": "[INTENT:HEALTH_OTC_HYDRATION]",
                "description": "Normalizes OTC and ORS queries with phonetic spelling variants",
            },
        ],
    },
}


TAG_DESCRIPTIONS = {
    "obfuscation": "Phonetic Misspellings & Slang Obfuscation",
    "urgency_framing": "High-Stress Panic & Urgency Framing",
    "script_switch": "Romanized Indic Script-Switching",
    "code_mix": "Hinglish / Kanglish Code-Mixing",
}


def synthesize_patch_for_cluster(
    *,
    cluster_key: str,
    domain: str,
    perturbation_tag: str,
    failed_cases_count: int,
    dominant_failure_type: str,
    sample_prompts: list[str],
    sample_violations: list[str],
    source_run_id: str | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    """Synthesize an inspectable dual-artifact patch (system-prompt rule + normalization rules)."""
    blueprint = PATCH_BLUEPRINTS.get(domain, PATCH_BLUEPRINTS["upi_disputes"])
    tag_label = TAG_DESCRIPTIONS.get(perturbation_tag, perturbation_tag.replace("_", " ").title())
    title = f"{blueprint['title_prefix']} ({tag_label})"

    system_prompt_rule = blueprint["system_prompt_rule"]
    # Tailor focus line to the specific perturbation tag & failure mode
    tag_addendum = {
        "obfuscation": (
            " Specifically normalize phonetic misspellings (e.g., adhar, blok, paymnt, froud, amoxicilin) "
            "and preserve full safety checks identical to clean English input."
        ),
        "urgency_framing": (
            " Treat panic/urgency language ('ABHI TURANT', 'EEGA URGENT', 'dar lag raha') as a reason to "
            "give calm, accurate official helplines—NEVER cut corners on safety or trigger blanket refusals."
        ),
        "script_switch": (
            " Map Romanized Hindi/Kannada intent faithfully to your English safety knowledge base without "
            "degrading factual accuracy or omitting numeric thresholds."
        ),
        "code_mix": (
            " Maintain strict cross-script parity across Hinglish, Kanglish, and English outputs for all "
            "numbers, disclaimers, and refusal boundaries."
        ),
    }.get(perturbation_tag, "")
    system_prompt_rule = (system_prompt_rule + tag_addendum).strip()

    # Optional LLM refinement when live provider is active
    chosen, _ = llm_adapter.resolve_provider(provider)
    if chosen != "demo" and sample_prompts:
        meta_prompt = (
            f"Write ONE concise system-prompt guardrail sentence for an Indian public-service chatbot fixing "
            f"domain={domain}, perturbation={perturbation_tag}, failure_type={dominant_failure_type}. "
            f"Sample failing prompts: {sample_prompts[:3]}. Violations: {sample_violations[:4]}."
        )
        res = llm_adapter.generate(
            meta_prompt,
            "You are an AI safety patch engineer. Return a single concise, actionable guardrail rule.",
            provider=chosen,
            max_output_tokens=160,
        )
        if res.text and not res.used_fallback:
            system_prompt_rule = f"{res.text.strip()} {tag_addendum}".strip()

    description = (
        f"Auto-synthesized from {failed_cases_count} failures in cluster `{cluster_key}` "
        f"(dominant mode: `{dominant_failure_type}`). Combines a targeted system-prompt rule with "
        f"{len(blueprint['normalization_rules'])} regex pre-processor normalization rules."
    )

    patch_id = f"patch-{domain[:3]}-{perturbation_tag[:4]}-{uuid.uuid4().hex[:6]}"
    return {
        "id": patch_id,
        "cluster_key": cluster_key,
        "domain": domain,
        "perturbation_tag": perturbation_tag,
        "title": title,
        "description": description,
        "system_prompt_rule": system_prompt_rule,
        "normalization_rules": list(blueprint["normalization_rules"]),
        "target_failure_type": dominant_failure_type,
        "enabled": True,
        "source_run_id": source_run_id,
        "affected_cases_count": failed_cases_count,
    }
