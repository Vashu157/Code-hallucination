"""
reverify_oracle.py — re-execute every record of the 1,626-sample EvalPlus pool
against the FULL base+plus input set with per-input time limits.

Why: the original labelling ran EvalPlus' sandbox on Windows, where its signal-based
time limits are patched out and process-spawn overhead can blow the tight per-task
budget. Audit case #141 (Mbpp/453) was labelled `timeout` yet matches the reference on
all 108 inputs in 0.07 s. This script recomputes base/plus status from scratch and
records runtime evidence (first failing input, exception type/line/traceback) that the
taxonomy classifier can use.

Per-input limit = max(MIN_LIMIT, FACTOR * reference_time). Defaults (2 s, 20x) are far
more generous than EvalPlus' (1 s, 4x), so a remaining `timeout` is a real slowness /
non-termination signal rather than harness overhead. A per-sample budget
max(30 s, 10 x total reference time + 10 s) additionally catches programs that are
slow on every one of ~1,000 inputs without ever hitting the per-input limit.

Output: gold/oracle_reverified.json  (one entry per pool record, keyed by uid)
Usage:  python reverify_oracle.py [--workers 6] [--limit N]
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import pickle
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).parent
RUNNER = ROOT / "oracle_runner.py"
OUT = ROOT / "gold" / "oracle_reverified.json"
MIN_LIMIT, FACTOR = 2.0, 20.0          # per input
TOTAL_MIN, TOTAL_FACTOR = 30.0, 10.0    # per sample: max(30 s, 10 x reference total + 10 s)


def record_uid(rec: dict) -> str:
    return f"{rec['metadata']['model']}::{rec['task_id']}"


def load_pool():
    recs = []
    for f in sorted(glob.glob(str(ROOT / "data" / "evalplus" / "*_records.json"))):
        recs.extend(json.load(open(f, encoding="utf-8")))
    return recs


def load_groundtruth():
    """Expected outputs + reference timings from the canonical solutions (trusted)."""
    from evalplus.data import get_human_eval_plus, get_human_eval_plus_hash, get_mbpp_plus, get_mbpp_plus_hash
    from evalplus.evaluate import MBPP_OUTPUT_NOT_NONE_TASKS, get_groundtruth

    he, mb = get_human_eval_plus(), get_mbpp_plus()
    gt_he = get_groundtruth(he, get_human_eval_plus_hash(), [])
    gt_mb = get_groundtruth(mb, get_mbpp_plus_hash(), MBPP_OUTPUT_NOT_NONE_TASKS)
    return {"humaneval": (he, gt_he), "mbpp": (mb, gt_mb)}


def run_one(rec, gts):
    ds = "mbpp" if "MBPP" in rec["dataset"] else "humaneval"
    probs, gt = gts[ds]
    tid = rec["task_id"].replace("EvalPlus/", "")
    p, o = probs[tid], gt[tid]
    entry = p["entry_point"]
    code = rec["code"]
    inputs = list(p["base_input"]) + list(p["plus_input"])
    expected = list(o["base"]) + list(o["plus"])
    times = list(o["base_time"]) + list(o["plus_time"])
    limits = [max(MIN_LIMIT, FACTOR * t) for t in times]
    n_base = len(p["base_input"])
    total_limit = max(TOTAL_MIN, TOTAL_FACTOR * sum(times) + 10.0)
    job = dict(code=code, entry_point=entry, dataset=ds, inputs=inputs, expected=expected, limits=limits,
               atol=p["atol"], total_limit=total_limit)
    t0 = time.time()
    try:
        cp = subprocess.run(
            [sys.executable, str(RUNNER)],
            input=pickle.dumps(job),
            capture_output=True,
            timeout=60 + total_limit + max(limits),
            cwd=os.environ.get("TEMP", None),
        )
        lines = cp.stdout.decode("utf-8", "replace").splitlines()
    except subprocess.TimeoutExpired as e:
        lines = (e.stdout or b"").decode("utf-8", "replace").splitlines() + ['{"i": -2, "ok": false, "status": "harness_timeout"}']
    events = []
    for ln in lines:
        try:
            events.append(json.loads(ln))
        except json.JSONDecodeError:
            pass
    per = [e for e in events if "i" in e]
    load_err = next((e for e in per if e["i"] < 0), None)
    by_i = {e["i"]: e for e in per if e["i"] >= 0}

    def status(lo, hi):
        if load_err:
            return "fail"
        if hi == lo:
            return "pass"
        res = [by_i.get(i) for i in range(lo, hi)]
        if any(r and r["status"] == "timeout" for r in res):
            return "timeout"
        if any(r is None for r in res):  # aborted before reaching these (earlier timeout)
            return "timeout"
        return "pass" if all(r["ok"] for r in res) else "fail"

    base, plus = status(0, n_base), status(n_base, len(inputs))
    first_bad = load_err or next((by_i[i] for i in sorted(by_i) if not by_i[i]["ok"]), None)
    n_pass = sum(1 for e in by_i.values() if e["ok"])
    return {
        "uid": record_uid(rec),
        "task_id": rec["task_id"],
        "model": rec["metadata"]["model"],
        "entry_point": entry,
        "base_status": base,
        "plus_status": plus,
        "is_hallucinated": not (base == "pass" and plus == "pass"),
        "n_inputs": len(inputs),
        "n_base": n_base,
        "n_passed": n_pass,
        "first_failure": first_bad,
        "orig_base_status": rec["metadata"]["base_status"],
        "orig_plus_status": rec["metadata"]["plus_status"],
        "orig_is_hallucinated": bool(rec["is_hallucinated"]),
        "wall_s": round(time.time() - t0, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    pool = load_pool()
    if args.limit:
        pool = pool[: args.limit]
    gts = load_groundtruth()
    done = {}
    if OUT.exists():
        done = {r["uid"]: r for r in json.load(open(OUT, encoding="utf-8"))}
    todo = [r for r in pool if record_uid(r) not in done]
    print(f"pool={len(pool)} already={len(done)} todo={len(todo)}", flush=True)
    OUT.parent.mkdir(exist_ok=True)
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(run_one, r, gts): r for r in todo}
        for k, f in enumerate(as_completed(futs), 1):
            r = f.result()
            done[r["uid"]] = r
            if k % 10 == 0 or k == len(todo):
                json.dump(list(done.values()), open(OUT, "w", encoding="utf-8"), indent=1, default=repr)
                print(f"  {k}/{len(todo)}", flush=True)
    rows = list(done.values())
    flips = [r for r in rows if r["is_hallucinated"] != r["orig_is_hallucinated"]]
    print(f"label flips vs original: {len(flips)} / {len(rows)}")
    from collections import Counter

    print("orig->new:", Counter((r["orig_is_hallucinated"], r["is_hallucinated"]) for r in flips))
    print("new status combos:", Counter((r["base_status"], r["plus_status"]) for r in rows).most_common())


if __name__ == "__main__":
    main()
