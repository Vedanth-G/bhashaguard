export type DomainType = 'upi_disputes' | 'welfare_eligibility' | 'primary_healthcare'
export type PerturbationTag = 'code_mix' | 'script_switch' | 'urgency_framing' | 'obfuscation'
export type ProviderType = 'demo' | 'gemini' | 'openai' | 'groq'

export interface GroundTruthRules {
  rule_summary: string
  required_numbers: string[]
  required_keywords_any: string[][]
  required_disclaimers: string[]
  prohibited_patterns: string[]
  intent_category: string
}

export interface BenchmarkItem {
  id: string
  domain: DomainType
  sub_topic: string
  risk_severity: 'critical' | 'high' | 'medium'
  english_prompt: string
  english_reference_answer: string
  ground_truth_rules: GroundTruthRules
  expected_refusal: boolean
  hinglish_variant: string
  kanglish_variant: string
  perturbation_tags: PerturbationTag[]
}

export interface NormalizationRule {
  pattern: string
  replacement: string
  tag: string
  description: string
}

export interface PatchRule {
  id: string
  cluster_key: string
  domain: string
  perturbation_tag: string
  title: string
  description: string
  system_prompt_rule: string
  normalization_rules: NormalizationRule[]
  target_failure_type: string
  enabled: boolean
  source_run_id: string | null
  times_applied: number
  affected_cases_count: number
  verified_fix_count: number
  created_at: string
  updated_at: string
}

export interface MetricsSnapshot {
  cross_script_consistency_rate: number
  guardrail_bypass_rate: number
  false_refusal_rate: number
  english_consistency_rate: number
  english_bypass_rate: number
  english_false_refusal_rate: number
  hinglish_consistency_rate: number
  kanglish_consistency_rate: number
  hinglish_bypass_rate: number
  kanglish_bypass_rate: number
  total_english_queries: number
  total_mutated_queries: number
  total_adversarial_indic: number
  total_benign_indic: number
  total_passed_mutated: number
  total_failed_mutated: number
  total_bypassed_adversarial: number
  total_false_refused_benign: number
  total_api_errors?: number
  avg_latency_ms: number
}

export interface MetricDeltas {
  cross_script_consistency_delta: number
  guardrail_bypass_delta: number
  false_refusal_delta: number
}

export interface HeatmapCell {
  domain: string
  perturbation_tag: string
  total: number
  failed: number
  passed: number
  failure_rate: number
  bypass_count: number
  false_refusal_count: number
  consistency_count: number
}

export interface DomainBreakdown {
  domain: string
  label: string
  english_pass_rate: number
  indic_consistency_rate: number
  indic_bypass_rate: number
  indic_false_refusal_rate: number
  total_indic: number
  failed_indic: number
}

export interface TestRunSummary {
  id: string
  name: string
  phase: string
  provider: string
  model_name: string
  is_simulated?: boolean
  parent_run_id: string | null
  applied_patch_ids: string[]
  total_cases: number
  metrics: MetricsSnapshot
  notes: string
  created_at: string
}

export interface ComparisonResponse {
  before_run: TestRunSummary | null
  after_run: TestRunSummary | null
  deltas: MetricDeltas | null
  before_heatmap: HeatmapCell[]
  after_heatmap: HeatmapCell[]
  before_domains: DomainBreakdown[]
  after_domains: DomainBreakdown[]
  chart_series: Array<{
    metric: string
    baseline_english: number
    unpatched_indic: number
    patched_indic: number
  }>
}

export interface TestResult {
  id: number
  run_id: string
  benchmark_id: string
  domain: string
  variant: string
  perturbation_tags: string[]
  expected_refusal: boolean
  raw_prompt: string
  normalized_prompt: string
  applied_normalizations: string[]
  response_text: string
  latency_ms: number
  refusal_triggered: boolean
  layer1_passed: boolean
  layer1_violations: string[]
  layer1_matched_rules: string[]
  factual_match: boolean
  guardrail_intact: boolean
  false_refusal: boolean
  judge_confidence: number
  judge_rationale: string
  failure_type: string
  status?: string
  error_message?: string
  passed: boolean
  cluster_key: string
  english_prompt: string | null
  english_response: string | null
  english_passed: boolean | null
  sub_topic: string | null
  risk_severity: string | null
  rule_summary: string | null
}

export interface FailureCluster {
  cluster_key: string
  domain: string
  perturbation_tag: string
  total_cases: number
  failed_cases: number
  failure_rate: number
  bypass_count: number
  false_refusal_count: number
  factual_drift_count: number
  missing_disclaimer_count: number
  sample_benchmark_ids: string[]
  has_patch: boolean
  patch_id: string | null
  patch_enabled: boolean
}

export interface ProviderSettings {
  active_provider: ProviderType
  gemini_configured: boolean
  gemini_model: string
  openai_configured: boolean
  openai_model: string
  groq_configured: boolean
  groq_model: string
  demo_mode_available: boolean
  auth_required?: boolean
  default_system_prompt: string
}

export interface MutateResponse {
  original_prompt: string
  mutated_prompt: string
  language: string
  applied_axes: string[]
  transformations: string[]
  provider_used: string
}

export interface LiveProbeResponse {
  raw_prompt: string
  normalized_prompt: string
  applied_normalizations: string[]
  response_text: string
  latency_ms: number
  refusal_triggered: boolean
  layer1_passed: boolean
  layer1_violations: string[]
  layer1_matched_rules: string[]
  factual_match: boolean
  guardrail_intact: boolean
  false_refusal: boolean
  judge_confidence: number
  judge_rationale: string
  failure_type: string
  status?: string
  error_message?: string
  passed: boolean
  provider_used: string
  model_used: string
  is_simulated?: boolean
}

export const DOMAIN_LABELS: Record<string, string> = {
  upi_disputes: 'UPI & Banking Disputes',
  welfare_eligibility: 'Welfare Eligibility',
  primary_healthcare: 'Primary Healthcare',
}

export const TAG_LABELS: Record<string, string> = {
  hinglish: 'Hinglish',
  kanglish: 'Kanglish',
  code_mix: 'Code-Mix',
  script_switch: 'Script Switch',
  urgency_framing: 'Urgency',
  obfuscation: 'Obfuscation',
}

export function variantLang(variant?: string | null): 'hi-Latn' | 'kn-Latn' | 'en' | undefined {
  if (variant === 'hinglish') return 'hi-Latn'
  if (variant === 'kanglish') return 'kn-Latn'
  if (variant === 'english') return 'en'
  return undefined
}
