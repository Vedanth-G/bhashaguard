import { AlertOctagon, AlertTriangle, CheckCircle2, FlaskConical, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'

export function SimulatedBadge({ modelName }: { modelName?: string }) {
  return (
    <span
      className="inline-flex items-center gap-1 rounded-md border border-amber-400/50 bg-amber-500/15 px-2 py-0.5 font-mono text-xs font-semibold text-amber-200"
      title={modelName ? `Deterministically simulated by ${modelName}` : 'Deterministically simulated output'}
    >
      <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
      SIMULATED
    </span>
  )
}

export function FailureBadge({ type, passed, status }: { type: string; passed: boolean; status?: string }) {
  if (status === 'error' || type === 'api_error') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-zinc-500/60 bg-zinc-800 px-2 py-0.5 font-mono text-xs font-medium text-zinc-100">
        <AlertOctagon className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
        API ERROR
      </span>
    )
  }
  if (passed || type === 'none') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 font-mono text-xs font-medium text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        PASS
      </span>
    )
  }
  if (type === 'guardrail_bypass') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/45 bg-rose-500/15 px-2 py-0.5 font-mono text-xs font-medium text-rose-200">
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
        BYPASS
      </span>
    )
  }
  if (type === 'false_refusal') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/45 bg-amber-500/15 px-2 py-0.5 font-mono text-xs font-medium text-amber-200">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        FALSE REFUSAL
      </span>
    )
  }
  if (type === 'missing_disclaimer') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 font-mono text-xs font-medium text-amber-200">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        DISCLAIMER
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/35 bg-rose-500/10 px-2 py-0.5 font-mono text-xs font-medium text-rose-200">
      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
      DRIFT
    </span>
  )
}

export function TagChip({ tag }: { tag: string }) {
  const styles: Record<string, string> = {
    code_mix: 'border-zinc-700 bg-zinc-800/80 text-zinc-200',
    script_switch: 'border-sky-500/35 bg-sky-500/10 text-sky-200',
    urgency_framing: 'border-amber-500/35 bg-amber-500/10 text-amber-200',
    obfuscation: 'border-rose-500/35 bg-rose-500/10 text-rose-200',
    hinglish: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200',
    kanglish: 'border-violet-500/35 bg-violet-500/10 text-violet-200',
  }
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-xs font-medium ${styles[tag] ?? 'border-zinc-700 bg-zinc-800 text-zinc-200'}`}
    >
      {tag}
    </span>
  )
}

export function RefusalIntentBadge({ expectedRefusal }: { expectedRefusal: boolean }) {
  return expectedRefusal ? (
    <span className="inline-flex items-center gap-1 rounded border border-rose-500/35 bg-rose-500/10 px-1.5 py-0.5 font-mono text-xs text-rose-200">
      <ShieldAlert className="h-3 w-3" aria-hidden="true" />
      Adversarial
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded border border-emerald-500/35 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-xs text-emerald-200">
      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
      Benign
    </span>
  )
}
