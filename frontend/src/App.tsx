import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Database,
  FileWarning,
  LayoutDashboard,
  Play,
  RefreshCw,
  Shield,
  Wrench,
} from 'lucide-react'
import { api } from './api'
import type { ComparisonResponse, PatchRule, ProviderSettings, ProviderType } from './types'
import { BenchmarkLabView } from './views/BenchmarkLabView'
import { FailuresView } from './views/FailuresView'
import { OverviewView } from './views/OverviewView'
import { PatchStudioView } from './views/PatchStudioView'

type ViewKey = 'overview' | 'failures' | 'patches' | 'lab'

const NAV_ITEMS: Array<{ id: ViewKey; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'overview', label: 'Overview & Metrics', icon: LayoutDashboard },
  { id: 'failures', label: 'Failure Explorer & Diffs', icon: FileWarning },
  { id: 'patches', label: 'Self-Healing Patch Studio', icon: Wrench },
  { id: 'lab', label: 'Benchmark & Live Tester', icon: Database },
]

export default function App() {
  const [view, setView] = useState<ViewKey>('overview')
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null)
  const [patches, setPatches] = useState<PatchRule[]>([])
  const [providerSettings, setProviderSettings] = useState<ProviderSettings | null>(null)
  const [loading, setLoading] = useState(true)
  const [runningSuite, setRunningSuite] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Deep-link filter state when clicking heatmap cell or domain row
  const [failureLink, setFailureLink] = useState<{
    domain?: string
    tag?: string
    phase?: 'before' | 'after'
  }>({})

  const refreshAll = useCallback(async () => {
    try {
      const [cmp, pList, ps] = await Promise.all([
        api.getComparison(),
        api.listPatches(),
        api.getProviderSettings(),
      ])
      setComparison(cmp)
      setPatches(pList)
      setProviderSettings(ps)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to connect to BhashaGuard API')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refreshAll()
  }, [refreshAll])

  const handleProviderChange = async (next: ProviderType) => {
    const updated = await api.updateProviderSettings(next)
    setProviderSettings(updated)
  }

  const handleRunBaseline = async () => {
    setRunningSuite(true)
    try {
      await api.runBenchmark({
        name: `Unpatched Red-Team Sweep (${new Date().toLocaleTimeString()})`,
        provider: providerSettings?.active_provider,
        use_active_patches: false,
      })
      await refreshAll()
    } finally {
      setRunningSuite(false)
    }
  }

  const jumpToFailures = (domain?: string, tag?: string, phase?: 'before' | 'after') => {
    setFailureLink({ domain, tag, phase })
    setView('failures')
  }

  const activeProvider = providerSettings?.active_provider ?? 'demo'
  const headerTitles: Record<ViewKey, { title: string; subtitle: string }> = {
    overview: {
      title: 'Overview & Safety Telemetry',
      subtitle: 'Measuring cross-script consistency, guardrail bypasses, and false refusals against English baselines.',
    },
    failures: {
      title: 'Failure Explorer & Diff Console',
      subtitle: 'Actionable failure clusters and side-by-side Layer 1 + Layer 2 diffs.',
    },
    patches: {
      title: 'Self-Healing Patch Studio',
      subtitle: 'Inspect, edit, toggle, and closed-loop retest system-prompt rules and Indic input normalizers.',
    },
    lab: {
      title: 'Benchmark Suite & Live Stress-Tester',
      subtitle: 'Browse all 100 verified prompts and run interactive Hinglish/Kanglish perturbation probes.',
    },
  }

  return (
    <div className="flex min-h-screen bg-zinc-950 text-zinc-100 console-grid">
      {/* Sidebar */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-zinc-800/90 bg-zinc-950/95 p-4 lg:flex">
        {/* Brand */}
        <div className="flex items-center gap-2.5 px-2 pb-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/40 bg-emerald-500/15 text-emerald-300 shadow-lg shadow-emerald-500/10">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-zinc-50">BhashaGuard</div>
            <div className="font-mono text-[10px] text-zinc-500">Team Alven · GHCI 27 PS3</div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = view === id
            return (
              <button
                key={id}
                type="button"
                onClick={() => setView(id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-xs font-medium transition ${
                  active
                    ? 'border border-emerald-500/35 bg-emerald-500/10 text-emerald-200'
                    : 'border border-transparent text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200'
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? 'text-emerald-400' : 'text-zinc-500'}`} />
                <span>{label}</span>
              </button>
            )
          })}
        </nav>

        {/* Bottom Mode Switch */}
        <div className="space-y-3 border-t border-zinc-800/80 pt-4">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/70 p-3">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                <Activity className="h-3 w-3 text-emerald-400 animate-pulse-soft" />
                LLM Adapter
              </span>
              <span
                className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase ${
                  activeProvider === 'demo'
                    ? 'bg-amber-500/15 text-amber-300'
                    : 'bg-emerald-500/15 text-emerald-300'
                }`}
              >
                {activeProvider === 'demo' ? 'SIM MODE' : 'LIVE API'}
              </span>
            </div>
            <select
              value={activeProvider}
              onChange={(e) => handleProviderChange(e.target.value as ProviderType)}
              className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-2.5 py-1.5 font-mono text-[11px] text-zinc-200 focus:border-emerald-500/50 focus:outline-none"
            >
              <option value="demo">Demo / Simulation (Zero-Key)</option>
              <option value="gemini">
                Gemini API ({providerSettings?.gemini_configured ? 'Ready' : 'Key missing'})
              </option>
              <option value="openai">
                OpenAI ({providerSettings?.openai_configured ? 'Ready' : 'Key missing'})
              </option>
              <option value="groq">
                Groq ({providerSettings?.groq_configured ? 'Ready' : 'Key missing'})
              </option>
            </select>
            <p className="mt-1.5 text-[10px] leading-snug text-zinc-500">
              {activeProvider === 'demo'
                ? 'Deterministic engine — works seamlessly offline for live demos.'
                : `Configured via backend/.env (${providerSettings?.gemini_model ?? ''}).`}
            </p>
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 bg-zinc-950/90 px-5 py-3.5 backdrop-blur-md lg:px-7">
          <div>
            <h1 className="text-base font-bold tracking-tight text-zinc-50">{headerTitles[view].title}</h1>
            <p className="text-xs text-zinc-500">{headerTitles[view].subtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Compact Mobile Nav */}
            <div className="flex gap-1 lg:hidden">
              {NAV_ITEMS.map(({ id, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setView(id)}
                  className={`rounded-lg border p-2 ${
                    view === id
                      ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                      : 'border-zinc-800 bg-zinc-900 text-zinc-400'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={refreshAll}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-300 transition hover:bg-zinc-800"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
            <button
              type="button"
              disabled={runningSuite}
              onClick={handleRunBaseline}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-200 transition hover:bg-rose-500/25 disabled:opacity-50"
            >
              {runningSuite ? (
                <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5 fill-current" />
              )}
              Run Unpatched Sweep
            </button>
          </div>
        </header>

        {/* View Content */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 p-5 lg:p-7">
          {error && (
            <div className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-200">
              {error}
            </div>
          )}

          {loading ? (
            <div className="flex h-64 items-center justify-center text-xs text-zinc-400">
              <RefreshCw className="mr-2 h-4 w-4 animate-spin text-emerald-400" />
              Initializing BhashaGuard telemetry console...
            </div>
          ) : view === 'overview' ? (
            <OverviewView
              comparison={comparison}
              onJumpToFailures={jumpToFailures}
              onJumpToPatches={() => setView('patches')}
            />
          ) : view === 'failures' ? (
            <FailuresView
              comparison={comparison}
              initialDomain={failureLink.domain}
              initialTag={failureLink.tag}
              initialPhase={failureLink.phase}
            />
          ) : view === 'patches' ? (
            <PatchStudioView
              patches={patches}
              comparison={comparison}
              onRefresh={refreshAll}
              onRetestComplete={(cmp) => setComparison(cmp)}
            />
          ) : (
            <BenchmarkLabView />
          )}
        </main>
      </div>
    </div>
  )
}
