"""Exercise interrupted and out-of-order release batches without either wiki."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import release_runner as runner
from amend_release_styles import amend
from check_hosted_release import hosted_reader
from check_release_consumers import consumers, issues
from deploy_release import account, apply_batch, endpoint, preflight, reconcile, refresh
from release_bundle import BROWSER, operations, signature

from erenshor.infrastructure.wiki.client import MediaWikiUploadWarningError


def page(text, version, parent=0, author="Editor"):
    revision = SimpleNamespace(revision_id=version, parent_revision_id=parent, user=author) if version else None
    return SimpleNamespace(source_text=text, revision=revision)


class RolloutTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "state.json"
        self.client = Mock(edit_account="Editor", api_url=endpoint(18781))
        self.old = page("previous", 31)
        self.client.get_page_snapshots.return_value = {"Zones": self.old}
        self.rows = operations({"changes": {"Zones": {"before": "previous", "base": 123, "proposed": "new"}}}, {})
        runner.plan(self.client, self.rows, self.path, False)
        self.state = runner.checked_state(self.path, self.rows, endpoint(18781))
        self.args = SimpleNamespace(
            mode="apply",
            port=None,
            batch="directories",
            approved_manifest=None,
            journal=self.path,
            folder=self.path.parent,
            title="Zones",
            revision=32,
        )

    def test_locked_origin_and_baseline(self):
        with self.assertRaises(ValueError):
            endpoint(8088)
        with self.assertRaises(ValueError):
            runner.checked_state(self.path, self.rows, endpoint(None))
        with self.assertRaisesRegex(ValueError, "hosted revision"):
            runner.plan(self.client, self.rows, self.path.with_name("host.json"), True)
        self.rows["Zones"]["proposed"] = "stale"
        with self.assertRaises(ValueError):
            runner.checked_state(self.path, self.rows, endpoint(18781))

    def test_wrong_order_or_no_approval(self):
        with self.assertRaisesRegex(ValueError, "approved"):
            apply_batch(self.args, self.rows, self.state, Mock())
        self.args.batch = "sidebar"
        with self.assertRaisesRegex(ValueError, "order"):
            apply_batch(self.args, self.rows, self.state, Mock())

    def test_order_and_roles(self):
        titles = [
            "MediaWiki:Sidebar",
            *reversed(BROWSER),
            "Quests",
            "MediaWiki:Gadgets-definition",
            "MediaWiki:Gadget-x.js",
            "Template:Item",
            "Module:Erenshor/Icon",
            "Template:Icon/styles.css",
        ]
        rows = operations({"changes": dict.fromkeys(titles, self.rows["Zones"])}, {})
        self.assertEqual(list(rows), list(reversed(titles)))
        self.assertEqual(account(rows["MediaWiki:Sidebar"], False), "interface")
        self.assertEqual(account({**rows["Quests"], "base": None}, True), "administrator")
        self.assertNotEqual(signature(rows), signature(dict(reversed(rows.items()))))

    def test_components_precede_live_consumers(self):
        edges = [
            ("Module:Erenshor/Icon", "Module:Erenshor/Link"),
            ("Module:Erenshor/Link", "Module:Erenshor/Atlas"),
            ("Module:Erenshor/QuestList", "Template:Quest areas"),
            ("Template:Zone photograph", "Template:Quest areas"),
            ("Template:Quest areas", "Template:Zone overview"),
            ("Template:Zone directory", "Template:Zone Navbox"),
            ("Template:Directory link", "Template:Character"),
            ("Template:ItemTooltip", "Template:Item"),
            ("Template:ItemData/SourceNote", "Template:ItemData"),
        ]
        titles = {title for edge in edges for title in edge}
        order = list(operations({"changes": dict.fromkeys(titles, self.rows["Zones"])}, {}))
        for helper, consumer in edges:
            with self.subTest(helper=helper, consumer=consumer):
                self.assertLess(order.index(helper), order.index(consumer))

    def step(self):
        runner.step(
            self.client,
            self.path.parent,
            self.path,
            self.state,
            "Zones",
            row=self.rows["Zones"],
            undo=False,
            hosted=True,
        )

    def test_same_text_new_revision(self):
        self.client.get_page_snapshots.return_value = {"Zones": page("previous", 32)}
        with self.assertRaisesRegex(ValueError, "Concurrent"):
            self.step()
        self.client.safe_edit_page.assert_not_called()

    def test_manual_checkpoint(self):
        self.rows["Zones"]["role"] = "browser"
        with self.assertRaisesRegex(RuntimeError, "Browser checkpoint"):
            self.step()
        self.client.safe_edit_page.assert_not_called()

    def test_lost_response_reconcile_and_reverse(self):
        self.client.safe_edit_page.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.step()
        state = runner.checked_state(self.path, self.rows, endpoint(18781))
        self.assertEqual(state["pending"]["title"], "Zones")
        self.args.mode = "acknowledge"
        for p in (page("new", 32, 30), page("new", 32, 31, "Other"), page("new", 33, 31), page("other", 32, 31)):
            self.client.get_page_snapshots.return_value = {"Zones": p}
            with self.assertRaises(ValueError):
                reconcile(self.args, self.rows, state, lambda _: self.client)
        self.client.get_page_snapshots.return_value = {"Zones": page("new", 32, 31)}
        reconcile(self.args, self.rows, state, lambda _: self.client)
        self.assertEqual(runner.next_batch(self.rows, state, False), [])
        self.assertEqual(runner.next_batch(self.rows, state, True), ["Zones"])
        self.assertEqual(self.client.safe_edit_page.call_count, 1)

    def test_cancel_only_unchanged_pending(self):
        self.state["pending"] = {"title": "Zones", "undo": False}
        self.args.mode = "cancel-pending"
        self.client.get_page_snapshots.return_value = {"Zones": page("previous", 32)}
        with self.assertRaises(ValueError):
            reconcile(self.args, self.rows, self.state, lambda _: self.client)
        self.client.get_page_snapshots.return_value = {"Zones": self.old}
        reconcile(self.args, self.rows, self.state, lambda _: self.client)
        self.assertIsNone(self.state["pending"])

    def test_later_binary_upload_blocks_removal(self):
        version = SimpleNamespace(user="Editor", sha1="abc")
        self.client.get_file_versions.return_value = (version, version)
        with self.assertRaisesRegex(ValueError, "file history"):
            runner.guard_removal(self.client, "File:Art", {"file": "abc"}, page("text", 2))

    def test_hosted_warnings_never_confirm(self):
        self.client.upload_file.side_effect = MediaWikiUploadWarningError({"was-deleted": "Art"}, "key")
        row = {"file": "abc", "sha256": "verified", "proposed": "credit"}
        with patch("release_runner.verified", return_value="verified"), self.assertRaises(MediaWikiUploadWarningError):
            runner.upload(self.client, self.path.parent, "File:Art", row, "test", hosted=True)
        self.client.confirm_upload.assert_not_called()

    def test_purge_must_be_confirmed(self):
        self.state["written"]["Zones"] = 32
        self.client.get_embeddedin_pages.return_value = ("Bard",)
        self.client.purge_pages.side_effect = [("Zones",), ()]
        with self.assertRaisesRegex(ValueError, "Bard"):
            refresh(self.client, self.rows, self.state)

    def test_preflight_halts_entire_batch(self):
        with (
            patch("deploy_release.check_actions", return_value={"Zones": {"blocked": ["edit"]}}),
            self.assertRaisesRegex(ValueError, "Zones"),
        ):
            preflight(["Zones"], self.rows, self.state, lambda _: self.client, False)
        self.client.safe_edit_page.assert_not_called()

    def test_hosted_reader_rejects_writes_partial_results_and_stale_parses(self):
        read = hosted_reader(self.client, {"Zones": 7})
        with self.assertRaises(ValueError):
            read("edit")
        self.client._request.assert_not_called()
        self.client._request.return_value = {"continue": {}, "query": {}}
        with self.assertRaises(ValueError):
            read("query")
        self.client._request.return_value = {"parse": {"revid": 6}}
        with self.assertRaises(ValueError):
            read("parse", page="Zones")
        self.client._request.return_value = {"parse": {"revid": 7}}
        self.assertEqual(read("parse", page="Zones"), {"revid": 7})

    def test_only_unwritten_styles_can_be_amended(self):
        title = "Template:Example/styles.css"
        old = {**self.rows, title: dict(self.rows["Zones"])}
        new = {**old, title: {**old[title], "proposed": "corrected"}}
        state = {**self.state, "signature": signature(old), "written": {"Zones": 32}}
        updated = amend(old, new, state, [title])
        self.assertEqual(updated["written"], {"Zones": 32})
        self.assertEqual(updated["signature"], signature(new))
        self.assertEqual(updated["previous_signature"], signature(old))
        for bad in (
            dict(reversed(new.items())),
            {**new, title: {**new[title], "before": "changed"}},
            {**new, "Zones": new[title]},
        ):
            with self.assertRaises(ValueError):
                amend(old, bad, state, [title])
        for bad_state in (
            {**state, "pending": {"title": title}},
            {**state, "written": {"Zones": 32, title: 33}},
            {**state, "reversing": True},
        ):
            with self.assertRaises(ValueError):
                amend(old, new, bad_state, [title])

    def test_existing_readers(self):
        titles = {
            "Bard": "review",
            "Chord: Song": "review",
            "Note: Song": "review",
            "Skill Book: Kick": "review",
            "Template:Example": "missing",
            "Prototype": "local-only",
            "Bellwain Island": "review",
        }
        self.assertEqual(
            consumers({"outside_review": titles}), ["Bard", "Chord: Song", "Note: Song", "Skill Book: Kick"]
        )
        metric = {"name": "scribunto-limitreport-memusage", "0": 8, "1": 10}
        self.assertEqual(issues({"text": "ok", "limitreportdata": [metric]}), [metric["name"]])
        self.assertTrue(issues({"text": '<span class="scribunto-error">', "limitreportdata": []}))
        self.assertFalse(issues({"text": "ok", "limitreportdata": []}))
