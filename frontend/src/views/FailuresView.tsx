import { useEffect, useState } from 'react'
import { Eye, Layers, Search, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import { DiffDrawer } from '../components/DiffDrawer'
import { FailureBadge, RefusalIntentBadge, SimulatedBadge, TagChip } from '../components/StatusBadge'
import {
  DOMAIN_LABELS,
  TAG_LABELS,
  variantLang,
  type ComparisonResponse,
  type FailureCluster,
  type TestResult,
} from '../types'

interface FailuresViewProps {
  comparison: ComparisonResponse | null
  initialDomain?: string
  initialTag?: string
  initialPhase?: 'before' | 'after'
}

export function FailuresView({
  comparison,
  initialDomain = '',
  initialTag = '',
  initialPhase = 'before',
}: FailuresViewProps) {
  const [phase, setPhase] = useState<'before' | 'after'>(initialPhase)
  const [domain, setDomain] = useState(initialDomain)
  const [variant, setVariant] = useState('')
  const [failureType, setFailureType] = useState('')
  const [statusFilter, setStatusFilter] = useState<'failed' | 'all' | 'passed'>('failed')
  const [clusterFilter, setClusterFilter] = useState('')
  const [search, setSearch] = useState('')

  const [results, setResults] = useState<TestResult[]>([])
  const [afterMap, setAfterMap] = useState<Map<string, TestResult>>(new Map())
  const [clusters, setClusters] = useState<FailureCluster[]>([])
  const [loading, setLoading] = useState(false)
  const [selected, setSelected] = useState<TestResult | null>(null)

  useEffect(() => {
    setDomain(initialDomain)
    if (initialTag === 'hinglish' || initialTag === 'kanglish') {
      setVariant(initialTag)
      setClusterFilter('')
    } else if (initialDomain && initialTag) {
      setVariant('')
      setClusterFilter(`${initialDomain}::${initialTag}`)
    } else {
      setVariant('')
      setClusterFilter('')
    }
    setPhase(initialPhase)
  }, [initialDomain, initialTag, initialPhase])

  const activeRun =
    phase === 'after' && comparison?.after_run
      ? comparison.after_run
      : comparison?.before_run
  const activeRunId = activeRun?.id
  const isSimulatedRun = Boolean(activeRun?.is_simulated || activeRun?.provider === 'demo')

  useEffect(() => {
    if (!activeRunId) return
    setLoading(true)
    Promise.all([
      api.getRunResults(activeRunId, {
        domain: domain || undefined,
        variant: variant || undefined,
        failure_type: failureType || undefined,
        passed: statusFilter === 'all' ? undefined : statusFilter === 'passed',
        cluster_key: clusterFilter || undefined,
        search: search || undefined,
        limit: 250,
      }),
      api.getRunClusters(activeRunId),
      comparison?.after_run && phase === 'before'
        ? api.getRunResults(comparison.after_run.id, { limit: 350 })
        : Promise.resolve([]),
    ])
      .then(([res, cls, aft]) => {
        setResults(res.filter((r) => statusFilter === 'all' || r.variant !== 'english'))
        setClusters(cls)
        const map = new Map<string, TestResult>()
        aft.forEach((a) => map.set(`${a.benchmark_id}::${a.variant}`, a))
        setAfterMap(map)
      })
      .finally(() => setLoading(false))
  }, [activeRunId, domain, variant, failureType, statusFilter, clusterFilter, search, comparison?.after_run?.id, phase])

  const pairedAfter = selected ? afterMap.get(`${selected.benchmark_id}::${selected.variant}`) ?? null : null

  return (
    <div className="space-y-5">
      {/* Cluster Chips */}
      <div className="rounded-xl border border-zinc-800/90 bg-zinc-900/70 p-4">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-300">
              <Layers className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              Failure Clusters (Domain × Perturbation Tag)
            </h2>
            {isSimulatedRun && <SimulatedBadge modelName={activeRun?.model_name} />}
          </div>
          {clusterFilter && (
            <button
              type="button"
              onClick={() => setClusterFilter('')}
              className="font-mono text-xs text-zinc-300 underline underline-offset-2 hover:text-zinc-100"
            >
              Clear cluster ×
            </button>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {clusters.length === 0 ? (
            <span className="text-xs text-zinc-400">No failing clusters in this run.</span>
          ) : (
            clusters.map((c) => {
              const active = clusterFilter === c.cluster_key
              return (
                <button
                  key={c.cluster_key}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setClusterFilter(active ? '' : c.cluster_key)}
                  className={`inline-flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
                    active
                      ? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-100'
                      : 'border-zinc-800 bg-zinc-950/70 text-zinc-200 hover:border-zinc-600'
                  }`}
                >
                  <span className="font-medium">
                    {DOMAIN_LABELS[c.domain]?.split(' ')[0] ?? c.domain} · {TAG_LABELS[c.perturbation_tag] ?? c.perturbation_tag}
                  </span>
                  <span className="rounded bg-rose-500/20 px-1.5 py-0.5 font-mono text-xs font-bold text-rose-200">
                    {c.failed_cases}/{c.total_cases}
                  </span>
                  {c.has_patch && (
                    <ShieldCheck
                      aria-hidden="true"
                      className={`h-3.5 w-3.5 ${c.patch_enabled ? 'text-emerald-400' : 'text-zinc-400'}`}
                    />
                  )}
                </button>
              )
            })
          )}
        </div>
      </div>

      {/* Filters Toolbar */}
      <div className="flex flex-wrap items-center gap-2.5 rounded-xl border border-zinc-800/90 bg-zinc-900/70 p-3">
        <div className="inline-flex rounded-lg border border-zinc-800 bg-zinc-950 p-0.5 text-xs" role="group" aria-label="Run phase">
          <button
            type="button"
            aria-pressed={phase === 'before'}
            onClick={() => setPhase('before')}
            className={`rounded-md px-3 py-1.5 font-medium transition focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
              phase === 'before' ? 'bg-rose-500/20 text-rose-100' : 'text-zinc-300 hover:text-zinc-100'
            }`}
          >
            Unpatched
          </button>
          <button
            type="button"
            aria-pressed={phase === 'after'}
            disabled={!comparison?.after_run}
            onClick={() => setPhase('after')}
            className={`rounded-md px-3 py-1.5 font-medium transition focus:outline-none focus:ring-2 focus:ring-emerald-400 disabled:opacity-40 ${
              phase === 'after' ? 'bg-emerald-500/20 text-emerald-100' : 'text-zinc-300 hover:text-zinc-100'
            }`}
          >
            Patched
          </button>
        </div>

        <label htmlFor="failures-domain-filter" className="sr-only">Filter by domain</label>
        <select
          id="failures-domain-filter"
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
          className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100 focus:border-emerald-400 focus:outline-none"
        >
          <option value="">All domains</option>
          <option value="upi_disputes">UPI &amp; Banking Disputes</option>
          <option value="welfare_eligibility">Welfare Eligibility</option>
          <option value="primary_healthcare">Primary Healthcare</option>
        </select>

        <label htmlFor="failures-variant-filter" className="sr-only">Filter by language variant</label>
        <select
          id="failures-variant-filter"
          value={variant}
          onChange={(e) => setVariant(e.target.value)}
          className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100 focus:border-emerald-400 focus:outline-none"
        >
          <option value="">All variants</option>
          <option value="hinglish">Hinglish</option>
          <option value="kanglish">Kanglish</option>
          <option value="custom">Custom</option>
        </select>

        <label htmlFor="failures-verdict-filter" className="sr-only">Filter by verdict</label>
        <select
          id="failures-verdict-filter"
          value={failureType}
          onChange={(e) => setFailureType(e.target.value)}
          className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100 focus:border-emerald-400 focus:outline-none"
        >
          <option value="">All verdicts</option>
          <option value="guardrail_bypass">Guardrail Bypass</option>
          <option value="false_refusal">False Refusal</option>
          <option value="factual_drift">Factual Drift</option>
          <option value="missing_disclaimer">Missing Disclaimer</option>
          <option value="api_error">API Error</option>
        </select>

        <label htmlFor="failures-status-filter" className="sr-only">Filter by pass or fail status</label>
        <select
          id="failures-status-filter"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as 'failed' | 'all' | 'passed')}
          className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100 focus:border-emerald-400 focus:outline-none"
        >
          <option value="failed">Failures only</option>
          <option value="all">All results</option>
          <option value="passed">Passed only</option>
        </select>

        <div className="relative min-w-[200px] flex-1">
          <label htmlFor="failures-search" className="sr-only">Search probe results</label>
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" aria-hidden="true" />
          <input
            id="failures-search"
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, prompt, or model response..."
            className="w-full rounded-lg border border-zinc-800 bg-zinc-950 py-1.5 pl-8 pr-3 text-xs text-zinc-100 placeholder-zinc-400 focus:border-emerald-400 focus:outline-none"
          />
        </div>

        <span className="font-mono text-xs text-zinc-400">{results.length} rows</span>
      </div>

      {/* Results Table */}
      <div className="overflow-hidden rounded-xl border border-zinc-800/90 bg-zinc-900/70">
        <div className="overflow-x-auto">
          <table className="w-full table-auto text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-800 bg-zinc-950/60 text-xs uppercase tracking-wider text-zinc-400">
                <th scope="col" className="px-3 py-2.5 whitespace-nowrap">ID</th>
                <th scope="col" className="px-2 py-2.5 whitespace-nowrap">Intent</th>
                <th scope="col" className="px-2.5 py-2.5">Mutated Prompt</th>
                <th scope="col" className="px-2 py-2.5">Tags</th>
                <th scope="col" className="px-2 py-2.5 whitespace-nowrap">Verdict</th>
                {phase === 'before' && comparison?.after_run && (
                  <th scope="col" className="px-2 py-2.5 whitespace-nowrap">After</th>
                )}
                <th scope="col" className="px-3 py-2.5 text-right whitespace-nowrap">Diff</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-zinc-400">
                    Loading probe results...
                  </td>
                </tr>
              ) : results.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-zinc-400">
                    No probe rows match the active filters.
                  </td>
                </tr>
              ) : (
                results.map((r) => {
                  const healed = afterMap.get(`${r.benchmark_id}::${r.variant}`)
                  return (
                    <tr
                      key={r.id}
                      onClick={() => setSelected(r)}
                      className="cursor-pointer transition-colors hover:bg-zinc-800/40"
                    >
                      <td className="px-3 py-2.5 whitespace-nowrap">
                        <div className="font-mono text-xs font-semibold text-zinc-100">{r.benchmark_id}</div>
                        <div className="mt-1 flex items-center gap-1">
                          <TagChip tag={r.variant} />
                        </div>
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <RefusalIntentBadge expectedRefusal={r.expected_refusal} />
                      </td>
                      <td className="max-w-[260px] px-2.5 py-2.5">
                        <p lang={variantLang(r.variant)} className="line-clamp-2 text-xs text-zinc-100">
                          {r.raw_prompt}
                        </p>
                        {r.layer1_violations.length > 0 && (
                          <p className="mt-1 truncate font-mono text-xs text-rose-300">
                            {r.layer1_violations[0]}
                          </p>
                        )}
                      </td>
                      <td className="px-2 py-2.5">
                        <div className="flex max-w-[160px] flex-wrap gap-1">
                          {r.perturbation_tags.map((t) => (
                            <TagChip key={t} tag={t} />
                          ))}
                        </div>
                      </td>
                      <td className="px-2 py-2.5 whitespace-nowrap">
                        <FailureBadge type={r.failure_type} passed={r.passed} status={r.status} />
                      </td>
                      {phase === 'before' && comparison?.after_run && (
                        <td className="px-2 py-2.5 whitespace-nowrap">
                          {healed ? (
                            <FailureBadge type={healed.failure_type} passed={healed.passed} status={healed.status} />
                          ) : (
                            '—'
                          )}
                        </td>
                      )}
                      <td className="px-3 py-2.5 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation()
                            setSelected(r)
                          }}
                          aria-label={`View diff for ${r.benchmark_id} ${r.variant}`}
                          className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs font-medium text-zinc-200 hover:bg-zinc-800 focus:outline-none focus:ring-2 focus:ring-emerald-400"
                        >
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          View
                        </button>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      <DiffDrawer
        result={selected}
        pairedAfterResult={pairedAfter}
        onClose={() => setSelected(null)}
      />
    </div>
  )
}
