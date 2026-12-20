"""Offline release checks. Never contact either wiki."""

import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from character_profiles import FILES as PROFILE_FILES
from check_hub_dependencies import CONTRIBUTOR_FILES, compare_readers
from preview_hubs import FILES, MATHERS_FILES
from rehearse_release import snapshot
from release_access import cascade_holds, inspect_page, targets
from release_review import media, resolve_files, texts, verified_export
from release_sources import credit, verify


class ReleaseReviewTests(unittest.TestCase):
    def test_hosted_template_style_compatibility(self):
        # The farm rejects these on save even when the mirror accepts them.
        styles = {**FILES, **MATHERS_FILES, **PROFILE_FILES, **CONTRIBUTOR_FILES}
        self.assertIn("Template:Character profile/styles.css", styles)
        self.assertIn("Template:Article layout/styles.css", styles)
        for title, path in styles.items():
            if title.startswith("Template:") and title.endswith("/styles.css"):
                with self.subTest(title=title):
                    css = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S).lower()
                    self.assertNotRegex(css, r":focus-visible\b")
                    self.assertNotRegex(css, r"\boverscroll-behavior\s*:")
                    self.assertNotRegex(css, r"\bminmax\(\s*min\(")

    def test_rehearsal_checks_reader_links_across_revision_ids(self):
        page = {"dependencies": [], "links": ["Bard"], "red_links": [], "revision": 82}
        report = {"components": [], "images": {}, "optional_missing": [], "pages": {"Classes": page}}
        latest = {**page, "revision": 15}
        stage = {**report, "pages": {"Classes": latest}}
        compare_readers(report, stage)
        latest["red_links"] = ["Bard"]
        with self.assertRaisesRegex(ValueError, "red_links on Classes"):
            compare_readers(report, stage)

    def test_stage_uses_local_revision_and_releases_dependencies_first(self):
        changes = {
            "Quests": {"before": "old", "proposed": "new", "base": 55},
            "Module:Erenshor/QuestList": {"before": None, "proposed": "module", "base": None},
        }
        revisions = {"Quests": {"revid": 21, "slots": {"main": {"content": "old"}}}, "Module:Erenshor/QuestList": {}}
        plan = snapshot(changes, revisions)
        self.assertEqual(list(plan), ["Module:Erenshor/QuestList", "Quests"])
        self.assertEqual(plan["Quests"]["base"], 21)
        revisions["Quests"]["slots"]["main"]["content"] = "newer"
        with self.assertRaisesRegex(ValueError, "baseline"):
            snapshot(changes, revisions)
        with self.assertRaisesRegex(ValueError, "scope"):
            snapshot({"Bellwain Island": {}}, {"Bellwain Island": {}})

    def test_cascading_protection_distinguishes_session_rights(self):
        records = {
            name: {"blocked": ["edit"], "protection": [{"type": "edit", **attrs}]}
            for name, attrs in [("Home", {"cascade": True}), ("Style", {"source": "Home"}), ("Other", {})]
        }
        self.assertEqual(cascade_holds(records, {"editprotected"}), ["Home", "Style"])
        self.assertEqual(cascade_holds(records, {"protect"}), [])

    def test_access_review_covers_only_proposed_writes_and_new_title_rollback(self):
        groups = targets(
            {
                "changes": {"MediaWiki:Sidebar": {"base": 3}, "NPCs": {"base": None}},
                "media": {"File:New": {"action": "check source and credit"}, "File:Live": {"action": "retain"}},
            }
        )
        self.assertEqual(groups["administrator"], {"NPCs": None, "File:New": None})
        self.assertEqual(groups["interface"], {"MediaWiki:Sidebar": 3})
        self.assertEqual(groups["bot"], {"NPCs": None, "File:New": None})
        page = {"lastrevid": 3, "ns": 8, "actions": {"edit": False}}
        self.assertEqual(inspect_page(page, 3, False), ["edit"])
        self.assertEqual(inspect_page(page, 4, False), ["revision changed"])
        self.assertEqual(inspect_page(page, None, True), ["revision changed"])
        new = {"missing": True, "ns": 6, "actions": {"create": True, "edit": True, "delete": True}}
        self.assertEqual(inspect_page(new, None, False), ["upload"])
        self.assertEqual(inspect_page(new, None, True), [])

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
            page = verify(review, source)["File:A"]["proposed_file_page"]
            self.assertIn("{{License|Game|source=Erenshor, captured in game for the Erenshor Wiki}}", page)
            self.assertIn("gallery image record", credit("Interactive map gallery", path))
            self.assertIn("map texture record", credit("Game textures", path))
            for label in ("Character locator maps", "North-up zone terrain"):
                self.assertIn("terrain tiles", credit(label, path))
            self.assertNotIn(str(path.parent), page)
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                verify(review, {**source, "Game textures": {"A": path}})
            path.write_bytes(b"changed")
            self.assertIsNone(verify(review, source)["File:A"]["proposed_description"])
            self.assertIsNone(verify(review, source)["File:A"]["proposed_file_page"])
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
