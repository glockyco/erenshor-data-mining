"""Protect editor-owned directions during local article previews."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import preview_hubs as preview


class ItemRefreshTest(unittest.TestCase):
    def test_independent_edits_block_replacement_and_reversal(self):
        title = "Old Church Key"
        pilot = {title: preview.MATHERS / (title + ".wiki")}
        original = pilot[title].read_text()
        edited = original.replace("== Getting the key ==", "== Getting the key ==\nA reader's shortcut.")
        rev = {"revid": 42, "slots": {"main": {"content": edited}}}
        pages = {"pages": [{"title": title, "revisions": [rev]}]}
        with (
            tempfile.TemporaryDirectory() as tmp,
            httpx.Client(base_url="http://localhost:8088", trust_env=False) as client,
            patch.object(preview, "call", return_value=pages),
            patch.object(preview, "login") as login,
        ):
            plan = Path(tmp) / "preview.json"
            with self.assertRaisesRegex(ValueError, "Review changes"):
                preview.run(client, plan, "plan", pilot=pilot)
            self.assertFalse(plan.exists())
            for mode in ["apply", "rollback"]:
                change = {"base": 40, "before": original, "after": edited}
                if mode == "rollback":
                    change["written"] = 41
                plan.write_text(json.dumps({"origin": str(client.base_url), "changes": {title: change}}))
                with self.assertRaisesRegex(RuntimeError, "changed since the snapshot"):
                    preview.run(client, plan, mode, pilot=pilot)
            login.assert_not_called()
