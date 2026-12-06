"""
dataset_stats.py — Table II analogue: how the evaluation data of this replication differs
from the data the SDHD paper reports, and how much the label definition matters.

Writes results/study/DATASET_COMPARISON.md and results/study/dataset_stats.json.
Usage: python dataset_stats.py
"""

from __future__ import annotations

import io
import json
import tokenize
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

from paper_reference_data import TABLE_II_DATASETS
from run_study import load_gold, load_samples

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "study"


def n_tokens(code: str) -> int:
    try:
        return sum(1 for t in tokenize.generate_tokens(io.StringIO(code).readline)
                   if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
                                     tokenize.COMMENT, tokenize.ENDMARKER))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return len(code.split())


def main():
    samples, gold = load_samples(), load_gold()
    oracle = {r["uid"]: r for r in json.load(open(ROOT / "gold" / "oracle_reverified.json", encoding="utf-8"))}
    lab2p = ROOT / "gold" / "pool_labels_v2.json"
    lab2 = {r["uid"]: r["label"] for r in json.load(open(lab2p, encoding="utf-8"))} if lab2p.exists() else {}

    by_bench = defaultdict(list)
    for u, s in samples.items():
        by_bench[s["dataset"]].append(u)

    stats, rows = {}, []
    for b, us in sorted(by_bench.items()):
        tasks = {samples[u]["task_id"] for u in us}
        o = [oracle[u] for u in us]
        st = {
            "samples": len(us),
            "tasks": len(tasks),
            "models": sorted({samples[u]["model"] for u in us}),
            "visible_tests_per_task": mean(len(samples[u]["visible_tests"]) for u in us),
            "base_tests_per_task": mean(r["n_base"] for r in o),
            "all_tests_per_task": mean(r["n_inputs"] for r in o),
            "tokens_per_sample": mean(n_tokens(samples[u]["code"]) for u in us),
            "chars_per_sample": mean(len(samples[u]["code"]) for u in us),
            "halluc_rate_original": mean(r["orig_is_hallucinated"] for r in o),
            "halluc_rate_reverified": mean(r["is_hallucinated"] for r in o),
            "halluc_rate_base_only": mean(r["base_status"] != "pass" for r in o),
            "flips_spurious_timeout": sum(r["orig_is_hallucinated"] and not r["is_hallucinated"] for r in o),
            "plus_only_failures": sum(r["base_status"] == "pass" and r["plus_status"] != "pass" for r in o),
        }
        if lab2:
            st["v2_types"] = dict(Counter(lab2.get(u, "?") for u in us).most_common())
        stats[b] = st

    md = ["# Dataset comparison: SDHD paper vs this replication", "",
          "## Table II analogue", "",
          "| Benchmark | Source | # tasks | # samples | Tests / task | Avg tokens / sample | Labels from |",
          "|---|---|---:|---:|---|---:|---|"]
    for name, d in TABLE_II_DATASETS.items():
        md.append(f"| {name} (paper) | paper Table II | {d['tasks']} | n/r | {d['avg_tests_per_task'] or 'N/A'} | "
                  f"{d['avg_tokens_per_sample']} | not reported (MBPP); CodeHalu execution (CHE); manual (HC) |")
    for b, st in stats.items():
        md.append(f"| {b} (ours) | {', '.join(st['models'])} | {st['tasks']} | {st['samples']} | "
                  f"{st['visible_tests_per_task']:.1f} visible / {st['base_tests_per_task']:.1f} base / "
                  f"{st['all_tests_per_task']:.0f} base+plus | {st['tokens_per_sample']:.1f} | "
                  f"EvalPlus differential oracle, re-executed |")
    md += ["", "n/r = not reported. The paper does not say which LLM produced the MBPP code it evaluated or how the "
           "MBPP ground-truth hallucination labels were obtained; MBPP itself ships no generated code and no "
           "hallucination labels.", ""]

    md += ["## Label definition changes the positive class", "",
           "| Benchmark | original EvalPlus labels | re-verified (base+plus) | base tests only (paper-style 3-assert oracle) | "
           "spurious-timeout flips | hallucinations only visible with plus inputs |",
           "|---|---:|---:|---:|---:|---:|"]
    for b, st in stats.items():
        md.append(f"| {b} | {100*st['halluc_rate_original']:.1f}% | {100*st['halluc_rate_reverified']:.1f}% | "
                  f"{100*st['halluc_rate_base_only']:.1f}% | {st['flips_spurious_timeout']} | {st['plus_only_failures']} |")
    md.append("")

    # gold vs oracle disagreement (human judgement vs strict differential testing)
    conf = [g for g in gold.values() if g.get("oracle_is_hallucinated") is not None
            and g["oracle_is_hallucinated"] != g["gold_is_hallucinated"]]
    md += ["## Human gold vs execution oracle (150 audited items)", "",
           f"{len(conf)} of 150 items disagree. In every case both annotators independently labelled the code Clean, "
           "and the code passes the base tests; it fails only on EvalPlus' extra (plus) inputs: edge cases, very "
           "large values, or inputs whose expected behaviour the prompt leaves to the reference solution. "
           "The gold set keeps the human judgement; these items show where 'hallucination' stops being a "
           "property of the code alone and starts depending on how strict the oracle is.", "",
           "| audit id | task | model | oracle base/plus | inputs passed |", "|---:|---|---|---|---:|"]
    for g in sorted(conf, key=lambda x: x["audit_id"]):
        o = oracle[g["uid"]]
        md.append(f"| {g['audit_id']} | {g['task_id']} | {g['model']} | {o['base_status']}/{o['plus_status']} | "
                  f"{o['n_passed']}/{o['n_inputs']} |")
    md.append("")

    if lab2:
        md += ["## Hallucination type mix (v2 oracle-side labeller, pool)", "",
               "| Benchmark | " + " | ".join(["Clean", "DCH", "SAH", "IH", "ESH", "PCH", "CBH", "LDH", "LFH"]) + " |",
               "|---|" + "---:|" * 9]
        for b, st in stats.items():
            t = st["v2_types"]
            md.append(f"| {b} | " + " | ".join(str(t.get(k, 0)) for k in
                                               ["Clean", "DCH", "SAH", "IH", "ESH", "PCH", "CBH", "LDH", "LFH"]) + " |")
        md.append("")
    gd = Counter(g["gold_label"] for g in gold.values())
    md += ["Gold-150 type mix: " + ", ".join(f"{k} {v}" for k, v in gd.most_common()), ""]

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "DATASET_COMPARISON.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    json.dump(stats, open(OUT / "dataset_stats.json", "w", encoding="utf-8"), indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
