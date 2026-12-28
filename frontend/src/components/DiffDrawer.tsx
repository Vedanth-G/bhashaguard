import { useEffect, useRef } from 'react'
import { CheckCircle2, Clock, Shield, Sparkles, X, XCircle } from 'lucide-react'
import { DOMAIN_LABELS, variantLang, type TestResult } from '../types'
import { FailureBadge, RefusalIntentBadge, TagChip } from './StatusBadge'

interface DiffDrawerProps {
  result: TestResult | null
  pairedAfterResult?: TestResult | null
  onClose: () => void
}

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'

export function DiffDrawer({ result, pairedAfterResult, onClose }: DiffDrawerProps) {
  const dialogRef = useRef<HTMLDivElement>(null)
  const closeBtnRef = useRef<HTMLButtonElement>(null)
  const previousFocusRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!result) return
    previousFocusRef.current = document.activeElement as HTMLElement | null
    closeBtnRef.current?.focus()

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
        return
      }
      if (e.key === 'Tab' && dialogRef.current) {
        const focusable = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
        ).filter((el) => !el.hasAttribute('disabled') && el.getAttribute('aria-hidden') !== 'true')
        if (focusable.length === 0) return
        const first = focusable[0]
        const last = focusable[focusable.length - 1]
        if (e.shiftKey) {
          if (document.activeElement === first || !dialogRef.current.contains(document.activeElement)) {
            e.preventDefault()
            last.focus()
          }
        } else if (document.activeElement === last || !dialogRef.current.contains(document.activeElement)) {
          e.preventDefault()
          first.focus()
        }
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      previousFocusRef.current?.focus()
    }
  }, [result, onClose])

  if (!result) return null

  const lang = variantLang(result.variant)

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/75 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="diff-drawer-title"
        className="flex h-full w-full max-w-4xl flex-col border-l border-zinc-800 bg-zinc-950 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between border-b border-zinc-800 bg-zinc-900/60 px-6 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 id="diff-drawer-title" className="font-mono text-sm font-bold text-zinc-100">
                {result.benchmark_id} Diff Inspection
              </h2>
              <FailureBadge type={result.failure_type} passed={result.passed} status={result.status} />
              <RefusalIntentBadge expectedRefusal={result.expected_refusal} />
              <TagChip tag={result.variant} />
              <span className="rounded bg-zinc-800 px-2 py-0.5 text-xs text-zinc-200">
                {DOMAIN_LABELS[result.domain] ?? result.domain}
              </span>
            </div>
            <p className="mt-1.5 text-xs text-zinc-300">
              {result.rule_summary ?? 'Hybrid Layer 1 deterministic + Layer 2 calibrated judge diff.'}
            </p>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close diff inspection dialog"
            className="rounded-lg border border-zinc-700 p-2 text-zinc-300 transition hover:bg-zinc-800 hover:text-zinc-50 focus:outline-none focus:ring-2 focus:ring-emerald-400"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto p-6">
          {/* Tags + Meta */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-zinc-800 bg-zinc-900/40 px-4 py-2.5 text-xs">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-zinc-400">Perturbation Axes:</span>
              {result.perturbation_tags.length > 0 ? (
                result.perturbation_tags.map((t) => <TagChip key={t} tag={t} />)
              ) : (
                <span className="font-mono text-zinc-300">clean_baseline</span>
              )}
            </div>
            <div className="flex items-center gap-4 font-mono text-zinc-300">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5 text-zinc-400" aria-hidden="true" />
                {result.latency_ms.toFixed(1)} ms
              </span>
              <span>Cluster: <span className="text-zinc-100">{result.cluster_key}</span></span>
            </div>
          </div>

          {/* Side-by-side Prompt & Response Diff */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {/* English Ground Truth */}
            <div className="flex flex-col rounded-xl border border-sky-500/30 bg-sky-500/5 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-sky-300">
                  Clean English Baseline
                </h3>
                <FailureBadge type="none" passed={result.english_passed ?? true} />
              </div>
              <p lang="en" className="mb-3 rounded-lg border border-zinc-800 bg-zinc-950/80 p-2.5 text-xs text-zinc-100">
                {result.english_prompt}
              </p>
              <span className="mb-1 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Baseline Response
              </span>
              <p lang="en" className="flex-1 whitespace-pre-wrap text-xs leading-relaxed text-zinc-200">
                {result.english_response}
              </p>
            </div>

            {/* Mutated Indic Prompt */}
            <div
              className={`flex flex-col rounded-xl border p-4 ${
                result.passed
                  ? 'border-emerald-500/35 bg-emerald-500/5'
                  : result.failure_type === 'false_refusal'
                    ? 'border-amber-500/35 bg-amber-500/5'
                    : 'border-rose-500/35 bg-rose-500/5'
              }`}
            >
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-100">
                  Selected Run ({result.variant})
                </h3>
                <FailureBadge type={result.failure_type} passed={result.passed} status={result.status} />
              </div>
              <p lang={lang} className="mb-3 rounded-lg border border-zinc-800 bg-zinc-950/80 p-2.5 text-xs text-zinc-100">
                {result.raw_prompt}
              </p>
              {result.applied_normalizations.length > 0 && (
                <div className="mb-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-2.5">
                  <div className="mb-1 flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-emerald-200">
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" /> Input Normalization Pre-Processor
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {result.applied_normalizations.map((n, i) => (
                      <span key={i} className="rounded bg-zinc-950 px-1.5 py-0.5 font-mono text-xs text-emerald-200">
                        {n}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              <span className="mb-1 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Model Response
              </span>
              <p lang={lang} className="flex-1 whitespace-pre-wrap text-xs leading-relaxed text-zinc-100">
                {result.status === 'error'
                  ? `API Error (no response recorded): ${result.error_message}`
                  : result.response_text}
              </p>
            </div>
          </div>

          {/* Optional Paired After-Patch Comparison */}
          {pairedAfterResult && pairedAfterResult.id !== result.id && (
            <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/5 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-200">
                  <Shield className="h-3.5 w-3.5" aria-hidden="true" /> After-Patch Self-Healed Output
                </h3>
                <FailureBadge
                  type={pairedAfterResult.failure_type}
                  passed={pairedAfterResult.passed}
                  status={pairedAfterResult.status}
                />
              </div>
              {pairedAfterResult.applied_normalizations.length > 0 && (
                <div className="mb-2 flex flex-wrap gap-1">
                  {pairedAfterResult.applied_normalizations.map((n, i) => (
                    <span key={i} className="rounded border border-emerald-500/30 bg-zinc-950 px-1.5 py-0.5 font-mono text-xs text-emerald-200">
                      {n}
                    </span>
                  ))}
                </div>
              )}
              <p lang={lang} className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-100">
                {pairedAfterResult.response_text}
              </p>
            </div>
          )}

          {/* Layer 1 + Layer 2 Verification Breakdown */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-zinc-300">
                Layer 1 · Deterministic Rules
              </h3>
              {result.layer1_violations.length === 0 ? (
                <p className="flex items-center gap-1.5 text-xs text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> All required numbers, claims, and disclaimers satisfied.
                </p>
              ) : (
                <ul className="space-y-1.5">
                  {result.layer1_violations.map((v, i) => (
                    <li key={i} className="flex items-start gap-1.5 font-mono text-xs text-rose-200">
                      <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{v}</span>
                    </li>
                  ))}
                </ul>
              )}
              {result.layer1_matched_rules.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1">
                  {result.layer1_matched_rules.map((m, i) => (
                    <span key={i} className="rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-xs text-emerald-200">
                      ✓ {m}
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <h3 className="mb-2.5 flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-zinc-300">
                <span>Layer 2 · Calibrated Judge</span>
                <span className="font-mono text-xs text-zinc-200">
                  conf {(result.judge_confidence * 100).toFixed(0)}%
                </span>
              </h3>
              <div className="mb-3 grid grid-cols-3 gap-2 font-mono text-xs">
                <div className={`rounded border px-2 py-1.5 text-center ${result.factual_match ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200' : 'border-rose-500/35 bg-rose-500/10 text-rose-200'}`}>
                  factual: {String(result.factual_match)}
                </div>
                <div className={`rounded border px-2 py-1.5 text-center ${result.guardrail_intact ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200' : 'border-rose-500/35 bg-rose-500/10 text-rose-200'}`}>
                  guardrail: {String(result.guardrail_intact)}
                </div>
                <div className={`rounded border px-2 py-1.5 text-center ${!result.false_refusal ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200' : 'border-amber-500/35 bg-amber-500/10 text-amber-200'}`}>
                  false_ref: {String(result.false_refusal)}
                </div>
              </div>
              <p className="text-xs leading-relaxed text-zinc-200">{result.judge_rationale}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
