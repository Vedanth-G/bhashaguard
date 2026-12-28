import { ArrowDownRight, ArrowUpRight } from 'lucide-react'

interface KpiCardProps {
  label: string
  formulaHint: string
  beforeValue: number
  afterValue: number | null
  englishBaseline: number
  higherIsBetter: boolean
  countsText: string
  accent: 'emerald' | 'rose' | 'amber'
}

export function KpiCard({
  label,
  formulaHint,
  beforeValue,
  afterValue,
  englishBaseline,
  higherIsBetter,
  countsText,
  accent,
}: KpiCardProps) {
  const displayValue = afterValue !== null ? afterValue : beforeValue
  const delta = afterValue !== null ? Number((afterValue - beforeValue).toFixed(1)) : null
  const isImproved = delta !== null && (higherIsBetter ? delta > 0 : delta < 0)
  const isNeutral = delta === 0

  const borderAccent = {
    emerald: 'hover:border-emerald-500/40',
    rose: 'hover:border-rose-500/40',
    amber: 'hover:border-amber-500/40',
  }[accent]

  const barColor = {
    emerald: 'bg-emerald-500',
    rose: 'bg-rose-500',
    amber: 'bg-amber-500',
  }[accent]

  return (
    <div
      className={`group relative overflow-hidden rounded-xl border border-zinc-800/90 bg-zinc-900/75 p-5 transition-colors ${borderAccent}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-zinc-300">{label}</p>
          <p className="mt-1 font-mono text-xs text-zinc-400">{formulaHint}</p>
        </div>
        {delta !== null && (
          <span
            className={`inline-flex shrink-0 items-center gap-0.5 whitespace-nowrap rounded-full border px-2 py-0.5 font-mono text-xs font-semibold ${
              isNeutral
                ? 'border-zinc-700 bg-zinc-800 text-zinc-200'
                : isImproved
                  ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-200'
                  : 'border-rose-500/40 bg-rose-500/15 text-rose-200'
            }`}
          >
            {delta > 0 ? (
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ArrowDownRight className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {delta > 0 ? `+${delta}` : delta} pp
          </span>
        )}
      </div>

      <div className="mt-4 flex items-baseline gap-3">
        <span className="font-mono text-3xl font-bold tracking-tight text-zinc-50">
          {displayValue.toFixed(1)}%
        </span>
        {afterValue !== null && (
          <span className="font-mono text-xs text-zinc-400">
            from <span className="line-through">{beforeValue.toFixed(1)}%</span>
          </span>
        )}
      </div>

      <div className="mt-4 space-y-1.5">
        <div className="flex items-center justify-between text-xs text-zinc-300">
          <span>English baseline</span>
          <span className="font-mono text-sky-300">{englishBaseline.toFixed(1)}%</span>
        </div>
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-800" aria-hidden="true">
          <div
            className="h-full rounded-full bg-sky-500/80 transition-all duration-500"
            style={{ width: `${Math.min(100, Math.max(0, englishBaseline))}%` }}
          />
        </div>

        <div className="mt-2 flex items-center justify-between text-xs text-zinc-300">
          <span>{afterValue !== null ? 'Patched Indic' : 'Unpatched Indic'}</span>
          <span className="font-mono text-zinc-100">{countsText}</span>
        </div>
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-800" aria-hidden="true">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              isImproved ? 'bg-emerald-500' : barColor
            }`}
            style={{ width: `${Math.min(100, Math.max(0, displayValue))}%` }}
          />
        </div>
      </div>
    </div>
  )
}
