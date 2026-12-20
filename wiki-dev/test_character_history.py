"""Regression checks for the local character snapshot chain."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import character_profiles as profiles
from preview_hubs import character_history, registration


class CharacterHistoryTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.paths = []
        self.origin = "http://localhost:8088"
        for rev, before, after in [(10, "contributor text", "pilot"), (11, "pilot", "reviewed")]:
            path = Path(temp.name) / f"{rev}.json"
            change = {"base": rev, "written": rev + 1, "before": before, "after": after}
            path.write_text(json.dumps({"origin": self.origin, "changes": {"Acceptor": change}}))
            self.paths.append(path)
        self.revisions = {"Acceptor": {"revid": 12, "slots": {"main": {"content": "reviewed"}}}}

    def test_recovery_keeps_original_and_latest(self) -> None:
        merged = character_history(self.origin, self.paths, self.revisions)
        self.assertEqual(
            merged["Acceptor"], {"base": 10, "written": 12, "before": "contributor text", "after": "reviewed"}
        )

    def test_rejects_reordered_and_intervening_edits(self) -> None:
        with self.assertRaises(ValueError):
            character_history(self.origin, self.paths[::-1], self.revisions)
        self.revisions["Acceptor"]["revid"] = 13
        with self.assertRaises(ValueError):
            character_history(self.origin, self.paths, self.revisions)

    def test_rejects_foreign_or_reverted_snapshot(self) -> None:
        with self.assertRaises(ValueError):
            character_history("http://localhost:9999", self.paths, self.revisions)
        data = json.loads(self.paths[0].read_text())
        data["changes"]["Acceptor"]["restored"] = True
        self.paths[0].write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            character_history(self.origin, self.paths, self.revisions)

    def test_gadget_order_stabilizes(self) -> None:
        existing = "* other[ResourceLoader]|other.js"
        hub = registration(existing)
        self.assertNotIn(profiles.GADGET, hub)
        pilot = profiles.registration(hub)
        self.assertEqual(registration(pilot), pilot)
        self.assertEqual(profiles.registration(pilot), pilot)
        self.assertIn(existing, pilot)


if __name__ == "__main__":
    unittest.main()
