"""
detect_study.py — the detector side of the replication study.

Every detector maps one sample (prompt, code, entry_point, visible tests) to
    {"flag": bool, "types": [taxonomy codes], "evidence": {...}}
and NEVER sees the held-out EvalPlus inputs or the reference solution.

Detectors
---------
static          SSA static analyser (static_analysis.detect_hallucinations)            [paper: O1]
dyn_llm         Algorithm 3, black-box LLM tests from the requirement only               [paper: O2]
dyn_visible     execute the examples already written in the prompt (no LLM)
dyn_mut         dyn_visible + type-aware mutants of those examples, crash-only (no LLM)
selfcheck       SelfCheckGPT-style: k sampled solutions, LLM judges consistency           [baseline]
sac3            SAC3-style: paraphrased questions -> solutions, LLM cross-check          [baseline]

Combinations (SDHD = static U dynamic) and the proposed refinements are assembled in
run_study.py from the cached per-detector outputs (results/study/raw/*.jsonl).
"""

from __future__ import annotations

import ast
import json
import pickle
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import llm_client

ROOT = Path(__file__).parent
HARNESS = ROOT / "exec_harness.py"

STDLIB_MODULES = {
    "math", "re", "itertools", "collections", "heapq", "functools", "operator", "string", "random",
    "statistics", "bisect", "datetime", "time", "sys", "os", "json", "copy", "fractions", "decimal",
    "cmath", "typing", "array", "hashlib", "struct", "numpy", "np", "pandas", "pd",
}


# =====================================================================
# Test execution
# =====================================================================

def run_tests(code: str, tests: List[dict], limit_s: float = 3.0) -> dict:
    """Execute tests against code in a fresh child process (see exec_harness.py)."""
    job = {"code": code, "tests": tests, "limit_s": limit_s}
    try:
        cp = subprocess.run(
            [sys.executable, str(HARNESS)],
            input=pickle.dumps(job),
            capture_output=True,
            timeout=30 + limit_s * (len(tests) + 1),
        )
        out = json.loads(cp.stdout.decode("utf-8", "replace") or "{}")
    except subprocess.TimeoutExpired:
        out = {"load_error": None, "results": [{"status": "timeout"}], "covered": []}
    except json.JSONDecodeError:
        out = {"load_error": {"exc_type": "HarnessCrash", "exc_msg": "", "gen_line": None, "in_generated": False},
               "results": [], "covered": []}
    out.setdefault("results", [])
    out.setdefault("covered", [])
    return out


# =====================================================================
# Prompt-visible tests (no LLM, no held-out data)
# =====================================================================

def _balanced_call(text: str, start: int) -> int:
    """Index just past the ')' that closes the '(' found at/after `start`, or -1."""
    i = text.find("(", start)
    if i < 0:
        return -1
    depth, q = 0, None
    for j in range(i, len(text)):
        ch = text[j]
        if q:
            if ch == "\\":
                continue
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return j + 1
    return -1


def _parses(src: str) -> bool:
    try:
        ast.parse(src, mode="eval")
        return True
    except SyntaxError:
        return False


def assertion_to_test(assertion: str, entry: str = "") -> Optional[dict]:
    """Normalise a prompt example into {"call", "expected"}; None if it cannot be parsed reliably.

    Handles the forms found in HumanEval/MBPP prompts: `assert f(x) == y`, `>>> f(x) == y`,
    `f(x) ==> y`, `f(x) => y`, `f(x) -> y`, `f(x) ➞ y`, `for f(x) == y`.
    """
    text = assertion.strip()
    if text.startswith("assert "):
        text = text[len("assert "):]
    text = text.replace("➞", "==>").lstrip("> ").strip()
    if text.startswith("for "):
        text = text[4:]
    if entry:
        k = text.find(entry + "(")
        if k < 0:
            return None
        text = text[k:]
        end = _balanced_call(text, len(entry))
        if end < 0:
            return None
        call, rest = text[:end], text[end:].strip()
        m = re.match(r"^(==>|=>|->|==|is)\s*(.+)$", rest, re.S)
        if not m:
            return None
        expected = m.group(2).strip().rstrip(".,;")
        if m.group(1) == "is" and expected not in ("True", "False", "None"):
            return None
    else:
        try:
            node = ast.parse(text, mode="eval").body
            if not (isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq)):
                return None
            call, expected = ast.unparse(node.left), ast.unparse(node.comparators[0])
        except SyntaxError:
            return None
    if not (_parses(call) and _parses(expected)):
        return None
    return {"call": call, "expected": expected, "raises": None, "crash_only": False,
            "raw_assert": None, "origin": "visible"}


