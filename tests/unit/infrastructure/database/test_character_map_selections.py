from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from erenshor.application.processor.writer import Writer
from erenshor.application.wiki_lua.link_catalog import build_map_selections
from erenshor.domain.value_objects.item_public_view import PublicPlace, PublicSource
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository


@pytest.fixture
def characters(tmp_path: Path) -> Iterator[tuple[Writer, CharacterRepository]]:
    path = tmp_path / "characters.sqlite"
    writer = Writer(path)
    writer.create_schema()
    connection = DatabaseConnection(path, read_only=True)
    try:
        yield writer, CharacterRepository(connection)
    finally:
        connection.close()
        writer.conn.close()


def _place(writer: Writer, key: str, name: str, tier: str, spawns: list[tuple[str, str, float]]) -> None:
    writer.insert_characters(
        [
            {
                "stable_key": key,
                "display_name": name,
                "wiki_page_name": name,
                "image_name": name,
                "encounter_tier": tier,
                "can_be_damaged": int(tier != "npc"),
                "level_scales_with_player": 0,
            }
        ]
    )
    writer.insert_character_deduplications([{"group_key": key, "member_stable_key": key}])
    writer.insert_character_spawns(
        [
            {"character_stable_key": key, "spawn_point_stable_key": spawn, "scene": scene, "spawn_chance": chance}
            for spawn, scene, chance in spawns
        ]
    )
    writer.conn.commit()


def test_a_character_at_one_spawn_point_selects_its_marker_and_several_select_the_name_search(
    characters: tuple[Writer, CharacterRepository],
) -> None:
    writer, repo = characters
    _place(writer, "character:finkle", "Finkle", "npc", [("spawn:hidden:1", "Hidden", 100.0)])
    _place(
        writer,
        "character:bandit",
        "Bandit",
        "enemy",
        [("spawn:hidden:2", "Hidden", 80.0), ("spawn:brake:1", "Brake", 80.0)],
    )
    _place(writer, "character:keeper", "Keeper", "npc", [("spawn:a", "Hidden", 100.0), ("spawn:b", "Hidden", 100.0)])

    assert repo.get_map_selections({"Hidden", "Brake"}) == {
        "character:finkle": "marker:spawn:hidden:1",
        "character:bandit": "enemy:Bandit",
        "character:keeper": "npc:Keeper",
    }


def test_the_map_shows_no_spawn_off_its_scenes_or_without_a_chance(
    characters: tuple[Writer, CharacterRepository],
) -> None:
    writer, repo = characters
    _place(
        writer,
        "character:bandit",
        "Bandit",
        "enemy",
        [("spawn:hidden:2", "Hidden", 80.0), ("spawn:void:1", "Void", 80.0)],
    )
    _place(writer, "character:unused", "Unused", "npc", [("spawn:hidden:3", "Hidden", 0.0)])
    _place(writer, "character:away", "Away", "npc", [("spawn:void:2", "Void", 100.0)])

    # One spawn point is left on the map, so the bandit's marker replaces the name search.
    assert repo.get_map_selections({"Hidden"}) == {"character:bandit": "marker:spawn:hidden:2"}


def _source(item: str, place_set: str) -> PublicSource:
    # Map selections read only the item and its place set.
    return cast("PublicSource", SimpleNamespace(item_stable_key=item, place_set_key=place_set))


def _located(place_set: str, scene: str, marker: str | None, relation: str = "spawn") -> PublicPlace:
    return PublicPlace(place_set, place_set + scene, relation, scene, None, marker, None, None, None, None, None, None)


class _PublicView:
    def __init__(self, sources: list[PublicSource], places: list[PublicPlace]) -> None:
        self._sources, self._places = sources, places

    def sources(self) -> list[PublicSource]:
        return self._sources

    def places(self, place_set_key: str | None) -> list[PublicPlace]:
        return [place for place in self._places if place.place_set_key == place_set_key]


def test_an_item_selects_the_map_only_with_a_source_the_map_marks(
    characters: tuple[Writer, CharacterRepository],
) -> None:
    _, repo = characters
    view = _PublicView(
        [_source("item:ring", "drop"), _source("item:ghost", "unplaced"), _source("item:far", "void")],
        [
            _located("drop", "Hidden", "spawn:hidden:2"),
            _located("unplaced", "Hidden", "spawn:hidden:9", relation="unlocated"),
            _located("void", "Void", "spawn:void:1"),
        ],
    )

    assert build_map_selections(repo, view, {"Hidden"}) == {"item:ring": "item:item:ring"}
