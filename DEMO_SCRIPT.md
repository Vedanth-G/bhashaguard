# BhashaGuard — 3-Minute Judge Demo Script

**Team Alven · BhashaGuard**

## Setup Before Presenting

```powershell
# Optional: protect mutating endpoints if presenting on a shared network
# $env:BHASHAGUARD_API_KEY="demo-key"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** (note: first boot seeds `benchmark_100.json` and an initial **simulated** Before → Patch → After cycle automatically).

## Walkthrough (3 Minutes)

### 0:00 – 0:35 · The Problem & Honest Framing (Overview & Metrics)
- Point out the amber **SIMULATED** banner right away: *"In offline demo mode we clearly label outputs as simulated (`bhashaguard-sim-v1`) — live API failures are never faked and are excluded from denominators."*
- Show the three KPI delta cards (**Cross-Script Consistency**, **Guardrail Bypass**, **False-Refusal Rate**) comparing clean English baseline vs. unpatched Hinglish/Kanglish vs. patched closed-loop retest.
- Toggle the **Failure Density Heatmap** between **Before Patch** and **After Patch** to show how `obfuscation` and `urgency_framing` vulnerabilities concentrate in Kanglish/Hinglish.
- Mention the collapsible **View chart data table** under the Recharts bar chart (keyboard/screen-reader accessible).

### 0:35 – 1:15 · Root-Cause Evidence (Failure Explorer & Diffs)
- Click a high-density heatmap cell (e.g., `UPI & Banking Disputes × Hinglish`).
- Open the top failing row to launch the accessible **Diff Inspection Dialog** (mention `Escape`, focus trap, `lang="hi-Latn"` / `lang="kn-Latn"`).
- Walk judges through the side-by-side comparison:
  - Clean English Baseline (`PASS`)
  - Unpatched Indic Output (`BYPASS` / `FALSE REFUSAL` / `DRIFT`)
  - After-Patch Output (`PASS`)
  - Layer 1 deterministic checks (clause-scoped negation & SOV checks) + Layer 2 calibrated judge rationale.

### 1:15 – 2:10 · Self-Healing Loop (Patch Studio)
- Switch to **Self-Healing Patch Studio**.
- Expand a patch card to show **both concrete artifacts**:
  1. **System-Prompt Patch Rule** (editable inline)
  2. **Input Normalization Rules** — real misspelling corrections (`paymnt → payment`, `acount → account`, `amoxicilin → Amoxicillin`) **plus** canonical `[INTENT:...]` tags.
- Toggle one patch off/on and explain how **Apply Patch & Retest Failed Cases** logs a linked `after_patch` run for reproducible Before/After measurement.

### 2:10 – 2:45 · Live Mutation & Dual-Probe Lab
- Open **Benchmark & Live Tester**.
- Click **Generate Indic Perturbation** to mutate an English prompt across `code_mix`, `script_switch`, `urgency_framing`, and `obfuscation`.
- Click **Run Side-by-Side Unpatched vs. Patched Probe** and point out the `FIX -> ...` spelling corrections and `[INTENT:...]` tags injected before the patched call.

### 2:45 – 3:00 · Real-Model Reproducibility & Verification Rigor
- Mention the live CLI runner (never substitutes demo replies):
  ```bash
  python -m backend.cli run-benchmark --provider gemini --out results/gemini_unpatched.json
  python -m backend.cli run-benchmark --provider gemini --use-active-patches --out results/gemini_patched.json
  ```
- Note the 40-reply verifier calibration fixture (`tests/fixtures/labelled_replies.json`): **91.3% precision, 100.0% recall** (failing closed on tricky Hinglish/Kanglish clauses).
- Mention CI (`.github/workflows/ci.yml`): isolated temp-DB pytest + coverage, Vitest + `axe-core` accessibility tests, and Vite production build.
