"""
test_gold_standard_dataset.py
==============================
Unit tests verifying the schema, integrity, and loaders for the 150 human-audited gold standard dataset.
"""

import unittest
from dataset_loaders import load_gold_standard_audit, DatasetRecord


class TestGoldStandardDataset(unittest.TestCase):

    def test_load_all_records(self):
        recs = load_gold_standard_audit()
        self.assertEqual(len(recs), 150)
        for r in recs:
            self.assertIsInstance(r, DatasetRecord)
            self.assertTrue(r.task_id)
            self.assertTrue(r.prompt)
            self.assertTrue(r.code)

    def test_clean_and_hallucinated_split(self):
        clean = load_gold_standard_audit(clean_only=True)
        hallu = load_gold_standard_audit(hallucinated_only=True)
        self.assertEqual(len(clean), 70)
        self.assertEqual(len(hallu), 80)
        self.assertEqual(len(clean) + len(hallu), 150)

    def test_category_filters(self):
        dch = load_gold_standard_audit(category="DCH")
        self.assertEqual(len(dch), 11)
        sah = load_gold_standard_audit(category="SAH")
        self.assertEqual(len(sah), 7)
        ih = load_gold_standard_audit(category="IH")
        self.assertEqual(len(ih), 17)
        esh = load_gold_standard_audit(category="ESH")
        self.assertEqual(len(esh), 4)
        pch = load_gold_standard_audit(category="PCH")
        self.assertEqual(len(pch), 7)
        ldh = load_gold_standard_audit(category="LDH")
        self.assertEqual(len(ldh), 18)
        lfh = load_gold_standard_audit(category="LFH")
        self.assertEqual(len(lfh), 16)

    def test_test_condition_switching(self):
        recs_zero = load_gold_standard_audit(test_condition="zero")
        self.assertEqual(len(recs_zero[0].tests), 0)

        recs_vis = load_gold_standard_audit(test_condition="visible")
        # Sample 0 has 1 visible prompt doctest/assert
        self.assertEqual(len(recs_vis[0].tests), 1)


if __name__ == "__main__":
    unittest.main()
