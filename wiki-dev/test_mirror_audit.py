"""Reader mirror safety checks, with no network or writes."""

import io
import unittest
from unittest.mock import patch

from fill_uploads import unsupported
from mirror_audit import compare, inventory, main
from preview_hubs import refresh_details


class MirrorAuditTests(unittest.TestCase):
    @patch("preview_hubs.call")
    @patch("preview_hubs.api_response")
    def test_new_article_refreshes_referring_pages(self, query, purge):
        query.side_effect = [
            {"query": {"backlinks": [{"title": "A Hidden Cause"}]}, "continue": {"blcontinue": "next"}},
            {"query": {"backlinks": [{"title": "Vethalo Gala"}]}},
        ]
        purge.return_value = [{"title": t, "purged": True} for t in ["A Hidden Cause", "Vethalo Gala"]]
        refresh_details(None, set(), existence_changes={"Aquilimar Guild"})
        self.assertEqual(query.call_args.kwargs["blcontinue"], "next")
        purge.assert_called_once_with(None, "purge", titles="A Hidden Cause|Vethalo Gala")

    @patch("mirror_audit.inventory")
    def test_existing_output_stops_before_network_requests(self, inventory):
        with patch("sys.argv", ["mirror_audit.py", __file__]), patch("sys.stderr", new_callable=io.StringIO) as stderr:
            with self.assertRaises(SystemExit):
                main()
            self.assertIn("Already exists", stderr.getvalue())
        inventory.assert_not_called()

    @patch("fill_uploads._json_get")
    def test_local_upload_policy(self, get):
        get.return_value = {"query": {"fileextensions": [{"ext": "png"}]}}
        self.assertEqual(
            unsupported({"File:A.PNG": {"name": "A.PNG"}, "File:B.svg": {"name": "B.svg"}}), ["File:B.svg"]
        )

    @patch("mirror_audit.uploads", return_value={})
    @patch("mirror_audit._json_get")
    def test_release_includes_code_after_empty_help_namespace(self, get, uploads):
        get.side_effect = [
            {"batchcomplete": True},
            {"query": {"pages": [{"title": "Module:Example", "revisions": [{"sha1": "a"}]}]}},
        ]
        self.assertIn("Module:Example", inventory("test", (12, 828)))
        self.assertEqual([c.args[1]["gapnamespace"] for c in get.call_args_list], ["12", "828"])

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
