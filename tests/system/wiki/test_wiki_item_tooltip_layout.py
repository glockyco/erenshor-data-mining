"""Browser coverage for the layout of item tooltip cards on the local wiki."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest
from playwright.sync_api import expect

if TYPE_CHECKING:
    from playwright.sync_api import Page

WIKI_BASE_URL = os.environ.get("ERENSHOR_WIKI_BASE_URL", "http://localhost:8088")

# The game centers the effect lines below the description, like the description itself.
_TEXT_OFFSETS_FROM_CARD_CENTER = """
selectors => selectors.flatMap(selector =>
    [...document.querySelectorAll(selector)].map(line => {
        const card = line.closest('.item-tooltip');
        const range = document.createRange();
        range.selectNodeContents(line);
        const text = range.getBoundingClientRect();
        const box = card.getBoundingClientRect();
        return {
            selector,
            text: line.textContent.trim(),
            offset: (text.left + text.right) / 2 - (box.left + box.right) / 2,
        };
    })
)
"""


@pytest.mark.parametrize(
    ("title", "selectors"),
    [
        (
            "Item_Effect_Lines_Fixture",
            [".item-tooltip-activatable-name", ".item-tooltip .item-spell-flag"],
        ),
        ("Abyssal_Plate", [".item-tooltip-worn-name", ".item-tooltip-proc-usage"]),
        ("Ember_Longsword", [".item-tooltip-proc-name"]),
        ("Item_Consumable_Effect_Fixture", [".item-tooltip-activatable-name", ".item-tooltip-proc-usage"]),
    ],
)
def test_effect_lines_are_centered_in_the_card(browser_page: Page, title: str, selectors: list[str]) -> None:
    browser_page.goto(f"{WIKI_BASE_URL}/index.php?title={title}", wait_until="domcontentloaded")
    browser_page.locator(".item-tooltip").first.wait_for()

    lines = browser_page.evaluate(_TEXT_OFFSETS_FROM_CARD_CENTER, selectors)

    assert {line["selector"] for line in lines} == set(selectors)
    assert [line for line in lines if abs(line["offset"]) > 2] == []


@pytest.mark.parametrize("title", ["Item_Effect_Lines_Fixture", "Item_Consumable_Effect_Fixture"])
def test_effect_line_keeps_a_gap_below_the_description(browser_page: Page, title: str) -> None:
    browser_page.goto(f"{WIKI_BASE_URL}/index.php?title={title}", wait_until="domcontentloaded")
    browser_page.locator(".item-tooltip-activatable-name").first.wait_for()

    gap = browser_page.evaluate(
        """() => {
            const text = node => { const r = document.createRange(); r.selectNodeContents(node); return r; };
            const description = document.querySelector('.item-tooltip-description').firstChild;
            const effect = document.querySelector('.item-tooltip-activatable-name');
            return text(effect).getBoundingClientRect().top - text(description).getBoundingClientRect().bottom;
        }"""
    )

    assert gap >= 6


def test_spell_scroll_lines_keep_the_game_blank_lines(browser_page: Page) -> None:
    browser_page.goto(
        f"{WIKI_BASE_URL}/index.php?title=Item_Spell_Scroll_Spacing_Fixture", wait_until="domcontentloaded"
    )
    browser_page.locator(".item-tooltip-book-description").first.wait_for()

    requirement, mana, spell_type, description = browser_page.evaluate(
        """() => ['.item-tooltip-book-requirement', '.item-tooltip-book-detail',
                  '.item-tooltip-book-detail + .item-tooltip-book-detail', '.item-tooltip-book-description']
            .map(selector => { const r = document.querySelector(selector).getBoundingClientRect();
                               return { top: r.top, bottom: r.bottom }; })"""
    )

    # The game leaves a blank line before Mana Cost and before the description, none between the details.
    line = mana["bottom"] - mana["top"]
    assert mana["top"] - requirement["bottom"] >= line * 0.8
    assert spell_type["top"] - mana["bottom"] < 2
    assert description["top"] - spell_type["bottom"] >= line * 0.8


def test_historical_notice_does_not_push_item_tooltip_below_infobox(browser_page: Page) -> None:
    browser_page.goto(f"{WIKI_BASE_URL}/index.php?title=Historical_Layout_Item", wait_until="domcontentloaded")
    notice = browser_page.locator(".navbox").first
    infobox = browser_page.locator(".portable-infobox").first
    tooltip = browser_page.locator(".item-tooltip").first
    tooltip.wait_for()

    notice_box = notice.bounding_box()
    infobox_box = infobox.bounding_box()
    tooltip_box = tooltip.bounding_box()

    assert notice_box is not None and infobox_box is not None and tooltip_box is not None
    assert notice_box["y"] + notice_box["height"] <= infobox_box["y"]
    assert tooltip_box["y"] < infobox_box["y"] + infobox_box["height"]
    assert tooltip_box["x"] + tooltip_box["width"] <= infobox_box["x"]


def test_quality_tabs_remember_selection_on_another_article(browser_page: Page) -> None:
    browser_page.goto(f"{WIKI_BASE_URL}/index.php?title=Ember_Longsword")
    tabs = browser_page.get_by_role("tablist", name="Ember Longsword quality")
    expect(tabs.get_by_role("tab")).to_have_count(8)
    standard = tabs.get_by_role("tab", name="Standard")
    expect(standard).to_have_attribute("aria-selected", "true")
    standard.press("End")
    ascended = tabs.get_by_role("tab", name="Ascended")
    expect(ascended).to_be_focused()
    expect(ascended).to_have_attribute("aria-selected", "true")
    borders = ascended.evaluate(
        "tab => ['Top','Right','Bottom','Left'].map(edge => getComputedStyle(tab)[`border${edge}Width`])"
    )
    assert len(set(borders)) == 1
    expect(browser_page.get_by_role("tabpanel")).to_have_count(1)

    browser_page.goto(f"{WIKI_BASE_URL}/index.php?title=Abyssal_Plate")
    expect(browser_page.get_by_role("tabpanel", name="Ascended")).to_be_visible()
    browser_page.reload()
    expect(browser_page.get_by_role("tabpanel", name="Ascended")).to_be_visible()
    browser_page.emulate_media(media="print")
    expect(browser_page.locator(".item-tooltip-quality:visible")).to_have_count(8)
    expect(browser_page.locator(".item-tooltip-quality-label:visible")).to_have_count(8)


def test_vector_article_bounds_match_wikigg(browser_page: Page) -> None:
    """Check the article edges seen on wiki.gg, including both sides of the sidebar breakpoint."""
    browser_page.goto(f"{WIKI_BASE_URL}/index.php?title=Abyssal_Plate")
    browser_page.locator(".item-tooltip").first.wait_for()
    article = browser_page.locator(".content-wrapper #content > .content-body > main")
    for width, left, right in [
        (390, 12, 378),
        (720, 12, 708),
        (721, 160, 708),
        (731, 160, 718),
        (900, 160, 887),
        (901, 177, 884),
        (992, 201, 967),
        (993, 201, 792),
        (1190, 201, 989),
        (1191, 201, 850),
    ]:
        browser_page.set_viewport_size({"width": width, "height": 900})
        box = article.bounding_box()
        assert box is not None
        assert (box["x"], box["x"] + box["width"]) == pytest.approx((left, right), abs=1), width
        if width > 720:
            panel = browser_page.locator("#mw-panel").bounding_box()
            assert panel is not None
            assert panel["x"] + panel["width"] <= box["x"], width
