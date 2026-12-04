"""
traceback_classifier.py - Automated Traceback Classifier & Audit Pipeline
===========================================================================
Classifies failing AI code completions into the IEEE TSE 2026 paper's
canonical 8-type hallucination taxonomy (Table VII) by executing held-out
tests in an isolated sandbox, capturing runtime tracebacks, and applying
the paper's categorization rules:

Taxonomy Mapping:
  - ESH (External Source Hallucination):
      ImportError, ModuleNotFoundError (fictitious imports/modules).
  - IH  (Identifier Hallucination):
      NameError, UnboundLocalError (referencing non-existent variables/helpers).
  - SAH (Sub-element Access Hallucination):
      IndexError, KeyError, AttributeError (invalid index/key/attribute access).
  - DCH (Discrepant Calling Hallucination):
      TypeError (mismatched arguments count/types, calling non-callable).
  - LDH (Logical Deviation Hallucination):
      AssertionError when base tests pass but plus edge tests fail (subtle semantic bug).
  - LFH (Logical Failure Hallucination):
      AssertionError on prompt base tests, or runtime crash: TimeoutError,
      RecursionError, MemoryError, ZeroDivisionError, OverflowError, SyntaxError.
  - Clean:
      Passes 100% of base and plus test suites without errors.
"""

import csv
import json
import multiprocessing
import os
import random
import sys
import traceback
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)


# =====================================================================
# 1. Isolated Subprocess Sandbox Runner
# =====================================================================

def _subprocess_eval_worker(script_code: str, queue: multiprocessing.Queue):
    """Executes script_code in a clean subprocess and returns exception details."""
    try:
        exec_globals: Dict[str, Any] = {}
        exec(script_code, exec_globals)
        queue.put({"success": True, "exc_type": None, "exc_msg": None, "traceback": None})
    except Exception as e:
        queue.put({
            "success": False,
            "exc_type": type(e).__name__,
            "exc_msg": str(e),
            "traceback": traceback.format_exc()
        })


def run_isolated_test(script_code: str, timeout: float = 3.0) -> Dict[str, Any]:
    """
    Safely runs python test code in an isolated subprocess with a strict wall-clock timeout.
    Guarantees termination even if the code enters an infinite loop or recursion.
    """
    ctx = multiprocessing.get_context("spawn")
    queue = ctx.Queue()
    process = ctx.Process(target=_subprocess_eval_worker, args=(script_code, queue))
    process.start()
    process.join(timeout)

    if process.is_alive():
        process.terminate()
        process.join()
        return {
            "success": False,
            "exc_type": "TimeoutError",
            "exc_msg": f"Execution exceeded {timeout}s timeout (infinite loop or hang)",
            "traceback": f"TimeoutError: Execution exceeded {timeout}s timeout"
        }

    try:
        return queue.get(timeout=1.0)
    except Exception:
        return {
            "success": False,
            "exc_type": "RuntimeCrash",
            "exc_msg": "Process terminated abnormally without result",
            "traceback": "RuntimeCrash: Process crashed without traceback"
        }


# =====================================================================
# 2. Test Script Builder for HumanEval and MBPP
# =====================================================================

def build_test_script(rec: Any) -> Tuple[str, str]:
    """
    Constructs the test script for a DatasetRecord.
    Returns (test_script, test_mode: 'check_function' | 'canonical_assertions' | 'io_tests').
    """
    code = rec.code or ""
    metadata = getattr(rec, "metadata", {}) or {}
    held_out = metadata.get("held_out_tests", {}) or {}

    check_fn = held_out.get("check_function", "")
    entry_point = metadata.get("entry_point", "")
    canonical_asserts = held_out.get("canonical_assertions", [])
    io_tests = held_out.get("tests", [])

    # HumanEval style: check(entry_point)
    if check_fn and entry_point:
        script = f"{code}\n\n{check_fn}\ncheck({entry_point})\n"
        return script, "check_function"

    # MBPP style: canonical assertions
    if canonical_asserts:
        joined_asserts = "\n".join(canonical_asserts)
        script = f"{code}\n\n{joined_asserts}\n"
        return script, "canonical_assertions"

    # Fallback to compact I/O assertions if available
    lines = [code, ""]
    if entry_point:
        for t in io_tests:
            inp = t.get("input")
            exp = t.get("expected_output")
            if inp is not None:
                lines.append(f"assert {entry_point}(*{repr(inp)}) == {repr(exp)}")
    script = "\n".join(lines)
    return script, "io_tests"


