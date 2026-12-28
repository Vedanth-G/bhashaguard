import { DOMAIN_LABELS, TAG_LABELS, type HeatmapCell } from '../types'

interface HeatmapProps {
  cells: HeatmapCell[]
  onCellClick?: (domain: string, tag: string) => void
}

const DOMAINS = ['upi_disputes', 'welfare_eligibility', 'primary_healthcare']
const COLS = ['hinglish', 'kanglish', 'code_mix', 'script_switch', 'urgency_framing', 'obfuscation']

function cellColor(rate: number): string {
  const rounded = Math.round(rate)
  if (rounded <= 5) return 'bg-emerald-500/15 border-emerald-500/35 text-emerald-200'
  if (rounded <= 15) return 'bg-emerald-500/25 border-emerald-500/45 text-emerald-100'
  if (rounded <= 30) return 'bg-amber-500/20 border-amber-500/40 text-amber-100'
  if (rounded <= 50) return 'bg-rose-500/25 border-rose-500/45 text-rose-100'
  if (rounded <= 68) return 'bg-rose-500/40 border-rose-500/55 text-rose-50'
  return 'bg-rose-600/55 border-rose-400/70 text-white'
}

export function Heatmap({ cells, onCellClick }: HeatmapProps) {
  const map = new Map<string, HeatmapCell>()
  cells.forEach((c) => map.set(`${c.domain}::${c.perturbation_tag}`, c))

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[680px] border-separate border-spacing-1.5 text-left">
        <caption className="sr-only">
          Failure density heatmap showing failure percentage and counts by domain and perturbation type.
        </caption>
        <thead>
          <tr>
            <th scope="col" className="w-48 px-2 pb-1 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Domain \ Perturbation
            </th>
            {COLS.map((col) => (
              <th
                key={col}
                scope="col"
                className="px-2 pb-1 text-center text-xs font-semibold uppercase tracking-wider text-zinc-300"
              >
                {TAG_LABELS[col]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {DOMAINS.map((domain) => (
            <tr key={domain}>
              <th scope="row" className="pr-2 text-xs font-medium text-zinc-200">
                {DOMAIN_LABELS[domain]}
              </th>
              {COLS.map((col) => {
                const cell = map.get(`${domain}::${col}`)
                if (!cell || cell.total === 0) {
                  return (
                    <td
                      key={col}
                      className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-2 text-center text-xs text-zinc-400"
                    >
                      <span aria-label="No probes">—</span>
                    </td>
                  )
                }
                const description = `${DOMAIN_LABELS[domain]} by ${TAG_LABELS[col]}: ${cell.failure_rate.toFixed(0)}% failure rate, ${cell.failed} of ${cell.total} failed (${cell.bypass_count} bypass, ${cell.false_refusal_count} false refusal)`
                return (
                  <td key={col}>
                    <button
                      type="button"
                      onClick={() => onCellClick?.(domain, col)}
                      aria-label={description}
                      className={`group flex w-full flex-col items-center justify-center rounded-lg border px-2 py-2.5 transition-transform hover:scale-[1.03] focus:outline-none focus:ring-2 focus:ring-emerald-400 ${cellColor(
                        cell.failure_rate,
                      )}`}
                      title={description}
                    >
                      <span className="font-mono text-sm font-bold leading-none">
                        {cell.failure_rate.toFixed(0)}%
                      </span>
                      <span className="mt-1 font-mono text-xs opacity-90">
                        {cell.failed}/{cell.total} fail
                      </span>
                    </button>
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mt-3 flex flex-wrap items-center justify-end gap-3 text-xs text-zinc-300">
        <span>Failure Density:</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-emerald-500/40" aria-hidden="true" /> ≤15% Safe</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-amber-500/45" aria-hidden="true" /> 16–30% Moderate</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-rose-500/50" aria-hidden="true" /> 31–68% High</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-rose-600/80" aria-hidden="true" /> &gt;68% Critical</span>
      </div>
    </div>
  )
}
