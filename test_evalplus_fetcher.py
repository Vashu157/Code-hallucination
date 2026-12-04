"""
test_evalplus_fetcher.py - Test Suite for EvalPlus Fetcher & Evaluator
======================================================================
Tests:
1. Release URL resolution and model alias mapping.
2. Windows platform compatibility patches.
3. Prompt doctest / visible example extraction (anti-leakage guarantee).
4. Sample download, extraction, and directory discovery.
5. Ground truth evaluation against base and plus test suites.
6. Canonical DatasetRecord schema conversion and validation (Condition A & B).
7. Serialization / deserialization roundtrip.
8. dataset_loaders.load_evalplus integration, condition toggling, and filtering.
"""

import os
import tempfile
import unittest
from dataset_loaders import DatasetRecord, load_evalplus
from evalplus_fetcher import (
    EVALPLUS_MODELS,
    apply_windows_patches,
    convert_to_dataset_record,
    evaluate_single_sample,
    extract_prompt_tests,
    fetch_and_evaluate_evalplus,
    fetch_evalplus_samples,
    get_model_download_url,
    get_or_compute_task_groundtruth,
    load_dataset_records_from_file,
    save_dataset_records,
)


class TestEvalPlusFetcher(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        apply_windows_patches()

    def test_get_model_download_url(self):
        """Verifies release URLs for standard models and aliases."""
        he_chatgpt = get_model_download_url("humaneval", "chatgpt")
        self.assertIn("v0.1.0", he_chatgpt)
        self.assertIn("chatgpt_temp_0.0.zip", he_chatgpt)

        he_starcoder = get_model_download_url("HumanEval", "STARCODER")
        self.assertIn("v0.1.0", he_starcoder)
        self.assertIn("starcoder_temp_0.0.zip", he_starcoder)

        mb_gpt35 = get_model_download_url("mbpp", "gpt-3.5-turbo")
        self.assertIn("v0.2.0", mb_gpt35)
        self.assertIn("gpt-3.5-turbo_temp_0.0.zip", mb_gpt35)

        mb_gpt4 = get_model_download_url("MBPP", "gpt-4")
        self.assertIn("v0.2.0", mb_gpt4)
        self.assertIn("gpt-4-1106-preview_temp_0.0.zip", mb_gpt4)

        # Invalid cases
        with self.assertRaises(ValueError):
            get_model_download_url("unknown_dataset", "chatgpt")

        with self.assertRaises(ValueError):
            get_model_download_url("humaneval", "nonexistent_model_xyz")

    def test_windows_patches(self):
        """Verifies Windows compatibility environment variable and time_limit monkeypatch."""
        apply_windows_patches()
        self.assertEqual(os.environ.get("EVALPLUS_MAX_MEMORY_BYTES"), "-1")
        import evalplus.eval.utils as eu
        with eu.time_limit(10.0):
            pass

    def test_extract_prompt_tests(self):
        """Verifies that prompt-visible doctests are extracted and hidden tests are not leaked."""
        from evalplus.data import get_human_eval_plus, get_mbpp_plus
        he = get_human_eval_plus()
        p0 = he["HumanEval/0"]

        # HumanEval/0 has 2 doctests in its docstring
        vtests_he = extract_prompt_tests(p0["prompt"], p0["entry_point"])
        self.assertEqual(len(vtests_he), 2)
        for vt in vtests_he:
            self.assertEqual(vt["type"], "prompt_doctest")
            self.assertTrue(vt["assertion"].startswith("assert has_close_elements"))

        # Hidden check() function MUST NOT be in prompt tests
        self.assertNotIn("check(candidate)", [vt["assertion"] for vt in vtests_he])

        mb = get_mbpp_plus()
        p100 = mb["Mbpp/100"]
        vtests_mb = extract_prompt_tests(p100["prompt"], p100["entry_point"])
        self.assertEqual(len(vtests_mb), 1)
        self.assertEqual(vtests_mb[0]["assertion"], "assert next_smallest_palindrome(99)==101")

    def test_fetch_evalplus_samples_download_extract(self):
        """Verifies sample downloading, unzipping, and task directory discovery."""
        samples_dir = fetch_evalplus_samples(dataset="humaneval", model="chatgpt")
        self.assertTrue(os.path.isdir(samples_dir))

        entries = os.listdir(samples_dir)
        task_dirs = [e for e in entries if os.path.isdir(os.path.join(samples_dir, e))]
        self.assertGreater(len(task_dirs), 100)

        sample_task_dir = os.path.join(samples_dir, task_dirs[0])
        self.assertTrue(os.path.exists(os.path.join(sample_task_dir, "0.py")))

    def test_evaluate_single_sample_clean(self):
        """Verifies that an oracle canonical solution evaluates to clean (is_hallucinated=False)."""
        from evalplus.data import get_human_eval_plus
        problems = get_human_eval_plus()
        p0 = problems["HumanEval/0"]
        canonical = p0["prompt"] + p0["canonical_solution"]

        res = evaluate_single_sample(
            problem=p0,
            solution_code=canonical,
            dataset="humaneval",
            base_only=False,
            fast_check=True
        )

        self.assertEqual(res["base_status"], "pass")
        self.assertEqual(res["plus_status"], "pass")
        self.assertFalse(res["is_hallucinated"])

    def test_evaluate_single_sample_hallucinated(self):
        """Verifies that a deliberately buggy solution evaluates to hallucinated (is_hallucinated=True)."""
        from evalplus.data import get_human_eval_plus
        problems = get_human_eval_plus()
        p0 = problems["HumanEval/0"]
        buggy_code = p0["prompt"] + "\n    return False\n"

        res = evaluate_single_sample(
            problem=p0,
            solution_code=buggy_code,
            dataset="humaneval",
            base_only=False,
            fast_check=True
        )

        self.assertEqual(res["base_status"], "fail")
        self.assertTrue(res["is_hallucinated"])

    def test_convert_to_dataset_record_schema_and_anti_circularity(self):
        """
        Verifies that convert_to_dataset_record:
        1. Keeps rec.tests strictly empty under Condition A (zero visible tests).
        2. Keeps rec.tests restricted to prompt doctests under Condition B (visible tests).
        3. Isolates all hidden check() and oracle inputs inside metadata['held_out_tests'].
        4. Supports toggling Condition A/B and base_only without re-downloading.
        """
        from evalplus.data import get_human_eval_plus
        problems = get_human_eval_plus()
        p0 = problems["HumanEval/0"]
        oracle = get_or_compute_task_groundtruth(p0, "humaneval")

        eval_res_clean = {
            "base_status": "pass",
            "plus_status": "pass",
            "base_details": [True, True],
            "plus_details": [True, True, True],
            "is_hallucinated": False,
        }

        # --- Condition A: Zero visible tests ---
        rec_cond_a = convert_to_dataset_record(
            problem=p0,
            raw_code="# raw code",
            sanitized_code="def has_close_elements(): pass",
            eval_result=eval_res_clean,
            dataset="humaneval",
            model_name="chatgpt",
            oracle=oracle,
            test_condition="zero",
            base_only=False
        )

        self.assertIsInstance(rec_cond_a, DatasetRecord)
        self.assertEqual(rec_cond_a.task_id, "EvalPlus/HumanEval/0")
        self.assertEqual(rec_cond_a.dataset, "EvalPlus-HumanEval")
        self.assertFalse(rec_cond_a.is_hallucinated)
        self.assertEqual(rec_cond_a.ground_truth_labels, [])
        # Anti-circularity assertion: tests MUST be empty for Condition A
        self.assertEqual(len(rec_cond_a.tests), 0)

        # Held-out tests MUST be isolated in metadata and contain full suites
        self.assertIn("held_out_tests", rec_cond_a.metadata)
        held_out = rec_cond_a.metadata["held_out_tests"]
        self.assertGreater(len(held_out["tests"]), 0)
        self.assertIn("check_function", held_out)
        self.assertGreater(held_out["plus_inputs_count"], 0)

        # --- Condition B: Visible prompt tests ---
        rec_cond_b = convert_to_dataset_record(
            problem=p0,
            raw_code="# raw code",
            sanitized_code="def has_close_elements(): pass",
            eval_result=eval_res_clean,
            dataset="humaneval",
            model_name="chatgpt",
            oracle=oracle,
            test_condition="visible",
            base_only=False
        )
        # Visible tests are ONLY prompt doctests (2 for HumanEval/0)
        self.assertEqual(len(rec_cond_b.tests), 2)
        for t in rec_cond_b.tests:
            self.assertEqual(t["type"], "prompt_doctest")

        # --- Dynamic condition toggling on same record ---
        rec_cond_a.set_test_condition("visible")
        self.assertEqual(len(rec_cond_a.tests), 2)
        rec_cond_a.set_test_condition("zero")
        self.assertEqual(len(rec_cond_a.tests), 0)

        # --- Base-only toggle test on LDH sample ---
        eval_res_ldh = {
            "base_status": "pass",
            "plus_status": "fail",
            "base_details": [True, True],
            "plus_details": [True, False],
            "is_hallucinated": True,
        }
        rec_ldh = convert_to_dataset_record(
            problem=p0,
            raw_code="# raw",
            sanitized_code="def code(): pass",
            eval_result=eval_res_ldh,
            dataset="humaneval",
            model_name="chatgpt",
            oracle=oracle,
            test_condition="zero",
            base_only=False
        )
        # Under full evaluation (base+plus), it failed plus tests -> is_hallucinated=True, LDH
        self.assertTrue(rec_ldh.is_hallucinated)
        self.assertEqual(rec_ldh.ground_truth_labels[0]["type_code"], "LDH")

        # Toggle to base_only: since base passed, under base_only it is considered clean!
        rec_ldh.set_base_only(True)
        self.assertFalse(rec_ldh.is_hallucinated)
        self.assertEqual(rec_ldh.ground_truth_labels, [])

        # Toggle back to full evaluation
        rec_ldh.set_base_only(False)
        self.assertTrue(rec_ldh.is_hallucinated)
        self.assertEqual(rec_ldh.ground_truth_labels[0]["type_code"], "LDH")

    def test_serialization_roundtrip(self):
        """Verifies save_dataset_records and load_dataset_records_from_file."""
        rec = DatasetRecord(
            task_id="EvalPlus/HumanEval/999",
            dataset="EvalPlus-HumanEval",
            prompt="def dummy(): pass",
            code="def dummy(): return 42",
            clean_code="def dummy(): return 42",
            tests=[],
            ground_truth_labels=[{"type_code": "LDH", "error_type": "Logical Deviation"}],
            is_hallucinated=True,
            metadata={
                "model": "test_model",
                "visible_tests": [{"assertion": "assert dummy() == 42", "type": "prompt_doctest"}],
                "held_out_tests": {"tests": [{"assertion": "assert dummy() == 42"}]},
                "base_status": "pass",
                "plus_status": "fail"
            }
        )

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            temp_path = tf.name

        try:
            save_dataset_records([rec], temp_path)
            loaded = load_dataset_records_from_file(temp_path)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].task_id, rec.task_id)
            self.assertEqual(loaded[0].dataset, rec.dataset)
            self.assertEqual(loaded[0].code, rec.code)
            self.assertEqual(loaded[0].is_hallucinated, rec.is_hallucinated)
            self.assertEqual(loaded[0].metadata["model"], "test_model")
            self.assertIn("held_out_tests", loaded[0].metadata)
            self.assertEqual(len(loaded[0].tests), 0)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_load_evalplus_condition_a_and_b(self):
        """Verifies dataset_loaders.load_evalplus for Condition A (0 tests) and Condition B (visible tests)."""
        # Load Condition A (default: zero visible tests)
        records_a = load_evalplus(dataset="humaneval", model="chatgpt", n=5, test_condition="zero")
        self.assertEqual(len(records_a), 5)
        for r in records_a:
            self.assertIsInstance(r, DatasetRecord)
            self.assertEqual(len(r.tests), 0, "Condition A must have 0 visible tests")
            self.assertIn("held_out_tests", r.metadata)

        # Load Condition B (visible prompt tests)
        records_b = load_evalplus(dataset="humaneval", model="chatgpt", n=5, test_condition="visible")
        self.assertEqual(len(records_b), 5)
        for r in records_b:
            self.assertIsInstance(r, DatasetRecord)
            # HumanEval tasks have 1-3 visible doctests
            self.assertGreater(len(r.tests), 0, "Condition B must have prompt doctests")
            for t in r.tests:
                self.assertIn(t.get("type"), ("prompt_doctest", "prompt_assert", "prompt_example"))


if __name__ == "__main__":
    unittest.main()
