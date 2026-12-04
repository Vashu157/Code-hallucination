"""
generate_audit_dataset.py - End-to-End Pipeline for Traceback Classification & 150 Audit Generation
=====================================================================================================
1. Loads all 1,626 evaluated records across HumanEval+ and MBPP+ (6 models).
2. Classifies each failing record using the traceback classifier and isolated execution sandbox.
3. Selects a stratified, balanced audit cohort of 150 tasks (fixed seed=42).
4. Exports data/audit_150_samples.csv and data/audit_150_samples.json.
5. Prints category distributions and audit instructions.
"""

import os
import sys
import time
from typing import Dict, List, Any
from collections import Counter

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

from dataset_loaders import load_evalplus
from traceback_classifier import (
    classify_record,
    select_stratified_audit_cohort,
    export_audit_sheet,
)

DATASET_CONFIGS = [
    {"dataset": "humaneval", "model": "chatgpt"},
    {"dataset": "humaneval", "model": "starcoder"},
    {"dataset": "humaneval", "model": "code-llama-7b"},
    {"dataset": "mbpp", "model": "gpt-3.5-turbo"},
    {"dataset": "mbpp", "model": "deepseek-coder"},
    {"dataset": "mbpp", "model": "starcoder"},
]


def run_classification_and_audit_generation():
    print("=" * 80)
    print("STARTING TRACEBACK CLASSIFICATION & STRATIFIED AUDIT GENERATION")
    print("=" * 80)

    # 1. Load all records
    all_records = []
    for cfg in DATASET_CONFIGS:
        ds = cfg["dataset"]
        model = cfg["model"]
        print(f"Loading {ds.upper()} | Model: {model}...")
        recs = load_evalplus(dataset=ds, model=model, test_condition="zero", base_only=False, auto_fetch=False)
        all_records.extend(recs)
        print(f"  Loaded {len(recs)} records.")

    print(f"\nTotal loaded records: {len(all_records)}")

    # 2. Classify records
    print("\nRunning Traceback & Exception Classifier across all records...")
    t0 = time.time()
    classified_results: List[Dict[str, Any]] = []

    clean_count = 0
    hallu_count = 0

    for i, r in enumerate(all_records, 1):
        c_res = classify_record(r, timeout=2.5)
        classified_results.append(c_res)
        if c_res["is_hallucinated"]:
            hallu_count += 1
        else:
            clean_count += 1

        if i % 100 == 0 or i == len(all_records):
            print(f"  Progress: {i}/{len(all_records)} (Clean: {clean_count}, Hallucinated: {hallu_count})")

    elapsed = time.time() - t0
    print(f"Classification completed in {elapsed:.1f}s.")

    # 3. Overall Category Distribution
    cat_counts = Counter(r["predicted_category"] for r in classified_results)
    print("\n" + "=" * 80)
    print("CLASSIFIED HALLUCINATION CATEGORY DISTRIBUTION (ALL 1,626 RECORDS)")
    print("=" * 80)
    header = f"{'Category':<10} {'Name':<42} {'Count':<8} {'Percent':<8}"
    print(header)
    print("-" * 80)
    cat_names = {
        "Clean": "No Hallucination (Passed Base + Plus)",
        "LDH": "Logical Deviation Hallucination (Plus Fail)",
        "LFH": "Logical Failure Hallucination (Base Fail/Crash)",
        "DCH": "Discrepant Calling Hallucination (TypeError)",
        "SAH": "Sub-element Access Hallucination (Index/Key/Attr)",
        "IH":  "Identifier Hallucination (NameError)",
        "ESH": "External Source Hallucination (ImportError)",
    }
    for cat in ["Clean", "LDH", "LFH", "DCH", "SAH", "IH", "ESH"]:
        cnt = cat_counts.get(cat, 0)
        pct = (cnt / len(classified_results)) * 100
        print(f"{cat:<10} {cat_names.get(cat, 'Unknown'):<42} {cnt:<8} {pct:5.1f}%")
    print("=" * 80)

    # 4. Select Stratified 150 Cohort
    print("\nSelecting Stratified 150-Sample Audit Cohort (seed=42)...")
    audit_cohort = select_stratified_audit_cohort(classified_results, total_samples=150, seed=42)

    cohort_cats = Counter(r["predicted_category"] for r in audit_cohort)
    cohort_models = Counter(f"{r['dataset']}/{r['model']}" for r in audit_cohort)

    print("\n" + "=" * 80)
    print("STRATIFIED AUDIT COHORT COMPOSITION (150 SAMPLES)")
    print("=" * 80)
    print("Category Breakdown in Audit Cohort:")
    for cat, cnt in cohort_cats.most_common():
        print(f"  - {cat:<6}: {cnt:>2} samples ({cnt/len(audit_cohort)*100:4.1f}%)")

    print("\nModel Representation in Audit Cohort:")
    for mod, cnt in cohort_models.most_common():
        print(f"  - {mod:<32}: {cnt:>2} samples")
    print("=" * 80)

    # 5. Export Audit Sheets
    csv_out = os.path.join(PROJECT_ROOT, "data", "audit_150_samples.csv")
    json_out = os.path.join(PROJECT_ROOT, "data", "audit_150_samples.json")
    export_audit_sheet(audit_cohort, csv_out, json_out)

    print("\nAudit sheet generation complete!")
    return audit_cohort


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    run_classification_and_audit_generation()
