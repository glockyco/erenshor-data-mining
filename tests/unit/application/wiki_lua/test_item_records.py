"""The item record that ItemsV2 publishes for each item."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.unit.application.wiki_lua.fakes import make_item

from erenshor.application.wiki_lua.item_records import item_record
from erenshor.domain.entities.item_stats import ItemStats
from erenshor.domain.value_objects.crafting_recipe import CraftingRecipe
from erenshor.domain.value_objects.wiki_link import ItemLink

if TYPE_CHECKING:
    from collections.abc import Mapping

    from erenshor.domain.entities.item import Item


def record(
    item: Item,
    *,
    stats: list[ItemStats] | None = None,
    classes: list[str] | None = None,
    recipe: CraftingRecipe | None = None,
    class_display_names: Mapping[str, str] | None = None,
    zone_restrictions: list[tuple[str, str]] | None = None,
) -> dict[str, object]:
    return item_record(
        item,
        stats or [],
        classes or [],
        recipe,
        class_display_names,
        zone_restrictions=zone_restrictions or [],
    )


def test_a_record_holds_the_tooltip_fields_and_the_standard_stats() -> None:
    item = make_item()
    stats = [
        ItemStats.model_validate(
            {
                "item_stable_key": "item:sword_of_flames",
                "quality": "Standard",
                "weapon_dmg": 7,
                "str": 1,
                "dex": None,
                "ac": 3,
            }
        )
    ]

    assert record(
        item,
        stats=stats,
        classes=["Knight", "Paladin"],
        class_display_names={"Knight": "Knight", "Paladin": "Paladin"},
    ) == {
        "name": "Sword of Flames",
        "description": "Long prose should stay out of Lua data modules.",
        "page": "Sword of Flames",
        "icon": "Sword of Flames icon.png",
        "slot": "Primary",
        "weaponType": "Sword",
        "itemLevel": 12,
        "weaponDelay": 2.5,
        "buyValue": 100,
        "sellValue": 25,
        "stackable": False,
        "unique": True,
        "type": "Weapon",
        "damage": 7,
        "armor": 3,
        "classes": ["Knight", "Paladin"],
        "classLinks": [
            {"kind": "class", "stablekey": "class:knight"},
            {"kind": "class", "stablekey": "class:paladin"},
        ],
        "stats": [{"quality": "Standard", "weaponDamage": 7, "ac": 3, "str": 1}],
    }


def test_preserves_all_quality_rows_in_gameplay_order() -> None:
    item = make_item()
    qualities = [
        "Standard",
        "Improved +1",
        "Improved +2",
        "Improved +3",
        "Improved +4",
        "Improved +5",
        "Blessed",
        "Ascended",
    ]
    stats = [
        ItemStats.model_validate(
            {
                "item_stable_key": item.stable_key,
                "quality": quality,
                "weapon_dmg": index + 10,
                "hp": index + 20,
                "ac": index + 1,
            }
        )
        for index, quality in reversed(list(enumerate(qualities)))
    ]

    rows = record(item, stats=stats)["stats"]

    assert isinstance(rows, list)
    assert [row["quality"] for row in rows] == qualities
    assert [row["weaponDamage"] for row in rows] == list(range(10, 18))


def test_damage_and_armor_come_from_the_standard_quality() -> None:
    item = make_item()
    blessed = ItemStats.model_validate(
        {"item_stable_key": item.stable_key, "quality": "Blessed", "weapon_dmg": 12, "ac": 6}
    )
    base = ItemStats.model_validate(
        {"item_stable_key": item.stable_key, "quality": "Standard", "weapon_dmg": 7, "ac": 3}
    )

    result = record(item, stats=[blessed, base])

    assert (result["damage"], result["armor"]) == (7, 3)


def test_preserves_improved_plus_five_resists_from_release_data() -> None:
    item = make_item()
    stats = [
        ItemStats.model_validate(
            {"item_stable_key": item.stable_key, "quality": quality, "mr": mr, "er": er, "pr": pr, "vr": vr}
        )
        for quality, mr, er, pr, vr in (
            ("Standard", 0, 0, 0, 0),
            ("Improved +4", 1, 1, 1, 1),
            ("Improved +5", 6, 7, 8, 9),
        )
    ]

    rows = record(item, stats=stats)["stats"]

    assert isinstance(rows, list)
    by_quality = {row["quality"]: row for row in rows}
    assert {by_quality["Improved +4"][key] for key in ("mr", "er", "pr", "vr")} == {1}
    assert tuple(by_quality["Improved +5"][key] for key in ("mr", "er", "pr", "vr")) == (6, 7, 8, 9)


def test_keeps_the_cast_time_of_the_click_effect() -> None:
    item = make_item(spell_cast_time=1.5, weapon_dly=2.5)

    assert record(item)["castTime"] == 1.5


def test_builds_effect_chance_fields() -> None:
    item = make_item(
        weapon_proc_on_hit_stable_key="spell:ember_proc",
        weapon_proc_chance=33,
        wand_effect_stable_key="spell:wand_proc",
        wand_proc_chance=25,
        bow_effect_stable_key="spell:bow_proc",
        bow_proc_chance=12,
    )

    result = record(item)

    assert (result["weaponProcChance"], result["wandProcChance"], result["bowProcChance"]) == (33, 25, 12)


def test_builds_tooltip_source_fields_and_recipe_links() -> None:
    item = make_item(
        lore="Forged in a reliable test furnace.",
        is_wand=1,
        wand_range=35,
        book_title="The Ember Manual",
        template=1,
    )
    stats = [ItemStats.model_validate({"item_stable_key": item.stable_key, "quality": "Standard", "str": 4})]
    recipe = CraftingRecipe(
        materials=[
            (
                ItemLink(
                    page_title="Chunk of Copper Ore",
                    display_name="Chunk of Copper Ore",
                    image_name="Chunk of Copper Ore",
                ),
                2,
            )
        ],
        results=[
            (
                ItemLink(page_title="Ember Longsword", display_name="Ember Longsword", image_name="Ember Longsword"),
                1,
            )
        ],
    )

    result = record(item, stats=stats, recipe=recipe)

    assert result["description"] == "Forged in a reliable test furnace."
    assert result["bookTitle"] == "The Ember Manual"
    assert result["wandRange"] == 35
    assert result["ingredients"] == [
        {
            "quantity": 2,
            "link": {
                "kind": "item",
                "page": "Chunk of Copper Ore",
                "text": "Chunk of Copper Ore",
                "image": "Chunk of Copper Ore icon.png",
            },
        }
    ]
    assert result["rewards"] == [
        {
            "quantity": 1,
            "link": {
                "kind": "item",
                "page": "Ember Longsword",
                "text": "Ember Longsword",
                "image": "Ember Longsword icon.png",
            },
        }
    ]


def test_lists_the_zones_where_using_an_item_has_another_outcome() -> None:
    stone, plain = make_item(stable_key="item:time_stone"), make_item(stable_key="item:plain")

    restricted = record(
        stone,
        zone_restrictions=[("zone:shiveringtomb2", "returned unused"), ("zone:stowawayportal", "returned unused")],
    )

    assert restricted["zoneRestrictions"] == [
        {"zoneKey": "zone:shiveringtomb2", "outcome": "returned unused"},
        {"zoneKey": "zone:stowawayportal", "outcome": "returned unused"},
    ]
    assert "zoneRestrictions" not in record(plain)


def test_includes_economy_flags_with_nondefault_values() -> None:
    item = make_item(must_be_equipped_to_click=1, player_cannot_sell=1, rare_item=1)

    result = record(item)

    assert result["mustBeEquippedToClick"] is True
    assert result["playerCannotSell"] is True
    assert result["rareItem"] is True
