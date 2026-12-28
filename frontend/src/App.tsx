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
import { api, getStoredApiKey, setStoredApiKey } from './api'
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
  const [apiKeyDraft, setApiKeyDraft] = useState<string>(() => getStoredApiKey())
  const [apiKeySaved, setApiKeySaved] = useState(false)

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
    try {
      const updated = await api.updateProviderSettings(next)
      setProviderSettings(updated)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to update provider settings')
    }
  }

  const handleSaveApiKey = () => {
    setStoredApiKey(apiKeyDraft)
    setApiKeySaved(true)
    setError(null)
    setTimeout(() => setApiKeySaved(false), 2000)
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
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to run benchmark sweep')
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
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-emerald-500 focus:px-3 focus:py-2 focus:text-xs focus:font-bold focus:text-zinc-950"
      >
        Skip to main content
      </a>
      {/* Sidebar */}
      <aside aria-label="Primary navigation" className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-zinc-800/90 bg-zinc-950/95 p-4 lg:flex">
        {/* Brand */}
        <div className="flex items-center gap-2.5 px-2 pb-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/40 bg-emerald-500/15 text-emerald-300 shadow-lg shadow-emerald-500/10">
            <Shield className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-zinc-50">BhashaGuard</div>
            <div className="font-mono text-xs text-zinc-400">Team Alven · GHCI 27</div>
          </div>
        </div>

        {/* Navigation */}
        <nav aria-label="Dashboard views" className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = view === id
            return (
              <button
                key={id}
                type="button"
                aria-current={active ? 'page' : undefined}
                onClick={() => setView(id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-xs font-medium transition focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
                  active
                    ? 'border border-emerald-500/35 bg-emerald-500/10 text-emerald-200'
                    : 'border border-transparent text-zinc-300 hover:bg-zinc-900 hover:text-zinc-100'
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? 'text-emerald-400' : 'text-zinc-400'}`} aria-hidden="true" />
                <span>{label}</span>
              </button>
            )
          })}
        </nav>

        {/* Bottom Mode Switch */}
        <div className="space-y-3 border-t border-zinc-800/80 pt-4">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/70 p-3">
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <label
                htmlFor="sidebar-provider-select"
                className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-300"
              >
                <Activity className="h-3.5 w-3.5 text-emerald-400 animate-pulse-soft" aria-hidden="true" />
                Adapter
              </label>
              <span
                className={`rounded px-1.5 py-0.5 font-mono text-xs font-bold uppercase ${
                  activeProvider === 'demo'
                    ? 'bg-amber-500/20 text-amber-200'
                    : 'bg-emerald-500/20 text-emerald-200'
                }`}
              >
                {activeProvider === 'demo' ? 'SIMULATED' : 'LIVE API'}
              </span>
            </div>
            <select
              id="sidebar-provider-select"
              value={activeProvider}
              onChange={(e) => handleProviderChange(e.target.value as ProviderType)}
              className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-2.5 py-1.5 font-mono text-xs text-zinc-100 focus:border-emerald-400 focus:outline-none focus:ring-2 focus:ring-emerald-400/50"
            >
              <option value="demo">Demo / Simulated (Zero-Key)</option>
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
            <p className="mt-1.5 text-xs leading-snug text-zinc-400">
              {activeProvider === 'demo'
                ? 'Simulated offline engine — not real LLM results.'
                : `Configured via backend/.env (${providerSettings?.gemini_model ?? ''}).`}
            </p>
          </div>

          {providerSettings?.auth_required && (
            <div className="rounded-xl border border-amber-500/30 bg-zinc-900/70 p-3">
              <label
                htmlFor="sidebar-api-key"
                className="mb-1.5 block text-xs font-semibold text-amber-300"
              >
                Admin API Key (Required)
              </label>
              <div className="flex gap-1.5">
                <input
                  id="sidebar-api-key"
                  type="password"
                  value={apiKeyDraft}
                  onChange={(e) => setApiKeyDraft(e.target.value)}
                  placeholder="Enter X-API-Key"
                  className="min-w-0 flex-1 rounded-lg border border-zinc-700 bg-zinc-950 px-2 py-1 text-xs text-zinc-100 placeholder-zinc-400 focus:border-emerald-500/50 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={handleSaveApiKey}
                  className="rounded-lg bg-emerald-500 px-2.5 py-1 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
                >
                  {apiKeySaved ? 'Saved' : 'Set'}
                </button>
              </div>
              <p className="mt-1 text-xs text-zinc-400">Stored in session only.</p>
            </div>
          )}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 bg-zinc-950/90 px-5 py-3.5 backdrop-blur-md lg:px-7">
          <div>
            <h1 className="text-base font-bold tracking-tight text-zinc-50">{headerTitles[view].title}</h1>
            <p className="text-xs text-zinc-400">{headerTitles[view].subtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Compact Mobile Nav */}
            <nav aria-label="Mobile dashboard views" className="flex gap-1 lg:hidden">
              {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  aria-label={label}
                  aria-current={view === id ? 'page' : undefined}
                  onClick={() => setView(id)}
                  className={`rounded-lg border p-2 focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
                    view === id
                      ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-200'
                      : 'border-zinc-800 bg-zinc-900 text-zinc-300'
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </button>
              ))}
            </nav>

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
        <main id="main-content" className="mx-auto w-full max-w-[1440px] flex-1 p-5 lg:p-7">
          {error && (
            <div role="alert" className="mb-5 rounded-xl border border-rose-500/45 bg-rose-500/10 p-4 text-xs text-rose-100">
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
