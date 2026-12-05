"""The item lists: which items each list holds and the column values of their rows."""

from __future__ import annotations

import pytest

from erenshor.application.wiki_lua.item_lists import item_list_modules, item_list_records
from erenshor.domain.value_objects.progression import ProgressionQuestItem

BUCKLER = "item:secondary - 1 - old buckler"
LUTE = "item:weap - 10 - lute"
HELM = "item:head - 5 - helm"

ITEMS: dict[str, dict[str, object]] = {
    BUCKLER: {
        "kind": "weapon",
        "slot": "Secondary",
        "shield": True,
        "wand": False,
        "bow": False,
        "itemLevel": 1,
        "damage": 0,
        "effects": [{"kind": "weaponProc", "spellKey": "spell:bash", "trigger": "Bash", "chance": 5}],
        "stats": [
            {"quality": "Blessed", "ac": 9},
            {"quality": "Standard", "ac": 6},
        ],
        "classLinks": [{"kind": "class", "stablekey": "class:paladin"}],
    },
    LUTE: {
        "kind": "weapon",
        "slot": "Primary",
        "weaponType": "OneHandMelee",
        "shield": False,
        "itemLevel": 10,
        "damage": 7,
        "weaponDelay": 2.0,
        "harmonyMod": 1.5,
        "dissonanceMod": 0.5,
    },
    HELM: {"kind": "armor", "slot": "Head", "itemLevel": 5, "stats": [{"quality": "Standard", "ac": 3}]},
    "item:gen - stone": {"kind": "general"},
}


def test_shields_are_weapons_and_lists_group_by_slot() -> None:
    records = item_list_records(ITEMS, {}, {})

    assert sorted(records) == ["armor/Head", "weapons/Primary", "weapons/Secondary"]  # the stone is in no list
    assert [row["item"] for row in records["weapons/Secondary"]["rows"]] == [BUCKLER]  # type: ignore[index]


def test_a_row_copies_its_record_and_keeps_only_the_standard_stats() -> None:
    [buckler] = item_list_records(ITEMS, {}, {})["weapons/Secondary"]["rows"]  # type: ignore[misc]

    assert buckler == {
        "item": BUCKLER,
        "slot": "Secondary",
        "shield": True,
        "itemLevel": 1,
        "damage": 0,
        "effects": [{"kind": "weaponProc", "spellKey": "spell:bash", "trigger": "Bash", "chance": 5}],
        "stats": {"quality": "Standard", "ac": 6},
        "classes": ["class:paladin"],
    }


def test_harmony_and_dissonance_appear_only_on_instruments() -> None:
    [lute] = item_list_records(ITEMS, {}, {})["weapons/Primary"]["rows"]  # type: ignore[misc]
    [helm] = item_list_records(ITEMS, {}, {})["armor/Head"]["rows"]  # type: ignore[misc]

    assert (lute["harmonyMod"], lute["dissonanceMod"]) == (1.5, 0.5)
    assert "harmonyMod" not in helm


def test_an_equippable_item_without_a_slot_fails() -> None:
    with pytest.raises(ValueError, match="item:weap - x has no slot to group the weapons list by"):
        item_list_records({"item:weap - x": {"kind": "weapon"}}, {}, {})


def test_a_part_names_the_keys_that_have_no_page() -> None:
    known = frozenset({BUCKLER, LUTE, HELM, "spell:bash"})
    catalog: dict[str, dict[str, object]] = {key: {"name": key, "page": key} for key in known}
    catalog["class:paladin"] = {"name": "Paladin"}

    modules = item_list_modules(
        ITEMS, {}, {}, native_catalog=catalog, node_names={}, known_keys=known, part_budget=100_000
    )

    assert any('["class:paladin"] = "Paladin"' in text for path, text in modules.items() if "/" in path)


