from erenshor.application.wiki_tooltips.compare import (
    ObservedLine,
    item_cast_time,
    item_worn_line,
    line_differences,
    normalize_damage,
    viewer_exclusion,
)
from erenshor.application.wiki_tooltips.tmp import Span, Tone


def line(text: str, tone: Tone = Tone.NORMAL) -> ObservedLine:
    return ObservedLine("source window", "field", 1, (Span(text, tone),))


def test_exact_match_passes_but_missing_resist_and_tone_do_not() -> None:
    game = [line("Resist Type: Magic", Tone.MAGIC)]
    assert line_differences(game, list(game)) == []
    assert line_differences(game, [line("Resist Type: Magic")])[0]["kind"] == "replace"
    assert line_differences(game, [])[0]["game"][0]["spans"][0]["text"] == "Resist Type: Magic"


def test_damage_interval_exception_does_not_rewrite_the_description() -> None:
    assert normalize_damage(line("Damage: 15 / tick")).text == "Damage: 15 / 3 sec"
    description = line("Apply a DOT that does 15 damage / tick for 6 ticks")
    assert normalize_damage(description) == description


def test_base_dps_is_neither_excluded_nor_accepted_as_an_extra_line() -> None:
    dps = ObservedLine("ItemInfoWindow.DisplayItem", "OtherTextParent", 1, (Span("Base DPS: 4", Tone.NORMAL),))
    assert viewer_exclusion(dps, level_scaled_mana=False) is None
    assert line_differences([], [dps])[0]["kind"] == "insert"


def test_book_requirement_remains_visible_without_known_state() -> None:
    source = "ItemInfoWindow.DisplayItem"
    known = ObservedLine(source, "ReqLvl", 1, (Span("YOU ALREADY KNOW THIS SKILL", Tone.NEGATIVE),))
    requirement = ObservedLine(source, "ReqLvl", 1, (Span("Required Level: 5", Tone.NORMAL),))
    assert viewer_exclusion(known, level_scaled_mana=False) == "viewer book knowledge"
    assert viewer_exclusion(requirement, level_scaled_mana=False) is None


def test_item_cast_time_replaces_or_adds_the_cast_time_line() -> None:
    shown = [line("Spell Line: Generic"), line("Cast Time: 4.0 sec"), line("Resist Type: Magic")]
    assert [entry.text for entry in item_cast_time(shown, "0.0")][1] == "Cast Time: 0.0 sec"
    hidden = [line("Spell Line: Generic"), line("Stuns Target")]
    assert [entry.text for entry in item_cast_time(hidden, "6.3")] == [
        "Spell Line: Generic",
        "Cast Time: 6.3 sec",
        "Stuns Target",
    ]


def test_item_cast_time_keeps_the_face_of_the_details_window() -> None:
    italic = [
        ObservedLine("w", "SpellDetailsDesc", 1, (Span(text, Tone.NORMAL, italic=True),))
        for text in (
            "Spell Line: Generic",
            "Cast Time: 4.0 sec",
        )
    ]
    assert all(span.italic for entry in item_cast_time(italic, "0.0") for span in entry.spans)
    assert all(span.italic for entry in item_cast_time(italic[:1], "6.3") for span in entry.spans)


def test_item_worn_line_follows_the_activatable_lines() -> None:
    window = [
        ObservedLine("w", "Lore", 1, (Span("A helm", Tone.NORMAL),)),
        ObservedLine("w", "ClickSpell", 1, (Span("Activatable: Meditative Trance", Tone.NORMAL),)),
        ObservedLine("w", "ClickSpell", 2, (Span("Must Equip to Cast", Tone.NORMAL),)),
    ]
    assert [entry.text for entry in item_worn_line(window, "Flow")][-1] == "Worn Effect: Flow"
