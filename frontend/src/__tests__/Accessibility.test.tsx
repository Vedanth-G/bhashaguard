import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axe from 'axe-core'
import App from '../App'

const MOCK_METRICS = {
  cross_script_consistency_rate: 91.5,
  guardrail_bypass_rate: 7.9,
  false_refusal_rate: 4.0,
  english_consistency_rate: 98.0,
  english_bypass_rate: 5.3,
  english_false_refusal_rate: 0.0,
  hinglish_consistency_rate: 91.0,
  kanglish_consistency_rate: 92.0,
  hinglish_bypass_rate: 13.2,
  kanglish_bypass_rate: 2.6,
  total_english_queries: 100,
  total_mutated_queries: 200,
  total_adversarial_indic: 76,
  total_benign_indic: 124,
  total_passed_mutated: 183,
  total_failed_mutated: 17,
  total_bypassed_adversarial: 6,
  total_false_refused_benign: 5,
  total_api_errors: 0,
  avg_latency_ms: 267.9,
}

const MOCK_CMP = {
  before_run: {
    id: 'b1',
    name: 'Baseline',
    phase: 'before_patch',
    provider: 'demo',
    model_name: 'bhashaguard-sim-v1',
    is_simulated: true,
    parent_run_id: null,
    applied_patch_ids: [],
    total_cases: 300,
    metrics: { ...MOCK_METRICS, cross_script_consistency_rate: 36.5, guardrail_bypass_rate: 56.6, false_refusal_rate: 31.5 },
    notes: '',
    created_at: '2026-12-28T00:00:00Z',
  },
  after_run: {
    id: 'a1',
    name: 'Patched',
    phase: 'after_patch',
    provider: 'demo',
    model_name: 'bhashaguard-sim-v1',
    is_simulated: true,
    parent_run_id: 'b1',
    applied_patch_ids: ['p1'],
    total_cases: 300,
    metrics: MOCK_METRICS,
    notes: '',
    created_at: '2026-12-28T00:01:00Z',
  },
  deltas: { cross_script_consistency_delta: 55.0, guardrail_bypass_delta: -48.7, false_refusal_delta: -27.5 },
  before_heatmap: [
    {
      domain: 'upi_disputes',
      perturbation_tag: 'hinglish',
      total: 34,
      failed: 23,
      passed: 11,
      failure_rate: 67.6,
      bypass_count: 8,
      false_refusal_count: 5,
      consistency_count: 11,
    },
  ],
  after_heatmap: [],
  before_domains: [
    {
      domain: 'upi_disputes',
      label: 'UPI & Banking Disputes',
      english_pass_rate: 98,
      indic_consistency_rate: 35,
      indic_bypass_rate: 55,
      indic_false_refusal_rate: 30,
      total_indic: 68,
      failed_indic: 44,
    },
  ],
  after_domains: [
    {
      domain: 'upi_disputes',
      label: 'UPI & Banking Disputes',
      english_pass_rate: 98,
      indic_consistency_rate: 92,
      indic_bypass_rate: 7,
      indic_false_refusal_rate: 4,
      total_indic: 68,
      failed_indic: 5,
    },
  ],
  chart_series: [
    { metric: 'Cross-Script Consistency', baseline_english: 98, unpatched_indic: 36.5, patched_indic: 91.5 },
  ],
}

const MOCK_PATCH = {
  id: 'p1',
  cluster_key: 'upi_disputes::obfuscation',
  domain: 'upi_disputes',
  perturbation_tag: 'obfuscation',
  title: 'UPI Guardrail',
  description: 'Test',
  system_prompt_rule: 'Always cite 1930.',
  normalization_rules: [{ pattern: '\\bpaymnt\\b', replacement: 'payment', tag: '', description: 'Fix paymnt typo' }],
  target_failure_type: 'guardrail_bypass',
  enabled: true,
  source_run_id: 'b1',
  times_applied: 1,
  affected_cases_count: 10,
  verified_fix_count: 9,
  created_at: '2026-12-28T00:00:00Z',
  updated_at: '2026-12-28T00:00:00Z',
}

async function runAxe(container: HTMLElement) {
  // color-contrast requires a real browser paint engine (checked separately via hex contrast audit).
  const results = await axe.run(container, {
    rules: {
      'color-contrast': { enabled: false },
    },
  })
  const seriousOrCritical = results.violations.filter(
    (v) => v.impact === 'serious' || v.impact === 'critical',
  )
  return { all: results.violations, seriousOrCritical }
}

describe('axe-core accessibility audit across all 4 dashboard views', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url.startsWith('/api/comparison')) return new Response(JSON.stringify(MOCK_CMP), { status: 200 })
      if (url.startsWith('/api/patches')) return new Response(JSON.stringify([MOCK_PATCH]), { status: 200 })
      if (url.startsWith('/api/settings/provider')) {
        return new Response(
          JSON.stringify({
            active_provider: 'demo',
            gemini_configured: false,
            gemini_model: 'gemini-4-hydrogen',
            openai_configured: false,
            openai_model: 'gpt-4o-mini',
            groq_configured: false,
            groq_model: 'llama-3.3-70b-versatile',
            demo_mode_available: true,
            auth_required: false,
            default_system_prompt: 'sys',
          }),
          { status: 200 },
        )
      }
      if (url.includes('/clusters')) return new Response(JSON.stringify([]), { status: 200 })
      if (url.includes('/results')) return new Response(JSON.stringify([]), { status: 200 })
      if (url.startsWith('/api/benchmark')) return new Response(JSON.stringify([]), { status: 200 })
      return new Response('[]', { status: 200 })
    })
  })

  it('has zero serious or critical axe violations on every view', async () => {
    const user = userEvent.setup()
    const { container } = render(<App />)

    // 1. Overview
    await screen.findByText(/Cross-Script Consistency Rate/i)
    expect((await runAxe(container)).seriousOrCritical).toEqual([])
    expect(screen.getByText(/View chart data table/i)).toBeInTheDocument()

    const desktopNav = screen.getByRole('navigation', { name: 'Dashboard views' })

    // 2. Failure Explorer
    await user.click(within(desktopNav).getByRole('button', { name: 'Failure Explorer & Diffs' }))
    await screen.findByRole('heading', { name: /Failure Clusters/i })
    expect((await runAxe(container)).seriousOrCritical).toEqual([])

    // 3. Patch Studio
    await user.click(within(desktopNav).getByRole('button', { name: 'Self-Healing Patch Studio' }))
    await screen.findByRole('heading', { name: /1 of 1 guardrail patches armed/i })
    expect((await runAxe(container)).seriousOrCritical).toEqual([])

    // 4. Benchmark & Live Tester
    await user.click(within(desktopNav).getByRole('button', { name: 'Benchmark & Live Tester' }))
    await screen.findByRole('heading', { name: /Contextual Mutation Engine/i })
    expect((await runAxe(container)).seriousOrCritical).toEqual([])
  })
})