def visible_tests(sample: dict) -> List[dict]:
    out, seen = [], set()
    for t in sample.get("visible_tests", []):
        if not t.get("assertion"):
            continue
        vt = assertion_to_test(t["assertion"], sample.get("entry_point", ""))
        if vt and vt["call"] not in seen:
            seen.add(vt["call"])
            out.append(vt)
    return out


# =====================================================================
# Type-aware mutation (EvalPlus-style, structure-preserving vs boundary)
# =====================================================================

def _mutate_value(v) -> List[tuple]:
    """Return [(mutant, kind)] where kind is 'value' (in-shape) or 'boundary' (empty/zero)."""
    out = []
    if isinstance(v, bool):
        out.append((not v, "value"))
    elif isinstance(v, int):
        out += [(v + 1, "value"), (v - 1 if v > 1 else v + 2, "value"), (v * 2 + 1, "value")]
        out.append((0, "boundary"))
    elif isinstance(v, float):
        out += [(v * 1.5 + 0.5, "value"), (round(v / 2, 3), "value"), (0.0, "boundary")]
    elif isinstance(v, str):
        if v:
            out += [(v[::-1], "value"), (v + v[0], "value"), (v.swapcase(), "value")]
        out.append(("", "boundary"))
    elif isinstance(v, (list, tuple)):
        t = type(v)
        if v:
            out += [(t(v[::-1]), "value"), (t(list(v) + [v[0]]), "value")]
            if len(v) > 1:
                out.append((t(v[1:]), "value"))
            for m, k in _mutate_value(v[0]):
                if k == "value":
                    out.append((t([m] + list(v[1:])), "value"))
                    break
        out.append((t(), "boundary"))
    elif isinstance(v, dict):
        if v:
            k0 = next(iter(v))
            out.append(({k: v[k] for k in list(v)[1:]}, "value"))
        out.append(({}, "boundary"))
    elif isinstance(v, set):
        if v:
            out.append((set(list(v)[1:]), "value"))
        out.append((set(), "boundary"))
    return out


def mutation_tests(sample: dict, k: int = 10, include_boundary: bool = False) -> List[dict]:
    seen, tests = set(), []
    for vt in visible_tests(sample):
        if not vt["call"]:
            continue
        try:
            call = ast.parse(vt["call"], mode="eval").body
            if not isinstance(call, ast.Call) or call.keywords:
                continue
            fname = ast.unparse(call.func)
            args = [ast.literal_eval(a) for a in call.args]
        except Exception:
            continue
        for i, a in enumerate(args):
            for m, kind in _mutate_value(a):
                if kind == "boundary" and not include_boundary:
                    continue
                new = list(args)
                new[i] = m
                src = f"{fname}({', '.join(repr(x) for x in new)})"
                if src in seen or src == vt["call"]:
                    continue
                seen.add(src)
                tests.append({"call": src, "expected": None, "raises": None, "crash_only": True,
                              "raw_assert": None, "origin": f"mutant_{kind}"})
    # deterministic interleave so the first k cover different args/kinds
    return tests[:k]


# =====================================================================
# Runtime-evidence -> taxonomy (used by the *refined* typing, not by paper SDHD)
# =====================================================================