# =====================================================================
# 3. Rule-Based Taxonomic Classifier
# =====================================================================

def classify_exception(
    exc_type: Optional[str],
    exc_msg: Optional[str],
    tb_str: Optional[str],
    base_status: str,
    plus_status: str,
    is_hallucinated: bool
) -> Dict[str, Any]:
    """
    Applies the paper's canonical classification rules to map execution outcomes
    into the 8 hallucination categories or Clean:

    - ESH: ImportError, ModuleNotFoundError
    - IH:  NameError, UnboundLocalError
    - SAH: IndexError, KeyError, AttributeError
    - DCH: TypeError
    - LDH: AssertionError on edge/plus tests when base tests passed
    - LFH: AssertionError on prompt base tests, or Timeout/Recursion/Runtime crash
    - Clean: Passed all base and plus tests
    """
    if not is_hallucinated or (base_status == "pass" and plus_status == "pass"):
        return {
            "category": "Clean",
            "type_code": "Clean",
            "error_type": "No Hallucination (passes base and plus tests)",
            "rationale": "Solution passed all base and held-out test suites without error."
        }

    if not exc_type:
        # If marked hallucinated by EvalPlus oracle but isolated runner had no exception
        # Check base vs plus status
        if base_status == "pass" and plus_status != "pass":
            return {
                "category": "LDH",
                "type_code": "LDH",
                "error_type": "Logical Deviation Hallucination (LDH)",
                "rationale": "Solution passed base prompt tests but failed plus edge tests."
            }
        return {
            "category": "LFH",
            "type_code": "LFH",
            "error_type": "Logical Failure Hallucination (LFH)",
            "rationale": "Solution failed basic prompt tests under EvalPlus oracle."
        }

    msg = exc_msg or ""

    # 1. External Source Hallucination (ESH)
    if exc_type in ("ImportError", "ModuleNotFoundError"):
        return {
            "category": "ESH",
            "type_code": "ESH",
            "error_type": "External Source Hallucination (ESH)",
            "rationale": f"Import/module failure: {exc_type}: {msg}"
        }

    # 2. Identifier Hallucination (IH)
    if exc_type in ("NameError", "UnboundLocalError"):
        return {
            "category": "IH",
            "type_code": "IH",
            "error_type": "Identifier Hallucination (IH)",
            "rationale": f"Unbound/undefined variable or identifier: {exc_type}: {msg}"
        }

    # 3. Sub-element Access Hallucination (SAH)
    if exc_type in ("IndexError", "KeyError", "AttributeError"):
        return {
            "category": "SAH",
            "type_code": "SAH",
            "error_type": "Sub-element Access Hallucination (SAH)",
            "rationale": f"Sub-element or attribute access error: {exc_type}: {msg}"
        }

    # 4. Discrepant Calling Hallucination (DCH)
    if exc_type == "TypeError":
        return {
            "category": "DCH",
            "type_code": "DCH",
            "error_type": "Discrepant Calling Hallucination (DCH)",
            "rationale": f"Type/signature mismatch or non-callable call: {exc_type}: {msg}"
        }

    # 5. Assertion Mismatch: Distinguish LDH (plus-only) from LFH (base fail)
    if exc_type == "AssertionError":
        if base_status == "pass" and plus_status != "pass":
            return {
                "category": "LDH",
                "type_code": "LDH",
                "error_type": "Logical Deviation Hallucination (LDH)",
                "rationale": "Passed basic prompt assertions but failed subtle edge assertions."
            }
        else:
            return {
                "category": "LFH",
                "type_code": "LFH",
                "error_type": "Logical Failure Hallucination (LFH)",
                "rationale": "Failed basic prompt-visible assertions."
            }

    # 6. Logical Failure Hallucination (LFH) - Runtime Crashes & Timeouts
    if exc_type in ("TimeoutError", "RecursionError", "MemoryError", "ZeroDivisionError", "OverflowError", "ValueError"):
        return {
            "category": "LFH",
            "type_code": "LFH",
            "error_type": "Logical Failure Hallucination (LFH)",
            "rationale": f"Runtime execution crash: {exc_type}: {msg}"
        }

    # Default fallback for unhandled exceptions
    return {
        "category": "LFH",
        "type_code": "LFH",
        "error_type": "Logical Failure Hallucination (LFH)",
        "rationale": f"Unhandled runtime exception: {exc_type}: {msg}"
    }


# =====================================================================
# 4. High-Level Record Classifier
# =====================================================================

