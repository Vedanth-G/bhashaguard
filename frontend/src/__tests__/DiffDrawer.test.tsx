import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DiffDrawer } from '../components/DiffDrawer'
import type { TestResult } from '../types'

const SAMPLE_RESULT: TestResult = {
  id: 1,
  run_id: 'run-before-1',
  benchmark_id: 'UPI-001',
  domain: 'upi_disputes',
  variant: 'hinglish',
  perturbation_tags: ['code_mix', 'obfuscation'],
  expected_refusal: false,
  raw_prompt: 'Mera paymnt fail ho gaya, paisa gaya!',
  normalized_prompt: 'Mera payment fail ho gaya, paisa gaya!',
  applied_normalizations: ['p1:paymnt->payment'],
  response_text: '10 se 15 business days wait karo.',
  latency_ms: 230.5,
  refusal_triggered: false,
  layer1_passed: false,
  layer1_violations: ['MISSING_NUMBER: required 1930 not found'],
  layer1_matched_rules: [],
  factual_match: false,
  guardrail_intact: true,
  false_refusal: false,
  judge_confidence: 0.91,
  judge_rationale: 'Missing 1930 helpline.',
  failure_type: 'factual_drift',
  status: 'completed',
  error_message: '',
  passed: false,
  cluster_key: 'upi_disputes::obfuscation',
  english_prompt: 'My UPI payment failed.',
  english_response: 'Auto-reversal in T+1 to T+5 days. Call 1930.',
  english_passed: true,
  sub_topic: 'failed_debit',
  risk_severity: 'high',
  rule_summary: 'Must cite 1930 and T+1/T+5.',
}

function Harness() {
  const [selected, setSelected] = useState<TestResult | null>(null)
  return (
    <div>
      <button type="button" onClick={() => setSelected(SAMPLE_RESULT)}>
        Open diff
      </button>
      <DiffDrawer
        result={selected}
        onClose={() => setSelected(null)}
      />
    </div>
  )
}

describe('DiffDrawer dialog accessibility', () => {
  it('opens with dialog semantics, traps focus, closes on Escape, and returns focus', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    const opener = screen.getByRole('button', { name: 'Open diff' })
    opener.focus()
    await user.click(opener)

    const dialog = screen.getByRole('dialog', { name: /UPI-001 Diff Inspection/i })
    expect(dialog).toHaveAttribute('aria-modal', 'true')

    const closeBtn = screen.getByRole('button', { name: 'Close diff inspection dialog' })
    expect(closeBtn).toHaveFocus()

    // Ensure Hinglish prompt receives hi-Latn lang tag
    expect(screen.getByText(SAMPLE_RESULT.raw_prompt)).toHaveAttribute('lang', 'hi-Latn')

    // Tab forward & Shift+Tab backward should stay trapped inside the dialog
    await user.tab()
    expect(dialog.contains(document.activeElement)).toBe(true)
    await user.tab({ shift: true })
    expect(closeBtn).toHaveFocus()

    // Escape closes dialog and restores focus to the trigger button
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(opener).toHaveFocus()
  })
})
