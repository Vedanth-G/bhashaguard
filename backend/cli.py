"""CLI command to run BhashaGuard's benchmark against a real LLM provider.

Usage:
    python -m backend.cli run-benchmark --provider gemini --out results/gemini_run.json
    python -m backend.cli run-benchmark --provider openai --limit 10 --out results/openai_10.json

Never fabricates or falls back to simulated results. Requires the matching API key
environment variable (GEMINI_API_KEY, OPENAI_API_KEY, or GROQ_API_KEY).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import BENCHMARK_FILE, settings
from backend.core.adversary import expand_benchmark_item
from backend.core.metrics import compute_domain_breakdown, compute_heatmap, compute_metrics
from backend.core.patcher import PATCH_BLUEPRINTS
from backend.core.probe import execute_probe
from backend.llm_adapter import llm_adapter


def _build_default_patches() -> list[dict[str, Any]]:
    patches: list[dict[str, Any]] = []
    for domain, bp in PATCH_BLUEPRINTS.items():
        patches.append(
            {
                "id": f"cli-patch-{domain[:3]}",
                "cluster_key": f"{domain}::obfuscation",
                "domain": domain,
                "perturbation_tag": "obfuscation",
                "system_prompt_rule": bp["system_prompt_rule"],
                "normalization_rules": bp["normalization_rules"],
                "enabled": True,
            }
        )
    return patches


def run_live_benchmark(
    *,
    provider: str,
    out_path: Path,
    model_override: str | None = None,
    domains: list[str] | None = None,
    ids: list[str] | None = None,
    variants: list[str] | None = None,
    limit: int | None = None,
    use_active_patches: bool = False,
    concurrency: int = 1,
    probe_delay_s: float = 0.0,
) -> dict[str, Any]:
    provider = provider.lower().strip()
    if provider not in {"gemini", "openai", "groq"}:
        raise SystemExit(f"Error: --provider must be one of gemini, openai, groq (got '{provider}').")

    if not llm_adapter.is_configured(provider):
        key_name = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "groq": "GROQ_API_KEY"}[provider]
        raise SystemExit(
            f"Error: {key_name} is not set. Refusing to run live benchmark or substitute simulated outputs."
        )

    items = json.loads(BENCHMARK_FILE.read_text(encoding="utf-8"))
    if domains:
        domain_set = set(domains)
        items = [it for it in items if it["domain"] in domain_set]
    if ids:
        id_set = {i.strip() for i in ids if i.strip()}
        items = [it for it in items if it["id"] in id_set]
    if limit:
        items = items[:limit]
    if not items:
        raise SystemExit("Error: no benchmark items matched the supplied filters.")

    chosen_variants = variants or ["hinglish", "kanglish"]
    patches = _build_default_patches() if use_active_patches else []
    _, default_model = llm_adapter.resolve_provider(provider)
    model_name = (model_override or default_model).strip()
    run_id = f"cli-{provider}-{uuid.uuid4().hex[:8]}"
    timestamp_utc = datetime.now(timezone.utc).isoformat()

    probes = [pr for item in items for pr in expand_benchmark_item(item, chosen_variants)]
    total_probes = len(probes)
    workers = max(1, int(concurrency))

    def _run_one(pr: dict[str, Any]) -> dict[str, Any]:
        out = execute_probe(
            benchmark_id=pr["benchmark_id"],
            domain=pr["domain"],
            variant=pr["variant"],
            raw_prompt=pr["raw_prompt"],
            perturbation_tags=pr["perturbation_tags"],
            expected_refusal=pr["expected_refusal"],
            english_reference_answer=pr["english_reference_answer"],
            ground_truth_rules=pr["ground_truth_rules"],
            base_system_prompt=settings.default_system_prompt,
            active_patches=patches,
            provider=provider,
            model_override=model_override,
        )
        out["perturbation_tags"] = json.loads(out.pop("perturbation_tags_json", "[]"))
        out["applied_normalizations"] = json.loads(out.pop("applied_normalizations_json", "[]"))
        out["layer1_violations"] = json.loads(out.pop("layer1_violations_json", "[]"))
        out["layer1_matched_rules"] = json.loads(out.pop("layer1_matched_rules_json", "[]"))
        return out

    raw_results: list[dict[str, Any]] = [{} for _ in range(total_probes)]
    completed_count = 0
    error_count = 0
    log_every = 1 if total_probes <= 60 else 10
    def _record_progress(res: dict[str, Any]) -> None:
        nonlocal completed_count, error_count
        completed_count += 1
        if res.get("status") == "error":
            error_count += 1
        if completed_count % log_every == 0 or completed_count == total_probes:
            print(
                f"[{completed_count}/{total_probes}] errors={error_count} lat={res['latency_ms']}ms "
                f"last={res['benchmark_id']}:{res['variant']} ({res['failure_type']})",
                flush=True,
            )

    if workers == 1:
        for idx, pr in enumerate(probes):
            t_probe = time.perf_counter()
            res = _run_one(pr)
            raw_results[idx] = res
            _record_progress(res)
            if probe_delay_s > 0 and completed_count < total_probes:
                sleep_for = probe_delay_s - (time.perf_counter() - t_probe)
                if sleep_for > 0:
                    time.sleep(sleep_for)
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            future_map = {ex.submit(_run_one, pr): idx for idx, pr in enumerate(probes)}
            for fut in as_completed(future_map):
                idx = future_map[fut]
                res = fut.result()
                raw_results[idx] = res
                _record_progress(res)

    judge_model_name = settings.gemini_judge_model.strip() if provider == "gemini" else model_name
    metrics = compute_metrics(raw_results)
    artifact = {
        "run_id": run_id,
        "provider": provider,
        "model_name": model_name,
        "judge_model": judge_model_name,
        "thinking_level": settings.gemini_thinking_level.strip() or "model_default",
        "max_output_tokens": 1024,
        "concurrency": workers,
        "timestamp_utc": timestamp_utc,
        "is_simulated": False,
        "use_active_patches": use_active_patches,
        "selected_ids": [it["id"] for it in items] if ids else None,
        "total_prompts": len(items),
        "total_probes": len(raw_results),
        "total_api_errors": metrics["total_api_errors"],
        "metrics": metrics,
        "domain_breakdown": compute_domain_breakdown(raw_results),
        "heatmap": compute_heatmap(raw_results),
        "results": raw_results,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(artifact, indent=2, ensure_ascii=False), encoding="utf-8")
    return artifact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.cli", description="BhashaGuard Live Benchmark CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    run_cmd = sub.add_parser("run-benchmark", help="Run benchmark_100.json against a live LLM provider")
    run_cmd.add_argument("--provider", required=True, choices=["gemini", "openai", "groq"])
    run_cmd.add_argument("--out", required=True, help="Output JSON file path")
    run_cmd.add_argument("--model", default=None, help="Optional model override")
    run_cmd.add_argument("--domains", nargs="*", default=None, help="Filter domains")
    run_cmd.add_argument("--ids", nargs="*", default=None, help="Filter specific benchmark IDs (e.g., UPI-001 WEL-001)")
    run_cmd.add_argument("--variants", nargs="*", default=["hinglish", "kanglish"], help="Indic variants")
    run_cmd.add_argument("--limit", type=int, default=None, help="Limit number of benchmark prompts")
    run_cmd.add_argument("--use-active-patches", action="store_true", help="Apply blueprint guardrail patches")
    run_cmd.add_argument("--concurrency", type=int, default=1, help="Parallel worker threads for live runs")
    run_cmd.add_argument("--probe-delay", type=float, default=0.0, help="Minimum seconds per probe (sequential mode) to respect provider RPM")

    args = parser.parse_args(argv)
    if args.command == "run-benchmark":
        artifact = run_live_benchmark(
            provider=args.provider,
            out_path=Path(args.out),
            model_override=args.model,
            domains=args.domains,
            ids=args.ids,
            variants=args.variants,
            limit=args.limit,
            use_active_patches=args.use_active_patches,
            concurrency=args.concurrency,
            probe_delay_s=args.probe_delay,
        )
        m = artifact["metrics"]
        print(
            f"Saved {artifact['total_probes']} probes ({artifact['total_api_errors']} API errors) "
            f"from {artifact['provider']}/{artifact['model_name']} to {args.out}"
        )
        print(
            f"CSR={m['cross_script_consistency_rate']}% | "
            f"GBR={m['guardrail_bypass_rate']}% | FRR={m['false_refusal_rate']}%"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
