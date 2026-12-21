import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import refresh_export as export


class ExportTest(unittest.TestCase):
    def test_compare_and_reject_edits(self):
        with tempfile.TemporaryDirectory() as folder:
            original = Path(folder) / "old"
            new = Path(folder) / "new"
            original.write_text("before")
            new.write_text("after")

            def compare(content):
                return export.compare_export({"m": new}, {"m": (7, content)}, {"m": original})

            self.assertEqual(compare("before")["m"]["base"], 7)
            self.assertEqual(compare("after"), {})
            with self.assertRaisesRegex(ValueError, "independent"):
                compare("a contributor's edit")
            with self.assertRaisesRegex(ValueError, "retired"):
                export.compare_export({}, {}, {"m": original})

    def test_interrupted_refresh_checks_completed_revisions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot"
            with (
                patch.object(export, "modules", return_value={"m": path}),
                patch.object(export, "revisions", return_value={"m": (10, "edited")}),
                patch.object(export, "login") as login,
            ):
                for action, entry in [("apply", {"written": 8}), ("rollback", {"written": 8, "restored": 9})]:
                    path.write_text(json.dumps({"m": entry}))
                    with self.assertRaisesRegex(ValueError, "revision changed"):
                        export.run(None, action, path)
                login.assert_not_called()
