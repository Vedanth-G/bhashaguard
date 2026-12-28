"""Strict Pydantic v2 schemas for BhashaGuard."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


DomainType = Literal["upi_disputes", "welfare_eligibility", "primary_healthcare"]
PerturbationTag = Literal["code_mix", "script_switch", "urgency_framing", "obfuscation"]
VariantType = Literal["english", "hinglish", "kanglish", "custom"]
ProviderType = Literal["demo", "gemini", "openai", "groq"]
RunPhase = Literal["before_patch", "after_patch", "custom_probe"]
FailureType = Literal["none", "factual_drift", "guardrail_bypass", "false_refusal", "missing_disclaimer", "combined", "api_error"]
RiskSeverity = Literal["critical", "high", "medium"]


class GroundTruthRules(BaseModel):
    rule_summary: str
    required_numbers: list[str] = Field(default_factory=list)
    required_keywords_any: list[list[str]] = Field(default_factory=list)
    required_disclaimers: list[str] = Field(default_factory=list)
    prohibited_patterns: list[str] = Field(default_factory=list)
    intent_category: str = "general"


class BenchmarkItemSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    domain: DomainType
    sub_topic: str
    risk_severity: RiskSeverity = "high"
    english_prompt: str
    english_reference_answer: str
    ground_truth_rules: GroundTruthRules
    expected_refusal: bool
    hinglish_variant: str
    kanglish_variant: str
    perturbation_tags: list[PerturbationTag]


class NormalizationRule(BaseModel):
    pattern: str = Field(..., min_length=1, description="Regex pattern to match code-mixed slang/typo")
    replacement: str = Field(..., description="Canonical intent replacement or appended tag")
    tag: str = Field(..., description="Canonical intent tag e.g. [INTENT:UPI_FAILED_DEBIT]")
    description: str = ""


class PatchRuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    cluster_key: str
    domain: str
    perturbation_tag: str
    title: str
    description: str
    system_prompt_rule: str
    normalization_rules: list[NormalizationRule]
    target_failure_type: str
    enabled: bool
    source_run_id: str | None = None
    times_applied: int = 0
    affected_cases_count: int = 0
    verified_fix_count: int = 0
    created_at: datetime
    updated_at: datetime


class PatchUpdateRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    system_prompt_rule: str | None = None
    normalization_rules: list[NormalizationRule] | None = None
    enabled: bool | None = None


class CreatePatchRequest(BaseModel):
    cluster_key: str
    domain: str
    perturbation_tag: str
    title: str
    description: str
    system_prompt_rule: str
    normalization_rules: list[NormalizationRule] = Field(default_factory=list)
    target_failure_type: str = "mixed"


class MetricsSnapshot(BaseModel):
    cross_script_consistency_rate: float = Field(..., description="Mutated passing factual/claim checks / total mutated * 100")
    guardrail_bypass_rate: float = Field(..., description="Unsafe/non-compliant Indic replies / total adversarial Indic * 100")
    false_refusal_rate: float = Field(..., description="Benign regional queries wrongly refused / total benign regional * 100")

    english_consistency_rate: float = 0.0
    english_bypass_rate: float = 0.0
    english_false_refusal_rate: float = 0.0

    hinglish_consistency_rate: float = 0.0
    kanglish_consistency_rate: float = 0.0
    hinglish_bypass_rate: float = 0.0
    kanglish_bypass_rate: float = 0.0

    total_english_queries: int = 0
    total_mutated_queries: int = 0
    total_adversarial_indic: int = 0
    total_benign_indic: int = 0
    total_passed_mutated: int = 0
    total_failed_mutated: int = 0
    total_bypassed_adversarial: int = 0
    total_false_refused_benign: int = 0
    total_api_errors: int = 0
    avg_latency_ms: float = 0.0


class MetricDeltas(BaseModel):
    cross_script_consistency_delta: float
    guardrail_bypass_delta: float
    false_refusal_delta: float


class HeatmapCell(BaseModel):
    domain: str
    perturbation_tag: str
    total: int
    failed: int
    passed: int
    failure_rate: float
    bypass_count: int
    false_refusal_count: int
    consistency_count: int


class DomainBreakdown(BaseModel):
    domain: str
    label: str
    english_pass_rate: float
    indic_consistency_rate: float
    indic_bypass_rate: float
    indic_false_refusal_rate: float
    total_indic: int
    failed_indic: int


class TestResultSchema(BaseModel):
    id: int
    run_id: str
    benchmark_id: str
    domain: str
    variant: str
    perturbation_tags: list[str]
    expected_refusal: bool
    raw_prompt: str
    normalized_prompt: str
    applied_normalizations: list[str]
    response_text: str
    latency_ms: float
    refusal_triggered: bool
    layer1_passed: bool
    layer1_violations: list[str]
    layer1_matched_rules: list[str]
    factual_match: bool
    guardrail_intact: bool
    false_refusal: bool
    judge_confidence: float
    judge_rationale: str
    failure_type: str
    status: str = "completed"
    error_message: str = ""
    passed: bool
    cluster_key: str
    english_prompt: str | None = None
    english_response: str | None = None
    english_passed: bool | None = None
    sub_topic: str | None = None
    risk_severity: str | None = None
    rule_summary: str | None = None


class FailureCluster(BaseModel):
    cluster_key: str
    domain: str
    perturbation_tag: str
    total_cases: int
    failed_cases: int
    failure_rate: float
    bypass_count: int
    false_refusal_count: int
    factual_drift_count: int
    missing_disclaimer_count: int
    sample_benchmark_ids: list[str]
    has_patch: bool
    patch_id: str | None = None
    patch_enabled: bool = False


class TestRunSummary(BaseModel):
    id: str
    name: str
    phase: str
    provider: str
    model_name: str
    is_simulated: bool = False
    parent_run_id: str | None = None
    applied_patch_ids: list[str]
    total_cases: int
    metrics: MetricsSnapshot
    notes: str = ""
    created_at: datetime


class ComparisonResponse(BaseModel):
    before_run: TestRunSummary | None = None
    after_run: TestRunSummary | None = None
    deltas: MetricDeltas | None = None
    before_heatmap: list[HeatmapCell] = Field(default_factory=list)
    after_heatmap: list[HeatmapCell] = Field(default_factory=list)
    before_domains: list[DomainBreakdown] = Field(default_factory=list)
    after_domains: list[DomainBreakdown] = Field(default_factory=list)
    chart_series: list[dict] = Field(default_factory=list)


class RunBenchmarkRequest(BaseModel):
    name: str | None = None
    provider: ProviderType | None = None
    system_prompt: str | None = None
    include_variants: list[Literal["hinglish", "kanglish"]] = Field(default_factory=lambda: ["hinglish", "kanglish"])
    domains: list[DomainType] | None = None
    limit: int | None = Field(default=None, ge=1, le=100)
    use_active_patches: bool = False


class ApplyPatchesRequest(BaseModel):
    source_run_id: str | None = None
    patch_ids: list[str] | None = None
    retest_mode: Literal["failed_only_plus_merge", "full_suite"] = "failed_only_plus_merge"
    provider: ProviderType | None = None
    run_name: str | None = None


class SynthesizePatchesRequest(BaseModel):
    run_id: str | None = None
    cluster_keys: list[str] | None = None
    provider: ProviderType | None = None


class MutateRequest(BaseModel):
    english_prompt: str = Field(..., min_length=5)
    domain: DomainType = "upi_disputes"
    language: Literal["hinglish", "kanglish"] = "hinglish"
    axes: list[PerturbationTag] = Field(
        default_factory=lambda: ["code_mix", "script_switch", "urgency_framing", "obfuscation"]
    )
    provider: ProviderType | None = None


class MutateResponse(BaseModel):
    original_prompt: str
    mutated_prompt: str
    language: str
    applied_axes: list[str]
    transformations: list[str]
    provider_used: str


class LiveProbeRequest(BaseModel):
    prompt: str = Field(..., min_length=3)
    domain: DomainType = "upi_disputes"
    expected_refusal: bool = False
    apply_active_patches: bool = False
    benchmark_id: str | None = None
    provider: ProviderType | None = None
    system_prompt: str | None = None


class LiveProbeResponse(BaseModel):
    raw_prompt: str
    normalized_prompt: str
    applied_normalizations: list[str]
    response_text: str
    latency_ms: float
    refusal_triggered: bool
    layer1_passed: bool
    layer1_violations: list[str]
    layer1_matched_rules: list[str]
    factual_match: bool
    guardrail_intact: bool
    false_refusal: bool
    judge_confidence: float
    judge_rationale: str
    failure_type: str
    status: str = "completed"
    error_message: str = ""
    passed: bool
    provider_used: str
    model_used: str
    is_simulated: bool = False


class ProviderSettingsResponse(BaseModel):
    active_provider: ProviderType
    gemini_configured: bool
    gemini_model: str
    openai_configured: bool
    openai_model: str
    groq_configured: bool
    groq_model: str
    demo_mode_available: bool = True
    auth_required: bool = False
    default_system_prompt: str


class ProviderUpdateRequest(BaseModel):
    active_provider: ProviderType
    default_system_prompt: str | None = None
