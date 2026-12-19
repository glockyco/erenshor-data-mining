"""Reader mirror safety checks, with no network or writes."""

import unittest
from unittest.mock import patch

from fill_uploads import unsupported
from mirror_audit import compare, inventory


class MirrorAuditTests(unittest.TestCase):
    @patch("fill_uploads._json_get")
    def test_local_upload_policy(self, get):
        get.return_value = {"query": {"fileextensions": [{"ext": "png"}]}}
        self.assertEqual(
            unsupported({"File:A.PNG": {"name": "A.PNG"}, "File:B.svg": {"name": "B.svg"}}), ["File:B.svg"]
        )

    def test_conflicts_and_local_work(self):
        page = {"sha1": "a", "file": None}
        other = {"sha1": "b", "file": None}
        upload = {"sha1": "a", "file": "c"}
        result = compare(
            {"Existing": page, "New": page, "Draft": other, "File:A": upload},
            {"Existing": page, "Draft": page, "File:A": page, "Sandbox": other},
        )
        self.assertEqual(
            {name: r["status"] for name, r in result.items()},
            {
                "Existing": "same",
                "New": "missing",
                "Draft": "review",
                "File:A": "file-conflict",
                "Sandbox": "local-only",
            },
        )

    @patch("mirror_audit.uploads")
    @patch("mirror_audit._json_get")
    def test_redirect_is_not_an_upload(self, get, uploads):
        def page(title):
            return {"query": {"pages": [{"title": title, "revisions": [{"sha1": "a"}]}]}}

        get.side_effect = [
            page("A"),
            page("Category:A"),
            dict(page("File:A"), **{"continue": {"gapcontinue": "B"}}),
            page("File:B"),
        ]
        uploads.return_value = {"File:B": {"sha1": "original"}}
        result = inventory("test")
        self.assertIsNone(result["File:A"]["file"])
        self.assertEqual(result["File:B"]["file"], "original")
