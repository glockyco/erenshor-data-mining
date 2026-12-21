import json
import tempfile
import unittest
from pathlib import Path

from article_coverage import LIVE_API, classify, receipts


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
            first = {"api": LIVE_API, "base": {"x": 0, "y": 0}, "written": {"x": 1, "y": 2}}
            later = {"api": LIVE_API, "base": {"x": 1}, "written": {"x": 3}}
            a.write_text(json.dumps(first))
            b.write_text(json.dumps(later))
            self.assertEqual(receipts([a, b]), {"x": 3, "y": 2})
            with self.assertRaises(ValueError):
                receipts([b, a])
            for change in (
                {"pending": "x"},
                {"api": "http://localhost"},
                {"base": first["base"]},
                {"written": {"x": None}},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    b.write_text(json.dumps(later | change))
                    receipts([a, b])
