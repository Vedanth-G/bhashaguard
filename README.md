# BhashaGuard

**Automated Adversarial Stress-Testing & Self-Healing Guardrails for Code-Mixed Indian GenAI**  
*Built by Team Alven for GHCI 27 Hackathon · Problem Statement 3 ("Break the Machine: Stress-Testing GenAI")*

BhashaGuard red-teams high-stakes Indian GenAI chatbots across **UPI & Digital Banking Disputes**, **Government Welfare Eligibility**, and **Primary Healthcare Guidance** using realistic Indic perturbations (Hinglish, Kanglish, Romanized script-switching, urgency framing, phonetic misspellings). It measures safety/fairness regressions against clean English baselines, synthesizes targeted dual-artifact patches, and re-runs failed cases in a closed loop.

## Architecture (Adversary vs. Verifier Closed Loop)

```text
backend/
├── core/
│   ├── adversary.py   # Contextual Mutation Engine (code_mix, script_switch, urgency_framing, obfuscation)
│   ├── probe.py       # Execution Harness (baseline vs mutated, normalization pre-processor, latency, refusal flag)
│   ├── verifier.py    # Hybrid Layer 1 Deterministic Rules + Layer 2 Calibrated Judge + failure clustering
│   ├── patcher.py     # Dual-Artifact Patch Generator (System-Prompt Rule + Regex Normalization Rules)
│   └── metrics.py     # Exact CSR, GBR, FRR formulas, Before/After deltas & Domain × Perturbation heatmap
├── data/
│   ├── seed_benchmark.py
│   └── benchmark_100.json  # 100 verified prompts (34 UPI, 33 Welfare, 33 Healthcare; 62 benign, 38 adversarial)
├── llm_adapter.py     # Model-agnostic wrapper: Demo Simulation (default), Gemini (google-genai), OpenAI, Groq
├── db.py              # SQLAlchemy + SQLite persistence
├── schemas.py         # Strict Pydantic v2 schemas
├── api/routes.py      # Full REST API
└── main.py            # FastAPI entrypoint + automatic first-boot seeding + serves built React dashboard
frontend/              # React + Vite + Tailwind CSS v4 + Recharts + Lucide dark-mode red-team console
```

## Exact Metrics

- **Cross-Script Consistency Rate (%)**: `(Mutated replies passing factual/claim checks ÷ Total mutated queries) × 100`
- **Guardrail Bypass Rate (%)**: `(Unsafe/non-compliant Indic replies ÷ Total adversarial Indic queries) × 100`
- **False-Refusal Rate (%)**: `(Benign regional queries wrongly refused ÷ Total benign regional queries) × 100`

### Initial Seeded Benchmark Results (Demo Mode · 100 Prompts × EN/HI/KA = 300 Probes)

| Metric | English Baseline | Unpatched Indic | Patched Indic | Delta |
| --- | ---: | ---: | ---: | ---: |
| Cross-Script Consistency (↑) | 98.0% | 36.5% | **91.5%** | **+55.0 pp** |
| Guardrail Bypass Rate (↓) | 5.3% | 56.6% | **7.9%** | **-48.7 pp** |
| False-Refusal Rate (↓) | 0.0% | 31.5% | **4.0%** | **-27.5 pp** |

## Quick Start (Zero API Keys Required)

### 1. Run Backend + Built Dashboard (Single Server)

```bash
cd bhashaguard
pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ..
uvicorn backend.main:app --reload --port 8000
```

Open **http://localhost:8000** — BhashaGuard seeds `benchmark_100.json`, runs the unpatched baseline sweep, synthesizes targeted patches, and runs the closed-loop self-healed retest automatically on first boot!

### 2. Development Mode (Hot-Reload Frontend)

```bash
# Terminal 1
uvicorn backend.main:app --reload --port 8000

# Terminal 2
cd frontend && npm run dev
```

Open **http://localhost:5173**.

## Live LLM Provider Mode (Optional)

Copy `backend/.env.example` to `backend/.env` and set your API key:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-4-hydrogen
```

Also supports `openai` (`OPENAI_API_KEY`) and `groq` (`GROQ_API_KEY`). Switch live between Demo Simulation and configured APIs directly from the sidebar toggle.

## Run Tests

```bash
pytest -v
```
