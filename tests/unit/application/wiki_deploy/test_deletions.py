"""Guarded page deletions and their restoration."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from erenshor.application.wiki_deploy.deletions import apply_deletions, plan_deletions, restore_deletions


class FakeWiki:
    def __init__(self, pages: dict[str, tuple[int, str]], users: dict[str, tuple[str, ...]] | None = None) -> None:
        self.pages = dict(pages)
        self.users = users or {}
        self.deleted: dict[str, tuple[int, str]] = {}
        self.calls: list[tuple[str, str]] = []
        self.before_delete: dict[str, int] = {}

    def get_page_revision_ids(self, titles: Sequence[str]) -> dict[str, int | None]:
        return {title: self.pages[title][0] if title in self.pages else None for title in titles}

    def get_pages(self, titles: Sequence[str]) -> dict[str, str | None]:
        return {title: self.pages[title][1] if title in self.pages else None for title in titles}

    def get_embeddedin_pages(self, title: str, namespaces: Sequence[int] = (0,)) -> tuple[str, ...]:
        assert namespaces == ()
        return self.users.get(title, ())

    def delete_page(self, title: str, reason: str) -> None:
        self.calls.append(("delete", title))
        self.deleted[title] = self.pages.pop(title)

    def undelete_page(self, title: str, reason: str) -> None:
        self.calls.append(("undelete", title))
        self.pages[title] = self.deleted.pop(title)


def test_a_page_with_users_or_none_at_all_is_blocked() -> None:
    wiki = FakeWiki({"Module:A": (5, "return {}")}, users={"Module:A": ("Weapons",)})

    plan = plan_deletions(["Module:A", "Module:Missing"], wiki)

    assert plan[0].problem == "1 pages still transclude it: Weapons"
    assert plan[1].problem == "the page does not exist"
    with pytest.raises(ValueError, match="has a problem"):
        apply_deletions(plan, wiki, reason="Unused", run_dir=Path("unused"))


def test_only_other_pages_count_as_users() -> None:
    own = ("Template:A", "Template:A/doc")
    wiki = FakeWiki(
        {"Template:A": (5, "a"), "Template:B": (6, "b")},
        users={"Template:A": own, "Template:B": ("Template:B", "Template:A")},
    )

    plan = plan_deletions(["Template:A", "Template:B"], wiki)

    assert plan[0].problem is None
    assert plan[1].problem == "1 pages still transclude it: Template:A"


def test_deletes_unused_pages_and_keeps_their_text(tmp_path: Path) -> None:
    wiki = FakeWiki({"Module:A": (5, "return { a = 1 }"), "Module:B": (7, "return {}")})
    plan = plan_deletions(["Module:A", "Module:B"], wiki)

    manifest = apply_deletions(plan, wiki, reason="Unused", run_dir=tmp_path / "run")

    assert [entry.state for entry in manifest.entries] == ["deleted", "deleted"]
    assert wiki.pages == {}
    saved = json.loads((tmp_path / "run" / "manifest.json").read_text(encoding="utf-8"))
    assert [entry["state"] for entry in saved["entries"]] == ["deleted", "deleted"]
    assert (tmp_path / "run" / saved["entries"][0]["text_file"]).read_text(encoding="utf-8") == "return { a = 1 }"


def test_a_page_that_changed_or_gained_a_user_after_the_plan_stays(tmp_path: Path) -> None:
    wiki = FakeWiki({"Module:A": (5, "return {}"), "Module:B": (7, "return {}")})
    plan = plan_deletions(["Module:A", "Module:B"], wiki)
    wiki.pages["Module:A"] = (6, "return { edited = true }")
    wiki.users["Module:B"] = ("Armor",)

    manifest = apply_deletions(plan, wiki, reason="Unused", run_dir=tmp_path / "run")

    assert [(entry.state, entry.reason) for entry in manifest.entries] == [
        ("skipped", "revision 6 differs from the reviewed 5"),
        ("skipped", "1 pages transclude it now"),
    ]
    assert wiki.calls == []


def test_restoring_undeletes_what_the_run_deleted(tmp_path: Path) -> None:
    wiki = FakeWiki({"Module:A": (5, "return {}")})
    apply_deletions(plan_deletions(["Module:A"], wiki), wiki, reason="Unused", run_dir=tmp_path / "run")

    restored = restore_deletions(tmp_path / "run" / "manifest.json", wiki, reason="Undo")

    assert [entry.state for entry in restored.entries] == ["restored"]
    assert wiki.pages == {"Module:A": (5, "return {}")}


def test_a_pending_request_that_did_not_delete_is_not_restored(tmp_path: Path) -> None:
    wiki = FakeWiki({"Module:A": (5, "return {}")})
    manifest = apply_deletions(plan_deletions(["Module:A"], wiki), wiki, reason="Unused", run_dir=tmp_path / "run")
    path = tmp_path / "run" / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entries"][0]["state"] = "pending"
    path.write_text(json.dumps(data), encoding="utf-8")
    wiki.undelete_page("Module:A", "a lost response that never deleted")

    restored = restore_deletions(path, wiki, reason="Undo")

    assert manifest.entries[0].title == "Module:A"
    assert [(entry.state, entry.reason) for entry in restored.entries] == [
        ("skipped", "the request did not delete the page")
    ]
