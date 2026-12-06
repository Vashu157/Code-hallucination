"""
llm_quality.py — is a model good enough to run the LLM detectors?

Runs Algorithm 3 on N gold samples, then runs the model's own test cases against the benchmark's
REFERENCE solution. A test the reference fails has a wrong expected value (or an invented
precondition). This judges the model only; no detector ever sees the reference.

Pass mark (agreed before running): >= 80% of tests correct and nearly all replies parse.
Cache is shared with the real run, so the Algorithm 3 calls made here are not repeated later.

Usage:  python llm_quality.py --provider ollama --model qwen2.5-coder:7b [--n 20] [--baselines 3]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="ollama")
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--baselines", type=int, default=3, help="samples to time SelfCheck and SAC3 on")
    args = ap.parse_args()
    os.environ["LLM_PROVIDER"] = args.provider
    os.environ["LLM_MODEL"] = args.model
    os.environ.setdefault("LLM_RPM", "100000")

    from evalplus.data import get_human_eval_plus, get_mbpp_plus

    import detect_study as ds
    import llm_client
    import run_study as rs

    samples, gold = rs.load_samples(), rs.load_gold()
    refs = {**get_human_eval_plus(), **get_mbpp_plus()}
    uids = list(gold)[:: max(1, len(gold) // args.n)][: args.n]  # spread across the gold set
    rows = []
    for i, u in enumerate(uids, 1):
        s, t0 = samples[u], time.time()
        try:
            r = ds.detect_dyn_llm(s)
        except Exception as e:  # unparseable reply, timeout, ...
            rows.append({"uid": u, "error": f"{type(e).__name__}: {str(e)[:120]}"})
            print(f"{i:2d}/{len(uids)} ERROR {rows[-1]['error']}", flush=True)
            continue
        secs = time.time() - t0
        tests = r["evidence"].get("tests", [])
        ref = refs[s["task_id"].replace("EvalPlus/", "")]
        run = ds.run_tests(ref["prompt"] + ref["canonical_solution"], tests) if tests else {"results": []}
        judged = [x for x in run["results"] if x["status"] != "bad_test"]
        ok = sum(x["status"] == "pass" for x in judged)
        rows.append({"uid": u, "n_tests": len(tests), "judged": len(judged), "correct": ok, "secs": round(secs, 1),
                     "flag": r["flag"], "gold_halluc": gold[u]["gold_is_hallucinated"]})
        print(f"{i:2d}/{len(uids)} tests={len(tests):2d} correct={ok:2d}/{len(judged):2d} flag={r['flag']!s:5s} "
              f"gold={gold[u]['gold_is_hallucinated']!s:5s} {secs:.0f}s", flush=True)

    good = [r for r in rows if "error" not in r]
    judged = sum(r["judged"] for r in good)
    summary = {
        "model": f"{args.provider}:{args.model}", "samples": len(rows), "parsed": len(good),
        "with_10_tests": sum(r["n_tests"] >= 10 for r in good),
        "tests_judged": judged, "tests_correct": sum(r["correct"] for r in good),
        "correct_rate": sum(r["correct"] for r in good) / judged if judged else 0.0,
        "flag_matches_gold": sum(r["flag"] == r["gold_halluc"] for r in good),
        "mean_secs_dyn_llm": sum(r["secs"] for r in good) / len(good) if good else 0.0,
    }
    for name in ("selfcheck", "sac3"):
        times = []
        for u in uids[: args.baselines]:
            t0 = time.time()
            try:
                res = ds.DETECTORS[name](samples[u])
                times.append(time.time() - t0)
                print(f"{name}: flag={res['flag']} gold={gold[u]['gold_is_hallucinated']} {times[-1]:.0f}s", flush=True)
            except Exception as e:
                print(f"{name}: ERROR {type(e).__name__}: {str(e)[:120]}", flush=True)
        summary[f"mean_secs_{name}"] = sum(times) / len(times) if times else None
        summary[f"{name}_parsed"] = f"{len(times)}/{args.baselines}"

    per_sample = sum(summary.get(f"mean_secs_{d}") or 0 for d in ("dyn_llm", "selfcheck", "sac3"))
    summary["est_hours_gold_150"] = round(per_sample * 150 / 3600, 1)
    summary["llm_stats"] = llm_client.STATS
    out = ROOT / "results" / "study" / f"quality_{re.sub(r'[^A-Za-z0-9.-]+', '-', args.model)}.json"
    out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
