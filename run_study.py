"""
run_study.py — run detectors, cache raw outputs, compose systems, compute metrics.

  python run_study.py run  --detectors static,dyn_visible,dyn_mut --set pool --workers 6
  python run_study.py run  --detectors dyn_llm --set gold                 # LLM, rate-limited, cached
  python run_study.py report

Evaluation sets
  gold : 150 audit items, adjudicated 9-class labels (gold/gold_labels_150.json)
  pool : all 1,626 EvalPlus records, binary labels from the re-verified oracle

Raw detector outputs live in results/study/raw/<detector>__<set>.jsonl (one line per uid),
so every number in the report can be recomputed without re-executing anything.
"""

from __future__ import annotations

import argparse
import glob
import json
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Dict, List

ROOT = Path(__file__).parent
RAW = ROOT / "results" / "study" / "raw"
OUT = ROOT / "results" / "study"
TYPES = ["DCH", "SAH", "IH", "ESH", "PCH", "CBH", "LDH", "LFH"]


# ---------------------------------------------------------------- data
def load_samples() -> Dict[str, dict]:
    oracle = {r["uid"]: r for r in json.load(open(ROOT / "gold" / "oracle_reverified.json", encoding="utf-8"))}
    out = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "evalplus" / "*_records.json"))):
        for r in json.load(open(f, encoding="utf-8")):
            uid = f"{r['metadata']['model']}::{r['task_id']}"
            o = oracle.get(uid)
            out[uid] = {
                "uid": uid, "task_id": r["task_id"], "dataset": r["dataset"], "model": r["metadata"]["model"],
                "prompt": r["prompt"], "code": r["code"], "entry_point": r["metadata"]["entry_point"],
                "visible_tests": r["metadata"].get("visible_tests", []),
                "label_bin": o["is_hallucinated"] if o else None,
                # base-tests-only label: what a 3-assert MBPP / HumanEval-base oracle would say
                "label_base": (o["base_status"] != "pass") if o else None,
                "orig_label_bin": bool(r["is_hallucinated"]),
            }
    return out


def load_gold() -> Dict[str, dict]:
    rows = json.load(open(ROOT / "gold" / "gold_labels_150.json", encoding="utf-8"))
    return {r["uid"]: r for r in rows}


def eval_set(name: str, samples, gold) -> List[str]:
    if name == "gold":
        return [u for u in gold if u in samples]
    if name == "pool":
        return [u for u, s in samples.items() if s["label_bin"] is not None]
    if name == "all":
        return list(samples)
    if name == "heldout400":
        return heldout_uids(samples, gold)
    raise ValueError(name)


HELDOUT_PATH = ROOT / "gold" / "heldout400.json"


def heldout_uids(samples, gold, n: int = 400, seed: int = 42) -> List[str]:
    """400 non-gold pool items, drawn once with a fixed seed, stratified by (benchmark, source model)
    in proportion to the pool, then frozen to gold/heldout400.json so the set never changes."""
    if HELDOUT_PATH.exists():
        return json.load(open(HELDOUT_PATH, encoding="utf-8"))["uids"]
    cand = sorted(u for u, s in samples.items() if u not in gold and s["label_bin"] is not None)
    strata: Dict[tuple, List[str]] = {}
    for u in cand:
        strata.setdefault((samples[u]["dataset"], samples[u]["model"]), []).append(u)
    rng = random.Random(seed)
    quotas = {k: n * len(v) / len(cand) for k, v in strata.items()}
    take = {k: int(q) for k, q in quotas.items()}
    for k in sorted(quotas, key=lambda k: quotas[k] - take[k], reverse=True)[: n - sum(take.values())]:
        take[k] += 1  # largest remainders
    picked = []
    for k in sorted(strata):
        picked += rng.sample(strata[k], take[k])
    HELDOUT_PATH.write_text(json.dumps({"seed": seed, "n": n, "strata": {f"{a}|{b}": c for (a, b), c in take.items()},
                                        "uids": picked}, indent=1), encoding="utf-8")
    return picked


# ---------------------------------------------------------------- raw runs
LLM_DETS = ("dyn_llm", "selfcheck", "sac3")


def model_slug() -> str:
    import llm_client

    return re.sub(r"[^A-Za-z0-9.-]+", "-", llm_client.DEFAULT_MODEL)


def raw_path(det: str, set_name: str) -> Path:
    # LLM outputs are kept per model so two models never mix in one file
    base = OUT / f"raw_{model_slug()}" if det in LLM_DETS else RAW
    return base / f"{det}__{set_name}.jsonl"


def load_raw(det: str, set_name: str) -> Dict[str, dict]:
    res = {}
    for sn in ([set_name] if set_name else []) + ["all", "pool", "gold", "heldout400"]:
        p = raw_path(det, sn)
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    d = json.loads(line)
                    res.setdefault(d["uid"], d)
    return res


