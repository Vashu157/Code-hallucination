"""
test_oracle_analysis.py — why do SDHD's LLM-generated tests flag correct code?

Two analyses on cached runs (no LLM calls, the reference solution is used for analysis only):

 1. False-alarm rate vs number of tests n. For every CLEAN sample (label: not hallucinated), runs
    the model's tests against the reference solution. If each test is correct with probability q,
    independently, P(>= 1 wrong test) = 1 - q^n. The observed false-alarm rate per n-bin is
    plotted against that curve, with q = the model's pooled test accuracy.
 2. Wrong-test categories. Every test that fails on the reference solution is classified:
      invalid-input        : the reference raises on the input (precondition violated)
      spurious-exception   : test expects an exception, the reference returns normally
      wrong-type           : expected value of a different type than the reference's output
      wrong-bool           : boolean expectation flipped
      wrong-value-near     : numeric, |expected - got| <= 1 or relative error <= 1%
      wrong-value          : any other wrong expected value
      timeout              : the reference times out on the input
    split by the test's design origin (BVA = boundary values, ECP = equivalence classes).

Writes results/study/test_oracle_analysis.{json,md} and results/study/fa_vs_q.png.
Usage: python test_oracle_analysis.py
"""
import ast
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
os.environ["LLM_OFFLINE"] = "1"
os.chdir(ROOT)
from evalplus.data import get_human_eval_plus, get_mbpp_plus  # noqa: E402

import detect_study as ds  # noqa: E402
import run_study as rs  # noqa: E402

OUT = ROOT / "results" / "study"
CACHE = ROOT / "cache" / "ref_runs.json"
RUNS = [  # (display name, raw slug, set)
    ("qwen2.5-coder-7b (held-out)", "qwen2.5-coder-7b", "heldout400"),
    ("gpt-oss-120b (held-out)", "openai-gpt-oss-120b", "heldout400"),
    ("qwen2.5-coder-7b (gold)", "qwen2.5-coder-7b", "gold"),
    ("gemini-3.5-flash-lite (gold)", "gemini-3.5-flash-lite", "gold"),
]
BINS = [(1, 6), (7, 9), (10, 12), (13, 15), (16, 99)]


def lit(s):
    try:
        return ast.literal_eval(s)
    except Exception:
        return s


def categorise(test, res):
    st = res.get("status")
    if st == "timeout":
        return "timeout"
    if st == "error":
        return "invalid-input"
    if test.get("raises"):
        return "spurious-exception"
    exp, got = lit(test.get("expected")), lit(res.get("got", ""))
    if isinstance(exp, bool) or isinstance(got, bool):
        return "wrong-bool" if isinstance(exp, bool) and isinstance(got, bool) else "wrong-type"
    if type(exp) is not type(got) and not (isinstance(exp, (int, float)) and isinstance(got, (int, float))):
        return "wrong-type"
    if isinstance(exp, (int, float)) and isinstance(got, (int, float)):
        try:
            d = abs(exp - got)
            if d <= 1 or (got and d / abs(got) <= 0.01):
                return "wrong-value-near"
        except (OverflowError, ValueError):  # huge ints / nan
            pass
    return "wrong-value"


