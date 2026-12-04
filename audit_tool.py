"""
audit_tool.py - Interactive CLI Tool for Manual Sample Auditing (150 Samples)
=============================================================================
Provides a clean, terminal-based review interface for the 150 stratified samples:
- Displays problem prompt, model-generated code, execution exception, and traceback.
- Displays the automated traceback classifier prediction.
- Prompts for your human audit label: Clean, DCH, SAH, IH, ESH, LDH, LFH (or press Enter to confirm prediction).
- Saves annotations directly into data/audit_150_samples.csv.
- Automatically calculates Cohen's Kappa (κ) upon completion.

Usage:
    python audit_tool.py
    python audit_tool.py --id 25
    python audit_tool.py --stats
"""

import argparse
import csv
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from traceback_classifier import compute_cohen_kappa

CSV_PATH = os.path.join(PROJECT_ROOT, "data", "audit_150_samples.csv")
VALID_LABELS = ["Clean", "DCH", "SAH", "IH", "ESH", "LDH", "LFH"]


def load_audit_csv() -> list:
    if not os.path.exists(CSV_PATH):
        print(f"[Error] Audit CSV file not found: {CSV_PATH}")
        print("Please run 'python generate_audit_dataset.py' first.")
        sys.exit(1)

    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def save_audit_csv(rows: list):
    fieldnames = list(rows[0].keys())
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_stats(rows: list):
    total = len(rows)
    completed = sum(1 for r in rows if r.get("human_label", "").strip())
    print("\n" + "=" * 60)
    print(f"AUDIT PROGRESS: {completed}/{total} ({completed/total*100:.1f}%) COMPLETED")
    print("=" * 60)
    if completed > 0:
        compute_cohen_kappa(CSV_PATH)


def interactive_audit(start_id: int = 1):
    rows = load_audit_csv()
    total = len(rows)

    idx = max(0, start_id - 1)

    while idx < total:
        row = rows[idx]
        audit_id = row.get("audit_id", idx + 1)
        task_id = row.get("task_id", "")
        model = row.get("model", "")
        pred = row.get("predicted_category", "")
        current_human = row.get("human_label", "").strip()

        print("\n" + "=" * 80)
        print(f"SAMPLE [{audit_id}/{total}]  |  Task: {task_id}  |  Model: {model}")
        print("=" * 80)

        print("\n--- [1] PROMPT / SPECIFICATION ---")
        prompt = row.get("prompt", "").strip()
        lines = prompt.splitlines()
        print("\n".join(lines[:12]))
        if len(lines) > 12:
            print("... [prompt truncated]")

        print("\n--- [2] MODEL GENERATED CODE ---")
        code = row.get("code", "").strip()
        print(code)

        print("\n--- [3] EXECUTION OUTCOME & TRACEBACK ---")
        exc_type = row.get("exception_type")
        exc_msg = row.get("exception_message")
        tb = row.get("failing_traceback", "")
        base_s = row.get("base_status")
        plus_s = row.get("plus_status")

        print(f"Base Tests: {base_s} | Plus Tests: {plus_s}")
        if exc_type:
            print(f"Exception:  {exc_type}: {exc_msg}")
            if tb and tb != "None":
                print(f"Traceback Snippet:\n{tb[-500:]}")
        else:
            print("No Exception (Passed sandbox execution)")

        print(f"\n--- [4] CLASSIFIER PREDICTION: [{pred}] ---")
        if current_human:
            print(f"Current Human Label: [{current_human}]")

        print("\nOptions:")
        print("  - Press Enter to accept predicted label")
        print("  - Or enter one of: Clean, DCH, SAH, IH, ESH, LDH, LFH")
        print("  - Type 'b' to go back, 'j <id>' to jump, 'q' to quit")

        choice = input(f"\nYour Label [{current_human or pred}]: ").strip()

        if choice.lower() == "q":
            break
        elif choice.lower() == "b":
            idx = max(0, idx - 1)
            continue
        elif choice.lower().startswith("j "):
            try:
                target_id = int(choice.split()[1])
                idx = max(0, min(total - 1, target_id - 1))
                continue
            except Exception:
                print("Invalid jump index.")
                continue

        if not choice:
            label = current_human if current_human else pred
        else:
            # Match case-insensitively
            matched = [lbl for lbl in VALID_LABELS if lbl.lower() == choice.lower()]
            if matched:
                label = matched[0]
            else:
                print(f"Invalid label '{choice}'. Must be one of: {VALID_LABELS}")
                continue

        row["human_label"] = label
        notes = input("Optional Notes/Rationale (press Enter to skip): ").strip()
        if notes:
            row["human_notes"] = notes

        rows[idx] = row
        save_audit_csv(rows)
        print(f"Saved: Audit #{audit_id} -> {label}")
        idx += 1

    print_stats(rows)


def main():
    parser = argparse.ArgumentParser(description="Interactive Audit Tool for 150 Samples")
    parser.add_argument("--id", type=int, default=1, help="Starting audit ID (1-150)")
    parser.add_argument("--stats", action="store_true", help="Display current audit statistics and Cohen's Kappa")
    args = parser.parse_args()

    rows = load_audit_csv()
    if args.stats:
        print_stats(rows)
    else:
        interactive_audit(start_id=args.id)


if __name__ == "__main__":
    main()
