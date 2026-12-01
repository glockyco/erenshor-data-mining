"""Compare typed tooltip facts and keep every unmatched line visible."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from typing import Any

from erenshor.application.wiki_tooltips.tmp import Lines, Span, Tone, parse_tmp

_QUALITY_NAMES = dict(
    zip(
        (1, 11, 12, 13, 14, 15, 2, 3),
        ("Standard", "Improved +1", "Improved +2", "Improved +3", "Improved +4", "Improved +5", "Blessed", "Ascended"),
        strict=True,
    )
)
_TICK_DAMAGE = re.compile(r"^Damage: [0-9]+(?:\.[0-9]+)? / tick$")
_KNOWN = re.compile(r"^YOU ALREADY KNOW THIS (?:SKILL|SPELL)$")
_HINTS = re.compile(r"^\(Hold (?:RIGHT MOUSE|CONTROL|DPAD DOWN) for details\)$")
_CAST_TIME = re.compile(r"^Cast Time: [0-9]+(?:\.[0-9]+)? sec$")


@dataclass(frozen=True, slots=True)
class ObservedLine:
    source: str
    field: str
    index: int
    spans: tuple[Span, ...]

    @property
    def text(self) -> str:
        return "".join(span.text for span in self.spans)


def normalize_line(spans: tuple[Span, ...]) -> tuple[Span, ...]:
    """Normalize whitespace that HTML collapses, without normalizing tone or text."""
    parts: list[Span] = []
    pending_space = False
    for span in spans:
        for piece in re.findall(r"\s+|\S+", span.text):
            if piece.isspace():
                pending_space = bool(parts)
                continue
            if pending_space:
                last = parts[-1]
                parts[-1] = Span(last.text + " ", last.tone, last.italic)
                pending_space = False
            if parts and (parts[-1].tone, parts[-1].italic) == (span.tone, span.italic):
                last = parts[-1]
                parts[-1] = Span(last.text + piece, last.tone, last.italic)
            else:
                parts.append(Span(piece, span.tone, span.italic))
    return tuple(parts)


def read_game_window(window: dict[str, Any], stable_key: str) -> dict[str, Lines]:
    """Parse all active fields. Leave inactive raw buffers in the capture only."""
    fields: dict[str, Lines] = {}
    for name, field in window["fields"].items():
        if field["active"]:
            fields[name] = parse_tmp(
                field["text"],
                source=window["source"],
                stable_key=stable_key,
                field=name,
                color=field["color"],
                face_color=field["face_color"],
                italic=field["italic"],
            )
    return fields


def viewer_exclusion(line: ObservedLine, *, level_scaled_mana: bool) -> str | None:
    text = line.text
    if line.source == "ItemInfoWindow.DisplayItem":
        if line.field == "ReqLvl" and _KNOWN.fullmatch(text):
            return "viewer book knowledge"
        if line.field == "ClickDesc" and _HINTS.fullmatch(text):
            return "viewer controls"
        if line.field == "Lore" and text == "Use CTRL + CLICK to separate stacks.":
            return "viewer controls"
    if (
        line.source == "ItemInfoWindow.LoadSpellDetails"
        and line.field == "SpellDetailsDesc"
        and level_scaled_mana
        and re.fullmatch(r"Mana Regen [+-][0-9]+(?:\.[0-9]+)?", text)
    ):
        return "viewer level scaled Mana Regen"
    return None


def normalize_damage(line: ObservedLine) -> ObservedLine:
    """Apply the approved unit change only on a mechanical damage row."""
    if not _TICK_DAMAGE.fullmatch(line.text):
        return line
    spans = list(line.spans)
    tail = spans[-1]
    if not tail.text.endswith(" / tick"):
        raise ValueError(f"Damage units cross differently styled spans: {line.text}")
    spans[-1] = Span(tail.text.removesuffix(" / tick") + " / 3 sec", tail.tone, tail.italic)
    return ObservedLine(line.source, line.field, line.index, tuple(spans))


def item_cast_time(details: list[ObservedLine], seconds: str) -> list[ObservedLine]:
    """Apply D14: an activatable casts for the item's own time, which the details window misstates.

    The window prints the spell's charge time, or nothing when the item also has a worn
    effect. The wiki prints the item's time after the damage row, or after the spell line.
    """
    wanted = f"Cast Time: {seconds} sec"
    lines = list(details)
    for index, line in enumerate(lines):
        if _CAST_TIME.fullmatch(line.text):
            lines[index] = ObservedLine(line.source, line.field, line.index, (_styled_like(line, wanted),))
            return lines
    anchor = max(
        (index for index, line in enumerate(lines) if line.text.startswith(("Damage:", "Spell Line:"))),
        default=None,
    )
    if anchor is None:
        raise ValueError("Item spell details have no spell line to place the cast time after")
    source = lines[anchor]
    italic = source.spans[0].italic if source.spans else False
    lines.insert(anchor + 1, ObservedLine(source.source, source.field, 0, (Span(wanted, Tone.NORMAL, italic),)))
    return lines


def _styled_like(line: ObservedLine, text: str) -> Span:
    """A span of new text in the tone and face of the line it stands for, which the game styles per field."""
    first = line.spans[0] if line.spans else Span("", Tone.NORMAL)
    return Span(text, first.tone, first.italic)


def item_worn_line(window: list[ObservedLine], spell_name: str) -> list[ObservedLine]:
    """Apply D14: show the worn effect that the item window hides behind an activatable."""
    click = [index for index, line in enumerate(window) if line.field == "ClickSpell"]
    if not click:
        raise ValueError("Item window has no activatable line for the worn effect to follow")
    first = window[click[0]]
    worn = ObservedLine(first.source, "ClickSpell", 0, (_styled_like(first, f"Worn Effect: {spell_name}"),))
    return [*window[: click[-1] + 1], worn, *window[click[-1] + 1 :]]


def line_differences(
    expected: list[ObservedLine],
    actual: list[ObservedLine],
) -> list[dict[str, Any]]:
    """Compare text and tone together and retain source line and field provenance."""
    matcher = SequenceMatcher(
        a=[normalize_line(line.spans) for line in expected],
        b=[normalize_line(line.spans) for line in actual],
        autojunk=False,
    )
    return [
        {"kind": tag, "game": [asdict(line) for line in expected[a:b]], "wiki": [asdict(line) for line in actual[c:d]]}
        for tag, a, b, c, d in matcher.get_opcodes()
        if tag != "equal"
    ]


def quality_name(quantity: int) -> str:
    return _QUALITY_NAMES[quantity]


def lines_for(source: str, field: str, lines: Lines) -> list[ObservedLine]:
    return [ObservedLine(source, field, index, spans) for index, spans in enumerate(lines, 1)]


def label(text: str) -> tuple[Span, ...]:
    return (Span(text, Tone.NORMAL),)
