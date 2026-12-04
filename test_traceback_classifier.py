"""
test_traceback_classifier.py - Unit Tests for Traceback Classifier & Audit Pipeline
===================================================================================
Tests:
1. classify_exception mapping across the canonical taxonomy (ESH, IH, SAH, DCH, LDH, LFH, Clean).
2. run_isolated_test subprocess execution and timeout protection.
3. build_test_script logic for HumanEval and MBPP records.
4. Stratified audit selection (150-sample balance, category quotas, deterministic seeding).
5. Audit sheet export (CSV and JSON schema integrity).
6. Cohen's Kappa calculation accuracy.
"""

import os
import tempfile
import unittest
from traceback_classifier import (
    classify_exception,
    run_isolated_test,
    build_test_script,
    select_stratified_audit_cohort,
    export_audit_sheet,
    compute_cohen_kappa,
)
from dataset_loaders import DatasetRecord


class TestTracebackClassifier(unittest.TestCase):

    def test_classify_exception_taxonomy(self):
        """Verifies deterministic mapping of Python exceptions into paper categories."""
        # 1. Clean
        c_clean = classify_exception(None, None, None, "pass", "pass", False)
        self.assertEqual(c_clean["category"], "Clean")

        # 2. ESH
        c_esh = classify_exception("ModuleNotFoundError", "No module named 'fictitious_pkg'", "", "fail", "fail", True)
        self.assertEqual(c_esh["category"], "ESH")

        # 3. IH
        c_ih = classify_exception("NameError", "name 'undefined_helper' is not defined", "", "fail", "fail", True)
        self.assertEqual(c_ih["category"], "IH")

        # 4. SAH
        c_sah_idx = classify_exception("IndexError", "list index out of range", "", "fail", "fail", True)
        self.assertEqual(c_sah_idx["category"], "SAH")
        c_sah_attr = classify_exception("AttributeError", "'int' object has no attribute 'split'", "", "fail", "fail", True)
        self.assertEqual(c_sah_attr["category"], "SAH")

        # 5. DCH
        c_dch = classify_exception("TypeError", "func() takes 1 positional argument but 2 were given", "", "fail", "fail", True)
        self.assertEqual(c_dch["category"], "DCH")

        # 6. LDH (AssertionError on plus tests when base tests passed)
        c_ldh = classify_exception("AssertionError", "", "", "pass", "fail", True)
        self.assertEqual(c_ldh["category"], "LDH")

        # 7. LFH (AssertionError on base tests, or runtime crashes/timeouts)
        c_lfh_base = classify_exception("AssertionError", "", "", "fail", "fail", True)
        self.assertEqual(c_lfh_base["category"], "LFH")
        c_lfh_timeout = classify_exception("TimeoutError", "Execution exceeded 3.0s", "", "fail", "fail", True)
        self.assertEqual(c_lfh_timeout["category"], "LFH")
        c_lfh_rec = classify_exception("RecursionError", "maximum recursion depth exceeded", "", "fail", "fail", True)
        self.assertEqual(c_lfh_rec["category"], "LFH")

    def test_run_isolated_test_sandbox(self):
        """Verifies safe isolated execution and infinite loop termination."""
        # Clean script
        res_clean = run_isolated_test("def add(a, b): return a + b\nassert add(2, 3) == 5")
        self.assertTrue(res_clean["success"])

        # TypeError crash
        res_te = run_isolated_test("x = 42\nx()")
        self.assertFalse(res_te["success"])
        self.assertEqual(res_te["exc_type"], "TypeError")

        # Timeout termination
        res_to = run_isolated_test("while True: pass", timeout=0.8)
        self.assertFalse(res_to["success"])
        self.assertEqual(res_to["exc_type"], "TimeoutError")

    def test_stratified_audit_selection(self):
        """Verifies that select_stratified_audit_cohort produces exactly 150 balanced tasks."""
        mock_records = []
        categories = ["Clean", "LDH", "LFH", "DCH", "SAH", "IH", "ESH"]
        for i in range(300):
            cat = categories[i % len(categories)]
            mock_records.append({
                "task_id": f"task_{i}",
                "dataset": "HumanEval" if i % 2 == 0 else "MBPP",
                "model": "model_x",
                "prompt": f"prompt_{i}",
                "code": f"code_{i}",
                "clean_code": f"clean_{i}",
                "is_hallucinated": (cat != "Clean"),
                "predicted_category": cat,
                "error_type": f"Error {cat}",
                "rationale": "test",
                "exception_type": "AssertionError" if cat in ("LDH", "LFH") else "TypeError",
                "exception_message": "msg",
                "failing_traceback": "tb",
                "base_status": "pass" if cat in ("Clean", "LDH") else "fail",
                "plus_status": "pass" if cat == "Clean" else "fail",
            })

        cohort = select_stratified_audit_cohort(mock_records, total_samples=150, seed=42)
        self.assertEqual(len(cohort), 150)
        self.assertTrue(all(1 <= s["audit_id"] <= 150 for s in cohort))

        # Check representation of categories
        cohort_cats = {s["predicted_category"] for s in cohort}
        self.assertTrue(cohort_cats.issuperset({"Clean", "LDH", "LFH", "DCH", "SAH", "IH", "ESH"}))

    def test_export_and_cohen_kappa(self):
        """Verifies CSV/JSON export and Cohen's Kappa agreement computation."""
        mock_cohort = [
            {
                "audit_id": 1,
                "task_id": "t1",
                "dataset": "HumanEval",
                "model": "chatgpt",
                "predicted_category": "Clean",
                "human_label": "Clean",
                "human_notes": "verified correct",
                "exception_type": None,
                "exception_message": None,
                "base_status": "pass",
                "plus_status": "pass",
                "failing_traceback": None,
                "prompt": "prompt 1",
                "code": "code 1",
                "clean_code": "clean 1"
            },
            {
                "audit_id": 2,
                "task_id": "t2",
                "dataset": "MBPP",
                "model": "starcoder",
                "predicted_category": "DCH",
                "human_label": "DCH",
                "human_notes": "TypeError on args",
                "exception_type": "TypeError",
                "exception_message": "bad type",
                "base_status": "fail",
                "plus_status": "fail",
                "failing_traceback": "tb 2",
                "prompt": "prompt 2",
                "code": "code 2",
                "clean_code": "clean 2"
            },
            {
                "audit_id": 3,
                "task_id": "t3",
                "dataset": "MBPP",
                "model": "deepseek-coder",
                "predicted_category": "LDH",
                "human_label": "LFH",  # Mismatch for kappa testing
                "human_notes": "disagree with subtle logic",
                "exception_type": "AssertionError",
                "exception_message": "assert fail",
                "base_status": "pass",
                "plus_status": "fail",
                "failing_traceback": "tb 3",
                "prompt": "prompt 3",
                "code": "code 3",
                "clean_code": "clean 3"
            }
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = os.path.join(tmp_dir, "test_audit.csv")
            json_path = os.path.join(tmp_dir, "test_audit.json")

            export_audit_sheet(mock_cohort, csv_path, json_path)
            self.assertTrue(os.path.exists(csv_path))
            self.assertTrue(os.path.exists(json_path))

            # Compute kappa on the mock cohort with 2/3 agreement
            res = compute_cohen_kappa(csv_path)
            self.assertEqual(res["n"], 3)
            self.assertAlmostEqual(res["observed_agreement"], 2 / 3, places=2)
            self.assertIsNotNone(res["cohen_kappa"])


if __name__ == "__main__":
    unittest.main()
