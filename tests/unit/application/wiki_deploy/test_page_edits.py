"""Planning reviewed one-time edits of live pages."""

from pathlib import Path

import pytest
from tests.fakes.mediawiki import MediaWikiFake

from erenshor.application.wiki_deploy.guarded_edits import apply_guarded_edits
from erenshor.application.wiki_deploy.manifest import read_repo_page_manifest
from erenshor.application.wiki_deploy.page_edits import (
    PageEditError,
    PageEditRequest,
    TextReplacement,
    load_page_edit_requests,
    parse_page_edit_requests,
    plan_page_edits,
    render_problems,
    unrecorded_creations,
)


def _request(*replacements: tuple[str, str]) -> PageEditRequest:
    return PageEditRequest(
        "Ancient Horror", "Replace the legacy blocks", tuple(TextReplacement(old, new) for old, new in replacements)
    )


def test_replacements_apply_in_order_to_the_live_text() -> None:
    wiki = MediaWikiFake()
    wiki.put_page("Ancient Horror", "[[Category:Treasure Hunting]]\n{{Enemy}}\n{{Enemy Stats}}")
    wiki.put_page("Category:Treasure Hunting", "Treasure hunting pages")

    [edit] = plan_page_edits([_request(("{{Enemy}}\n", ""), ("{{Enemy Stats}}", ""))], wiki)

    assert edit.content == "[[Category:Treasure Hunting]]\n"
    assert edit.original == "[[Category:Treasure Hunting]]\n{{Enemy}}\n{{Enemy Stats}}"
    assert edit.revision is not None
    assert edit.revision.revision_id == 1
    assert edit.summary == "Replace the legacy blocks"


@pytest.mark.parametrize("text", ["{{Enemy Stats}}", "{{Enemy}}{{Enemy}}"])
def test_an_old_text_that_is_not_on_the_page_exactly_once_fails(text: str) -> None:
    wiki = MediaWikiFake()
    wiki.put_page("Ancient Horror", text)
    with pytest.raises(PageEditError, match="Ancient Horror holds the text"):
        plan_page_edits([_request(("{{Enemy}}", ""))], wiki)


def test_a_missing_page_fails() -> None:
    with pytest.raises(PageEditError, match="Ancient Horror does not exist"):
        plan_page_edits([_request(("{{Enemy}}", ""))], MediaWikiFake())


def test_an_interface_page_fails_in_the_plan() -> None:
    wiki = MediaWikiFake()
    wiki.put_page("MediaWiki:Sidebar", "* World")
    request = PageEditRequest("MediaWiki:Sidebar", "Link", (TextReplacement("World", "Zones"),))
    with pytest.raises(PageEditError, match="interface administrator edits MediaWiki:Sidebar"):
        plan_page_edits([request], wiki)


def test_only_a_problem_that_the_live_page_does_not_have_blocks() -> None:
    wiki = MediaWikiFake()
    wiki.put_page("Ancient Horror", "{{Enemy}}[[Category:Missing]]")
    [kept] = plan_page_edits([_request(("{{Enemy}}", "text"))], wiki)
    assert render_problems(kept, wiki) == ()

    wiki = MediaWikiFake()
    wiki.put_page("Ancient Horror", "{{Enemy}}")
    [added] = plan_page_edits([_request(("{{Enemy}}", "[[Category:Missing]]"))], wiki)
    assert render_problems(added, wiki) == ("category without a page: Category:Missing",)


def test_an_edit_file_without_a_changed_text_fails(tmp_path: Path) -> None:
    path = tmp_path / "edits.toml"
    path.write_text(
        '[[pages]]\ntitle = "Ancient Horror"\nsummary = "s"\n[[pages.replace]]\nold = "a"\nnew = "a"\n',
        encoding="utf-8",
    )

    with pytest.raises(PageEditError, match="without a changed text"):
        load_page_edit_requests(path)


def test_captured_edit_bytes_do_not_reread_the_source(tmp_path: Path) -> None:
    path = tmp_path / "edits.toml"
    captured = (
        b'[[pages]]\ntitle = "Ancient Horror"\nsummary = "Reviewed"\n'
        b'[[pages.replace]]\nold = "Old prose"\nnew = "Approved prose"\n'
    )
    path.write_bytes(captured)
    path.write_bytes(captured.replace(b"Approved prose", b"Unreviewed prose"))

    [request] = parse_page_edit_requests(captured, source=str(path))

    assert request.replacements == (TextReplacement("Old prose", "Approved prose"),)
    assert load_page_edit_requests(path)[0].replacements == (TextReplacement("Old prose", "Unreviewed prose"),)


def test_captured_edit_validation_names_its_source() -> None:
    with pytest.raises(PageEditError, match=r"reviewed-edits\.toml lists no"):
        parse_page_edit_requests(b"pages = []", source="reviewed-edits.toml")


