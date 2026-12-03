"""Resolve how a player learns the words that start a quest."""

from __future__ import annotations

import re
import tomllib
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Sequence
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class DialogHint:
    character: str
    keyword: str
    text: str
    source: str | None


@dataclass(frozen=True, slots=True)
class _Entry:
    index: int
    reply: str
    keywords: tuple[str, ...]
    required_quest: str | None


@dataclass(frozen=True, slots=True)
class _Step:
    parent: int | None
    said: str
    hint: DialogHint | None = None


def load_dialog_hints(path: Path) -> list[DialogHint]:
    """Read reviewed [[hints]], rejecting records that cannot be rendered."""
    with path.open("rb") as file:
        data = tomllib.load(file)
    records = data.get("hints", [])
    if set(data) - {"hints"} or not isinstance(records, list):
        raise ValueError(f"{path.name} must contain only [[hints]] records")
    hints: list[DialogHint] = []
    for number, record in enumerate(records, start=1):
        where = f"{path.name} hint {number}"
        if not isinstance(record, dict) or set(record) - {"character", "keyword", "text", "source"}:
            raise ValueError(f"{where} must have character, keyword, text and optional source")
        character, keyword, text, source = (record.get(field) for field in ("character", "keyword", "text", "source"))
        if not isinstance(character, str) or not character.startswith("character:"):
            raise ValueError(f"{where} needs a character stable key")
        if not isinstance(keyword, str) or not keyword.strip():
            raise ValueError(f"{where} needs a keyword")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{where} needs hint text")
        if source is not None and (not isinstance(source, str) or not source):
            raise ValueError(f"{where} needs a source stable key")
        if ("{source}" in text) != (source is not None):
            raise ValueError(f"{where} must provide both a source and a {{source}} placeholder, or neither")
        hints.append(DialogHint(character, keyword.strip(), text.strip(), source))
    return hints


class _Conversation:
    def __init__(self, entries: list[_Entry]) -> None:
        self.entries = {entry.index: entry for entry in entries}
        self.greetings = {entry.index: _Step(None, "") for entry in entries if not entry.keywords}
        self._natural: dict[str | None, dict[int, _Step]] = {}
        patterns = {
            entry.index: tuple(
                (word, re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", re.IGNORECASE)) for word in entry.keywords
            )
            for entry in entries
            if entry.keywords
        }
        self.edges: dict[int, list[tuple[int, str]]] = {}
        for entry in entries:
            edges: list[tuple[int, str]] = []
            for index, candidates in patterns.items():
                if index == entry.index:
                    continue
                if word := next((word for word, pattern in candidates if pattern.search(entry.reply)), None):
                    edges.append((index, word))
            self.edges[entry.index] = edges

    def from_greeting(self, gate: str | None) -> dict[int, _Step]:
        if gate not in self._natural:
            self._natural[gate] = self.reachable(self.greetings, gate)
        return self._natural[gate]

    def reachable(self, seeds: dict[int, _Step], required_quest: str | None) -> dict[int, _Step]:
        # Do not assume quests are completed unless the assigning line already requires them.
        # GenericHail does not test the typed dialogue's completion gate.
        previous = {
            index: step
            for index, step in seeds.items()
            if not step.said or self.entries[index].required_quest in (None, required_quest)
        }
        pending = deque(previous)
        while pending:
            last = pending.popleft()
            for index, word in self.edges[last]:
                if index not in previous and self.entries[index].required_quest in (None, required_quest):
                    previous[index] = _Step(last, word)
                    pending.append(index)
        return previous

    def path(self, target: int, previous: dict[int, _Step]) -> list[tuple[int, _Step]]:
        path = []
        index: int | None = target
        while index is not None:
            step = previous[index]
            path.append((index, step))
            index = step.parent
        if path[-1][1].hint and self.greetings:
            index = next(reversed(self.greetings))
            path.append((index, self.greetings[index]))
        path.reverse()
        return path


def process_quest_dialog_paths(connection: sqlite3.Connection, hints: Sequence[DialogHint]) -> None:
    """Store the conversation for each executable dialog start, preferring paths without a hint."""
    starts: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for character, target, quest in connection.execute(
        "SELECT source_stable_key, dialog_index, quest_stable_key FROM quest_routes "
        "WHERE phase = 'start' AND method = 'dialog' ORDER BY source_stable_key, dialog_index"
    ):
        if target is None:
            raise ValueError(f"Quest {quest}: {character} dialog start has no assigning entry")
        starts[character].append((target, quest))

    by_character: dict[str, list[DialogHint]] = defaultdict(list)
    for hint in hints:
        if hint.source:
            table = {"character": "characters", "item": "items", "quest": "quests"}.get(hint.source.partition(":")[0])
            if (
                table is None
                or connection.execute(f"SELECT 1 FROM {table} WHERE stable_key = ?", (hint.source,)).fetchone() is None
            ):
                raise ValueError(f"{hint.character} dialogue hint {hint.keyword!r}: unknown source {hint.source!r}")
        by_character[hint.character].append(hint)

    for character in sorted(starts.keys() | by_character.keys()):
        conversation = _Conversation(
            [
                _Entry(
                    index,
                    " ".join(line.strip() for line in (reply or "").splitlines() if line.strip()),
                    tuple(word.strip() for word in (keywords or "").split(",") if word.strip()),
                    gate,
                )
                for index, reply, keywords, gate in connection.execute(
                    "SELECT dialog_index, dialog_text, keywords, required_quest_stable_key FROM character_dialogs "
                    "WHERE character_stable_key = ? ORDER BY dialog_index",
                    (character,),
                )
            ]
        )
        seeds: dict[int, _Step] = {}
        for hint in by_character.get(character, ()):
            matching = [
                entry
                for entry in conversation.entries.values()
                if any(word.casefold() == hint.keyword.casefold() for word in entry.keywords)
            ]
            if not matching:
                raise ValueError(f"{character}: stale dialogue hint {hint.keyword!r} matches no entry")
            for entry in matching:
                if entry.index in conversation.from_greeting(entry.required_quest):
                    raise ValueError(
                        f"{character} dialog {entry.index}: stale hint {hint.keyword!r}"
                        " is already reachable from a greeting"
                    )
                if entry.index in seeds:
                    raise ValueError(f"{character} dialog {entry.index}: multiple hints for one entry")
                seeds[entry.index] = _Step(None, hint.keyword, hint)

        reviewed: dict[str | None, dict[int, _Step]] = {}
        for index, quest in starts.get(character, ()):
            entry = conversation.entries[index]
            gate = entry.required_quest
            previous = conversation.from_greeting(gate)
            if index not in previous:
                if gate not in reviewed:
                    reviewed[gate] = conversation.reachable(seeds, gate)
                previous = reviewed[gate]
            if index not in previous:
                raise ValueError(
                    f"Quest {quest}: {character} dialog {index} ({', '.join(entry.keywords)}) is unreachable from a "
                    "greeting or reviewed hint. Add a hint to dialog-hints.toml."
                )
            connection.executemany(
                "INSERT INTO quest_dialog_path_steps VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    (
                        character,
                        index,
                        position,
                        step_index,
                        step.said,
                        conversation.entries[step_index].reply,
                        step.hint.text if step.hint else None,
                        step.hint.source if step.hint else None,
                    )
                    for position, (step_index, step) in enumerate(conversation.path(index, previous))
                ),
            )
