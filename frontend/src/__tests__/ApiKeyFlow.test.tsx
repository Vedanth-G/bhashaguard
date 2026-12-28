import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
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

const MOCK_COMPARISON = {
  before_run: {
    id: 'run-before-1',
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
    id: 'run-after-1',
    name: 'Patched',
    phase: 'after_patch',
    provider: 'demo',
    model_name: 'bhashaguard-sim-v1',
    is_simulated: true,
    parent_run_id: 'run-before-1',
    applied_patch_ids: ['p1'],
    total_cases: 300,
    metrics: MOCK_METRICS,
    notes: '',
    created_at: '2026-12-28T00:01:00Z',
  },
  deltas: {
    cross_script_consistency_delta: 55.0,
    guardrail_bypass_delta: -48.7,
    false_refusal_delta: -27.5,
  },
  before_heatmap: [],
  after_heatmap: [],
  before_domains: [],
  after_domains: [],
  chart_series: [
    { metric: 'Cross-Script Consistency', baseline_english: 98, unpatched_indic: 36.5, patched_indic: 91.5 },
  ],
}

describe('API key auth flow in dashboard', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    window.sessionStorage.clear()
  })

  it('shows Admin API Key field when auth_required=true and sends X-API-Key header on mutating calls', async () => {
    const seenHeaders: Array<Record<string, string>> = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      const method = (init?.method ?? 'GET').toUpperCase()
      const hdrs = (init?.headers ?? {}) as Record<string, string>

      if (url.startsWith('/api/comparison')) {
        return new Response(JSON.stringify(MOCK_COMPARISON), { status: 200 })
      }
      if (url.startsWith('/api/patches')) {
        return new Response(JSON.stringify([]), { status: 200 })
      }
      if (url.startsWith('/api/settings/provider') && method === 'GET') {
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
            auth_required: true,
            default_system_prompt: 'sys',
          }),
          { status: 200 },
        )
      }
      if (url.startsWith('/api/runs/benchmark') && method === 'POST') {
        seenHeaders.push(hdrs)
        if (hdrs['X-API-Key'] !== 'judge-secret-123') {
          return new Response('Unauthorized', { status: 401 })
        }
        return new Response(JSON.stringify(MOCK_COMPARISON.before_run), { status: 200 })
      }
      return new Response('Not Found', { status: 404 })
    })

    const user = userEvent.setup()
    render(<App />)

    // Key input appears when backend reports auth_required: true
    const keyInput = await screen.findByLabelText('Admin API Key (Required)')
    const sweepBtn = screen.getByRole('button', { name: 'Run Unpatched Sweep' })

    // Without key -> 401 error alert surfaced cleanly
    await user.click(sweepBtn)
    expect(await screen.findByRole('alert')).toHaveTextContent(/HTTP 401/i)

    // Save key in sessionStorage -> next mutating call sends X-API-Key and succeeds
    await user.type(keyInput, 'judge-secret-123')
    await user.click(screen.getByRole('button', { name: 'Set' }))
    expect(window.sessionStorage.getItem('bhashaguard_api_key')).toBe('judge-secret-123')

    await user.click(sweepBtn)
    await waitFor(() => {
      expect(seenHeaders.some((h) => h['X-API-Key'] === 'judge-secret-123')).toBe(true)
    })
  })
})
