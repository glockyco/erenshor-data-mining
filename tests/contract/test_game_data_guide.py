"""The Game Data guide states what the generator and the repository do."""

from __future__ import annotations

import re
from pathlib import Path

from erenshor.application.wiki.generators.field_preservation import DEFAULT_PRESERVATION_RULES

REPO_ROOT = Path(__file__).resolve().parents[2]
GUIDE = REPO_ROOT / "wiki" / "content" / "Erenshor Wiki" / "Game Data.wiki"
TEMPLATES_DIR = REPO_ROOT / "wiki" / "templates"

# The guide states each preservation rule with one fixed label.
RULE_BY_LABEL = {
    "Kept": "preserve",
    "Kept, filled when blank": "prefer_manual",
    "Replaced, kept when the game has no value": "prefer_database",
    "Merged": "merge",
}
_FIELD_ROW = re.compile(
    r"^\|\s*([A-Za-z]+)\s*\|\|\s*<code>([^<]+)</code>\s*\|\|\s*"
    r'class="ec-(keep|mixed)"\s*\|\s*(.+?)\s*$',
    re.MULTILINE,
)
_TEMPLATE_LINK = re.compile(r"\[\[Template:([^|\]]+)")
_CATEGORY_TAG = re.compile(r"\[\[Category:([^|\]]+)\]\]")
_CATEGORY_LINK = re.compile(r"\[\[:Category:([^|\]]+)\]\]")


def _section(page: str, heading: str) -> str:
    text = (GUIDE.with_suffix("") / f"{page}.wiki").read_text(encoding="utf-8")
    start = text.index(f"== {heading} ==")
    end = text.find("\n== ", start + 1)
    return text[start : end if end != -1 else len(text)]


def test_guide_field_table_equals_the_preservation_rules() -> None:
    section = _section("Editing", "Editing an article that the bot maintains")
    rows = [(match.group(1), match.group(2), match.group(4)) for match in _FIELD_ROW.finditer(section)]
    unknown_labels = sorted({label for _, _, label in rows if label not in RULE_BY_LABEL})
    assert not unknown_labels, f"Labels without a rule: {unknown_labels}"

    stated = {(template, field, RULE_BY_LABEL[label]) for template, field, label in rows}
    expected = {
        (template, field, rule)
        for template, fields in DEFAULT_PRESERVATION_RULES.items()
        for field, rule in fields.items()
        if rule != "override"
    }

    assert stated == expected, (
        f"Rules missing from the guide: {sorted(expected - stated)}\n"
        f"Rows that no rule backs: {sorted(stated - expected)}"
    )


def test_itemdata_editor_fields_match_the_reader_and_remain_kept() -> None:
    source = (REPO_ROOT / "wiki/modules/Erenshor/ItemData.lua").read_text()
    declaration = re.search(r"p\.EDITOR_FIELDS\s*=\s*\{([^}]+)\}", source)
    assert declaration is not None
    editor_fields = set(re.findall(r"([a-z]+)\s*=\s*true", declaration.group(1)))
    assert editor_fields
    rows = {
        (match.group(1), match.group(2), match.group(4))
        for match in _FIELD_ROW.finditer(_section("Editing", "Data-backed item pages"))
    }
    assert rows == {("ItemData", field, "Kept") for field in editor_fields}


def test_guide_lists_every_repository_template() -> None:
    section = _section("Templates", "Templates that the project maintains")
    listed = {match.group(1) for match in _TEMPLATE_LINK.finditer(section)}
    owned = {
        path.relative_to(TEMPLATES_DIR).with_suffix("").as_posix()
        for path in TEMPLATES_DIR.rglob("*.wiki")
        if path.name != "doc.wiki"
    }

    assert listed == owned, (
        f"Templates missing from the guide: {sorted(owned - listed)}\n"
        f"Listed templates that do not exist: {sorted(listed - owned)}"
    )


def test_guide_explains_every_historical_category() -> None:
    notice = (TEMPLATES_DIR / "Historical Content.wiki").read_text(encoding="utf-8")
    assigned = set(_CATEGORY_TAG.findall(notice))
    assert assigned, "The notice template no longer assigns a category."

    explained = set(_CATEGORY_LINK.findall(_section("Editing", "Removed, renamed, and unused content")))

    assert sorted(assigned - explained) == []


def test_guide_navigation_and_bookmarks() -> None:
    overview = GUIDE.read_text()
    navigation = (TEMPLATES_DIR / "Game data navigation.wiki").read_text()
    root = "Erenshor Wiki:Game Data"
    pages = {root: overview}
    for name in ("Editing", "Templates", "Technical reference", "Maintenance"):
        pages[f"{root}/{name}"] = (GUIDE.with_suffix("") / f"{name}.wiki").read_text()

    for title, source in pages.items():
        assert "{{Game data navigation}}" in source
        assert f"[[{title}|" in navigation
        if title != root:
            for heading in re.findall(r"^==+ (.+?) ==+$", source, re.MULTILINE):
                anchor = heading.replace(" ", "_")
                assert f'<span id="{anchor}">[[{title}#{heading}|' in overview

    assert "{{#invoke:Erenshor/GameData|guideIndex|anchors=yes}}" in overview
    assert "{{#invoke:Erenshor/GameData|guide}}" in pages[f"{root}/Technical reference"]


def test_ownership_labels_match_preservation_rules() -> None:
    for heading in ("Editing an article that the bot maintains", "Data-backed item pages"):
        for match in _FIELD_ROW.finditer(_section("Editing", heading)):
            expected = "keep" if RULE_BY_LABEL[match.group(4)] == "preserve" else "mixed"
            assert match.group(3) == expected, match.group(0)


def test_editor_requests_have_queues_and_instructions() -> None:
    template = (TEMPLATES_DIR / "Editor request.wiki").read_text()
    categories = set(_CATEGORY_TAG.findall(template))
    assert categories == {"Incomplete walkthroughs", "Pages needing verification"}
    for category in categories:
        page = GUIDE.parents[1] / "Category" / f"{category}.wiki"
        assert "[[Template:Editor request|" in page.read_text()
