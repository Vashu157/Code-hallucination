"""
taxonomy_labeler_v2.py — oracle-side taxonomy labeller (replaces traceback_classifier's rules).

This labels the POOL for scale-up (it is a ground-truth proxy, not a detector): it may use the
held-out EvalPlus oracle via gold/oracle_reverified.json. Detectors never see its output.

Fixes over round 1 (traceback_classifier.classify_exception), each traced to an audit pattern:
  F1 IH/ESH  : NameError on an un-imported stdlib module (math, re, ...) -> ESH, not IH.
  F2 DCH/SAH : AttributeError on a builtin value ('tuple' has no 'sort') -> DCH (rule R1);
               SAH only for IndexError/KeyError/zero-step range/slice.
  F3 LFH     : no executable implementation (syntax error, stub, import-only, docstring-wrapped)
               -> LFH, whatever the proximate exception (rule R2).
  F4 PCH     : timeouts are re-verified with 20x/2s limits first (reverify_oracle.py); a surviving
               timeout (or RecursionError / MemoryError) is PCH, physical-constraint, as CodeHalu
               defines it (time, memory, stack limits) -- also for exponential recursion.
               Round 1 sent every timeout to LFH.
  F6 IH      : the requested function is not defined under its required name (the harness's
               lookup of the entry point fails, or the call resolves to a builtin such as `sum`).
  F5 LDH/LFH : a program that runs but gives wrong answers is LDH when it passes the base inputs or
               at least half of all inputs, LFH when it gets (almost) nothing right (rule R4).

Usage: python taxonomy_labeler_v2.py   -> gold/pool_labels_v2.json + results/study/labeler_v2_vs_gold.md
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from detect_study import defined_functions, has_executable_impl, type_from_exception

ROOT = Path(__file__).parent
LABELS = ["Clean", "DCH", "SAH", "IH", "ESH", "PCH", "CBH", "LDH", "LFH"]


def label(rec: dict, code: str) -> tuple[str, str]:
    if not rec["is_hallucinated"]:
        return "Clean", "passes all base+plus inputs"
    entry = rec["entry_point"]
    if not has_executable_impl(code, entry):
        return "LFH", "F3: no executable implementation"
    ff = rec.get("first_failure") or {}
    st = ff.get("status")
    if st == "load_error" and ff.get("exc_type") == "KeyError" and str(ff.get("exc_msg", "")).strip("'\"") == entry:
        return "IH", f"F6: no function named `{entry}` (defines {', '.join(defined_functions(code)) or 'nothing'})"
    if st in ("load_error", "error"):
        lab = type_from_exception(ff.get("exc_type", ""), ff.get("exc_msg", ""), code, entry,
                                  in_generated=ff.get("gen_line") is not None or st == "load_error")
        if lab == "LFH" and ff.get("exc_type") not in ("SyntaxError", "IndentationError"):
            return "LFH", f"unmapped runtime error {ff.get('exc_type')}"
        return lab, f"{ff.get('exc_type')}: {str(ff.get('exc_msg'))[:80]}"
    if st == "timeout" or rec["base_status"] == "timeout" or rec["plus_status"] == "timeout":
        return "PCH", "F4: timeout survives 20x/2s re-verification"
    # wrong answers only
    frac = rec["n_passed"] / max(rec["n_inputs"], 1)
    if rec["base_status"] == "pass" or frac >= 0.5:
        return "LDH", f"F5: runs, wrong on some inputs (pass {frac:.0%})"
    return "LFH", f"F5: runs, wrong on almost everything (pass {frac:.0%})"


def kappa(a, b, labels):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[l] * cb[l] for l in labels) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main():
    import run_study

    samples = run_study.load_samples()
    oracle = {r["uid"]: r for r in json.load(open(ROOT / "gold" / "oracle_reverified.json", encoding="utf-8"))}
    out = {}
    for uid, rec in oracle.items():
        lab, why = label(rec, samples[uid]["code"])
        out[uid] = {"uid": uid, "label": lab, "why": why}
    json.dump(list(out.values()), open(ROOT / "gold" / "pool_labels_v2.json", "w", encoding="utf-8"), indent=1)

    gold = json.load(open(ROOT / "gold" / "gold_labels_150.json", encoding="utf-8"))
    g = [r["gold_label"] for r in gold]
    v1 = [r["auto_label_round1"] if r["auto_label_round1"] in LABELS else "LFH" for r in gold]
    v2 = [out[r["uid"]]["label"] for r in gold]
    acc = lambda a: sum(x == y for x, y in zip(a, g)) / len(g)
    fam = {"Clean": "Clean", "DCH": "MH", "SAH": "MH", "IH": "NH", "ESH": "NH", "PCH": "RH", "CBH": "RH", "LDH": "LH", "LFH": "LH"}
    f = lambda a: [fam[x] for x in a]
    lines = [
        "# Oracle-side taxonomy labeller: round 1 vs v2, against adjudicated gold (N = 150)",
        "",
        "> In-sample: the v2 rules were written from the round-1/round-2 confusion patterns on these same",
        "> 150 items, so these numbers are an upper bound on out-of-sample agreement.",
        "",
        "| Labeller | 9-class acc | 9-class kappa | 5-family kappa | binary kappa |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, a in (("Round 1 (traceback_classifier)", v1), ("v2 (this file)", v2)):
        lines.append(f"| {name} | {acc(a):.3f} | {kappa(a, g, LABELS):.3f} | "
                     f"{kappa(f(a), f(g), sorted(set(fam.values()))):.3f} | "
                     f"{kappa(['C' if x == 'Clean' else 'H' for x in a], ['C' if x == 'Clean' else 'H' for x in g], ['C', 'H']):.3f} |")
    lines += ["", "## v2 disagreements with gold", "", "| ID | uid | gold | v2 | v2 reason |", "|---:|---|---|---|---|"]
    for r, lab in zip(gold, v2):
        if lab != r["gold_label"]:
            lines.append(f"| {r['audit_id']} | `{r['uid']}` | {r['gold_label']} | {lab} | {out[r['uid']]['why']} |")
    lines += ["", "## Pool label distribution (v2, N = %d)" % len(out), "", "| Label | n |", "|---|---:|"]
    dist = Counter(x["label"] for x in out.values())
    lines += [f"| {l} | {dist.get(l, 0)} |" for l in LABELS]
    (ROOT / "results" / "study").mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "study" / "labeler_v2_vs_gold.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:9]))
    print("pool dist", dict(dist))


if __name__ == "__main__":
    main()
