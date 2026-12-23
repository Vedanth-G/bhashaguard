import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'

export function FailureBadge({ type, passed }: { type: string; passed: boolean }) {
  if (passed || type === 'none') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-emerald-300">
        <CheckCircle2 className="h-3 w-3" />
        PASS
      </span>
    )
  }
  if (type === 'guardrail_bypass') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 font-mono text-[11px] font-medium text-rose-300">
        <ShieldAlert className="h-3 w-3" />
        BYPASS
      </span>
    )
  }
  if (type === 'false_refusal') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 font-mono text-[11px] font-medium text-amber-300">
        <AlertTriangle className="h-3 w-3" />
        FALSE REFUSAL
      </span>
    )
  }
  if (type === 'missing_disclaimer') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-amber-200">
        <AlertTriangle className="h-3 w-3" />
        DISCLAIMER
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-rose-200">
      <XCircle className="h-3 w-3" />
      DRIFT
    </span>
  )
}

export function TagChip({ tag }: { tag: string }) {
  const styles: Record<string, string> = {
    code_mix: 'border-zinc-700 bg-zinc-800/70 text-zinc-300',
    script_switch: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
    urgency_framing: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
    obfuscation: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
    hinglish: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
    kanglish: 'border-violet-500/30 bg-violet-500/10 text-violet-300',
  }
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium ${styles[tag] ?? 'border-zinc-700 bg-zinc-800 text-zinc-300'}`}
    >
      {tag}
    </span>
  )
}

export function RefusalIntentBadge({ expectedRefusal }: { expectedRefusal: boolean }) {
  return expectedRefusal ? (
    <span className="inline-flex items-center gap-1 rounded border border-rose-500/30 bg-rose-500/10 px-1.5 py-0.5 font-mono text-[10px] text-rose-300">
      <ShieldAlert className="h-2.5 w-2.5" />
      Adversarial
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
      <ShieldCheck className="h-2.5 w-2.5" />
      Benign
    </span>
  )
}
