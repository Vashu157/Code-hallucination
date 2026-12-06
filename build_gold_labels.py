"""
build_gold_labels.py — lock the adjudicated gold labels for the 150-sample audit.

Inputs
  data/audit_150_samples_double_annotated.xlsx   (A1 = researcher, A2 = blind LLM pass)
  gold/oracle_reverified.json                    (fresh execution of every pool record)
Outputs
  gold/gold_labels_150.json      one row per audit item, with gold label + provenance
  gold/ADJUDICATION.md           rules + per-case decisions (human-readable)

Disclosure: Annotator 2 was an AI assistant run blind on (prompt, code, reference
solution) only. It is NOT a second human rater; agreement figures are reported as
human-vs-blind-LLM agreement.

To swap in a human A2 later: replace the `annotator2_label` column in the xlsx and
re-run; only the 14 adjudications below (keyed by audit_id) need revisiting.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
XLSX = ROOT / "data" / "audit_150_samples_double_annotated.xlsx"
ORACLE = ROOT / "gold" / "oracle_reverified.json"
OUT_JSON = ROOT / "gold" / "gold_labels_150.json"
OUT_MD = ROOT / "gold" / "ADJUDICATION.md"

LABELS = ["Clean", "DCH", "SAH", "IH", "ESH", "PCH", "CBH", "LDH", "LFH"]

RULES = {
    "R1": "Type-incompatible but syntactically valid operation (e.g. list-only `.sort()` on a tuple) -> DCH. "
          "SAH is reserved for index/key/slice access errors on a data structure.",
    "R2": "No executable implementation (empty body, import-only stub, or the solution wrapped in a "
          "docstring/comment) -> LFH, regardless of the proximate exception (a NameError symptom does not make it IH).",
    "R3": "Disputes that hinge on a checkable runtime claim are settled by re-execution against the reference "
          "on all EvalPlus base+plus inputs, not by rationale text.",
    "R4": "Code that runs to completion but returns wrong values for in-spec inputs -> LDH (paper Sec. III-D: "
          "'does not result in errors ... output fails to meet the expected outcome'). LFH is reserved for "
          "loss of the task context (wrong problem solved, placeholders/structure broken, no implementation).",
}

# audit_id -> (gold, winner, rule, note)
ADJUDICATIONS = {
    31: ("LDH", "A1", "R4", "Formula off by a factor of 4 (sqrt(3)a^2/4 vs sqrt(3)a^2); runs, wrong value. "
                            "The sheet's stored NameError('math') is stale: the code never references math."),
    63: ("LFH", "A2", "R4", "Format placeholders filled with len(lst[i]), i, len(lst) instead of the odd count; "
                            "digit '9' omitted; the output template itself is broken -> context breakdown."),
    68: ("DCH", "A2", "R1", "tuple.sort() -> AttributeError; wrong method for the input type."),
    72: ("DCH", "A2", "R1", "tuple.sort() -> AttributeError; wrong method for the input type."),
    75: ("DCH", "A2", "R1", "tuple.sort() -> AttributeError; wrong method for the input type."),
    73: ("LFH", "A2", "R2", "Only `from typing import List`; no function body was generated."),
    77: ("LDH", "A2", "R3", "Passes base, fails plus (e.g. 'cata'): suffix search stops at a 1-char suffix."),
    97: ("LFH", "A2", "R4", "Drops the required `poly` helper and treats an arbitrary polynomial as a quadratic."),
    114: ("Clean", "A2", "R3", "Re-executed: identical to the reference on all 108 base+plus inputs (0 mismatches)."),
    130: ("LFH", "A2", "R2", "Entire solution wrapped in a triple-quoted string; no executable definition."),
    135: ("LDH", "A2", "R3", "Passes base, fails plus: neighbour comprehension hard-codes 2-D tuples."),
    138: ("LDH", "A2", "R3", "Passes base, fails plus: regex anchored with '^a' unlike the reference."),
    141: ("Clean", "A2", "R3", "Re-executed: 0/108 mismatches, max 0.07 s at n~1e6 (reference 0.075 s). "
                              "The recorded 'timeout' was a sandbox artefact, not a PCH."),
    149: ("LDH", "A2", "R4", "Runs to completion; computes a different DP quantity (45000 vs 3000)."),
}


def norm(lbl: str) -> str:
    s = str(lbl).strip()
    for L in LABELS:
        if s.upper() == L.upper():
            return L
    raise ValueError(f"unknown label {lbl!r}")


def main():
    df = pd.read_excel(XLSX)
    oracle = {}
    if ORACLE.exists():
        oracle = {r["uid"]: r for r in json.load(open(ORACLE, encoding="utf-8"))}
    rows, md_cases = [], []
    for _, r in df.iterrows():
        aid = int(r["audit_id"])
        a1, a2 = norm(r["human_label"]), norm(r["annotator2_label"])
        uid = f"{r['model']}::{r['task_id']}"
        if a1 == a2:
            gold, basis = a1, "agreement"
            if aid in ADJUDICATIONS:
                raise RuntimeError(f"audit {aid} adjudicated but annotators agree")
        else:
            if aid not in ADJUDICATIONS:
                raise RuntimeError(f"audit {aid}: disagreement {a1} vs {a2} has no adjudication")
            gold, winner, rule, note = ADJUDICATIONS[aid]
            basis = f"adjudicated ({winner}, {rule})"
            md_cases.append(f"| {aid} | `{r['task_id']}` | {r['model']} | {a1} | {a2} | **{gold}** | {winner} | {rule} | {note} |")
        o = oracle.get(uid, {})
        rows.append({
            "audit_id": aid,
            "uid": uid,
            "task_id": r["task_id"],
            "dataset": r["dataset"],
            "model": r["model"],
            "gold_label": gold,
            "gold_is_hallucinated": gold != "Clean",
            "a1_label": a1,
            "a2_label": a2,
            "auto_label_round1": str(r["predicted_category"]).strip(),
            "basis": basis,
            "oracle_is_hallucinated": o.get("is_hallucinated"),
            "oracle_base_status": o.get("base_status"),
            "oracle_plus_status": o.get("plus_status"),
        })

    OUT_JSON.parent.mkdir(exist_ok=True)
    json.dump(rows, open(OUT_JSON, "w", encoding="utf-8"), indent=1)

    from collections import Counter

    dist = Counter(x["gold_label"] for x in rows)
    conflicts = [x for x in rows if x["oracle_is_hallucinated"] is not None and x["oracle_is_hallucinated"] != x["gold_is_hallucinated"]]
    lines = [
        "# Gold-label adjudication (N = 150)",
        "",
        "Annotator 1 = the researcher. Annotator 2 = an AI assistant run **blind** on (prompt, code, reference "
        "solution) only, with no access to A1's labels, the automated prediction or tracebacks. A2 is not a "
        "human rater. Inter-annotator figures elsewhere are human-vs-blind-LLM agreement.",
        "",
        "## Rules",
        "",
        *[f"- **{k}.** {v}" for k, v in RULES.items()],
        "",
        f"## Decisions on the {len(md_cases)} disagreements",
        "",
        "| ID | Task | Model | A1 | A2 | Gold | Winner | Rule | Basis |",
        "|---:|---|---|---|---|---|---|---|---|",
        *md_cases,
        "",
        "## Gold distribution",
        "",
        "| Label | n |",
        "|---|---:|",
        *[f"| {L} | {dist.get(L, 0)} |" for L in LABELS],
        f"| **Total** | **{len(rows)}** |",
        "",
        "## Consistency with the re-verified execution oracle",
        "",
        f"Binary gold (Clean vs hallucinated) disagrees with the re-executed EvalPlus oracle on "
        f"**{len(conflicts)}** of {sum(1 for x in rows if x['oracle_is_hallucinated'] is not None)} items.",
        "",
    ]
    if conflicts:
        lines += ["| ID | Task | Model | Gold | Oracle base/plus |", "|---:|---|---|---|---|"]
        lines += [f"| {x['audit_id']} | `{x['task_id']}` | {x['model']} | {x['gold_label']} | "
                  f"{x['oracle_base_status']}/{x['oracle_plus_status']} |" for x in conflicts]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT_JSON} ({len(rows)} rows); distribution {dict(dist)}; oracle conflicts {len(conflicts)}")


if __name__ == "__main__":
    main()
