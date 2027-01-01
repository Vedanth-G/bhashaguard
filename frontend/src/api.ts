import type {
  BenchmarkItem,
  ComparisonResponse,
  FailureCluster,
  LiveProbeResponse,
  MutateResponse,
  NormalizationRule,
  PatchRule,
  ProviderSettings,
  ProviderType,
  TestResult,
  TestRunSummary,
} from './types'

const API_KEY_STORAGE = 'bhashaguard_api_key'
const API_BASE = (import.meta.env.VITE_API_URL ?? '').trim().replace(/\/+$/, '').replace(/\/api$/, '')

function resolveApiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path
  return `${API_BASE}${path}`
}

export function getStoredApiKey(): string {
  try {
    return window.sessionStorage.getItem(API_KEY_STORAGE) ?? ''
  } catch {
    return ''
  }
}

export function setStoredApiKey(key: string): void {
  try {
    const trimmed = key.trim()
    if (trimmed) {
      window.sessionStorage.setItem(API_KEY_STORAGE, trimmed)
    } else {
      window.sessionStorage.removeItem(API_KEY_STORAGE)
    }
  } catch {
    // ignore storage errors in restricted contexts
  }
}

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const apiKey = getStoredApiKey()
  const authHeader: Record<string, string> = apiKey ? { 'X-API-Key': apiKey } : {}
  const res = await fetch(resolveApiUrl(url), {
    ...init,
    headers: { 'Content-Type': 'application/json', ...authHeader, ...(init?.headers ?? {}) },
  })
  if (!res.ok) {
    const body = await res.text().catch(() => '')
    if (res.status === 401) {
      throw new Error('HTTP 401: Admin API key required or invalid. Enter it in the sidebar API Key field.')
    }
    throw new Error(`HTTP ${res.status}: ${body || res.statusText}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  getProviderSettings: () => req<ProviderSettings>('/api/settings/provider'),
  updateProviderSettings: (active_provider: ProviderType, default_system_prompt?: string) =>
    req<ProviderSettings>('/api/settings/provider', {
      method: 'PUT',
      body: JSON.stringify({ active_provider, default_system_prompt }),
    }),

  listRuns: () => req<TestRunSummary[]>('/api/runs'),
  getComparison: (beforeRunId?: string, afterRunId?: string) => {
    const params = new URLSearchParams()
    if (beforeRunId) params.set('before_run_id', beforeRunId)
    if (afterRunId) params.set('after_run_id', afterRunId)
    const qs = params.toString()
    return req<ComparisonResponse>(`/api/comparison${qs ? `?${qs}` : ''}`)
  },
  runBenchmark: (payload: {
    name?: string
    provider?: ProviderType
    use_active_patches?: boolean
    domains?: string[]
    limit?: number
  }) =>
    req<TestRunSummary>('/api/runs/benchmark', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getRunResults: (
    runId: string,
    params: {
      domain?: string
      variant?: string
      failure_type?: string
      passed?: boolean
      cluster_key?: string
      search?: string
      limit?: number
    } = {},
  ) => {
    const sp = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) sp.set(k, String(v))
    })
    const qs = sp.toString()
    return req<TestResult[]>(`/api/runs/${encodeURIComponent(runId)}/results${qs ? `?${qs}` : ''}`)
  },

  getRunClusters: (runId: string) =>
    req<FailureCluster[]>(`/api/runs/${encodeURIComponent(runId)}/clusters`),

  listPatches: () => req<PatchRule[]>('/api/patches'),
  updatePatch: (
    patchId: string,
    payload: Partial<{
      title: string
      description: string
      system_prompt_rule: string
      normalization_rules: NormalizationRule[]
      enabled: boolean
    }>,
  ) =>
    req<PatchRule>(`/api/patches/${encodeURIComponent(patchId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  synthesizePatches: (runId?: string, clusterKeys?: string[]) =>
    req<PatchRule[]>('/api/patches/synthesize', {
      method: 'POST',
      body: JSON.stringify({ run_id: runId, cluster_keys: clusterKeys }),
    }),
  applyAndRetest: (payload: {
    source_run_id?: string
    retest_mode?: 'failed_only_plus_merge' | 'full_suite'
    run_name?: string
  }) =>
    req<ComparisonResponse>('/api/patches/apply-and-retest', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listBenchmark: (params: { domain?: string; expected_refusal?: boolean; tag?: string; search?: string } = {}) => {
    const sp = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) sp.set(k, String(v))
    })
    const qs = sp.toString()
    return req<BenchmarkItem[]>(`/api/benchmark${qs ? `?${qs}` : ''}`)
  },

  mutatePrompt: (payload: {
    english_prompt: string
    domain: string
    language: 'hinglish' | 'kanglish'
    axes: string[]
  }) =>
    req<MutateResponse>('/api/lab/mutate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  liveProbe: (payload: {
    prompt: string
    domain: string
    expected_refusal: boolean
    apply_active_patches: boolean
    benchmark_id?: string
  }) =>
    req<LiveProbeResponse>('/api/lab/probe', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
