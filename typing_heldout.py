"""
typing_heldout.py — does runtime-evidence typing (SDHD-T) still help on the held-out 400?

Per-type F1 (one-vs-rest, sample level) on gold/heldout400.json against the v2 oracle-side labeller
(gold/pool_labels_v2.json). Caveat: v2 also reads runtime exceptions, so these labels are not
independent of runtime typing; the human-labelled gold set (T4) is the primary evidence.
Writes results/study/typing_heldout.json.   Usage: python typing_heldout.py [--model qwen2.5-coder:7b]
"""

from __future__ import annotations

import argparse
import json
import os
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
PAIRS = [("SDHD [visible]", "SDHD-T [visible]"), ("SDHD [LLM tests (Alg. 3)]", "SDHD-T [LLM tests (Alg. 3)]")]
NAMES = ["SDHD [visible]", "SDHD-T [visible]", "SDHD [LLM tests (Alg. 3)]", "SDHD-T [LLM tests (Alg. 3)]",
         "SDHD-C [visible + LLM inputs, crash oracle]"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    os.environ["LLM_MODEL"] = ap.parse_args().model
    import study_report as sr
    from run_study import TYPES, eval_set, load_gold, load_raw, load_samples, per_type

    s, g = load_samples(), load_gold()
    raw = {d: load_raw(d, "") for d in ["static", *sr.DYN[:-1], "selfcheck", "sac3"]}
    raw["dyn_llm_v"] = {u: sr.derive_valid_inputs(r) for u, r in raw["dyn_llm"].items()}
    ho = eval_set("heldout400", s, g)
    sysm = {u: sr.compose(raw, u, s) for u in ho}
    lab = {r["uid"]: r["label"] for r in json.load(open(ROOT / "gold" / "pool_labels_v2.json", encoding="utf-8"))}
    L = [lab[u] for u in ho]
    present = [T for T in TYPES if Counter(L).get(T)]

    def macro(n, ii):
        pt = per_type([L[i] for i in ii], [sysm[ho[i]][n][1] for i in ii])
        pr = [T for T in present if any(L[i] == T for i in ii)]
        return sum(pt[T]["F1"] for T in pr) / len(pr)

    idx = list(range(len(ho)))
    out = {"support": dict(Counter(L)), "macro": {n: macro(n, idx) for n in NAMES},
           "per_type": {n: {T: per_type(L, [sysm[u][n][1] for u in ho])[T]["F1"] for T in present} for n in NAMES},
           "gain": {}}
    rng = random.Random(0)
    for a, b in PAIRS:
        d = sorted(macro(b, ii) - macro(a, ii) for ii in ([rng.choice(idx) for _ in idx] for _ in range(1000)))
        out["gain"][f"{a} -> {b}"] = {"diff": macro(b, idx) - macro(a, idx), "lo": d[25], "hi": d[974]}
    (ROOT / "results" / "study" / "typing_heldout.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({"macro": out["macro"], "gain": out["gain"]}, indent=1))


if __name__ == "__main__":
    main()
