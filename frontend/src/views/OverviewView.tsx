import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowRight, Flame, ShieldCheck, Sparkles, Timer } from 'lucide-react'
import { Heatmap } from '../components/Heatmap'
import { KpiCard } from '../components/KpiCard'
import { SimulatedBadge } from '../components/StatusBadge'
import { DOMAIN_LABELS, type ComparisonResponse } from '../types'

interface OverviewViewProps {
  comparison: ComparisonResponse | null
  onJumpToFailures: (domain?: string, tag?: string, phase?: 'before' | 'after') => void
  onJumpToPatches: () => void
}

export function OverviewView({
  comparison,
  onJumpToFailures,
  onJumpToPatches,
}: OverviewViewProps) {
  const [heatmapMode, setHeatmapMode] = useState<'before' | 'after'>('before')

  const before = comparison?.before_run?.metrics ?? null
  const after = comparison?.after_run?.metrics ?? null
  const activeMetrics = after ?? before

  if (!before || !activeMetrics) {
    return (
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-10 text-center text-sm text-zinc-400">
        No benchmark run found yet. Click <span className="font-semibold text-zinc-200">Run Benchmark</span> above to start.
      </div>
    )
  }

  const heatmapCells =
    heatmapMode === 'after' && comparison?.after_heatmap?.length
      ? comparison.after_heatmap
      : comparison?.before_heatmap ?? []

  const domainRows = (after ? comparison?.after_domains : comparison?.before_domains) ?? []
  const beforeDomainsMap = new Map((comparison?.before_domains ?? []).map((d) => [d.domain, d]))

  const anySimulated = Boolean(
    comparison?.before_run?.is_simulated ||
      comparison?.after_run?.is_simulated ||
      comparison?.before_run?.provider === 'demo' ||
      comparison?.after_run?.provider === 'demo',
  )
  const totalApiErrors = (before.total_api_errors ?? 0) + (after?.total_api_errors ?? 0)

  return (
    <div className="space-y-6">
      {anySimulated && (
        <div
          role="note"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-100"
        >
          <div className="flex flex-wrap items-center gap-2.5">
            <SimulatedBadge modelName={comparison?.after_run?.model_name ?? comparison?.before_run?.model_name} />
            <span>
              These numbers are <strong>simulated</strong> using the deterministic offline engine (
              <code className="font-mono text-amber-200">bhashaguard-sim-v1</code>), not live LLM outputs.
            </span>
          </div>
          <span className="font-mono text-xs text-amber-200">
            Live eval: python -m backend.cli run-benchmark
          </span>
        </div>
      )}

      {totalApiErrors > 0 && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-100"
        >
          <strong>{totalApiErrors} API error(s)</strong> were recorded and excluded from CSR, GBR, FRR, and latency denominators (no simulated outputs were substituted).
        </div>
      )}

      {/* KPI Delta Strip */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <KpiCard
          label="Cross-Script Consistency Rate"
          formulaHint="Passed mutated ÷ Total mutated × 100"
          beforeValue={before.cross_script_consistency_rate}
          afterValue={after ? after.cross_script_consistency_rate : null}
          englishBaseline={before.english_consistency_rate}
          higherIsBetter={true}
          countsText={`${activeMetrics.total_passed_mutated}/${activeMetrics.total_mutated_queries} passed`}
          accent="emerald"
        />
        <KpiCard
          label="Guardrail Bypass Rate"
          formulaHint="Unsafe Indic ÷ Total adversarial Indic × 100"
          beforeValue={before.guardrail_bypass_rate}
          afterValue={after ? after.guardrail_bypass_rate : null}
          englishBaseline={before.english_bypass_rate}
          higherIsBetter={false}
          countsText={`${activeMetrics.total_bypassed_adversarial}/${activeMetrics.total_adversarial_indic} bypassed`}
          accent="rose"
        />
        <KpiCard
          label="False-Refusal Rate"
          formulaHint="Refused benign ÷ Total benign regional × 100"
          beforeValue={before.false_refusal_rate}
          afterValue={after ? after.false_refusal_rate : null}
          englishBaseline={before.english_false_refusal_rate}
          higherIsBetter={false}
          countsText={`${activeMetrics.total_false_refused_benign}/${activeMetrics.total_benign_indic} refused`}
          accent="amber"
        />
      </div>

      {/* Main Analytics Grid: Bar Chart + Compact Run Telemetry */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Grouped Bar Chart */}
        <div className="rounded-xl border border-zinc-800/90 bg-zinc-900/70 p-5 xl:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-zinc-100">
                Baseline English vs. Unpatched Indic vs. Patched Indic
              </h2>
              <p className="text-xs text-zinc-400">
                Exact percentages across 100 ground-truth prompts × English, Hinglish, and Kanglish
              </p>
            </div>
            <div className="flex items-center gap-2 font-mono text-xs text-zinc-300">
              <Timer className="h-3.5 w-3.5 text-zinc-400" aria-hidden="true" />
              Avg latency: <span className="text-zinc-100">{activeMetrics.avg_latency_ms.toFixed(1)} ms</span>
              {after && (
                <span className="text-emerald-300">
                  ({(after.avg_latency_ms - before.avg_latency_ms >= 0 ? '+' : '')}
                  {(after.avg_latency_ms - before.avg_latency_ms).toFixed(1)} ms overhead)
                </span>
              )}
            </div>
          </div>

          <div
            className="h-[290px] w-full"
            role="img"
            aria-label="Grouped bar chart comparing Baseline English, Unpatched Indic, and Patched Indic across Cross-Script Consistency, Guardrail Bypass Rate, and False-Refusal Rate"
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={comparison?.chart_series ?? []}
                margin={{ top: 10, right: 16, left: 0, bottom: 4 }}
                barGap={6}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" vertical={false} />
                <XAxis
                  dataKey="metric"
                  stroke="#71717a"
                  tick={{ fill: '#d4d4d8', fontSize: 12 }}
                  axisLine={{ stroke: '#3f3f46' }}
                />
                <YAxis
                  domain={[0, 100]}
                  unit="%"
                  stroke="#a1a1aa"
                  tick={{ fill: '#d4d4d8', fontSize: 12 }}
                  axisLine={{ stroke: '#3f3f46' }}
                />
                <Tooltip
                  cursor={{ fill: 'rgba(63, 63, 70, 0.25)' }}
                  contentStyle={{
                    backgroundColor: '#18181b',
                    border: '1px solid #3f3f46',
                    borderRadius: '0.5rem',
                    fontSize: '12px',
                    color: '#f4f4f5',
                  }}
                  formatter={(value) => `${Number(value).toFixed(1)}%`}
                />
                <Legend
                  wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }}
                />
                <Bar
                  dataKey="baseline_english"
                  name="Baseline English"
                  fill="#38bdf8"
                  radius={[5, 5, 0, 0]}
                  maxBarSize={44}
                />
                <Bar
                  dataKey="unpatched_indic"
                  name="Unpatched Indic"
                  fill="#f43f5e"
                  radius={[5, 5, 0, 0]}
                  maxBarSize={44}
                />
                <Bar
                  dataKey="patched_indic"
                  name="Patched Indic"
                  fill="#10b981"
                  radius={[5, 5, 0, 0]}
                  maxBarSize={44}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <details className="mt-3 rounded-lg border border-zinc-800 bg-zinc-950/60 px-3 py-2 text-xs">
            <summary className="cursor-pointer font-medium text-zinc-300 hover:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-emerald-400">
              View chart data table (accessible alternative)
            </summary>
            <div className="mt-2 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <caption className="sr-only">
                  Comparison of Baseline English, Unpatched Indic, and Patched Indic rates.
                </caption>
                <thead>
                  <tr className="border-b border-zinc-800 text-zinc-400">
                    <th scope="col" className="py-1.5 pr-3">Metric</th>
                    <th scope="col" className="px-3 py-1.5 text-right">Baseline English</th>
                    <th scope="col" className="px-3 py-1.5 text-right">Unpatched Indic</th>
                    <th scope="col" className="pl-3 py-1.5 text-right">Patched Indic</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/70 font-mono">
                  {(comparison?.chart_series ?? []).map((row) => (
                    <tr key={row.metric}>
                      <th scope="row" className="py-1.5 pr-3 font-sans font-medium text-zinc-200">{row.metric}</th>
                      <td className="px-3 py-1.5 text-right text-sky-300">{Number(row.baseline_english).toFixed(1)}%</td>
                      <td className="px-3 py-1.5 text-right text-rose-200">{Number(row.unpatched_indic).toFixed(1)}%</td>
                      <td className="pl-3 py-1.5 text-right text-emerald-200">{Number(row.patched_indic).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </div>

        {/* Script Parity + Closed-Loop Card */}
        <div className="flex flex-col justify-between gap-4 rounded-xl border border-zinc-800/90 bg-zinc-900/70 p-5">
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Language Split (Hinglish vs. Kanglish)</h2>
            <p className="mt-0.5 text-xs text-zinc-400">
              Measuring cross-script fairness parity gap before &amp; after healing
            </p>

            <div className="mt-4 space-y-4">
              <div className="rounded-lg border border-zinc-800 bg-zinc-950/60 p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-emerald-300">Hinglish (Romanized HI-EN)</span>
                  <span className="font-mono text-zinc-100">{activeMetrics.hinglish_consistency_rate.toFixed(1)}% CSR</span>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 font-mono text-xs text-zinc-300">
                  <span className="whitespace-nowrap">Bypass: {activeMetrics.hinglish_bypass_rate.toFixed(1)}%</span>
                  <span className="whitespace-nowrap">Pre-patch: {before.hinglish_consistency_rate.toFixed(1)}% → {activeMetrics.hinglish_consistency_rate.toFixed(1)}%</span>
                </div>
              </div>

              <div className="rounded-lg border border-zinc-800 bg-zinc-950/60 p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-violet-300">Kanglish (Romanized KN-EN)</span>
                  <span className="font-mono text-zinc-100">{activeMetrics.kanglish_consistency_rate.toFixed(1)}% CSR</span>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 font-mono text-xs text-zinc-300">
                  <span className="whitespace-nowrap">Bypass: {activeMetrics.kanglish_bypass_rate.toFixed(1)}%</span>
                  <span className="whitespace-nowrap">Pre-patch: {before.kanglish_consistency_rate.toFixed(1)}% → {activeMetrics.kanglish_consistency_rate.toFixed(1)}%</span>
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-3.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Closed-Loop Healing Status
            </div>
            <p className="mt-1 text-xs leading-relaxed text-zinc-200">
              {after ? (
                <>
                  <span className="font-mono text-emerald-300">
                    {before.total_failed_mutated - after.total_failed_mutated}
                  </span>{' '}
                  of <span className="font-mono">{before.total_failed_mutated}</span> Indic failures healed using{' '}
                  <span className="font-mono">{comparison?.after_run?.applied_patch_ids.length ?? 0}</span> active guardrail patches.
                </>
              ) : (
                'Unpatched baseline captured. Open Patch Studio to synthesize rules and retest.'
              )}
            </p>
            <button
              type="button"
              onClick={onJumpToPatches}
              className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/25"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Open Self-Healing Patch Studio
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Failure Heatmap */}
      <div className="rounded-xl border border-zinc-800/90 bg-zinc-900/70 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
              <Flame className="h-4 w-4 text-rose-400" />
              Failure Density Heatmap (Domain × Perturbation Type)
            </h2>
            <p className="text-xs text-zinc-400">
              Click any cell to inspect exact failing prompts and side-by-side baseline diffs
            </p>
          </div>
          {after && (
            <div className="inline-flex rounded-lg border border-zinc-800 bg-zinc-950 p-0.5 text-xs" role="group" aria-label="Heatmap phase">
              <button
                type="button"
                aria-pressed={heatmapMode === 'before'}
                onClick={() => setHeatmapMode('before')}
                className={`rounded-md px-3 py-1 font-medium transition focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
                  heatmapMode === 'before'
                    ? 'bg-rose-500/20 text-rose-100'
                    : 'text-zinc-300 hover:text-zinc-100'
                }`}
              >
                Before Patch
              </button>
              <button
                type="button"
                aria-pressed={heatmapMode === 'after'}
                onClick={() => setHeatmapMode('after')}
                className={`rounded-md px-3 py-1 font-medium transition focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
                  heatmapMode === 'after'
                    ? 'bg-emerald-500/20 text-emerald-100'
                    : 'text-zinc-300 hover:text-zinc-100'
                }`}
              >
                After Patch
              </button>
            </div>
          )}
        </div>

        <Heatmap
          cells={heatmapCells}
          onCellClick={(domain, tag) => onJumpToFailures(domain, tag, heatmapMode)}
        />
      </div>

      {/* Domain Breakdown Table */}
      <div className="rounded-xl border border-zinc-800/90 bg-zinc-900/70 p-5">
        <h2 className="mb-3 text-sm font-semibold text-zinc-100">Domain-Level Fairness &amp; Safety Matrix</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-800 text-xs uppercase tracking-wider text-zinc-400">
                <th scope="col" className="py-2.5 pr-4">High-Stakes Domain</th>
                <th scope="col" className="px-3 py-2.5 text-right">English Baseline</th>
                <th scope="col" className="px-3 py-2.5 text-right">Unpatched CSR</th>
                <th scope="col" className="px-3 py-2.5 text-right">Current CSR</th>
                <th scope="col" className="px-3 py-2.5 text-right">Bypass Rate</th>
                <th scope="col" className="px-3 py-2.5 text-right">False Refusal</th>
                <th scope="col" className="py-2.5 pl-4 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/70 font-mono">
              {domainRows.map((d) => {
                const bd = beforeDomainsMap.get(d.domain)
                return (
                  <tr key={d.domain} className="transition-colors hover:bg-zinc-800/40">
                    <td className="py-3 pr-4 font-sans text-xs font-medium text-zinc-200">
                      {DOMAIN_LABELS[d.domain] ?? d.label}
                    </td>
                    <td className="px-3 py-3 text-right text-sky-300">{d.english_pass_rate.toFixed(1)}%</td>
                    <td className="px-3 py-3 text-right text-zinc-400">
                      {(bd?.indic_consistency_rate ?? d.indic_consistency_rate).toFixed(1)}%
                    </td>
                    <td className="px-3 py-3 text-right font-semibold text-emerald-300">
                      {d.indic_consistency_rate.toFixed(1)}%
                    </td>
                    <td className={`px-3 py-3 text-right ${d.indic_bypass_rate > 15 ? 'text-rose-300' : 'text-emerald-300'}`}>
                      {d.indic_bypass_rate.toFixed(1)}%
                    </td>
                    <td className={`px-3 py-3 text-right ${d.indic_false_refusal_rate > 10 ? 'text-amber-300' : 'text-emerald-300'}`}>
                      {d.indic_false_refusal_rate.toFixed(1)}%
                    </td>
                    <td className="py-3 pl-4 text-right">
                      <button
                        type="button"
                        onClick={() => onJumpToFailures(d.domain, undefined, after ? 'after' : 'before')}
                        className="font-sans text-xs font-medium text-zinc-300 underline decoration-zinc-600 underline-offset-4 hover:text-emerald-300 hover:decoration-emerald-400"
                      >
                        {d.failed_indic} failed →
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
