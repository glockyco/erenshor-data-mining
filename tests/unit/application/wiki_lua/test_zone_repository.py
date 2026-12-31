from __future__ import annotations

from pathlib import Path

from erenshor.application.processor.writer import Writer
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.zones import ZoneRepository


def test_overview_repository_retains_connection_conditions_of_lines_that_connect(tmp_path: Path) -> None:
    path = tmp_path / "overview.sqlite"
    writer = Writer(path)
    writer.create_schema()
    writer.conn.executemany(
        "INSERT INTO zones (stable_key, scene_name, zone_name, display_name, wiki_page_name, image_name, zone_type) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            ("zone:one", "One", "One", "One", "One", "One", "Outdoor"),
            ("zone:two", "Two", "Two", "Two", "Two", "Two", "Dungeon"),
        ],
    )
    writer.conn.executemany(
        "INSERT INTO characters (stable_key, display_name, image_name, encounter_tier, level, "
        "is_friendly, invulnerable, can_be_damaged, level_scales_with_player) "
        "VALUES (?, 'Fixture', 'Fixture', ?, ?, ?, ?, ?, 0)",
        [
            ("character:releasable", "enemy", 34, 0, 1, 1),
            ("character:permanent", "enemy", 99, 0, 1, 0),
            ("character:town", "npc", 99, 1, 0, 1),
        ],
    )
    writer.conn.execute(
        "INSERT INTO character_deduplications (group_key, member_stable_key, is_wiki_generated) "
        "VALUES ('character:group', 'character:releasable', 1)"
    )
    writer.conn.executemany(
        "INSERT INTO character_spawns (character_stable_key, spawn_point_stable_key, zone_stable_key, "
        "is_directly_placed, spawn_chance, level_mod) VALUES (?, ?, 'zone:one', 0, ?, ?)",
        [
            ("character:releasable", "spawn:a", 50, 1),
            ("character:releasable", "spawn:b", 50, 1),
            ("character:permanent", "spawn:c", 50, 0),
            ("character:town", "spawn:d", 50, 0),
            ("character:releasable", "spawn:zero", 0, 20),
        ],
    )
    writer.conn.executemany(
        "INSERT INTO zone_lines (stable_key, scene, destination_zone_stable_key, component_is_enabled, "
        "collider_is_trigger, has_enabled_trigger, is_enabled, is_usable, unusable_reason) "
        "VALUES (?, 'One', 'zone:two', 1, 1, ?, ?, ?, ?)",
        [
            ("line:open", 1, 1, 1, None),
            ("line:locked", 1, 1, 1, None),
            ("line:inactive", 1, 0, 1, None),
            ("line:return", 1, 0, 1, None),
            ("line:not-physical", 0, 1, 0, "trigger_collider_disabled"),
            ("line:reviewed", 1, 1, 0, "Reviewed fixture obstruction."),
            ("line:never", 1, 0, 1, None),
        ],
    )
    writer.conn.executemany(
        "INSERT INTO gate_conditions (subject_kind, subject_stable_key, gate, group_index, atom_kind, atom_stable_key) "
        "VALUES ('zone_line', ?, ?, 0, ?, ?)",
        [
            ("line:locked", "fixture", "quest_done", "quest:gate"),
            ("line:never", "activation:object:never", "never", "object:never"),
        ],
    )
    writer.conn.execute(
        "INSERT INTO zone_line_destination_contexts "
        "VALUES ('line:return', 'stored_return', 'destination', 'landing', 'source')"
    )
    writer.conn.commit()
    connection = DatabaseConnection(path, read_only=True)
    try:
        repo = ZoneRepository(connection)
        spawns = repo.get_zone_overview_spawns()
        releasable = [row for row in spawns if row["character"] == "character:group"]
        assert len(releasable) == 1
        assert releasable[0]["damageable"] == 1 and releasable[0]["levelMod"] == 1
        assert any(row["damageable"] == 0 for row in spawns)
        assert any(row["tier"] == "npc" for row in spawns)
        connections = {row["line"]: row for row in repo.get_zone_overview_connections()}
        assert set(connections) == {"line:open", "line:locked", "line:inactive", "line:return"}
        assert connections["line:open"]["conditional"] == 0
        assert connections["line:locked"]["conditional"] == 1
        assert connections["line:inactive"]["conditional"] == 1
        assert connections["line:return"]["kind"] == "stored_return"
        assert connections["line:return"]["destination"] is None
    finally:
        connection.close()
        writer.conn.close()