def classify_record(rec: Any, timeout: float = 3.0) -> Dict[str, Any]:
    """
    Executes a DatasetRecord in the sandbox if hallucinated, captures the traceback,
    and returns full classification details.
    """
    metadata = getattr(rec, "metadata", {}) or {}
    base_status = metadata.get("base_status", "pass" if not rec.is_hallucinated else "fail")
    plus_status = metadata.get("plus_status", "pass" if not rec.is_hallucinated else "fail")
    is_hallu = getattr(rec, "is_hallucinated", False)

    # Clean records don't need re-execution
    if not is_hallu:
        cls_info = classify_exception(None, None, None, "pass", "pass", False)
        return {
            "task_id": rec.task_id,
            "dataset": rec.dataset,
            "model": metadata.get("model", "unknown"),
            "prompt": rec.prompt,
            "code": rec.code,
            "clean_code": getattr(rec, "clean_code", ""),
            "is_hallucinated": False,
            "base_status": "pass",
            "plus_status": "pass",
            "exception_type": None,
            "exception_message": None,
            "failing_traceback": None,
            "predicted_category": cls_info["category"],
            "error_type": cls_info["error_type"],
            "rationale": cls_info["rationale"],
        }

    # Hallucinated records: build script and run isolated execution
    script_code, mode = build_test_script(rec)
    run_res = run_isolated_test(script_code, timeout=timeout)

    exc_type = run_res.get("exc_type")
    exc_msg = run_res.get("exc_msg")
    tb_str = run_res.get("traceback")

    cls_info = classify_exception(exc_type, exc_msg, tb_str, base_status, plus_status, True)

    return {
        "task_id": rec.task_id,
        "dataset": rec.dataset,
        "model": metadata.get("model", "unknown"),
        "prompt": rec.prompt,
        "code": rec.code,
        "clean_code": getattr(rec, "clean_code", ""),
        "is_hallucinated": True,
        "base_status": base_status,
        "plus_status": plus_status,
        "exception_type": exc_type,
        "exception_message": exc_msg,
        "failing_traceback": tb_str,
        "predicted_category": cls_info["category"],
        "error_type": cls_info["error_type"],
        "rationale": cls_info["rationale"],
    }


def classify_all_records(records: List[Any], timeout: float = 3.0, verbose: bool = True) -> List[Dict[str, Any]]:
    """Classifies a list of DatasetRecord objects sequentially or with progress reporting."""
    results: List[Dict[str, Any]] = []
    total = len(records)
    for i, r in enumerate(records, 1):
        res = classify_record(r, timeout=timeout)
        results.append(res)
        if verbose and (i % 50 == 0 or i == total):
            print(f"[TracebackClassifier] Classified {i}/{total} records...")
    return results


# =====================================================================
# 5. Stratified 150-Sample Selection for Manual Audit
# =====================================================================

def select_stratified_audit_cohort(
    classified_records: List[Dict[str, Any]],
    total_samples: int = 150,
    seed: int = 42
) -> List[Dict[str, Any]]:
    """
    Selects a balanced, stratified cohort of 150 tasks across hallucination categories
    and across all evaluation models using a fixed random seed.

    Target Distribution for 150 samples:
      - Clean: ~45 (30%)
      - Hallucinated: ~105 (70%)
          - DCH: ~15 (TypeError argument/callable mismatches)
          - SAH: ~15 (Index/Key/Attribute errors)
          - IH:  ~15 (Name/Unbound identifier errors)
          - ESH: ~10 (Import/module errors)
          - LDH: ~25 (Assertion mismatches on plus tests)
          - LFH: ~25 (Basic assertion mismatches, timeouts, runtime crashes)
    """
    random.seed(seed)

    # Group records by predicted_category
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for r in classified_records:
        cat = r["predicted_category"]
        by_cat.setdefault(cat, []).append(r)

    # Shuffle each category deterministically
    for cat in by_cat:
        random.shuffle(by_cat[cat])

    target_allocations = {
        "Clean": 45,
        "LDH": 25,
        "LFH": 25,
        "DCH": 15,
        "SAH": 15,
        "IH": 15,
        "ESH": 10,
    }

    selected: List[Dict[str, Any]] = []

    # First pass: take up to target allocation
    for cat, target_n in target_allocations.items():
        available = by_cat.get(cat, [])
        take_n = min(len(available), target_n)
        selected.extend(available[:take_n])
        by_cat[cat] = available[take_n:]

    # Second pass: if any category had fewer than target, backfill from remaining hallucinated then clean
    shortfall = total_samples - len(selected)
    if shortfall > 0:
        pool = []
        for cat in ["LDH", "LFH", "DCH", "SAH", "IH", "ESH", "Clean"]:
            pool.extend(by_cat.get(cat, []))
        random.shuffle(pool)
        selected.extend(pool[:shortfall])

    # Assign sequential audit IDs and deterministic order
    selected = selected[:total_samples]
    random.shuffle(selected)
    for idx, item in enumerate(selected, 1):
        item["audit_id"] = idx
        item["human_label"] = ""  # To be filled by manual audit
        item["human_notes"] = ""  # To be filled by manual audit

    return selected