@pytest.mark.parametrize("content_model", ["wikitext", "Scribunto", "sanitized-css"])
def test_one_time_edits_preserve_the_live_content_model(content_model: str) -> None:
    wiki = MediaWikiFake()
    title = "User:Editor/Reviewed source"
    wiki.put_page(title, "old editor text", content_model=content_model)
    request = PageEditRequest(title, "Reviewed replacement", (TextReplacement("old", "new"),))

    [edit] = plan_page_edits([request], wiki)

    assert edit.content_model == content_model
    assert edit.original == "old editor text"
    assert edit.content == "new editor text"


@pytest.mark.parametrize("content_model", [None, "json"])
def test_one_time_edits_refuse_unknown_content_model(content_model: str | None) -> None:
    wiki = MediaWikiFake()
    title = "User:Editor/Reviewed source"
    wiki.put_page(title, "old editor text", content_model=content_model)
    if content_model is None:
        wiki.content_models.pop(title)
    request = PageEditRequest(title, "Reviewed replacement", (TextReplacement("old", "new"),))

    with pytest.raises(PageEditError, match="unsupported or missing content model"):
        plan_page_edits([request], wiki)


def _create(text: str = "'''New Quest''' is a quest.\n[[Category:Quests]]") -> PageEditRequest:
    return PageEditRequest("New Quest", "Create the quest page", (), text)


def test_a_new_page_is_created_and_recorded_without_a_rollback_text(tmp_path: Path) -> None:
    wiki = MediaWikiFake()
    wiki.put_page("Category:Quests", "Quest pages")
    [edit] = plan_page_edits([_create()], wiki)
    assert render_problems(edit, wiki) == ()

    result = apply_guarded_edits([edit], repo_root=tmp_path, run_dir=tmp_path / "run", client=wiki)

    assert not result.failed
    assert (result.created, result.edited) == (("New Quest",), ())
    assert wiki.pages["New Quest"] == "'''New Quest''' is a quest.\n[[Category:Quests]]"
    [entry] = read_repo_page_manifest(result.manifest_path).entries
    assert (entry.deploy_action, entry.old_revision_id, entry.rollback_text_source) == ("created", None, None)


def test_a_new_page_reports_a_category_without_a_page() -> None:
    [edit] = plan_page_edits([_create()], MediaWikiFake())
    assert render_problems(edit, MediaWikiFake()) == ("category without a page: Category:Quests",)


def test_a_page_to_create_that_exists_fails() -> None:
    wiki = MediaWikiFake()
    wiki.put_page("New Quest", "Editor text")
    with pytest.raises(PageEditError, match="New Quest already exists"):
        plan_page_edits([_create()], wiki)


def test_a_page_created_after_planning_keeps_its_text(tmp_path: Path) -> None:
    wiki = MediaWikiFake()
    [edit] = plan_page_edits([_create()], wiki)
    wiki.put_page("New Quest", "Editor text")

    result = apply_guarded_edits([edit], repo_root=tmp_path, run_dir=tmp_path / "run", client=wiki)

    assert result.failed
    assert result.created == ()
    assert wiki.pages["New Quest"] == "Editor text"


def test_only_pages_to_create_must_be_recorded_as_authored() -> None:
    edit = _request(("{{Enemy}}", ""))
    assert unrecorded_creations([edit, _create()], authored=()) == ("New Quest",)
    assert unrecorded_creations([edit, _create()], authored={"New Quest"}) == ()


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ('create = "Text"\n[[pages.replace]]\nold = "a"\nnew = "b"\n', "both creates and replaces"),
        ('create = "  "\n', "empty create text"),
    ],
)
def test_an_edit_file_with_an_invalid_create_fails(entry: str, message: str) -> None:
    content = f'[[pages]]\ntitle = "New Quest"\nsummary = "s"\n{entry}'.encode()
    with pytest.raises(PageEditError, match=message):
        parse_page_edit_requests(content, source="edits.toml")


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("Lead.\n==Masks==\n{{Item list|cosmetics}}", "heading repeats the page title: Masks"),
        ("Lead.\n=List of Masks=\n{{Item list|cosmetics}}", "level 1 heading: List of Masks"),
    ],
)
def test_an_edit_that_leaves_a_heading_against_the_layout_rule_fails(text: str, problem: str) -> None:
    wiki = MediaWikiFake()
    wiki.put_page("Masks", text + "\nold")
    request = PageEditRequest("Masks", "Replace the list", (TextReplacement("old", "new"),))
    with pytest.raises(PageEditError, match=f"Masks breaks the page layout rule: {problem}"):
        plan_page_edits([request], wiki)


def test_a_heading_inside_a_comment_or_pre_block_is_not_a_heading() -> None:
    wiki = MediaWikiFake()
    wiki.put_page("Masks", "Lead.\n<!--\n=Draft=\n-->\n<pre>\n==Masks==\n</pre>\n== Usage ==\nold")
    [edit] = plan_page_edits([PageEditRequest("Masks", "Edit", (TextReplacement("old", "new"),))], wiki)
    assert edit.content.endswith("new")