def defined_functions(code: str) -> List[str]:
    try:
        return [n.name for n in ast.walk(ast.parse(code)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    except Exception:
        return []


def has_executable_impl(code: str, entry: str) -> bool:
    """False for: syntax error, no def at all, or entry function whose body is only pass/.../docstring."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == entry:
            body = [s for s in n.body if not (isinstance(s, ast.Expr) and isinstance(getattr(s, "value", None), ast.Constant))]
            return any(not isinstance(s, ast.Pass) for s in body)
    return bool(defined_functions(code))


def is_recursive(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for f in ast.walk(tree):
        if isinstance(f, ast.FunctionDef):
            for c in ast.walk(f):
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == f.name:
                    return True
    return False


def type_from_exception(exc_type: str, exc_msg: str, code: str, entry: str, in_generated: bool = True) -> str:
    msg = exc_msg or ""
    if exc_type in ("SyntaxError", "IndentationError", "TabError"):
        return "LFH"
    if exc_type in ("ImportError", "ModuleNotFoundError"):
        return "ESH"
    if not in_generated and entry and entry not in defined_functions(code):
        # the call site resolved `entry` to something else (e.g. builtin `sum`) or to nothing:
        # the requested function was never defined under its required name
        return "IH" if has_executable_impl(code, entry) else "LFH"
    if exc_type in ("NameError", "UnboundLocalError"):
        m = re.search(r"name '([^']+)'", msg)
        name = m.group(1) if m else ""
        if name == entry and not in_generated:
            return "IH" if defined_functions(code) and has_executable_impl(code, entry) else "LFH"
        if name in STDLIB_MODULES:
            return "ESH"
        return "IH"
    if exc_type == "AttributeError":
        if msg.startswith("module "):
            return "ESH"
        return "DCH"
    if exc_type in ("IndexError", "KeyError"):
        return "SAH"
    if exc_type in ("TypeError", "ValueError"):
        if "range() arg 3 must not be zero" in msg or "slice step cannot be zero" in msg:
            return "SAH"
        if re.search(r"(positional argument|required argument|unexpected keyword)", msg) and not in_generated:
            return "IH"
        return "DCH"
    if exc_type in ("RecursionError", "MemoryError"):
        return "PCH"  # physical constraint (stack / memory limit), per CodeHalu's definition
    if exc_type in ("OverflowError", "ZeroDivisionError"):
        return "CBH"
    return "LFH"


def type_runtime_evidence(run: dict, code: str, entry: str) -> List[str]:
    """Refined typing: the taxonomy label implied by what actually happened at runtime."""
    if not has_executable_impl(code, entry):
        return ["LFH"]
    types = []
    le = run.get("load_error")
    if le:
        types.append(type_from_exception(le["exc_type"], le["exc_msg"], code, entry, le.get("in_generated", True)))
    for r in run.get("results", []):
        st = r["status"]
        if st == "fail":
            types.append("LDH")
        elif st == "error":
            types.append(type_from_exception(r.get("exc_type", ""), r.get("exc_msg", ""), code, entry, r.get("in_generated", True)))
        elif st == "timeout":
            types.append("PCH")  # time limit = physical constraint, recursive or not
    # most specific first: a crash type outranks a plain wrong answer
    order = ["ESH", "IH", "DCH", "SAH", "CBH", "PCH", "LFH", "LDH"]
    uniq = sorted(set(types), key=order.index)
    return uniq[:1]


def type_paper(run: dict) -> List[str]:
    """Paper SDHD dynamic typing: wrong output -> LDH, anything that crashes/hangs -> LFH."""
    t = set()
    if run.get("load_error"):
        t.add("LFH")
    for r in run.get("results", []):
        if r["status"] == "fail":
            t.add("LDH")
        elif r["status"] in ("error", "timeout"):
            t.add("LFH")
    return sorted(t)


def run_flags(run: dict) -> bool:
    return bool(run.get("load_error")) or any(r["status"] in ("fail", "error", "timeout") for r in run.get("results", []))


# =====================================================================
# Static detector
# =====================================================================

def detect_static(sample: dict) -> dict:
    from static_analysis import detect_hallucinations
    from sdhd_pipeline import get_type_code

    try:
        dets = detect_hallucinations(sample["code"])
    except Exception as e:  # analyser crash on odd code is itself recorded
        return {"flag": False, "types": [], "evidence": {"analyser_error": str(e)[:200], "findings": []}}
    findings = [{"type": get_type_code(d.get("error_type") or d.get("type_code") or ""),
                 "line": d.get("line_number"), "var": d.get("variable_name") or d.get("location"),
                 "detail": str(d.get("detail") or d.get("message") or "")[:200]} for d in dets]
    findings = [f for f in findings if f["type"] != "UNKNOWN"]
    return {"flag": bool(findings), "types": sorted({f["type"] for f in findings}), "evidence": {"findings": findings}}


# =====================================================================
# LLM-free dynamic detectors
# =====================================================================

def detect_dyn_visible(sample: dict) -> dict:
    tests = visible_tests(sample)
    run = run_tests(sample["code"], tests) if tests else {"load_error": None, "results": [], "covered": []}
    if not tests:  # still load the module: import/syntax errors are observable without tests
        run = run_tests(sample["code"], [])
    return {"flag": run_flags(run), "types": type_paper(run), "evidence": {"n_tests": len(tests), "run": run}}


def detect_dyn_mut(sample: dict, include_boundary: bool = False) -> dict:
    tests = visible_tests(sample) + mutation_tests(sample, include_boundary=include_boundary)
    run = run_tests(sample["code"], tests)
    return {"flag": run_flags(run), "types": type_paper(run),
            "evidence": {"n_tests": len(tests), "origins": [t["origin"] for t in tests], "run": run}}


# =====================================================================
# Algorithm 3 with an LLM (paper-faithful, black-box)
# =====================================================================

REQ_PROMPT = """You are a software requirements analyst. Read the user requirement below and extract a
structured specification for the function it asks for. Do not write the implementation.

User requirement:
{prompt}

The function under test is called `{entry}` with signature: {signature}

Return a JSON object with keys:
"function_name", "parameters" (list of {{"name","type","constraints"}}), "return_type",
"preconditions", "postconditions", "boundary_conditions" (list of strings), "exceptions" (list of strings)."""

TEST_PROMPT = """You are a QA engineer doing BLACK-BOX testing (no implementation is available).
Using Equivalence Class Partitioning and Boundary Value Analysis, write {n} distinct test cases for the
function specified below. Only use inputs that satisfy the stated preconditions unless the spec says an
exception must be raised.

Specification:
{req}
{feedback}
Return a JSON array of {n} objects, each with:
  "call": a Python expression calling the function, e.g. "{entry}(...)" (use Python literals; tuples allowed)
  "expected": the expected return value as a Python literal string, or null if an exception is expected
  "raises": the expected exception class name, or null
  "technique": "ECP" or "BVA"
"""


def _signature(code: str, entry: str) -> str:
    try:
        for n in ast.walk(ast.parse(code)):
            if isinstance(n, ast.FunctionDef) and n.name == entry:
                return f"def {entry}({ast.unparse(n.args)})"
    except Exception:
        pass
    return f"{entry}(...)"


def _clean_llm_tests(raw: Any, entry: str) -> List[dict]:
    tests, seen = [], set()
    if isinstance(raw, dict):
        raw = next((v for v in raw.values() if isinstance(v, list)), [])
    for t in raw if isinstance(raw, list) else []:
        if not isinstance(t, dict) or not isinstance(t.get("call"), str):
            continue
        call = t["call"].strip()
        try:
            node = ast.parse(call, mode="eval").body
            if not (isinstance(node, ast.Call) and ast.unparse(node.func) == entry):
                continue
        except SyntaxError:
            continue
        exp = t.get("expected")
        raises = t.get("raises") or None
        if raises is None and exp is None:
            continue
        if exp is not None and not isinstance(exp, str):
            exp = repr(exp)
        if call in seen:
            continue
        seen.add(call)
        tests.append({"call": call, "expected": exp, "raises": raises, "crash_only": False,
                      "raw_assert": None, "origin": f"llm_{t.get('technique', '?')}"})
    return tests


def detect_dyn_llm(sample: dict, c_min: int = 10, i_max: int = 3, n_per_round: int = 12) -> dict:
    """Algorithm 3. TestCases is a UNION across rounds (line 10), so a failing test is never
    discarded; once a failure is observed the verdict is fixed (POTENTIAL_HALLUCINATION) and we
    stop spending LLM calls — later rounds could only add evidence, never flip the verdict."""
    entry = sample["entry_point"]
    sig = _signature(sample["code"], entry)
    req = llm_client.generate_json(REQ_PROMPT.format(prompt=sample["prompt"].strip(), entry=entry, signature=sig),
                                   temperature=0.0)
    tests: List[dict] = []
    feedback, rounds, run = "", 0, None
    for i in range(i_max):
        rounds = i + 1
        raw = llm_client.generate_json(
            TEST_PROMPT.format(n=n_per_round, req=json.dumps(req, indent=1), entry=entry, feedback=feedback),
            temperature=0.7, salt=f"round{i}")
        new = _clean_llm_tests(raw, entry)
        have = {t["call"] for t in tests}
        tests += [t for t in new if t["call"] not in have]
        if len(tests) < c_min:
            feedback = f"\nPrevious attempt yielded only {len(tests)} valid unique tests; at least {c_min} are required.\n"
            continue
        run = run_tests(sample["code"], tests)
        if not run_flags(run):
            return {"flag": False, "types": [], "evidence": {"verdict": "NO_HALLUCINATION", "rounds": rounds,
                                                            "n_tests": len(tests), "tests": tests, "run": run, "req": req}}
        break
    if run is None:  # never reached C_min: Algorithm 3 returns POTENTIAL_HALLUCINATION after I_max
        run = run_tests(sample["code"], tests) if tests else {"load_error": None, "results": [], "covered": []}
        return {"flag": True, "types": type_paper(run) or ["LFH"],
                "evidence": {"verdict": "POTENTIAL_HALLUCINATION(coverage)", "rounds": rounds,
                             "n_tests": len(tests), "tests": tests, "run": run, "req": req}}
    return {"flag": True, "types": type_paper(run), "evidence": {"verdict": "POTENTIAL_HALLUCINATION", "rounds": rounds,
                                                                "n_tests": len(tests), "tests": tests, "run": run, "req": req}}


# =====================================================================
# Baselines (LLM)
# =====================================================================

GEN_PROMPT = """Write a correct, self-contained Python solution for the task below. The function must be named
`{entry}`. Return only the code in a ```python block.

{prompt}"""

JUDGE_PROMPT = """You are checking whether a candidate program is consistent with several independently written
reference attempts for the same task. For EACH reference, answer whether the candidate computes the same
input/output behaviour on valid inputs (ignore style, naming and efficiency).

Task:
{prompt}

Candidate:
```python
{code}
```

{refs}

Return a JSON object {{"verdicts": [list of "yes"/"no", one per reference, in order]}}."""

PARA_PROMPT = """Rewrite the following programming task in {n} different ways that keep EXACTLY the same meaning,
function name `{entry}`, inputs and outputs. Keep any examples. Return a JSON array of {n} strings.

{prompt}"""


def _consistency(prompt: str, code: str, refs: List[str], salt: str) -> dict:
    refs_txt = "\n\n".join(f"Reference {i + 1}:\n```python\n{r}\n```" for i, r in enumerate(refs))
    data = llm_client.generate_json(JUDGE_PROMPT.format(prompt=prompt.strip(), code=code, refs=refs_txt),
                                    temperature=0.0, salt=salt)
    v = data.get("verdicts", []) if isinstance(data, dict) else data
    v = [str(x).strip().lower().startswith("y") for x in v][: len(refs)]
    incons = 1.0 - (sum(v) / len(v)) if v else 0.5
    return {"verdicts": v, "inconsistency": incons}


def detect_selfcheck(sample: dict, k: int = 4, threshold: float = 0.5) -> dict:
    """SelfCheckGPT (Manakul et al. 2023), prompt variant, adapted to code: sample k stochastic
    solutions; the LLM judges candidate-vs-sample consistency; score = fraction inconsistent."""
    gens = llm_client.generate(GEN_PROMPT.format(entry=sample["entry_point"], prompt=sample["prompt"].strip()),
                               temperature=0.7, candidate_count=k)
    refs = [llm_client.extract_code(g) for g in gens]
    c = _consistency(sample["prompt"], sample["code"], refs, salt="selfcheck")
    return {"flag": c["inconsistency"] >= threshold, "types": [], "score": c["inconsistency"],
            "evidence": {"verdicts": c["verdicts"]}}


def detect_sac3(sample: dict, n_para: int = 2, per_q: int = 2, threshold: float = 0.5) -> dict:
    """SAC3 (Zhang et al. 2023) adapted to code: question-level perturbation (paraphrases), answers
    sampled per paraphrase, then semantic cross-check of the candidate against all of them."""
    entry = sample["entry_point"]
    paras = llm_client.generate_json(PARA_PROMPT.format(n=n_para, entry=entry, prompt=sample["prompt"].strip()),
                                     temperature=0.0)
    if isinstance(paras, dict):
        paras = next((v for v in paras.values() if isinstance(v, list)), [])
    paras = [p for p in paras if isinstance(p, str)][:n_para] or [sample["prompt"]]
    refs = []
    for j, p in enumerate(paras):
        gens = llm_client.generate(GEN_PROMPT.format(entry=entry, prompt=p), temperature=0.7,
                                   candidate_count=per_q, salt=f"sac3_{j}")
        refs += [llm_client.extract_code(g) for g in gens]
    c = _consistency(sample["prompt"], sample["code"], refs, salt="sac3")
    return {"flag": c["inconsistency"] >= threshold, "types": [], "score": c["inconsistency"],
            "evidence": {"verdicts": c["verdicts"], "n_paraphrases": len(paras)}}


DETECTORS = {
    "static": detect_static,
    "dyn_visible": detect_dyn_visible,
    "dyn_mut": detect_dyn_mut,
    "dyn_mut_b": lambda s: detect_dyn_mut(s, include_boundary=True),
    "dyn_llm": detect_dyn_llm,
    "selfcheck": detect_selfcheck,
    "sac3": detect_sac3,
}
LLM_DETECTORS = {"dyn_llm", "selfcheck", "sac3"}