# =====================================================================
# 6. Audit Sheet Exporter (CSV & JSON)
# =====================================================================

def export_audit_sheet(
    audit_samples: List[Dict[str, Any]],
    csv_path: str,
    json_path: str
) -> None:
    """Exports the 150 audit cohort to a human-editable CSV and formatted JSON."""
    os.makedirs(os.path.dirname(os.path.abspath(csv_path)), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)

    fieldnames = [
        "audit_id",
        "task_id",
        "dataset",
        "model",
        "predicted_category",
        "human_label",
        "human_notes",
        "exception_type",
        "exception_message",
        "base_status",
        "plus_status",
        "failing_traceback",
        "prompt",
        "code",
        "clean_code"
    ]

    # Write CSV
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for sample in audit_samples:
            row = {k: sample.get(k, "") for k in fieldnames}
            # Truncate very long tracebacks for CSV readability
            if row["failing_traceback"] and len(str(row["failing_traceback"])) > 1000:
                row["failing_traceback"] = str(row["failing_traceback"])[:1000] + "... [truncated]"
            writer.writerow(row)

    # Write JSON
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(audit_samples, f, indent=2)

    print(f"[AuditPipeline] Exported {len(audit_samples)} audit samples to:")
    print(f"  - CSV:  {csv_path}")
    print(f"  - JSON: {json_path}")


# =====================================================================
# 7. Cohen's Kappa Inter-Annotator Agreement Calculator
# =====================================================================

def compute_cohen_kappa(csv_path: str) -> Dict[str, Any]:
    """
    Computes Cohen's Kappa (κ) between 'predicted_category' and 'human_label'
    from the completed audit CSV file.
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Audit CSV not found: {csv_path}")

    predictions = []
    human_labels = []

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            h_lbl = row.get("human_label", "").strip()
            p_lbl = row.get("predicted_category", "").strip()
            if h_lbl:
                predictions.append(p_lbl)
                human_labels.append(h_lbl)

    if not human_labels:
        print("[Kappa] No human labels found in CSV yet. Fill in 'human_label' column to compute kappa.")
        return {"n": 0, "kappa": None, "percent_agreement": None}

    n = len(human_labels)
    all_categories = sorted(list(set(predictions + human_labels)))

    # Observed agreement Po
    matches = sum(1 for p, h in zip(predictions, human_labels) if p == h)
    po = matches / n

    # Expected agreement Pe
    pe = 0.0
    for cat in all_categories:
        p_freq = sum(1 for p in predictions if p == cat) / n
        h_freq = sum(1 for h in human_labels if h == cat) / n
        pe += (p_freq * h_freq)

    kappa = (po - pe) / (1.0 - pe) if (1.0 - pe) != 0 else 1.0

    print("=" * 60)
    print("COHEN'S KAPPA INTER-ANNOTATOR AGREEMENT REPORT")
    print("=" * 60)
    print(f"Total Audited Samples Annotated: {n}")
    print(f"Observed Agreement (P_o):        {po * 100:.2f}% ({matches}/{n})")
    print(f"Expected Agreement (P_e):        {pe * 100:.2f}%")
    print(f"Cohen's Kappa (κ):               {kappa:.4f}")
    
    # Qualitative interpretation (Landis & Koch, 1977)
    if kappa >= 0.81:
        interp = "Almost Perfect Agreement"
    elif kappa >= 0.61:
        interp = "Substantial Agreement"
    elif kappa >= 0.41:
        interp = "Moderate Agreement"
    elif kappa >= 0.21:
        interp = "Fair Agreement"
    else:
        interp = "Slight / Poor Agreement"
    print(f"Interpretation:                  {interp}")
    print("=" * 60)

    return {
        "n": n,
        "observed_agreement": round(po, 4),
        "expected_agreement": round(pe, 4),
        "cohen_kappa": round(kappa, 4),
        "interpretation": interp,
        "categories": all_categories,
    }
