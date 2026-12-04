"""
fetch_multi_model_benchmarks.py - Multi-Model EvalPlus Fetcher & Evaluator Runner
==================================================================================
1. Downloads pre-generated AI solutions from official EvalPlus GitHub releases:
   - HumanEval: ChatGPT, StarCoder, CodeLlama-7B
   - MBPP: GPT-3.5-Turbo, DeepSeek-Coder-6.7B, StarCoder
2. Executes the official EvalPlus sandbox tests (base + plus oracle suites)
   to empirically determine genuine pass/fail ground truth.
3. Exports clean, uniform DatasetRecord JSON files with visible/held-out test separation.
"""

import multiprocessing
import os
import sys
import time
from typing import Dict, List, Any

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from evalplus_fetcher import apply_windows_patches, fetch_and_evaluate_evalplus, load_dataset_records_from_file

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

BENCHMARK_TARGETS = [
    # HumanEval+ Models (v0.1.0 releases)
    {"dataset": "humaneval", "model": "chatgpt", "limit": None},
    {"dataset": "humaneval", "model": "starcoder", "limit": None},
    {"dataset": "humaneval", "model": "code-llama-7b", "limit": None},
    # MBPP+ Models (v0.2.0 releases)
    {"dataset": "mbpp", "model": "gpt-3.5-turbo", "limit": None},
    {"dataset": "mbpp", "model": "deepseek-coder", "limit": None},
    {"dataset": "mbpp", "model": "starcoder", "limit": None},
]


def run_multi_model_pipeline(targets: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    targets = targets or BENCHMARK_TARGETS
    apply_windows_patches()

    summary_rows = []
    print("=" * 75)
    print("STARTING MULTI-MODEL EVALPLUS DOWNLOAD & ORACLE EVALUATION PIPELINE")
    print("=" * 75)

    for i, target in enumerate(targets, 1):
        ds = target["dataset"]
        model = target["model"]
        limit = target.get("limit")

        out_dir = os.path.join(PROJECT_ROOT, "data", "evalplus")
        os.makedirs(out_dir, exist_ok=True)
        out_file = os.path.join(out_dir, f"{ds}_{model}_records.json")

        print(f"\n[{i}/{len(targets)}] Processing {ds.upper()}+ | Model: {model} (limit: {limit or 'FULL'})...")
        t0 = time.time()

        try:
            expected_tasks = 164 if "humaneval" in ds.lower() else 378
            records = None
            if limit is None and os.path.exists(out_file) and os.path.getsize(out_file) > 1000:
                try:
                    existing = load_dataset_records_from_file(out_file)
                    if len(existing) >= expected_tasks:
                        print(f"    [Cache] Found complete evaluation ({len(existing)} records) at {out_file}. Loaded from disk.")
                        records = existing
                        elapsed = 0.0
                except Exception:
                    records = None

            if records is None:
                records = fetch_and_evaluate_evalplus(
                    dataset=ds,
                    model=model,
                    limit=limit,
                    save_path=out_file,
                    test_condition="zero",  # Condition A default (0 visible tests in tests, prompt doctests in metadata)
                    base_only=False,       # Full base + plus ground truth
                    parallel=4,
                    verbose=True
                )
                elapsed = time.time() - t0

            clean_count = sum(1 for r in records if not r.is_hallucinated)
            hallu_count = sum(1 for r in records if r.is_hallucinated)
            lfh_count = sum(
                1 for r in records if any(lbl.get("type_code") == "LFH" for lbl in r.ground_truth_labels)
            )
            ldh_count = sum(
                1 for r in records if any(lbl.get("type_code") == "LDH" for lbl in r.ground_truth_labels)
            )

            pass_rate = (clean_count / len(records) * 100) if records else 0.0

            summary_rows.append({
                "dataset": ds.upper(),
                "model": model,
                "total": len(records),
                "clean": clean_count,
                "hallucinated": hallu_count,
                "lfh": lfh_count,
                "ldh": ldh_count,
                "pass_rate": round(pass_rate, 1),
                "time_sec": round(elapsed, 1),
                "saved_to": os.path.relpath(out_file, PROJECT_ROOT)
            })

        except Exception as e:
            print(f"[ERROR] Failed evaluating {ds}/{model}: {e}")
            import traceback
            traceback.print_exc()

    # Print consolidated summary table
    print("\n" + "=" * 88)
    print("MULTI-MODEL EVALPLUS BENCHMARK DATASET SUMMARY")
    print("=" * 88)
    header = f"{'Dataset':<12} {'Model':<18} {'Total':<7} {'Clean':<7} {'Hallu':<7} {'LFH':<6} {'LDH':<6} {'Pass %':<8} {'Time (s)':<8}"
    print(header)
    print("-" * 88)
    for r in summary_rows:
        row = (
            f"{r['dataset']:<12} "
            f"{r['model']:<18} "
            f"{r['total']:<7} "
            f"{r['clean']:<7} "
            f"{r['hallucinated']:<7} "
            f"{r['lfh']:<6} "
            f"{r['ldh']:<6} "
            f"{r['pass_rate']:<7}% "
            f"{r['time_sec']:<8}"
        )
        print(row)
    print("=" * 88)

    return summary_rows


if __name__ == "__main__":
    multiprocessing.freeze_support()
    run_multi_model_pipeline()
