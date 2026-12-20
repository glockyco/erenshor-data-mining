"""Private release scope must be reviewed again after changes on either side."""

import unittest

from release_lock import LICENSE_PAGES, check, decisions


class ReleaseLockTests(unittest.TestCase):
    def setUp(self):
        self.inventory = {t: {"public": {"revid": 19}} for t in (*LICENSE_PAGES, "Zones")}
        self.change = {"base": 19, "before": "road", "proposed": "route"}
        self.retained = {"action": "compare", "public": "a", "target": "File:Original", "local": "b"}
        self.review = {
            "changes": {"Zones": self.change},
            "media": {
                "File:Alias": self.retained,
                "File:View": {"action": "check source and credit", "public": None, "local": "c", "target": "File:View"},
            },
        }
        self.sources = {
            "File:View": {
                "file": "c",
                "sources": ["Landmarks"],
                "attribution": "game",
                "proposed_file_page": "source=game",
            }
        }
        self.expected = self.current()

    def current(self):
        return decisions(self.inventory, self.review, self.sources)

    def test_revision_and_text(self):
        check(self.expected, self.current())
        self.inventory["Zones"]["public"]["revid"] += 1
        with self.assertRaisesRegex(ValueError, "contributor"):
            self.current()
        self.change["base"] += 1
        with self.assertRaisesRegex(ValueError, "Zones"):
            check(self.expected, self.current())
        self.change["base"] = self.inventory["Zones"]["public"]["revid"] = 19
        self.change["proposed"] += "!"
        with self.assertRaisesRegex(ValueError, "Zones"):
            check(self.expected, self.current())

    def test_redirect(self):
        self.retained["target"] = "File:Different"
        with self.assertRaisesRegex(ValueError, "keep_hosted"):
            check(self.expected, self.current())

    def test_credits(self):
        self.sources["File:View"]["proposed_file_page"] = ""
        with self.assertRaisesRegex(ValueError, "attribution"):
            self.current()

    def test_host_rules(self):
        self.inventory["Template:License"]["public"]["revid"] += 1
        with self.assertRaisesRegex(ValueError, "Template:License"):
            check(self.expected, self.current())
