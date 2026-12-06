"""
study_report.py — compose systems from cached raw detector outputs and write the result tables.

Systems
  Static-only          static SSA analyser
  Dynamic-only [X]     dyn_X with paper typing (wrong output -> LDH, crash/hang -> LFH)
  SDHD [X]             static U dyn_X, paper typing                                [paper's method]
  SDHD-T [X]           same flags as SDHD, but typed from the runtime evidence     [typing fix only]
  SDHD-EV [X]          proposed: (a) execution-validated static -- a static finding whose line was
                       executed by the tests without raising is dropped; (b) runtime-evidence typing
  SelfCheck / SAC3     LLM consistency baselines (binary only)

Writes results/study/STUDY_RESULTS.md and results/study/metrics.json.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import detect_study as ds
from paper_reference_data import TABLE_III_RQ1, TABLE_IV_RQ2, TABLE_VII_RQ5
from run_study import TYPES, bootstrap_f1, load_gold, load_raw, load_samples, mcnemar, model_slug, per_type, prf

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "study"
DYN = ["dyn_visible", "dyn_mut", "dyn_mut_b", "dyn_llm", "dyn_llm_v"]
DYN_NAME = {"dyn_visible": "visible", "dyn_mut": "visible+mutants", "dyn_mut_b": "visible+mutants+boundary",
            "dyn_llm": "LLM tests (Alg. 3)", "dyn_llm_v": "LLM tests (Alg. 3, valid inputs)"}


def derive_valid_inputs(r: dict) -> dict:
    """dyn_llm re-scored without the LLM's 'must raise' tests (no new LLM calls).

    Black-box ECP/BVA invents invalid-input partitions and predicts an exception the spec never
    asks for (e.g. lists of unequal length); correct code then 'fails'. This keeps only tests that
    state an expected return value. Approximation: Algorithm 3 might have run another round if the
    filtered suite were below C_min; we do not re-query the LLM for that."""
    ev = r.get("evidence", {})
    run = ev.get("run") or {}
    tests, res = ev.get("tests", []), run.get("results", [])
    keep = [res[i] for i, t in enumerate(tests) if i < len(res) and not t.get("raises")]
    new = dict(run, results=keep)
    flag = ds.run_flags(new) if not str(ev.get("verdict", "")).endswith("(coverage)") else r["flag"]
    return {**r, "flag": flag, "types": (ds.type_paper(new) or ["LFH"]) if flag else [],
            "evidence": {**ev, "run": new}}


def refuted(finding: dict, run: dict) -> bool:
    """A static claim about line L is refuted if L executed and nothing raised at L."""
    line = finding.get("line")
    if not line or not run:
        return False
    if line not in set(run.get("covered", [])):
        return False
    le = run.get("load_error")
    if le and le.get("gen_line") == line:
        return False
    return not any(r.get("status") == "error" and r.get("gen_line") == line for r in run.get("results", []))


def compose(raw: dict, uid: str, samples: dict) -> dict:
    out = {}
    st = raw["static"].get(uid)
    if st:
        out["Static-only"] = (st["flag"], st["types"])
    code, entry = samples[uid]["code"], samples[uid]["entry_point"]
    for d in DYN:
        dy = raw[d].get(uid)
        if not dy:
            continue
        n = DYN_NAME[d]
        out[f"Dynamic-only [{n}]"] = (dy["flag"], dy["types"])
        if not st:
            continue
        run = dy["evidence"].get("run") or {}
        dyn_types = ds.type_runtime_evidence(run, code, entry) if dy["flag"] else []
        out[f"SDHD [{n}]"] = (st["flag"] or dy["flag"], sorted(set(st["types"]) | set(dy["types"])))
        out[f"SDHD-T [{n}]"] = (st["flag"] or dy["flag"], dyn_types or sorted(set(st["types"]))[:1])
        kept = [f for f in st["evidence"].get("findings", []) if not refuted(f, run)]
        out[f"SDHD-EV [{n}]"] = (bool(kept) or dy["flag"], dyn_types or sorted({f["type"] for f in kept})[:1])
    # proposed oracle-robust variant (oracle_robust.py, rule chosen on gold): LLM tests contribute their
    # INPUTS only, judged by a crash/hang oracle; expected values come from the prompt's examples alone
    vis, llm = raw["dyn_visible"].get(uid), raw["dyn_llm"].get(uid)
    if st and vis and llm:
        from oracle_robust import llm_counts

        c = llm_counts(llm)
        llm_hit = c["coverage_flag"] or c["crash"]
        run = (vis["evidence"].get("run") or {}) if vis["flag"] else (llm["evidence"].get("run") or {})
        dyn_flag = vis["flag"] or llm_hit
        dyn_types = ds.type_runtime_evidence(run, code, entry) if dyn_flag else []
        out["SDHD-C [visible + LLM inputs, crash oracle]"] = (st["flag"] or dyn_flag,
                                                              dyn_types or sorted(set(st["types"]))[:1])
    for b, name in (("selfcheck", "SelfCheck"), ("sac3", "SAC3")):
        r = raw[b].get(uid)
        if r:
            out[name] = (r["flag"], [])
    return out


def _order(n):
    keys = ["Static", "Dynamic", "SDHD [", "SDHD-T", "SDHD-EV", "SDHD-C", "SelfCheck", "SAC3"]
    sub = ["visible]", "mutants]", "boundary]", "Alg. 3)]", "inputs)]"]
    for i, k in enumerate(keys):
        if n.startswith(k):
            return (i, next((j for j, s in enumerate(sub) if n.endswith(s)), 9), n)
    return (99, 0, n)


def table_bin(uids, y_of, systems, title, min_cov=0.9):
    names = sorted({n for u in uids for n in systems[u]}, key=_order)
    rows, metrics = [], {}
    for n in names:
        us = [u for u in uids if n in systems[u]]
        if len(us) < min_cov * len(uids):
            continue
        y = [y_of(u) for u in us]
        p = [systems[u][n][0] for u in us]
        m = prf(y, p)
        lo, hi = bootstrap_f1(y, p)
        metrics[n] = {**m, "F1_lo": lo, "F1_hi": hi, "N": len(us)}
        rows.append(f"| {n} | {len(us)} | {m['P']:.3f} | {m['R']:.3f} | **{m['F1']:.3f}** [{lo:.3f}, {hi:.3f}] | "
                    f"{m['TP']} | {m['FP']} | {m['FN']} | {m['TN']} |")
    return [f"### {title}", "", "| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |",
            "|---|---:|---:|---:|---|---:|---:|---:|---:|", *rows, ""], metrics


def cmd_report(suffix: str = ""):
    samples, gold = load_samples(), load_gold()
    raw = {d: load_raw(d, "") for d in ["static", *DYN[:-1], "selfcheck", "sac3"]}
    raw["dyn_llm_v"] = {u: derive_valid_inputs(r) for u, r in raw["dyn_llm"].items()}
    systems = {u: compose(raw, u, samples) for u in samples}
    pool = [u for u, s in samples.items() if s["label_bin"] is not None]
    gl = [u for u in gold if u in samples]
    md = ["# SDHD replication study — results", "",
          "Recomputed from `results/study/raw/*.jsonl` by `python run_study.py report`. "
          "Binary task = flag a sample as hallucinated (any of the 8 types) vs clean.", "",
          f"LLM rows (Alg. 3, SelfCheck, SAC3) come from model `{model_slug()}`.", ""]
    allm = {}

    lines, allm["gold_binary"] = table_bin(gl, lambda u: gold[u]["gold_is_hallucinated"], systems,
                                           f"T1. Binary detection on the adjudicated gold set (N = {len(gl)})")
    md += lines
    p3, p4s, p4d = TABLE_III_RQ1["SDHD"]["MBPP"], TABLE_IV_RQ2["Static-only"]["MBPP"], TABLE_IV_RQ2["Dynamic-only"]["MBPP"]
    md += [f"Paper, MBPP column: SDHD P/R/F1 = {p3['P']}/{p3['R']}/{p3['F1']}; Static-only {p4s['P']}/{p4s['R']}/{p4s['F1']}; "
           f"Dynamic-only {p4d['P']}/{p4d['R']}/{p4d['F1']}; CodeHalu F1 {TABLE_III_RQ1['CodeHalu']['MBPP']['F1']}, "
           f"SelfCheck {TABLE_III_RQ1['Selfcheck']['MBPP']['F1']}, SAC3 {TABLE_III_RQ1['SCA3']['MBPP']['F1']}.", ""]

    lines, allm["gold_binary_oracle_full"] = table_bin(
        gl, lambda u: samples[u]["label_bin"], systems,
        f"T1b. Same 150 items, labels = re-verified EvalPlus oracle (base+plus; {sum(samples[u]['label_bin'] for u in gl)} positive)")
    md += lines
    lines, allm["gold_binary_oracle_base"] = table_bin(
        gl, lambda u: samples[u]["label_base"], systems,
        f"T1c. Same 150 items, labels = base tests only (paper-style few-assert oracle; "
        f"{sum(samples[u]['label_base'] for u in gl)} positive). Caveat: the prompt's visible examples are "
        "largely a subset of the base tests, so the [visible] rows are partly scored on their own tests here; "
        "the LLM-test and baseline rows are not.")
    md += lines

    lines, allm["pool_binary"] = table_bin(pool, lambda u: samples[u]["label_bin"], systems,
                                           f"T2. Binary detection on the EvalPlus pool (N = {len(pool)}, re-verified labels)")
    md += lines

    flips = [u for u in pool if samples[u]["label_bin"] != samples[u]["orig_label_bin"]]
    lines, allm["pool_binary_original_labels"] = table_bin(
        pool, lambda u: samples[u]["orig_label_bin"], systems,
        f"T3. Same systems scored against the ORIGINAL pool labels ({len(flips)} of {len(pool)} labels differ)")
    md += lines

    nb = sum(samples[u]["label_base"] for u in pool)
    npl = sum(samples[u]["label_bin"] for u in pool)
    lines, allm["pool_binary_base_labels"] = table_bin(
        pool, lambda u: samples[u]["label_base"], systems,
        f"T3b. Same systems scored against BASE-TESTS-ONLY labels (the paper-style oracle: {nb} hallucinated "
        f"vs {npl} with base+plus; {npl - nb} hallucinations are only exposed by EvalPlus' extra inputs)")
    md += lines

    from run_study import eval_set

    ho = [u for u in eval_set("heldout400", samples, gold) if u in raw["dyn_llm"]]
    if ho:
        part = "" if len(ho) == 400 else f"; PARTIAL: {len(ho)} of 400 done"
        lines, allm["heldout_binary"] = table_bin(
            ho, lambda u: samples[u]["label_bin"], systems,
            f"T8. Held-out random 400 non-gold items (gold/heldout400.json; re-verified labels{part}). "
            "SDHD-C's rule was chosen on the gold set before this set was run.")
        md += lines

    md += ["### T4. Per-type F1 on the gold set (Table VII analogue; one-vs-rest at sample level)", ""]
    glabels = [gold[u]["gold_label"] for u in gl]
    support = Counter(glabels)
    names = [n for n in sorted({n for u in gl for n in systems[u]}, key=_order)
             if n.startswith(("Static", "SDHD")) and all(n in systems[u] for u in gl)]
    pt = {n: per_type(glabels, [systems[u][n][1] for u in gl]) for n in names}
    md += ["| Type | support | paper MBPP | " + " | ".join(names) + " |", "|---|---:|---:|" + "---:|" * len(names)]
    for T in TYPES:
        md.append(f"| {T} | {support.get(T, 0)} | {TABLE_VII_RQ5['MBPP'][T]['F1']:.3f} | "
                  + " | ".join(f"{pt[n][T]['F1']:.3f}" for n in names) + " |")
    present = [T for T in TYPES if support.get(T)]
    md.append(f"| **macro-F1 ({len(present)} types present)** | | {sum(TABLE_VII_RQ5['MBPP'][T]['F1'] for T in present)/len(present):.3f} | "
              + " | ".join(f"**{sum(pt[n][T]['F1'] for T in present)/len(present):.3f}**" for n in names) + " |")
    md.append("")
    allm["gold_per_type"] = pt

    # paired bootstrap of the macro-F1 difference (same resampled items for both systems)
    import random as _r

    def macro(idx, n):
        g = [glabels[i] for i in idx]
        p_ = [systems[gl[i]][n][1] for i in idx]
        r = per_type(g, p_)
        return sum(r[T]["F1"] for T in present) / len(present)

    md += ["Paired bootstrap (2,000 resamples of the 150 items) of the macro-F1 difference:", "",
           "| A | B | macro-F1 B - A | 95% CI |", "|---|---|---:|---|"]
    allm["gold_macro_diff"] = {}
    for d in [x for x in DYN if f"SDHD [{DYN_NAME[x]}]" in names]:
        a = f"SDHD [{DYN_NAME[d]}]"
        for b in (f"SDHD-T [{DYN_NAME[d]}]", f"SDHD-EV [{DYN_NAME[d]}]"):
            if b not in names:
                continue
            rnd = _r.Random(0)
            diffs = sorted(macro(ix, b) - macro(ix, a) for ix in
                           ([rnd.randrange(len(gl)) for _ in gl] for _ in range(2000)))
            full = macro(range(len(gl)), b) - macro(range(len(gl)), a)
            lo, hi = diffs[50], diffs[1949]
            allm["gold_macro_diff"][f"{b} - {a}"] = [full, lo, hi]
            md.append(f"| {a} | {b} | {full:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
    md.append("")

    md += ["### T5. Paired significance (exact McNemar on per-sample binary correctness)", "",
           "| Set | A | B | only A right | only B right | p |", "|---|---|---|---:|---:|---:|"]
    pairs = [("SDHD [visible]", "SDHD-EV [visible]"), ("SDHD [visible+mutants]", "SDHD-EV [visible+mutants]"),
             ("SDHD [LLM tests (Alg. 3)]", "SDHD-EV [LLM tests (Alg. 3)]"), ("SDHD [visible]", "SDHD [LLM tests (Alg. 3)]"),
             ("SDHD [LLM tests (Alg. 3)]", "SDHD [LLM tests (Alg. 3, valid inputs)]"),
             ("SDHD [LLM tests (Alg. 3)]", "SDHD-EV [LLM tests (Alg. 3, valid inputs)]"),
             ("SDHD [LLM tests (Alg. 3)]", "SelfCheck"), ("SDHD [LLM tests (Alg. 3)]", "SAC3"),
             ("Dynamic-only [visible]", "SDHD [visible]"), ("SDHD [visible]", "SDHD [visible+mutants]"),
             ("SDHD [visible+mutants]", "SDHD [visible+mutants+boundary]")]
    for set_name, us, yf in (("gold", gl, lambda u: gold[u]["gold_is_hallucinated"]),
                             ("pool", pool, lambda u: samples[u]["label_bin"])):
        for a, b in pairs:
            uu = [u for u in us if a in systems[u] and b in systems[u]]
            if len(uu) < 0.9 * len(us):
                continue
            r = mcnemar([yf(u) for u in uu], [systems[u][a][0] for u in uu], [systems[u][b][0] for u in uu])
            md.append(f"| {set_name} | {a} | {b} | {r['b']} | {r['c']} | {r['p']:.3g} |")
    md.append("")

    md += ["### T6. F1 by benchmark and source model (pool)", "",
           "| Slice | N | % halluc. | Static-only | Dynamic-only [visible] | SDHD [visible] | SDHD-EV [visible] |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    slices = defaultdict(list)
    for u in pool:
        slices[samples[u]["dataset"]].append(u)
        slices[f"{samples[u]['dataset']} / {samples[u]['model']}"].append(u)
    for k in sorted(slices):
        us = slices[k]
        y = [samples[u]["label_bin"] for u in us]
        f = lambda n: prf(y, [systems[u].get(n, (False, []))[0] for u in us])["F1"]
        md.append(f"| {k} | {len(us)} | {100*sum(y)/len(y):.0f}% | {f('Static-only'):.3f} | {f('Dynamic-only [visible]'):.3f} | "
                  f"{f('SDHD [visible]'):.3f} | {f('SDHD-EV [visible]'):.3f} |")
    md.append("")

    p2 = ROOT / "gold" / "pool_labels_v2.json"
    if p2.exists():
        lab2 = {r["uid"]: r["label"] for r in json.load(open(p2, encoding="utf-8"))}
        md += ["### T7. Static findings on the pool: is the claimed type right?", "",
               "| Static type | samples flagged | actually hallucinated | type matches v2 label | all findings refuted by execution |",
               "|---|---:|---:|---:|---:|"]
        for T in TYPES[:6]:
            us = [u for u in pool if u in raw["static"] and T in raw["static"][u]["types"]]
            if not us:
                md.append(f"| {T} | 0 | – | – | – |")
                continue
            hal = sum(samples[u]["label_bin"] for u in us)
            exact = sum(lab2.get(u) == T for u in us)
            ref = sum(all(refuted(f, ((raw["dyn_visible"].get(u) or {}).get("evidence", {}).get("run") or {}))
                          for f in raw["static"][u]["evidence"]["findings"] if f["type"] == T) for u in us)
            md.append(f"| {T} | {len(us)} | {hal} ({100*hal/len(us):.0f}%) | {exact} | {ref} |")
        md.append("")
        dist = Counter(lab2[u] for u in pool if u in lab2)
        md += ["Pool type distribution (v2 labeller): " + ", ".join(f"{k} {v}" for k, v in dist.most_common()), ""]

        # T7b: what the static stage catches, by true type, and the best any static analyser could do here
        static_types = TYPES[:6]
        gold_lab = {u: gold[u]["gold_label"] for u in gl}
        pool_lab = {u: lab2[u] for u in pool if u in lab2}

        def caught(lab, T):
            us = [u for u, t in lab.items() if t == T and u in raw["static"]]
            return sum(raw["static"][u]["flag"] for u in us), len(us)

        md += ["### T7b. Static-only recall by true hallucination type, and the static ceiling", "",
               "Rows are the TRUE type (gold: human labels; pool: v2 labeller). The static stage is designed "
               "for the first six types; LDH/LFH (wrong-but-runnable logic) are invisible to any static rule.", "",
               "| True type | gold: flagged / items | pool: flagged / items |", "|---|---:|---:|"]
        allm["static_recall_by_type"] = {}
        for T in [*static_types, "LDH", "LFH", "Clean"]:
            gc, gn = caught(gold_lab, T)
            pc, pn = caught(pool_lab, T)
            allm["static_recall_by_type"][T] = {"gold": [gc, gn], "pool": [pc, pn]}
            md.append(f"| {T} | {gc} / {gn} | {pc} / {pn} |")
        for name, lab in (("gold", gold_lab), ("pool", pool_lab)):
            pos = [u for u, t in lab.items() if t != "Clean"]
            tgt = [u for u in pos if lab[u] in static_types]
            hit = sum(raw["static"][u]["flag"] for u in tgt if u in raw["static"])
            ceil_r = len(tgt) / len(pos)
            ceil_f1 = 2 * ceil_r / (1 + ceil_r)
            allm[f"static_ceiling_{name}"] = {"target_items": len(tgt), "hallucinated": len(pos),
                                              "recall_ceiling": ceil_r, "f1_ceiling": ceil_f1,
                                              "target_recall": hit / len(tgt) if tgt else 0.0}
            md.append("")
            md.append(f"**{name}:** {len(tgt)} of {len(pos)} hallucinations ({100*ceil_r:.0f}%) are of a static-detectable "
                      f"type, so a perfect static analyser (all of them, no false alarms) would reach recall "
                      f"{ceil_r:.2f} and F1 at most **{ceil_f1:.2f}** (paper, MBPP: 0.48). Ours catches "
                      f"{hit} of {len(tgt)} ({100*hit/max(len(tgt),1):.0f}%) of its own target types.")
        md.append("")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"STUDY_RESULTS{suffix}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    json.dump(allm, open(OUT / f"metrics{suffix}.json", "w", encoding="utf-8"), indent=1)
    print("\n".join(md))
