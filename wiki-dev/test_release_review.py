"""Offline release checks. Never contact either wiki."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from release_review import media, resolve_files, texts, verified_export
from release_sources import verify


class ReleaseReviewTests(unittest.TestCase):
    def test_require_exact_export_and_source(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "record"
            path.write_bytes(b"abc")
            digest = "a9993e364706816aba3e25717850c26c9cd0d89d"
            current = {"Module:Test": {"local": {"sha1": digest}}}
            files = {"Module:Test": path}
            self.assertEqual(verified_export(current, files), {"Module:Test"})
            review = {"File:A": {"action": "check source and credit", "local": digest, "pages": ["NPCs"]}}
            source = {"capture": {"A": path}}
            self.assertEqual(verify(review, source)["File:A"]["sources"], ["capture"])
            path.write_bytes(b"changed")
            self.assertEqual(verify(review, source)["File:A"]["sources"], [])
            with self.assertRaisesRegex(ValueError, "Stale"):
                verified_export(current, files)

    @patch("release_review.fetch")
    def test_existing_redirect_keeps_credits(self, fetch):
        fetch.return_value = [
            {
                "redirects": [{"from": "File:A", "to": "File:B"}, {"from": "File:B", "to": "File:C"}],
                "pages": [{"title": "File:C", "imageinfo": [{"sha1": "image"}]}],
            }
        ]
        rows = {"File:A": {"local": {"file": "image"}, "public": {"file": None}}}
        report = {"images": {"File:A": ["NPCs"]}, "optional_missing": []}
        record = media(rows, report)["File:A"]
        self.assertEqual((record["action"], record["target"]), ("retain", "File:C"))

    @patch("release_review.fetch")
    def test_redirect_loop_stops_review(self, fetch):
        fetch.return_value = [{"redirects": [{"from": "File:A", "to": "File:A"}], "pages": []}]
        with self.assertRaisesRegex(ValueError, "Circular"):
            resolve_files({"File:A"})

    @patch("release_review.fetch")
    def test_revision_changed_even_if_text_identical(self, fetch):
        fetch.return_value = [{"pages": [{"title": "Quests", "revisions": [{"revid": 2, "sha1": "abc"}]}]}]
        with self.assertRaisesRegex(ValueError, "Stale public"):
            texts({"Quests": {"public": {"revid": 1, "sha1": "abc"}}}, {"Quests"}, "public")

    @patch("release_review.fetch")
    def test_new_and_different_files_require_separate_checks(self, fetch):
        fetch.return_value = [{"pages": [{"title": "File:A", "missing": True}]}]
        rows = {
            "File:A": {"local": {"file": "x"}, "public": None},
            "File:B": {"local": {"file": "x"}, "public": {"file": "y"}},
        }
        report = {"images": {"File:A": [], "File:B": [], "File:C": []}, "optional_missing": ["File:C"]}
        self.assertEqual(
            {k: v["action"] for k, v in media(rows, report).items()},
            {"File:A": "check source and credit", "File:B": "compare"},
        )
