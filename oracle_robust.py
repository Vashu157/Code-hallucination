"""
oracle_robust.py — can SDHD's LLM tests be made robust to wrong expected values, without a reference?

Algorithm 3 asks the LLM for test inputs AND expected outputs from the requirement alone. On the gold
set ~40% of those expected values are wrong (llm_test_validity.py), and one wrong test is enough to
flag correct code. This script scores simple decision rules that only change WHEN the LLM tests are
believed. None of them uses the reference solution, the plus inputs or the labels.

Every rule keeps the paper's structure  flag = static OR dynamic(rule):
  paper        any LLM test fails / crashes / times out                         (= SDHD [LLM tests])
  k>=K         at least K LLM tests fail
  frac>=F      at least a fraction F of the judged LLM tests fail
  crash        LLM inputs, crash oracle: a test that does NOT expect an exception raises or hangs
               (the LLM's expected VALUES are ignored, its inputs are kept)
  vis+X        visible-example tests fail OR rule X on the LLM tests

Protocol: the rule is chosen on the gold set (in-sample, human labels), frozen to
results/study/oracle_robust_choice.json, then applied unchanged to the held-out 400
(gold/heldout400.json, re-verified labels) once its Algorithm 3 run exists.

Usage: python oracle_robust.py [--model qwen2.5-coder:7b] [--reselect]
Writes results/study/ORACLE_ROBUST.md and results/study/oracle_robust.json.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "study"
CHOICE = OUT / "oracle_robust_choice.json"


def llm_counts(r: dict, tests_meta: list | None = None) -> dict:
    ev = r.get("evidence", {})
    run = ev.get("run") or {}
    tests = ev.get("tests", [])
    res = run.get("results", [])
    judged = [x for x in res if x["status"] != "bad_test"]
    n_fail = sum(x["status"] in ("fail", "error", "timeout") for x in judged) + bool(run.get("load_error"))
    crash = bool(run.get("load_error")) or any(
        x["status"] in ("error", "timeout") and not (i < len(tests) and tests[i].get("raises"))
        for i, x in enumerate(res))
    return {"n_fail": n_fail, "n_judged": max(len(judged), 1), "crash": crash,
            "coverage_flag": str(ev.get("verdict", "")).endswith("(coverage)") and r["flag"], "paper": r["flag"]}


def rules():
    base = {"paper": lambda c: c["paper"]}
    for k in (2, 3, 4):
        base[f"k>={k}"] = (lambda k: lambda c: c["coverage_flag"] or c["n_fail"] >= k)(k)
    for f in (0.25, 0.5):
        base[f"frac>={f}"] = (lambda f: lambda c: c["coverage_flag"] or c["n_fail"] / c["n_judged"] >= f)(f)
    base["crash"] = lambda c: c["coverage_flag"] or c["crash"]
    out = dict(base)
    for name, fn in base.items():
        if name != "paper":
            out[f"vis+{name}"] = (lambda fn: lambda c, vis: vis or fn(c))(fn)
    return out


def predict(rule_name, fn, c, vis, st):
    dyn = fn(c, vis) if rule_name.startswith("vis+") else fn(c)
    return bool(st or dyn)


def evaluate(uids, y_of, raw_llm, raw_vis, raw_st):
    from run_study import bootstrap_f1, prf

    uids = [u for u in uids if u in raw_llm and u in raw_vis and u in raw_st]
    counts = {u: llm_counts(raw_llm[u]) for u in uids}
    y = [y_of(u) for u in uids]
    preds, table = {}, {}
    for name, fn in rules().items():
        p = [predict(name, fn, counts[u], raw_vis[u]["flag"], raw_st[u]["flag"]) for u in uids]
        m = prf(y, p)
        lo, hi = bootstrap_f1(y, p)
        preds[name], table[name] = p, {**m, "F1_lo": lo, "F1_hi": hi, "N": len(uids)}
    pv = [bool(raw_vis[u]["flag"] or raw_st[u]["flag"]) for u in uids]  # SDHD [visible]
    m = prf(y, pv)
    lo, hi = bootstrap_f1(y, pv)
    preds["SDHD [visible] (no LLM)"], table["SDHD [visible] (no LLM)"] = pv, {**m, "F1_lo": lo, "F1_hi": hi, "N": len(uids)}
    return uids, y, preds, table


def md_table(title, table, chosen=None):
    rows = [f"### {title}", "", "| Rule (flag = static OR ...) | N | P | R | F1 [95% CI] | TP | FP | FN | TN |",
            "|---|---:|---:|---:|---|---:|---:|---:|---:|"]
    for n, m in table.items():
        label = f"**{n}** (chosen on gold)" if n == chosen else ("paper: any LLM test fails" if n == "paper" else n)
        rows.append(f"| {label} | {m['N']} | {m['P']:.3f} | {m['R']:.3f} | **{m['F1']:.3f}** "
                    f"[{m['F1_lo']:.3f}, {m['F1_hi']:.3f}] | {m['TP']} | {m['FP']} | {m['FN']} | {m['TN']} |")
    return rows + [""]


def mcnemar_rows(set_name, y, preds, pairs):
    from run_study import mcnemar

    rows = []
    for a, b in pairs:
        r = mcnemar(y, preds[a], preds[b])
        rows.append(f"| {set_name} | {a} | {b} | {r['b']} | {r['c']} | {r['p']:.3g} |")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--reselect", action="store_true", help="re-pick the rule on gold (overwrites the frozen choice)")
    args = ap.parse_args()
    os.environ["LLM_MODEL"] = args.model
    import run_study as rs

    samples, gold = rs.load_samples(), rs.load_gold()
    raw_st, raw_vis = rs.load_raw("static", "all"), rs.load_raw("dyn_visible", "gold")
    md = [f"# Oracle-robust use of SDHD's LLM tests ({args.model})", "",
          "Every rule is SDHD's `static OR dynamic`; only the dynamic decision on the LLM tests changes. "
          "No rule sees the reference solution, the plus inputs or the labels.", ""]
    out = {"model": args.model}

    g_uids = rs.eval_set("gold", samples, gold)
    g_llm = rs.load_raw("dyn_llm", "gold")
    g_uids, gy, gpred, gtab = evaluate(g_uids, lambda u: gold[u]["gold_is_hallucinated"], g_llm, raw_vis, raw_st)
    if CHOICE.exists() and not args.reselect:
        choice = json.loads(CHOICE.read_text(encoding="utf-8"))
    else:  # best gold F1 among the alternatives to the paper's rule
        cands = {n: m for n, m in gtab.items() if n not in ("paper", "SDHD [visible] (no LLM)")}
        best = max(cands, key=lambda n: (cands[n]["F1"], cands[n]["P"]))
        choice = {"rule": best, "model": args.model, "selected_on": "gold (150, human labels)",
                  "gold_F1": gtab[best]["F1"]}
        CHOICE.write_text(json.dumps(choice, indent=1), encoding="utf-8")
    ch = choice["rule"]
    md += md_table(f"Gold set (N = {len(g_uids)}, human labels) — selection set, in-sample", gtab, ch)
    sig = ["| Set | A | B | only A right | only B right | p |", "|---|---|---|---:|---:|---:|"]
    pairs = [("paper", ch), ("SDHD [visible] (no LLM)", ch), ("SDHD [visible] (no LLM)", "paper")]
    sig += mcnemar_rows("gold", gy, gpred, pairs)
    out["gold"] = gtab

    h_llm = rs.load_raw("dyn_llm", "heldout400")
    h_all = rs.eval_set("heldout400", samples, gold)
    h_done = [u for u in h_all if u in h_llm]
    if h_done:
        h_uids, hy, hpred, htab = evaluate(h_done, lambda u: samples[u]["label_bin"], h_llm,
                                          rs.load_raw("dyn_visible", "all"), raw_st)
        note = "" if len(h_done) == len(h_all) else f" — PARTIAL, {len(h_done)} of {len(h_all)} done"
        md += md_table(f"Held-out 400 (re-verified EvalPlus labels; rule frozen before this run){note}", htab, ch)
        sig += mcnemar_rows("held-out", hy, hpred, pairs)
        out["heldout"] = htab
    else:
        md += ["### Held-out 400", "", "Algorithm 3 has not run on the held-out set yet.", ""]
    md += ["### Paired significance (exact McNemar)", "", *sig, "",
           f"Chosen rule: `{ch}` — selected by F1 on the gold set ({choice['selected_on']}) and frozen in "
           f"`{CHOICE.relative_to(ROOT).as_posix()}` before the held-out run was scored.", ""]
    out["choice"] = choice
    (OUT / "ORACLE_ROBUST.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "oracle_robust.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