def test_overview_marks_rare_spawns_and_called_helpers_but_not_bosses(tmp_path: Path) -> None:
    path = tmp_path / "incidental.sqlite"
    writer = Writer(path)
    writer.create_schema()
    writer.conn.execute(
        "INSERT INTO zones (stable_key, scene_name, zone_name, display_name, wiki_page_name, image_name, zone_type) "
        "VALUES ('zone:one', 'One', 'One', 'One', 'One', 'One', 'Dungeon')"
    )
    writer.conn.executemany(
        "INSERT INTO characters (stable_key, display_name, image_name, encounter_tier, level, "
        "is_friendly, invulnerable, can_be_damaged, level_scales_with_player) "
        "VALUES (?, 'Fixture', 'Fixture', ?, 10, 0, 0, 1, 0)",
        [
            ("character:usual", "enemy"),
            ("character:rare", "enemy"),
            ("character:helper", "enemy"),
            ("character:second-boss", "boss"),
        ],
    )
    writer.conn.executemany(
        "INSERT INTO character_spawns (character_stable_key, spawn_point_stable_key, zone_stable_key, "
        "is_directly_placed, spawn_chance, source_script) VALUES (?, ?, 'zone:one', 0, ?, ?)",
        [
            ("character:usual", "spawn:a", 99.99, None),
            ("character:rare", "spawn:a", 0.01, None),
            ("character:helper", "spawn:call", None, "FightEvent"),
            ("character:helper", "spawn:b", 50, None),
            ("character:second-boss", "spawn:call", None, "FightEvent"),
        ],
    )
    writer.conn.executemany(
        "INSERT INTO character_summons VALUES (?, 'spawn:call', 'FightEvent', 'Adds', 'alive', 0, 'character:usual')",
        [("character:helper",), ("character:second-boss",)],
    )
    writer.conn.commit()
    connection = DatabaseConnection(path, read_only=True)
    try:
        rows = ZoneRepository(connection).get_zone_overview_spawns()
        assert sorted((row["character"], row["incidental"]) for row in rows) == [
            ("character:helper", 0),
            ("character:helper", 1),
            ("character:rare", 1),
            ("character:second-boss", 0),
            ("character:usual", 0),
        ]
    finally:
        connection.close()
        writer.conn.close()


def test_explorer_indexes_actual_character_sources_in_their_own_scene(tmp_path: Path) -> None:
    import sqlite3

    path = tmp_path / "loot.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE characters(stable_key, display_name, is_vendor, encounter_tier);
            CREATE TABLE wiki_character_spawns(zone_stable_key, character_stable_key, spawn_chance,
                                               source_script, is_directly_placed);
            CREATE TABLE item_sources(source_copy_stable_key, item_stable_key, kind, probability_max);
            CREATE TABLE items(stable_key, display_name, wiki_page_name);
            INSERT INTO characters VALUES ('boss','Plaxitheris',0,'boss'), ('other','Other',0,'enemy');
            INSERT INTO wiki_character_spawns VALUES ('island','boss',1,NULL,0), ('island','boss',1,NULL,0),
                ('unused','boss',0,NULL,0), ('island','other',1,NULL,0);
            INSERT INTO items VALUES ('eye','Eye of Plaxitheris','Eye of Plaxitheris'), ('bread','Bread','Bread');
            INSERT INTO item_sources VALUES
                ('boss','eye','character_drop',100), ('other','eye','character_drop',10),
                ('boss','bread','common_world_item',10), ('boss','bread','vendor',100),
                ('boss','bread','character_drop',0);
        """)
    with DatabaseConnection(path, read_only=True) as connection:
        assert ZoneRepository(connection).get_explorer_entries() == [
            ("island", "drops", "Eye of Plaxitheris", "eye", "Plaxitheris")
        ]