BLUEPRINT = "item:furniture - stone bank blueprint"
BANK = "item:furniture - stone bank"
BELT = "item:gen - belt lamp"
FACTS: dict[str, dict[str, object]] = {
    BLUEPRINT: {"usages": [{"kind": "quest_requirement", "target_stable_key": "quest:furniture-stone-bank"}]},
    BANK: {"sources": [{"kind": "vendor", "source_stable_key": "character:breena", "conditions": "c1"}]},
    "item:gen - stone": {
        "usages": [{"kind": "smithing", "mechanic": "upgrade_material", "target_stable_key": "item:mold - box"}]
    },
    "item:weapon - sword": {
        "usages": [{"kind": "smithing", "mechanic": "combine_matching", "target_stable_key": "item:mold - vessel"}]
    },
}
CONDITIONS = {
    BANK: {
        "c1": [
            {
                "gate_key": "unlock",
                "alternatives": [[{"predicate": "quest_done", "reference_stable_key": "quest:furniture-stone-bank"}]],
            }
        ]
    }
}
GENERAL: dict[str, dict[str, object]] = {
    BLUEPRINT: {"kind": "general"},
    BANK: {"kind": "general", "furnitureSet": True},
    BELT: {"kind": "cosmetic", "cosmeticEffect": "belt lamp"},
    "item:mold - box": {"kind": "general"},
    "item:mold - vessel": {"kind": "general"},
    "item:mold - sword": {
        "kind": "mold",
        "ingredients": [{"quantity": 1, "link": {"kind": "item", "stablekey": "item:ore - iron ore"}}],
    },
    # A mold that no one can get keeps no recipe in the published facts, so the list has nothing to show.
    "item:mold - unused": {"kind": "mold"},
    "item:gen - note": {"kind": "general", "assignQuestOnRead": "quest:note"},
}


def test_a_blueprint_lists_the_furniture_that_its_quest_makes_a_vendor_sell() -> None:
    records = item_list_records(GENERAL, FACTS, CONDITIONS)

    [blueprint] = records["blueprints"]["rows"]  # type: ignore[misc]
    assert blueprint["item"] == BLUEPRINT
    assert blueprint["furniture"] == [BANK]
    assert blueprint["quests"] == ["quest:furniture-stone-bank"]


def test_an_item_is_in_every_use_list_it_qualifies_for() -> None:
    records = item_list_records(GENERAL, FACTS, CONDITIONS)

    quest_items = [row["item"] for row in records["quest items"]["rows"]]  # type: ignore[index]
    assert quest_items == ["item:furniture - stone bank blueprint", "item:gen - note"]
    assert [row["item"] for row in records["molds"]["rows"]] == [  # type: ignore[index]
        "item:mold - box",
        "item:mold - sword",
        "item:mold - vessel",
    ]
    assert [row["cosmeticEffect"] for row in records["cosmetics"]["rows"]] == ["belt lamp"]  # type: ignore[index]


def test_a_template_without_a_recipe_says_what_it_does() -> None:
    records = item_list_records(GENERAL, FACTS, CONDITIONS)

    rows = {row["item"]: row for row in records["molds"]["rows"]}  # type: ignore[index]
    assert rows["item:mold - vessel"]["smithing"] == "combine_matching"
    assert "smithing" not in rows["item:mold - box"]


RING = "item:ring - tempestalia"
STORM = "spell:invoke storm"
SCENT = "quest:scent of brashell"
RING_RECORDS: dict[str, dict[str, object]] = {RING: {"kind": "armor", "slot": "Ring"}}
RING_USE = ProgressionQuestItem(SCENT, RING, "casts", STORM)


def test_an_item_that_a_quest_needs_without_a_hand_in_is_a_quest_item() -> None:
    records = item_list_records(RING_RECORDS, {}, {}, (RING_USE,))

    [row] = records["quest items"]["rows"]  # type: ignore[misc]
    assert row["needs"] == [{"quest": SCENT, "relation": "casts", "key": STORM}]


def test_a_quest_use_that_has_no_wording_fails_generation() -> None:
    with pytest.raises(ValueError, match="no wording for the use 'swims' of item:ring - tempestalia"):
        item_list_records(RING_RECORDS, {}, {}, (ProgressionQuestItem(SCENT, RING, "swims", STORM),))


def test_a_part_names_the_progression_node_of_a_use() -> None:
    door = "door:fallen braxonia"
    use = ProgressionQuestItem(SCENT, RING, "key", door)
    modules = item_list_modules(
        RING_RECORDS,
        {},
        {},
        (use,),
        native_catalog={
            RING: {"name": "Tempestalia", "page": "Tempestalia"},
            SCENT: {"name": "The Scent of Brashell", "page": "The Scent of Brashell"},
        },
        node_names={door: "Fallen Braxonia gate"},
        known_keys={RING, SCENT},
        part_budget=100_000,
    )
    assert any(f'["{door}"] = "Fallen Braxonia gate"' in text for path, text in modules.items() if "/" in path)