def cmd_run(args):
    import detect_study as ds
    import llm_client

    samples, gold = load_samples(), load_gold()
    uids = eval_set(args.set, samples, gold)
    RAW.mkdir(parents=True, exist_ok=True)
    for det in args.detectors.split(","):
        fn = ds.DETECTORS[det]
        have = load_raw(det, args.set)
        todo = [u for u in uids if u not in have]
        if args.limit:
            todo = todo[: args.limit]
        print(f"[{det}] {len(uids)} in set, {len(have)} cached, running {len(todo)}", flush=True)
        if det in ds.LLM_DETECTORS and not llm_client.available():
            print(f"[{det}] skipped: no GOOGLE_API_KEY (cache-only mode)", flush=True)
            if not todo:
                continue
        raw_path(det, args.set).parent.mkdir(parents=True, exist_ok=True)
        fh = open(raw_path(det, args.set), "a", encoding="utf-8")
        workers = 1 if det in ds.LLM_DETECTORS else args.workers

        def one(u):
            t0 = time.time()
            r = fn(samples[u])
            r["uid"] = u
            r["secs"] = round(time.time() - t0, 3)
            if det in ds.LLM_DETECTORS:
                r["llm"] = f"{llm_client.PROVIDER}:{llm_client.DEFAULT_MODEL}"
            return r

        n = 0
        with ThreadPoolExecutor(workers) as ex:
            futs = [ex.submit(one, u) for u in todo]
            for f in as_completed(futs):
                try:
                    r = f.result()
                except llm_client.LLMUnavailable as e:
                    print(f"[{det}] LLM unavailable, stopping: {e}", flush=True)
                    for g in futs:
                        g.cancel()
                    break
                except Exception as e:
                    print(f"[{det}] error: {type(e).__name__}: {str(e)[:200]}", flush=True)
                    continue
                fh.write(json.dumps(r, default=repr) + "\n")
                fh.flush()
                n += 1
                if n % 100 == 0:
                    print(f"  [{det}] {n}/{len(todo)}  llm={llm_client.STATS}", flush=True)
        fh.close()
        print(f"[{det}] done ({n} new). llm={llm_client.STATS}", flush=True)


# ---------------------------------------------------------------- metrics
def prf(y, p):
    tp = sum(a and b for a, b in zip(y, p))
    fp = sum((not a) and b for a, b in zip(y, p))
    fn = sum(a and (not b) for a, b in zip(y, p))
    tn = len(y) - tp - fp - fn
    P = tp / (tp + fp) if tp + fp else 0.0
    R = tp / (tp + fn) if tp + fn else 0.0
    F = 2 * P * R / (P + R) if P + R else 0.0
    return {"P": P, "R": R, "F1": F, "TP": tp, "FP": fp, "FN": fn, "TN": tn, "Acc": (tp + tn) / len(y) if y else 0.0}


def bootstrap_f1(y, p, B=2000, seed=0):
    """Percentile 95% CI of F1 over B resamples of the samples (vectorised)."""
    import numpy as np

    rng = np.random.default_rng(seed)
    y, p = np.asarray(y, bool), np.asarray(p, bool)
    idx = rng.integers(0, len(y), size=(B, len(y)))
    yy, pp = y[idx], p[idx]
    tp = (yy & pp).sum(1)
    fp = (~yy & pp).sum(1)
    fn = (yy & ~pp).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        f = np.where(2 * tp + fp + fn > 0, 2 * tp / (2 * tp + fp + fn), 0.0)
    f.sort()
    return float(f[int(0.025 * B)]), float(f[int(0.975 * B) - 1])


def mcnemar(y, pa, pb):
    """Exact two-sided McNemar on correctness of two paired systems."""
    from math import comb

    b = sum((x == ya) and (z != ya) for x, z, ya in zip(pa, pb, y))
    c = sum((x != ya) and (z == ya) for x, z, ya in zip(pa, pb, y))
    n = b + c
    if n == 0:
        return {"b": b, "c": c, "p": 1.0}
    k = min(b, c)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)
    return {"b": b, "c": c, "p": p}


def per_type(gold_labels: List[str], pred_types: List[List[str]]):
    rows = {}
    for T in TYPES:
        y = [g == T for g in gold_labels]
        p = [T in pt for pt in pred_types]
        rows[T] = {**prf(y, p), "support": sum(y)}
    return rows


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--detectors", required=True)
    r.add_argument("--set", default="gold")
    r.add_argument("--workers", type=int, default=6)
    r.add_argument("--limit", type=int, default=0)
    rep = sub.add_parser("report")
    rep.add_argument("--llm-model", default="", help="take LLM rows from this model; writes STUDY_RESULTS__<model>.md")
    args = ap.parse_args()
    if args.cmd == "run":
        cmd_run(args)
    else:
        if args.llm_model:
            import os

            os.environ["LLM_MODEL"] = args.llm_model  # before llm_client is imported
        from study_report import cmd_report
        cmd_report("__" + re.sub(r"[^A-Za-z0-9.-]+", "-", args.llm_model) if args.llm_model else "")


if __name__ == "__main__":
    main()