def main():
    samples, gold = rs.load_samples(), rs.load_gold()
    refs = {**get_human_eval_plus(), **get_mbpp_plus()}
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    out, md = {}, ["# Why LLM-generated tests flag correct code", ""]
    curves = {}
    for name, slug, set_name in RUNS:
        path = OUT / f"raw_{slug}" / f"dyn_llm__{set_name}.jsonl"
        if not path.exists():
            continue
        in_set = set(rs.eval_set(set_name, samples, gold))
        label = (lambda u: gold[u]["gold_is_hallucinated"]) if set_name == "gold" else (lambda u: samples[u]["label_bin"])
        rows = {}
        for line in open(path, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                if r["uid"] in in_set:
                    rows[r["uid"]] = r
        judged = correct = 0
        clean = []  # (n, flagged, n_wrong)
        cats, cats_origin = Counter(), defaultdict(Counter)
        for u, r in rows.items():
            tests = r["evidence"].get("tests", [])
            if not tests:
                continue
            key = f"{slug}|{u}"
            if key not in cache:
                ref = refs[samples[u]["task_id"].replace("EvalPlus/", "")]
                cache[key] = ds.run_tests(ref["prompt"] + ref["canonical_solution"], tests)["results"]
            res = cache[key]
            pairs = [(t, x) for t, x in zip(tests, res) if x.get("status") != "bad_test"]
            judged += len(pairs)
            wrong = [(t, x) for t, x in pairs if x.get("status") != "pass"]
            correct += len(pairs) - len(wrong)
            for t, x in wrong:
                c = categorise(t, x)
                cats[c] += 1
                o = (t.get("origin") or "other").replace("llm_", "")
                o = "BVA" if "BVA" in o or "Boundary" in o else "ECP" if "ECP" in o or "Equivalence" in o else "other"
                cats_origin[o][c] += 1
            if not label(u):
                clean.append((len(pairs), bool(r["flag"]), len(wrong)))
        q = correct / judged if judged else 0
        bins = []
        for lo, hi in BINS:
            g = [c for c in clean if lo <= c[0] <= hi]
            if not g:
                continue
            mean_n = sum(c[0] for c in g) / len(g)
            bins.append(dict(bin=f"{lo}-{hi if hi < 99 else '+'}", N=len(g), mean_n=round(mean_n, 1),
                             observed_fa=round(sum(c[1] for c in g) / len(g), 3),
                             any_wrong_test=round(sum(c[2] > 0 for c in g) / len(g), 3),
                             predicted=round(1 - q ** mean_n, 3)))
        fa = sum(c[1] for c in clean) / len(clean) if clean else 0
        pred_all = sum(1 - q ** c[0] for c in clean) / len(clean) if clean else 0
        fa_from_wrong = sum(c[1] and c[2] > 0 for c in clean)
        out[name] = dict(samples=len(rows), clean=len(clean), q=round(q, 3), tests_judged=judged,
                         observed_fa=round(fa, 3), predicted_fa=round(pred_all, 3),
                         clean_flagged=sum(c[1] for c in clean), clean_flagged_with_wrong_test=fa_from_wrong,
                         bins=bins, wrong_test_categories=dict(cats),
                         by_origin={k: dict(v) for k, v in cats_origin.items()})
        curves[name] = (q, bins)
        md += [f"## {name}", "",
               f"{len(rows)} samples, {len(clean)} clean; {judged} judged tests, accuracy q = {q:.3f}. "
               f"False-alarm rate on clean code: observed {fa:.1%}, predicted by 1 - q^n: {pred_all:.1%}. "
               f"{fa_from_wrong} of {sum(c[1] for c in clean)} flagged clean samples have >= 1 test that the "
               f"reference also fails.", "",
               "| n (tests) | clean samples | mean n | observed false alarms | >= 1 wrong test | 1 - q^n |",
               "|---|---:|---:|---:|---:|---:|"]
        md += [f"| {b['bin']} | {b['N']} | {b['mean_n']} | {b['observed_fa']:.2f} | {b['any_wrong_test']:.2f} | "
               f"{b['predicted']:.2f} |" for b in bins]
        tot = sum(cats.values())
        md += ["", "| Wrong-test category | count | share | " + " | ".join(sorted(cats_origin)) + " |",
               "|---|---:|---:|" + "---:|" * len(cats_origin)]
        for c, k in cats.most_common():
            md.append(f"| {c} | {k} | {k / tot:.0%} | " +
                      " | ".join(str(cats_origin[o].get(c, 0)) for o in sorted(cats_origin)) + " |")
        md.append("")
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    (OUT / "test_oracle_analysis.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (OUT / "TEST_ORACLE_ANALYSIS.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 4))
    qs = [x / 100 for x in range(50, 100)]
    ax.plot(qs, [1 - q ** 12 for q in qs], "k--", lw=1, label="independent errors, n = 12: 1 - q^n")
    for name, d in out.items():
        ax.plot(d["q"], d["observed_fa"], "o", ms=8, label=f"{name}")
    ax.set_xlabel("accuracy of the model's generated tests (q)")
    ax.set_ylabel("false-alarm rate on correct code")
    ax.set_xlim(0.5, 1); ax.set_ylim(0, 1)
    ax.legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(OUT / "fa_vs_q.png", dpi=200)
    fig.savefig(ROOT / "paper" / "fa_vs_q.pdf")


if __name__ == "__main__":
    main()
