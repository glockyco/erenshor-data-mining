"""Tests for the scripted texts of the clean build."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

import pytest

from erenshor.application.processor.scripted_texts import process_scripted_texts
from erenshor.application.processor.writer import Writer

if TYPE_CHECKING:
    from pathlib import Path

_STATUE = "object:summerevent:statue[1]"
_THRONE = "object:vitheosend:throne[2]"
_FIEND = "prefab-object:abc:reliquary%20fiend[0]"


@pytest.fixture
def writer(tmp_path: Path) -> Writer:
    writer = Writer(tmp_path / "clean.sqlite")
    writer.create_schema()
    conn = writer.conn
    conn.executemany(
        "INSERT INTO quests (stable_key, db_name, display_name, image_name) VALUES (?, ?, ?, ?)",
        [(f"quest:{name}", name, name, name) for name in ("bellwain", "thedarkflame", "thelifeflame")],
    )
    conn.executemany(
        "INSERT INTO zones (stable_key, scene_name, zone_name, display_name, image_name, zone_type)"
        " VALUES (?, ?, ?, ?, ?, 'Outdoor')",
        [
            ("zone:summerevent", "SummerEvent", "Bellwain Island", "Bellwain Island", "Bellwain Island"),
            ("zone:vitheosend", "VitheosEnd", "Vitheo's Rest", "Vitheo's Rest", "Vitheo's Rest"),
        ],
    )
    conn.execute(
        "INSERT INTO characters (stable_key, display_name, image_name, encounter_tier, level_scales_with_player)"
        " VALUES ('character:reliquary fiend', 'Reliquary Fiend', 'Reliquary Fiend', 'boss', 0)"
    )
    conn.execute(
        "INSERT INTO scripted_events (event_key, quest_stable_key, rule, zone_stable_key, note)"
        f" VALUES ('{_STATUE}:script:AngelScript:0', 'quest:bellwain', 'bellwain_reveal', 'zone:summerevent', 'n')"
    )
    return writer


@pytest.fixture
def raw() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript(
        """
        CREATE TABLE Characters (StableKey TEXT PRIMARY KEY, NPCName TEXT);
        CREATE TABLE QuestActivationEffects (
            ListenerKey TEXT, Script TEXT, AtomKind TEXT, AtomStableKey TEXT
        );
        CREATE TABLE ScriptedTexts (
            TextKey TEXT PRIMARY KEY, ObjectKey TEXT, Scene TEXT, CharacterStableKey TEXT,
            Script TEXT, ComponentIndex INTEGER, Field TEXT, LineIndex INTEGER, Text TEXT
        );
        """
    )
    conn.execute("INSERT INTO Characters VALUES ('character:reliquary fiend', 'Reliquary Fiend')")
    conn.executemany(
        "INSERT INTO QuestActivationEffects VALUES (?, 'MultiQuestListener', 'quest_done', ?)",
        [(f"{_THRONE}:script:MultiQuestListener:0", quest) for quest in ("quest:thedarkflame", "quest:thelifeflame")],
    )
    return conn


def _text(
    raw: sqlite3.Connection,
    obj: str,
    line: tuple[str, str, int],
    text: str,
    *,
    scene: str | None = None,
    character: str | None = None,
) -> None:
    script, field, index = line
    key = f"{obj}:script:{script}:0:{field}:{index}"
    raw.execute(
        "INSERT INTO ScriptedTexts VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?)",
        (key, obj, scene, character, script, field, index, text),
    )


def _rows(writer: Writer) -> list[tuple[object, ...]]:
    rows = writer.conn.execute(
        "SELECT script, line_index, way, speaker, text, is_random, character_stable_key, zone_stable_key,"
        " (SELECT group_concat(quest_stable_key) FROM"
        "  (SELECT quest_stable_key FROM scripted_text_quests q WHERE q.text_key = t.text_key"
        "   ORDER BY quest_stable_key))"
        " FROM scripted_texts t ORDER BY text_key"
    ).fetchall()
    return [tuple(row) for row in rows]


def test_a_finishing_controller_ties_its_lines_to_its_quest(writer: Writer, raw: sqlite3.Connection) -> None:
    _text(raw, _STATUE, ("AngelScript", "Shouts", 0), "Captain Bellwain shouts: Wait...", scene="SummerEvent")
    _text(raw, _STATUE, ("AngelScript", "Shouts", 1), "Bellsie Bellwain: Hello, Captain.", scene="SummerEvent")

    assert process_scripted_texts(raw, writer) == 2
    assert _rows(writer) == [
        (
            "AngelScript",
            0,
            "shout",
            None,
            "Captain Bellwain shouts: Wait...",
            0,
            None,
            "zone:summerevent",
            "quest:bellwain",
        ),
        (
            "AngelScript",
            1,
            "shout",
            None,
            "Bellsie Bellwain: Hello, Captain.",
            0,
            None,
            "zone:summerevent",
            "quest:bellwain",
        ),
    ]


def test_an_emote_that_waits_for_two_quests_ties_to_both(writer: Writer, raw: sqlite3.Connection) -> None:
    _text(raw, _THRONE, ("MultiQuestListener", "Emote", 0), "The Abomination stirs.", scene="VitheosEnd")

    process_scripted_texts(raw, writer)

    assert _rows(writer) == [
        (
            "MultiQuestListener",
            0,
            "emote",
            None,
            "The Abomination stirs.",
            0,
            None,
            "zone:vitheosend",
            "quest:thedarkflame,quest:thelifeflame",
        ),
    ]


def test_a_boss_shout_names_the_boss_in_capitals(writer: Writer, raw: sqlite3.Connection) -> None:
    _text(raw, _FIEND, ("ReliquaryFiend", "Shouts", 0), "You will not leave!", character="character:reliquary fiend")

    process_scripted_texts(raw, writer)

    assert _rows(writer) == [
        (
            "ReliquaryFiend",
            0,
            "battle",
            "RELIQUARY FIEND",
            "YOU WILL NOT LEAVE!",
            1,
            "character:reliquary fiend",
            None,
            None,
        ),
    ]
    assert writer.conn.execute("SELECT prefix FROM scripted_texts").fetchone()[0] == "RELIQUARY FIEND SHOUTS: "


def test_a_script_without_a_print_rule_fails_the_build(writer: Writer, raw: sqlite3.Connection) -> None:
    _text(raw, _STATUE, ("NewScript", "Lines", 0), "Hello", scene="SummerEvent")

    with pytest.raises(ValueError, match=r"NewScript\.Lines, which has no print rule"):
        process_scripted_texts(raw, writer)
