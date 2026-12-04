"""Scripted texts: the lines that scene and character scripts write to the chat.

The export records each line with its object and script. The script decides how
the game shows a line and which name it prints before it, and a code fact pins
each script's print statement. A text ties to a quest when its controller
finishes that quest (``scripted_events``) or waits for it (a
``MultiQuestListener`` in ``QuestActivationEffects``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3

    from .writer import Writer


@dataclass(frozen=True, slots=True)
class _Print:
    """How the game prints one text field."""

    way: str
    # The name printed before the line: "character" for the NPC on the object,
    # a literal for a fixed speaker, or None when the line stands alone.
    speaker: str | None = None
    # What the game prints before the line, with {speaker} for the name.
    prefix: str | None = None
    upper_speaker: bool = False
    upper_text: bool = False
    random: bool = False


_PRINTS = {
    # code-fact: scripted_text.angel_shout
    ("AngelScript", "Shouts"): _Print("shout"),
    # code-fact: scripted_text.multi_quest_emote
    ("MultiQuestListener", "Emote"): _Print("emote"),
    # code-fact: scripted_text.reliquary_fiend_shout
    ("ReliquaryFiend", "Shouts"): _Print(
        "battle", speaker="character", prefix="{speaker} SHOUTS: ", upper_speaker=True, upper_text=True, random=True
    ),
    # code-fact: scripted_text.phase_shift_shout
    ("NPCPhaseShift", "ShoutLine"): _Print("battle"),
    # code-fact: scripted_text.fight_event_spawn
    ("NPCFightEvent", "PromptOnSpawn"): _Print("battle"),
    # code-fact: scripted_text.fight_event_cast
    ("NPCFightEvent", "PromptOnCast"): _Print("battle"),
    # code-fact: scripted_text.astra_spawn
    ("AstraListener", "SpawnText"): _Print("battle"),
    # code-fact: scripted_text.astra_alert
    ("AstraListener", "AlertMsg"): _Print("battle"),
    # code-fact: scripted_text.twin_anger
    ("RewardListener", "AngerLines"): _Print(
        "battle", speaker="Frost or Inferno", prefix="{speaker} shouts: ", upper_text=True, random=True
    ),
    # code-fact: scripted_text.shout_response
    ("NPCShoutListener", "Responses"): _Print("shout", speaker="character", prefix="{speaker} shouts: ", random=True),
    # code-fact: scripted_text.shout_keyword
    # The word the player shouts to wake the listener, in any case.
    ("NPCShoutListener", "KeyWord"): _Print("keyword"),
    # code-fact: scripted_text.memory_lore
    ("MemorySphere", "Lore"): _Print("say"),
}


def _controller_key(text_key: str, field: str, line_index: int) -> str:
    """The ``<object>:script:<Script>:<index>`` key that controller tables use."""
    suffix = f":{field}:{line_index}"
    if not text_key.endswith(suffix):
        raise ValueError(f"Scripted text key {text_key!r} does not end in {suffix!r}")
    return text_key[: -len(suffix)]


def process_scripted_texts(raw: sqlite3.Connection, writer: Writer) -> int:
    """Write ``scripted_texts`` and ``scripted_text_quests``. Return the number of texts."""
    conn = writer.conn
    zones = dict(conn.execute("SELECT scene_name, stable_key FROM zones"))
    characters = {key for (key,) in conn.execute("SELECT stable_key FROM characters")}
    rows = raw.execute(
        "SELECT TextKey, ObjectKey, Scene, CharacterStableKey, Script, Field, LineIndex, Text"
        " FROM ScriptedTexts ORDER BY TextKey"
    ).fetchall()
    if not rows:
        return 0
    finishes: dict[str, list[str]] = {}
    for event, quest in conn.execute("SELECT event_key, quest_stable_key FROM scripted_events"):
        finishes.setdefault(event, []).append(quest)
    waits: dict[str, list[str]] = {}
    for listener, quest in raw.execute(
        "SELECT DISTINCT ListenerKey, AtomStableKey FROM QuestActivationEffects"
        " WHERE Script = 'MultiQuestListener' AND AtomKind = 'quest_done' ORDER BY ListenerKey, AtomStableKey"
    ):
        waits.setdefault(listener, []).append(quest)

    texts: list[dict[str, object]] = []
    quests: list[dict[str, object]] = []
    for text_key, object_key, scene, character, script, field, line_index, text in rows:
        rule = _PRINTS.get((script, field))
        if rule is None:
            raise ValueError(f"Scripted text {text_key!r} comes from {script}.{field}, which has no print rule")
        if character is not None and character not in characters:
            raise ValueError(f"Scripted text {text_key!r} names {character!r}, which the clean database lacks")
        zone = None
        if scene is not None:
            zone = zones.get(scene)
            if zone is None:
                raise ValueError(f"Scripted text {text_key!r} is in scene {scene!r}, which has no zone")
        speaker = rule.speaker
        if speaker == "character":
            if character is None:
                raise ValueError(f"{script} text {text_key!r} prints its NPC's name but has no character")
            (name,) = raw.execute("SELECT NPCName FROM Characters WHERE StableKey = ?", (character,)).fetchone()
            speaker = str(name)
        if speaker and rule.upper_speaker:
            speaker = speaker.upper()
        texts.append(
            {
                "text_key": text_key,
                "object_key": object_key,
                "script": script,
                "field": field,
                "line_index": line_index,
                "way": rule.way,
                "speaker": speaker,
                "prefix": rule.prefix.format(speaker=speaker) if rule.prefix else None,
                "text": text.upper() if rule.upper_text else text,
                "is_random": int(rule.random),
                "character_stable_key": character,
                "zone_stable_key": zone,
            }
        )
        controller = _controller_key(text_key, field, line_index)
        quests.extend(
            {"text_key": text_key, "quest_stable_key": quest}
            for quest in dict.fromkeys([*finishes.get(controller, ()), *waits.get(controller, ())])
        )
    writer.insert_scripted_texts(texts)
    writer.insert_scripted_text_quests(quests)
    return len(texts)
