import json
import tempfile
import unittest
from pathlib import Path

from article_coverage import classify, receipts


class CoverageTest(unittest.TestCase):
    def test_release_requires_both_evidence_and_current_revision(self):
        pair = {"public": {"revid": 10, "redirect": False}}
        self.assertEqual(classify(pair, 10, True), "released")
        self.assertEqual(classify(pair, 9, True), "changed")
        self.assertEqual(classify(pair, None, True), "unconfirmed")
        self.assertEqual(classify(pair, 10, False), "other")
        self.assertEqual(classify({}, 10, True), "missing")
        pair["public"]["redirect"] = True
        self.assertEqual(classify(pair, 10, True), "redirect")

    def test_followup_and_incomplete_journals(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = (Path(folder) / f for f in ("a", "b"))
            a.write_text(json.dumps({"written": {"x": 1, "y": 2}}))
            b.write_text(json.dumps({"written": {"x": 3}}))
            self.assertEqual(receipts([a, b]), {"x": 3, "y": 2})
            b.write_text(json.dumps({"written": {"x": 3}, "pending": "x"}))
            with self.assertRaises(ValueError):
                receipts([a, b])
