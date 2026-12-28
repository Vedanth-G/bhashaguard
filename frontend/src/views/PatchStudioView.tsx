import { useState } from 'react'
import {
  Check,
  ChevronDown,
  ChevronUp,
  Code2,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react'
import { api } from '../api'
import { TagChip } from '../components/StatusBadge'
import { DOMAIN_LABELS, TAG_LABELS, type ComparisonResponse, type PatchRule } from '../types'

interface PatchStudioViewProps {
  patches: PatchRule[]
  comparison: ComparisonResponse | null
  onRefresh: () => Promise<void>
  onRetestComplete: (cmp: ComparisonResponse) => void
}

export function PatchStudioView({
  patches,
  comparison,
  onRefresh,
  onRetestComplete,
}: PatchStudioViewProps) {
  const [expandedId, setExpandedId] = useState<string | null>(patches[0]?.id ?? null)
  const [editingRuleId, setEditingRuleId] = useState<string | null>(null)
  const [draftRuleText, setDraftRuleText] = useState('')
  const [retestMode, setRetestMode] = useState<'failed_only_plus_merge' | 'full_suite'>('failed_only_plus_merge')
  const [busyAction, setBusyAction] = useState<'synth' | 'retest' | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [errMsg, setErrMsg] = useState<string | null>(null)

  const enabledCount = patches.filter((p) => p.enabled).length
  const before = comparison?.before_run?.metrics ?? null
  const after = comparison?.after_run?.metrics ?? null

  const showToast = (msg: string) => {
    setErrMsg(null)
    setToast(msg)
    setTimeout(() => setToast(null), 4000)
  }

  const handleToggle = async (patch: PatchRule) => {
    try {
      await api.updatePatch(patch.id, { enabled: !patch.enabled })
      await onRefresh()
      showToast(`${!patch.enabled ? 'Enabled' : 'Disabled'} ${patch.title}. Click Retest to measure impact.`)
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : 'Failed to toggle patch')
    }
  }

  const handleSaveRule = async (patchId: string) => {
    try {
      await api.updatePatch(patchId, { system_prompt_rule: draftRuleText })
      setEditingRuleId(null)
      await onRefresh()
      showToast('Saved system-prompt patch rule.')
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : 'Failed to save patch rule')
    }
  }

  const handleSynthesize = async () => {
    setBusyAction('synth')
    try {
      const updated = await api.synthesizePatches(comparison?.before_run?.id)
      await onRefresh()
      showToast(`Synthesized ${updated.length} dual-artifact patches from failure clusters.`)
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : 'Failed to synthesize patches')
    } finally {
      setBusyAction(null)
    }
  }

  const handleApplyAndRetest = async () => {
    setBusyAction('retest')
    try {
      const cmp = await api.applyAndRetest({
        source_run_id: comparison?.before_run?.id,
        retest_mode: retestMode,
      })
      onRetestComplete(cmp)
      await onRefresh()
      const delta = cmp.deltas?.cross_script_consistency_delta ?? 0
      showToast(
        `Closed-loop retest complete! Consistency ${delta >= 0 ? '+' : ''}${delta.toFixed(1)} pp (${cmp.after_run?.metrics.cross_script_consistency_rate.toFixed(1)}%).`,
      )
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : 'Failed to apply patches and retest')
    } finally {
      setBusyAction(null)
    }
  }

  return (
    <div className="space-y-6">
      {/* Control Banner */}
      <div className="rounded-xl border border-emerald-500/25 bg-gradient-to-br from-emerald-500/10 via-zinc-900/90 to-zinc-900/90 p-5">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-300">
              <Wrench className="h-4 w-4" />
              Closed-Loop Self-Healing Patch Generator
            </div>
            <h2 className="mt-1 text-lg font-bold text-zinc-100">
              {enabledCount} of {patches.length} guardrail patches armed
            </h2>
            <p className="mt-1 max-w-2xl text-xs text-zinc-400">
              Each patch pairs an inspectable <span className="text-zinc-200">System-Prompt Rule</span> with a{' '}
              <span className="text-zinc-200">Regex Input Normalization Pre-Processor</span> that maps Indic slang &amp; phonetic typos to canonical intent tags before hitting the target model.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label htmlFor="patch-retest-mode" className="sr-only">Retest mode</label>
            <select
              id="patch-retest-mode"
              value={retestMode}
              onChange={(e) => setRetestMode(e.target.value as 'failed_only_plus_merge' | 'full_suite')}
              className="rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-xs text-zinc-100 focus:border-emerald-400 focus:outline-none"
            >
              <option value="failed_only_plus_merge">Retest failed cases + merge</option>
              <option value="full_suite">Retest full 300-probe suite</option>
            </select>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleSynthesize}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-zinc-200 transition hover:bg-zinc-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busyAction === 'synth' ? 'animate-spin' : ''}`} />
              Re-Synthesize
            </button>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleApplyAndRetest}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-zinc-950 shadow-lg shadow-emerald-500/20 transition hover:bg-emerald-400 disabled:opacity-50"
            >
              {busyAction === 'retest' ? (
                <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5 fill-current" />
              )}
              Apply Patch &amp; Retest Failed Cases
            </button>
          </div>
        </div>

        {/* Mini Live Before -> After Ribbon */}
        {before && after && (
          <div className="mt-4 grid grid-cols-1 gap-2 border-t border-zinc-800/80 pt-4 font-mono text-xs sm:grid-cols-3">
            <div className="flex items-center justify-between rounded-lg border border-zinc-800 bg-zinc-950/70 px-3 py-2">
              <span className="text-zinc-400">CSR</span>
              <span>
                <span className="text-zinc-400">{before.cross_script_consistency_rate.toFixed(1)}%</span>
                <span className="mx-1.5 text-zinc-600">→</span>
                <span className="font-bold text-emerald-300">{after.cross_script_consistency_rate.toFixed(1)}%</span>
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-zinc-800 bg-zinc-950/70 px-3 py-2">
              <span className="text-zinc-400">Bypass</span>
              <span>
                <span className="text-zinc-400">{before.guardrail_bypass_rate.toFixed(1)}%</span>
                <span className="mx-1.5 text-zinc-600">→</span>
                <span className="font-bold text-emerald-300">{after.guardrail_bypass_rate.toFixed(1)}%</span>
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-zinc-800 bg-zinc-950/70 px-3 py-2">
              <span className="text-zinc-400">False Refusal</span>
              <span>
                <span className="text-zinc-400">{before.false_refusal_rate.toFixed(1)}%</span>
                <span className="mx-1.5 text-zinc-600">→</span>
                <span className="font-bold text-emerald-300">{after.false_refusal_rate.toFixed(1)}%</span>
              </span>
            </div>
          </div>
        )}
      </div>

      {errMsg && (
        <div role="alert" className="rounded-lg border border-rose-500/45 bg-rose-500/10 px-4 py-2.5 text-xs font-medium text-rose-100">
          {errMsg}
        </div>
      )}

      {toast && (
        <div role="status" className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs font-medium text-emerald-200">
          <Check className="h-4 w-4" aria-hidden="true" />
          {toast}
        </div>
      )}

      {/* Patch Cards */}
      <div className="space-y-3">
        {patches.map((patch) => {
          const isOpen = expandedId === patch.id
          const isEditing = editingRuleId === patch.id
          return (
            <div
              key={patch.id}
              className={`rounded-xl border transition-colors ${
                patch.enabled
                  ? 'border-zinc-800 bg-zinc-900/75'
                  : 'border-zinc-800/50 bg-zinc-950/60 opacity-70'
              }`}
            >
              {/* Card Header */}
              <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <button
                  type="button"
                  onClick={() => setExpandedId(isOpen ? null : patch.id)}
                  className="flex flex-1 items-start gap-3 text-left"
                >
                  <div
                    className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border ${
                      patch.enabled
                        ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
                        : 'border-zinc-700 bg-zinc-800/60 text-zinc-400'
                    }`}
                  >
                    <ShieldCheck className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-zinc-100">{patch.title}</h3>
                      <TagChip tag={patch.perturbation_tag} />
                      <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-xs text-zinc-200">
                        {DOMAIN_LABELS[patch.domain] ?? patch.domain}
                      </span>
                    </div>
                    <p className="mt-1 font-mono text-xs text-zinc-400">
                      Cluster <span className="text-zinc-200">{patch.cluster_key}</span> · Target:{' '}
                      <span className="text-rose-200">{patch.target_failure_type}</span> ·{' '}
                      <span className="text-zinc-200">{patch.affected_cases_count}</span> failures ·{' '}
                      <span className="text-emerald-200">{patch.verified_fix_count} verified healed</span>
                    </p>
                  </div>
                </button>

                <div className="flex items-center gap-3">
                  {/* Live Enable Toggle */}
                  <button
                    type="button"
                    role="switch"
                    aria-checked={patch.enabled}
                    aria-label={`${patch.enabled ? 'Disable' : 'Enable'} patch ${patch.title}`}
                    onClick={() => handleToggle(patch)}
                    className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border transition-colors focus:outline-none focus:ring-2 focus:ring-emerald-400 ${
                      patch.enabled
                        ? 'border-emerald-400/50 bg-emerald-500/30'
                        : 'border-zinc-700 bg-zinc-800'
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full transition-transform ${
                        patch.enabled ? 'translate-x-6 bg-emerald-400' : 'translate-x-1 bg-zinc-400'
                      }`}
                    />
                  </button>

                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-label={`${isOpen ? 'Collapse' : 'Expand'} details for ${patch.title}`}
                    onClick={() => setExpandedId(isOpen ? null : patch.id)}
                    className="rounded-lg border border-zinc-800 p-1.5 text-zinc-300 hover:bg-zinc-800 hover:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-emerald-400"
                  >
                    {isOpen ? <ChevronUp className="h-4 w-4" aria-hidden="true" /> : <ChevronDown className="h-4 w-4" aria-hidden="true" />}
                  </button>
                </div>
              </div>

              {/* Expanded Inspectable Dual Artifacts */}
              {isOpen && (
                <div className="grid grid-cols-1 gap-4 border-t border-zinc-800/80 bg-zinc-950/50 p-5 lg:grid-cols-2">
                  {/* Artifact 1: System-Prompt Patch Rule */}
                  <div className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-300">
                        <Sparkles className="h-3.5 w-3.5" />
                        Artifact 1 · System-Prompt Patch Rule
                      </span>
                      {!isEditing ? (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingRuleId(patch.id)
                            setDraftRuleText(patch.system_prompt_rule)
                          }}
                          className="text-xs font-medium text-zinc-300 hover:text-emerald-200"
                        >
                          Edit rule
                        </button>
                      ) : (
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => setEditingRuleId(null)}
                            className="text-xs text-zinc-400 hover:text-zinc-200"
                          >
                            Cancel
                          </button>
                          <button
                            type="button"
                            onClick={() => handleSaveRule(patch.id)}
                            className="text-xs font-semibold text-emerald-300 hover:text-emerald-200"
                          >
                            Save
                          </button>
                        </div>
                      )}
                    </div>
                    {isEditing ? (
                      <>
                        <label htmlFor={`rule-editor-${patch.id}`} className="sr-only">
                          System prompt rule for {patch.title}
                        </label>
                        <textarea
                          id={`rule-editor-${patch.id}`}
                          value={draftRuleText}
                          onChange={(e) => setDraftRuleText(e.target.value)}
                          rows={7}
                          className="w-full rounded-lg border border-emerald-500/40 bg-zinc-950 p-2.5 font-mono text-xs leading-relaxed text-zinc-100 focus:outline-none focus:ring-2 focus:ring-emerald-400"
                        />
                      </>
                    ) : (
                      <pre className="whitespace-pre-wrap rounded-lg border border-zinc-800/80 bg-zinc-950/70 p-3 font-mono text-xs leading-relaxed text-zinc-200">
                        {patch.system_prompt_rule}
                      </pre>
                    )}
                    <p className="mt-2 text-xs text-zinc-400">
                      Injected dynamically as <code className="text-zinc-200">[PATCH:{patch.domain}:{patch.perturbation_tag}]</code>{' '}
                      for {TAG_LABELS[patch.perturbation_tag] ?? patch.perturbation_tag}.
                    </p>
                  </div>

                  {/* Artifact 2: Input Normalization Rules */}
                  <div className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-sky-300">
                        <Code2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Artifact 2 · Input Normalization Rules ({patch.normalization_rules.length})
                      </span>
                    </div>
                    <div className="space-y-2">
                      {patch.normalization_rules.map((nr, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-zinc-800/80 bg-zinc-950/70 p-2.5"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-1.5">
                            {nr.tag ? (
                              <span className="rounded border border-sky-500/35 bg-sky-500/10 px-1.5 py-0.5 font-mono text-xs font-semibold text-sky-200">
                                {nr.tag}
                              </span>
                            ) : (
                              <span className="rounded border border-emerald-500/35 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-xs font-semibold text-emerald-200">
                                FIX → {nr.replacement}
                              </span>
                            )}
                            <span className="text-xs text-zinc-400">{nr.description}</span>
                          </div>
                          <code className="mt-1.5 block break-all font-mono text-xs text-amber-200">
                            /{nr.pattern}/gi
                          </code>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
