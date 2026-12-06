"""The Spawns dataset folds a character key's placements into the numbers that quest text prints."""

from __future__ import annotations

from erenshor.application.wiki_lua.spawns import build_spawn_records


def _placement(character: str, **values: object) -> dict[str, object]:
    return {
        "character": character,
        "chance": None,
        "respawn": None,
        "resetsOnEntry": 0,
        "x": None,
        "z": None,
        "eventX": None,
        "eventZ": None,
    } | values


def test_a_single_placement_keeps_its_chance_respawn_and_position() -> None:
    records = build_spawn_records([_placement("character:parzgil", chance=75.0, respawn=305.55557, x=379.4, z=611.6)])

    assert records["character:parzgil"] == {
        "places": 1,
        "chanceMin": 75.0,
        "chanceMax": 75.0,
        "respawnMin": 306,
        "respawnMax": 306,
        "x": 379,
        "z": 612,
    }


def test_several_placements_give_ranges_and_no_position() -> None:
    records = build_spawn_records(
        [
            _placement("character:honor guard", chance=33.3, respawn=488.9, x=145.0, z=594.0),
            _placement("character:honor guard", chance=8.3, respawn=305.6, x=633.0, z=444.0),
        ]
    )

    record = records["character:honor guard"]
    assert (record["chanceMin"], record["chanceMax"]) == (8.3, 33.3)
    assert (record["respawnMin"], record["respawnMax"]) == (306, 489)
    assert record["places"] == 2
    assert "x" not in record


def test_a_scripted_spawn_gives_the_place_of_its_event() -> None:
    records = build_spawn_records(
        [_placement("character:demented malaroth", x=428.0, z=642.0, eventX=336.2, eventZ=673.9)]
    )

    assert (records["character:demented malaroth"]["x"], records["character:demented malaroth"]["z"]) == (336, 674)


def test_a_zone_reset_spawn_has_no_respawn_time() -> None:
    records = build_spawn_records([_placement("character:guard", chance=100.0, respawn=300.0, resetsOnEntry=1)])

    record = records["character:guard"]
    assert record["respawnOnEntry"] is True
    assert "respawnMin" not in record
