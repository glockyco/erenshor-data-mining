from __future__ import annotations

import json
from pathlib import Path

import pytest

from erenshor.application.processor.mapping import (
    MappingOverride,
    load_mapping,
    validate_character_name_overrides,
)


def _override(*, display_name: str, expected_npc_name: str | None) -> MappingOverride:
    return MappingOverride(
        display_name=display_name,
        wiki_page_name=display_name,
        image_name=display_name,
        expected_npc_name=expected_npc_name,
        is_wiki_generated=1,
        is_map_visible=1,
        encounter_tier=None,
        loot_unreachable=False,
        never_met=None,
    )


def test_load_mapping_preserves_expected_npc_name(tmp_path: Path) -> None:
    path = tmp_path / "mapping.json"
    path.write_text(
        json.dumps(
            {
                "rules": {
                    "character:guard": {
                        "display_name": "Fire Guard",
                        "wiki_page_name": "Fire Guard",
                        "image_name": "Fire Guard",
                        "expected_npc_name": "Guard",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    mapping, _, _ = load_mapping(path)

    assert mapping["character:guard"]["expected_npc_name"] == "Guard"


def test_matching_game_name_needs_no_pin() -> None:
    mapping = {"character:guard": _override(display_name="Guard", expected_npc_name=None)}

    validate_character_name_overrides(mapping, {"character:guard": "Guard"})


def test_pinned_intentional_rename_is_valid() -> None:
    mapping = {"character:guard": _override(display_name="Fire Guard", expected_npc_name="Guard")}

    validate_character_name_overrides(mapping, {"character:guard": "Guard"})


def test_unpinned_display_name_override_is_rejected() -> None:
    mapping = {"character:guard": _override(display_name="Fire Guard", expected_npc_name=None)}

    with pytest.raises(ValueError, match="without 'expected_npc_name'"):
        validate_character_name_overrides(mapping, {"character:guard": "Guard"})


def test_changed_pinned_game_name_is_rejected() -> None:
    mapping = {"character:guard": _override(display_name="Fire Guard", expected_npc_name="Guard")}

    with pytest.raises(ValueError, match="expected NPCName 'Guard', found 'Arcanist'"):
        validate_character_name_overrides(mapping, {"character:guard": "Arcanist"})


def _write_rule(tmp_path: Path, **fields: object) -> Path:
    path = tmp_path / "mapping.json"
    rule = {"display_name": "Catnip", "wiki_page_name": "Catnip", "image_name": "Catnip", **fields}
    path.write_text(json.dumps({"rules": {"character:catnip": rule}}))
    return path


def test_encounter_tier_override_is_loaded(tmp_path: Path) -> None:
    characters, _, _ = load_mapping(_write_rule(tmp_path, encounter_tier="enemy", reason="Killed for a quest item."))

    assert characters["character:catnip"]["encounter_tier"] == "enemy"


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"encounter_tier": "rare", "reason": "x"}, "must be one of"),
        ({"encounter_tier": "enemy"}, "requires a 'reason'"),
    ],
)
def test_invalid_encounter_tier_override_is_rejected(tmp_path: Path, fields: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        load_mapping(_write_rule(tmp_path, **fields))


def test_unreachable_loot_requires_a_reason(tmp_path: Path) -> None:
    characters, _, _ = load_mapping(_write_rule(tmp_path, loot_unreachable=True, reason="Destroyed by its fight."))
    assert characters["character:catnip"]["loot_unreachable"] is True

    with pytest.raises(ValueError, match="'loot_unreachable' requires a 'reason'"):
        load_mapping(_write_rule(tmp_path, loot_unreachable=True))


def test_a_never_met_copy_carries_its_reason(tmp_path: Path) -> None:
    characters, _, _ = load_mapping(_write_rule(tmp_path, never_met=True, reason="Inactive at load."))
    assert characters["character:catnip"]["never_met"] == "Inactive at load."

    with pytest.raises(ValueError, match="'never_met' requires a 'reason'"):
        load_mapping(_write_rule(tmp_path, never_met=True))


def test_only_a_character_can_be_never_met(tmp_path: Path) -> None:
    path = _write_rules(
        tmp_path,
        {"item:catnip": {"display_name": "Catnip", "image_name": "Catnip", "never_met": True, "reason": "Unused."}},
    )
    with pytest.raises(ValueError, match="'never_met' applies only to a character"):
        load_mapping(path)


def test_a_stance_rule_cannot_set_the_image(tmp_path: Path) -> None:
    path = tmp_path / "mapping.json"
    path.write_text(json.dumps({"rules": {"stance:normal": {"display_name": "Normal", "wiki_page_name": "Normal"}}}))
    rules, _, _ = load_mapping(path)
    assert rules["stance:normal"]["image_name"] is None

    path.write_text(json.dumps({"rules": {"stance:normal": {"display_name": "Normal", "image_name": "Normal"}}}))
    with pytest.raises(ValueError, match="must not set 'image_name'"):
        load_mapping(path)


def _write_rules(tmp_path: Path, rules: dict[str, object]) -> Path:
    path = tmp_path / "mapping.json"
    path.write_text(json.dumps({"rules": rules}))
    return path


def test_a_zone_line_exclusion_maps_the_line_to_its_reason(tmp_path: Path) -> None:
    path = _write_rules(tmp_path, {"zoneline:a": {"is_usable": 0, "reason": " No walk reaches it. "}})
    assert load_mapping(path) == ({}, {}, {"zoneline:a": "No walk reaches it."})


@pytest.mark.parametrize(
    "rule",
    [
        {"is_usable": 1, "reason": "A rule cannot make a line usable."},
        {"is_usable": False, "reason": "Not an integer."},
        {"is_usable": "0", "reason": "Not an integer."},
        {"reason": "No exclusion."},
        {"is_usable": 0},
        {"is_usable": 0, "reason": " "},
        {"is_usable": 0, "reason": 3},
        {"is_usable": 0, "reason": "Reviewed.", "component_is_enabled": 1},
    ],
)
def test_a_zone_line_rule_must_be_a_reviewed_exclusion(tmp_path: Path, rule: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="zoneline:a"):
        load_mapping(_write_rules(tmp_path, {"zoneline:a": rule}))


@pytest.mark.parametrize("key", ["character:a", "spawn:a", "trigger:a", "zone:a"])
def test_only_a_zone_line_rule_can_set_usability(tmp_path: Path, key: str) -> None:
    rule = {"display_name": "A", "image_name": "A", "is_usable": 0, "reason": "Wrong kind."}
    with pytest.raises(ValueError, match="'is_usable' belongs to a zoneline: rule"):
        load_mapping(_write_rules(tmp_path, {key: rule}))
