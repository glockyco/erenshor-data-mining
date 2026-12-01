import re
from collections.abc import Iterator
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from erenshor.application.wiki.generators.field_preservation import FieldPreservationConfig, FieldPreservationHandler
from erenshor.application.wiki.generators.pages.entities import EntityPageGenerator
from erenshor.application.wiki.generators.sections.item import ItemSectionGenerator
from erenshor.application.wiki.services.class_display_service import ClassDisplayNameService
from erenshor.application.wiki_deploy.link_audit import LinkTargets
from erenshor.domain.enriched_data.item import EnrichedItemData
from erenshor.domain.entities.item import Item
from erenshor.domain.entities.item_stats import ItemStats
from erenshor.domain.entities.skill import Skill
from erenshor.domain.entities.spell import Spell
from erenshor.domain.value_objects.crafting_recipe import CraftingRecipe
from erenshor.domain.value_objects.item_public_view import (
    ItemStatus,
    PublicCondition,
    PublicPlace,
    PublicSource,
    PublicUse,
)
from erenshor.domain.value_objects.proc_info import ProcInfo
from erenshor.domain.value_objects.source_info import SourceInfo
from erenshor.domain.value_objects.wiki_link import AbilityLink, CharacterLink, ItemLink, QuestLink, ZoneLink
from erenshor.infrastructure.database.connection import DatabaseConnection


@pytest.fixture
def class_display(tmp_path: Path) -> Iterator[ClassDisplayNameService]:
    with DatabaseConnection(tmp_path / "classes.sqlite") as db:
        with db.connect() as conn:
            conn.execute("CREATE TABLE classes (class_name TEXT PRIMARY KEY, display_name TEXT NOT NULL)")
            conn.executemany(
                "INSERT INTO classes VALUES (?, ?)",
                [
                    ("Duelist", "Windblade"),
                    ("Stormcaller", "Stormcaller"),
                    ("UnfamiliarInternal", "Bard"),
                ],
            )
        yield ClassDisplayNameService(db)


def test_weapon_page_uses_single_lua_item_tooltip() -> None:
    generator = ItemSectionGenerator()
    item = Item(
        stable_key="item:ember_longsword",
        display_name="Ember Longsword",
        item_name="Ember Longsword",
        required_slot="PrimaryOrSecondary",
        this_weapon_type="OneHandMelee",
        item_value=12500,
    )
    enriched = EnrichedItemData(
        item=item,
        stats=[ItemStats(item_stable_key=item.stable_key, quality="Standard", weapon_dmg=10)],
        classes=[],
    )

    result = generator.generate_template(enriched, "Ember Longsword")

    assert "{{ItemTooltip" in result
    assert "|kind=Weapon" in result
    assert "|damage=10" in result
    assert "|stablekey=item:ember_longsword" in result
    assert "{{Item/Weapon" not in result
    assert result.count("{{ItemTooltip") == 1


def test_harmony_and_dissonance_are_unscaled_tooltip_multipliers() -> None:
    item = Item(
        stable_key="item:lute",
        display_name="Lute",
        required_slot="Secondary",
        instrument=1,
        harmony_mod=0.070000000298023224,
        dissonance_mod=0.0,
    )
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=item, stats=[ItemStats(item_stable_key=item.stable_key, quality="Standard")], classes=[]),
        "Lute",
    )
    assert "|harmony=0.07\n" in result
    assert "|dissonance=0\n" in result


def test_songwriting_quotes_exported_pages_as_literal_text() -> None:
    item = Item(stable_key="item:book - songwriting", display_name="A Guide To Songwriting", book_title="Songwriting")
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=item, stats=[], classes=[], book_pages=("A Guide to Songwriting", "Notes | Chords")),
        "A Guide To Songwriting",
    )
    assert "|book_text=<p>A Guide to Songwriting</p>\n<p>Notes &#124; Chords</p>" in result
    assert "|song_mechanics=1\n" in result
    assert "|song_reference=" not in result


def test_weapon_tooltip_args_are_display_ready(class_display: ClassDisplayNameService) -> None:
    """Proc fields carry the legacy display contract: linked spell name,
    .png icon, cast time in seconds, and blanks instead of zero noise."""
    generator = ItemSectionGenerator(class_display=class_display)
    item = Item(
        stable_key="item:oldenbow",
        display_name="Oldenbow",
        item_name="Oldenbow",
        required_slot="Primary",
        this_weapon_type="TwoHandBow",
        is_bow=1,
        bow_range=25,
        is_wand=0,
        wand_range=1,
        weapon_dly=1.6,
    )
    spell = Spell(
        stable_key="spell:ice_spear",
        spell_name="Ice Spear",
        display_name="Ice Spear",
        wiki_page_name="Ice Spear",
        image_name="Ice Spear",
        required_level=21,
        spell_charge_time=60.0,
        target_damage=1100,
        target_healing=0,
        shielding_amt=0,
        xp_bonus=0.0,
    )
    enriched = EnrichedItemData(
        item=item,
        stats=[ItemStats(item_stable_key=item.stable_key, quality="Standard", weapon_dmg=38)],
        classes=["Stormcaller"],
        proc=ProcInfo(
            proc_link=AbilityLink(page_title="Ice Spear", display_name="Ice Spear", image_name="Ice Spear"),
            description="",
            proc_chance="8",
            proc_style="Attack",
            spell=spell,
        ),
    )

    result = generator.generate_template(enriched, "Oldenbow")

    assert "|icon=Oldenbow icon.png" in result
    assert "|type=Primary\n" in result
    assert "|two_handed=True" in result
    assert "|range=25" in result
    assert "|proc_spell_name={{AbilityLink|stablekey=spell:ice_spear}}" in result
    assert "|proc_spell_icon=Ice Spear icon.png" in result
    assert "|proc_cast_time=1.0" in result
    assert "|proc_target_damage=1100" in result
    assert "|proc_target_healing=\n" in result
    assert "|proc_shielding_amt=\n" in result
    assert "|proc_xp_bonus=\n" in result
    assert "|classes=Stormcaller\n" in result


@pytest.mark.parametrize("slot", ["Primary", "Head", "Charm"])
def test_item_class_restrictions_accept_new_classes_and_database_names(
    slot: str, class_display: ClassDisplayNameService
) -> None:
    item = Item(stable_key="item:restriction", item_name="Restriction", required_slot=slot)
    enriched = EnrichedItemData(
        item=item,
        stats=[ItemStats(item_stable_key=item.stable_key, quality="Standard", weapon_dmg=10)],
        classes=["Duelist", "UnfamiliarInternal"],
    )

    result = ItemSectionGenerator(class_display=class_display).generate_template(enriched, "Restriction")

    assert "|classes=Bard, Windblade\n" in result
    assert "|duelist=" not in result
    assert "UnfamiliarInternal" not in result
    assert "item-tooltip-class" not in result


def test_scroll_class_levels_follow_item_restrictions_and_database_names(
    class_display: ClassDisplayNameService,
) -> None:
    item = Item(
        stable_key="item:scroll",
        item_name="Scroll",
        required_slot="General",
        teach_spell_stable_key="spell:lesson",
    )
    enriched = EnrichedItemData(
        item=item,
        stats=[],
        classes=["Duelist", "UnfamiliarInternal"],
        taught_spell=Spell(stable_key="spell:lesson", spell_name="Lesson", required_level=7),
    )

    result = ItemSectionGenerator(class_display=class_display).generate_template(enriched, "Scroll")

    assert "|class_levels=Windblade: 7, Bard: 7\n" in result
    assert "|required_level=7\n" in result
    assert "|duelist_level=" not in result
    assert "item-tooltip-book-class-req" not in result


def test_skill_book_class_levels_follow_skill_mapping_and_database_names(
    class_display: ClassDisplayNameService,
) -> None:
    item = Item(
        stable_key="item:book",
        item_name="Book",
        required_slot="General",
        teach_skill_stable_key="skill:lesson",
    )
    enriched = EnrichedItemData(
        item=item,
        stats=[],
        classes=["Stormcaller"],
        taught_skill=Skill(
            stable_key="skill:lesson",
            skill_name="Lesson",
            class_levels={"Duelist": 9, "UnfamiliarInternal": 3, "Stormcaller": 0},
        ),
    )

    result = ItemSectionGenerator(class_display=class_display).generate_template(enriched, "Book")

    assert "|class_levels=Windblade: 9, Bard: 3\n" in result
    assert "Stormcaller: 0" not in result
    assert "|duelist_level=" not in result
    assert "item-tooltip-book-class-req" not in result


def test_item_class_rendering_requires_database_display_names() -> None:
    item = Item(stable_key="item:test", item_name="Test", required_slot="Primary")
    enriched = EnrichedItemData(
        item=item,
        stats=[ItemStats(item_stable_key=item.stable_key, quality="Standard")],
        classes=["UnfamiliarInternal"],
    )
    with pytest.raises(ValueError, match="ClassDisplayNameService"):
        ItemSectionGenerator().generate_template(enriched, "Test")


def test_two_handed_melee_keeps_game_label_and_category_flag() -> None:
    item = Item(
        stable_key="item:two_handed_sword",
        item_name="Two-Handed Sword",
        required_slot="Primary",
        this_weapon_type="TwoHandMelee",
        weapon_dly=2,
    )
    enriched = EnrichedItemData(
        item=item,
        stats=[ItemStats(item_stable_key=item.stable_key, quality="Standard", weapon_dmg=20)],
        classes=[],
    )

    result = ItemSectionGenerator().generate_template(enriched, "Two-Handed Sword")

    assert "|type=Primary - 2-Handed" in result
    assert "|two_handed=True" in result


def test_melee_range_matches_game_and_does_not_appear_without_attack_stats() -> None:
    sword = Item(
        stable_key="item:weap - 1 - rusty sword",
        item_name="Rusty Shortsword",
        required_slot="PrimaryOrSecondary",
        this_weapon_type="OneHandMelee",
        weapon_dly=1.25,
    )
    stats = [ItemStats(item_stable_key=sword.stable_key, quality="Standard", weapon_dmg=3)]
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=sword, stats=stats, classes=[]), "Rusty Shortsword"
    )
    assert "|range=1\n" in result

    armor = sword.model_copy(update={"required_slot": "Chest", "weapon_dly": 0})
    no_damage = [ItemStats(item_stable_key=sword.stable_key, quality="Standard", weapon_dmg=0)]
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=armor, stats=no_damage, classes=[]), "Rusty Shortsword"
    )
    assert "|range=\n" in result


def test_click_effect_requires_equipping_only_when_game_flag_is_set() -> None:
    item = Item(
        stable_key="item:back - 42 - wakeweaver",
        item_name="Wakeweaver",
        required_slot="Back",
        item_effect_on_click_stable_key="spell:dru - predator's grace",
        must_be_equipped_to_click=1,
    )
    stats = [ItemStats(item_stable_key=item.stable_key, quality="Standard", ac=100)]
    enriched = EnrichedItemData(item=item, stats=stats, classes=[])
    generator = ItemSectionGenerator()

    assert "|must_equip=True" in generator.generate_template(enriched, "Wakeweaver")
    unflagged = EnrichedItemData(item=item.model_copy(update={"must_be_equipped_to_click": 0}), stats=stats, classes=[])
    assert "|must_equip=\n" in generator.generate_template(unflagged, "Wakeweaver")


def test_item_window_value_uses_no_trade_flag_not_vendor_sell_restriction() -> None:
    generator = ItemSectionGenerator()
    bow = Item(stable_key="item:molorai_bow", item_name="Molorai Bow", required_slot="Primary", item_value=400)
    stats = [ItemStats(item_stable_key=bow.stable_key, quality="Standard", weapon_dmg=23)]
    assert "|value=400\n" in generator.generate_template(
        EnrichedItemData(item=bow, stats=stats, classes=[]), "Molorai Bow"
    )

    restricted = bow.model_copy(update={"item_value": 5000, "no_trade_no_destroy": 1})
    assert "|value=Unsellable\n" in generator.generate_template(
        EnrichedItemData(item=restricted, stats=stats, classes=[]), "Restricted Bow"
    )

    vendor_only = bow.model_copy(update={"player_cannot_sell": 1})
    assert "|value=400\n" in generator.generate_template(
        EnrichedItemData(item=vendor_only, stats=stats, classes=[]), "Vendor Restricted Bow"
    )

    wakeweaver = Item(stable_key="item:wakeweaver", item_name="Wakeweaver", required_slot="Back", item_value=0)
    assert "|value=Unsellable\n" in generator.generate_template(
        EnrichedItemData(item=wakeweaver, stats=stats, classes=[]), "Wakeweaver"
    )


def _proc_generator() -> EntityPageGenerator:
    generator = object.__new__(EntityPageGenerator)
    generator.context = SimpleNamespace(
        spell_repo=SimpleNamespace(
            get_spell_by_stable_key=lambda key: Spell(
                stable_key=key,
                spell_name=key,
                display_name=key,
                wiki_page_name=key,
                image_name=key,
            )
        )
    )
    return generator


def test_weapon_proc_trigger_follows_the_item_window() -> None:
    generator = _proc_generator()

    def style(required_slot: str, shield: int) -> str:
        item = Item(
            stable_key=f"item:{required_slot.lower()}",
            item_name=required_slot,
            required_slot=required_slot,
            shield=shield,
            weapon_proc_on_hit_stable_key="spell:stun",
            weapon_proc_chance=10,
        )
        proc = generator._extract_proc(item)
        assert proc is not None
        return proc.proc_style

    assert style("Primary", 0) == "Attack"
    assert style("Secondary", 1) == "Bash"
    assert style("Bracer", 0) == "Cast"

    ring = Item(
        stable_key="item:proc_ring",
        item_name="Proc Ring",
        required_slot="Ring",
        weapon_proc_on_hit_stable_key="spell:stun",
        weapon_proc_chance=10,
    )
    with pytest.raises(ValueError, match="item:proc_ring: the item window shows no trigger"):
        generator._extract_proc(ring)


def test_item_effect_selection_matches_game_click_priority() -> None:
    generator = _proc_generator()
    item = Item(
        stable_key="item:helmet_of_clarity",
        display_name="Helmet of Clarity",
        item_name="Helmet of Clarity",
        item_effect_on_click_stable_key="spell:meditative_trance",
        worn_effect_stable_key="spell:flow",
    )

    proc = generator._extract_proc(item)

    assert proc is not None
    assert proc.proc_style == "Activatable"
    assert proc.spell is not None
    assert proc.spell.stable_key == "spell:meditative_trance"

    generator = ItemSectionGenerator()
    item = Item(
        stable_key="item:magical_bag",
        display_name="Magical Bag",
        item_name="Magical Bag",
        required_slot="General",
        lore="A larger bag.",
        item_value=25,
    )
    enriched = EnrichedItemData(item=item, stats=[], classes=[])

    result = generator.generate_template(enriched, "Magical Bag")

    assert "{{Item/General" in result
    assert "|description=A larger bag." in result
    assert "{{ItemTooltip" not in result
    assert "|stablekey=item:magical_bag" in result


def _source(
    key: str,
    item: str,
    kind: str,
    source: str | None = None,
    chance: float | None = None,
) -> PublicSource:
    return PublicSource(
        source_key=key,
        item_stable_key=item,
        kind=kind,
        source_stable_key=source,
        source_group_key=None,
        source_copy_stable_key=None,
        variant_key=None,
        mechanic=None,
        probability_kind="unknown" if chance is None else "exact",
        probability_min=chance,
        probability_max=chance,
        probability_basis="per_kill",
        quantity_kind="exact",
        quantity_min=1,
        quantity_max=1,
        expected_quantity=1,
        guaranteed=chance == 100,
        place_set_key=None,
    )


def _place(key: str, relation: str, **fields: Any) -> PublicPlace:
    values: dict[str, Any] = {
        "place_set_key": "places:fixture",
        "place_key": key,
        "relation": relation,
        "scene": None,
        "zone_stable_key": None,
        "marker_stable_key": None,
        "x": None,
        "y": None,
        "z": None,
        "player_level_min": None,
        "player_level_max": None,
        "source_copy_stable_key": None,
    }
    return PublicPlace(**(values | fields))


def _use(key: str, item: str, target: str, kind: str, **fields: Any) -> PublicUse:
    values: dict[str, Any] = {
        "use_key": key,
        "item_stable_key": item,
        "target_stable_key": target,
        "kind": kind,
        "variant_key": None,
        "material_slot": None,
        "quantity_kind": "exact",
        "quantity_min": 1,
        "quantity_max": 1,
        "mechanic": None,
        "outcome_key": None,
        "place_set_key": None,
    }
    return PublicUse(**(values | fields))


@pytest.mark.parametrize("eligible", [False, True])
@pytest.mark.parametrize("is_auctionable", [0, 1])
def test_auction_house_row_depends_on_canonical_listing_source(
    eligible: bool,
    is_auctionable: int,
) -> None:
    item = Item(stable_key="item:test", item_name="Test", is_auctionable=is_auctionable)
    enriched = EnrichedItemData(
        item=item,
        stats=[],
        classes=[],
        sources=SourceInfo(
            acquisitions=(
                (_source("acq:auction", item.stable_key, "auction_house", "mechanic:auction_house"),)
                if eligible
                else ()
            )
        ),
    )
    result = ItemSectionGenerator().generate_template(enriched, "Test")
    assert ("|auctionhousesource=yes\n" in result) == eligible
    fetched = "{{Item|stablekey=item:test|title=Test|auctionhousesource=Editor text}}"
    merged = (
        FieldPreservationHandler(FieldPreservationConfig(link_targets=LinkTargets(())))
        .merge_templates(fetched, result, ["Item"])
        .text
    )
    assert "Editor text" not in merged
    assert ("|auctionhousesource=yes" in merged) == eligible


def test_item_source_preserves_small_world_chances_and_enemy_gate() -> None:
    item = Item(stable_key="item:balance", item_name="Crystallized Balance")
    facts = (
        replace(
            _source("acq:1", item.stable_key, "special_world_drop", chance=0.05),
            conditions=(
                PublicCondition(0, 0, 0, "level", "actor_level", actor="enemy", minimum=30, minimum_inclusive=False),
            ),
        ),
        _source("acq:2", item.stable_key, "special_world_drop", chance=0.625),
        _source("acq:3", item.stable_key, "special_world_drop", chance=0.002),
    )
    enriched = EnrichedItemData(item=item, stats=[], classes=[], sources=SourceInfo(acquisitions=facts))
    result = ItemSectionGenerator().generate_template(enriched, "Crystallized Balance")
    assert "0.05% per kill" in result
    assert "enemy level above 30" in result
    assert "0.625% per kill" in result
    assert "0.002% per kill" in result


def test_common_world_bounds_and_distinct_copy_sources_survive_folding() -> None:
    item = Item(stable_key="item:food", item_name="Food")
    links = {
        f"character:enemy_{index}": CharacterLink(
            f"Enemy {index}", f"Enemy {index}", stable_key=f"character:enemy_{index}"
        )
        for index in range(7)
    }
    facts = (
        *tuple(
            replace(_source(f"acq:{index}", item.stable_key, "character_drop", key, 10), source_copy_stable_key=key)
            for index, key in enumerate(links)
        ),
        replace(
            _source("acq:world", item.stable_key, "common_world_item", chance=0.1),
            probability_kind="bounded",
            probability_max=0.9,
        ),
    )
    sources = SourceInfo(acquisitions=facts, links=links)
    enriched = EnrichedItemData(item=item, stats=[], classes=[], sources=sources)
    generator = ItemSectionGenerator()
    result = generator.generate_template(enriched, "Food")
    assert 'data-expandtext="3 more"' in result
    assert result.count("Any enemy with common drops (0.1% to 0.9% per kill)") == 1
    for link in links.values():
        assert result.count(str(link)) == 1
    assert generator.provenance_manifest(sources)["acquisitions"] == [asdict(fact) for fact in facts]


def test_vendor_gate_alternatives_and_furniture_location_are_not_erased() -> None:
    item = Item(stable_key="item:test", item_name="Test")
    links = {
        "character:vendor": CharacterLink("Vendor", "Vendor", stable_key="character:vendor"),
        "quest:a": QuestLink("Quest A", "Quest A", stable_key="quest:a"),
        "quest:b": QuestLink("Quest B", "Quest B", stable_key="quest:b"),
        "item:furniture": ItemLink("Furniture", "Furniture", stable_key="item:furniture"),
        "zone:hall": ZoneLink("Hall", "Hall", stable_key="zone:hall"),
    }
    fact = replace(
        _source("acq:vendor", item.stable_key, "vendor", "character:vendor"),
        conditions=(
            PublicCondition(0, 0, 0, "unlock", "quest_done", "quest:a"),
            PublicCondition(0, 1, 0, "unlock", "quest_done", "quest:b"),
        ),
        place_set_key="places:fixture",
    )
    place = _place(
        "placement:room",
        "spawn",
        zone_stable_key="zone:hall",
        conditions=(PublicCondition(0, 0, 0, "furniture", "room_furnished", "item:furniture", "L1"),),
    )
    sources = SourceInfo(acquisitions=(fact,), links=links, places={"places:fixture": (place,)})
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=item, stats=[], classes=[], sources=sources),
        "Test",
    )
    # Both alternatives of one gate survive as an "or", and the furnished room keeps its slot.
    assert re.search(r"stablekey=quest:a\}\}.* or .*stablekey=quest:b\}\}", result)
    assert re.search(r"\{\{ItemLink\|stablekey=item:furniture\}\} in room L1", result)


def test_a_place_needing_more_than_another_in_its_zone_is_left_out() -> None:
    item = Item(stable_key="item:test", item_name="Test")
    links = {
        "character:boss": CharacterLink("Boss", "Boss", stable_key="character:boss"),
        **{f"quest:{q}": QuestLink(f"Quest {q}", f"Quest {q}", stable_key=f"quest:{q}") for q in "abc"},
        **{f"zone:{z}": ZoneLink(z, z, stable_key=f"zone:{z}") for z in ("jaws", "garden")},
    }

    def needs(*quests: str) -> tuple[PublicCondition, ...]:
        return tuple(PublicCondition(i, 0, 0, f"gate{i}", "quest_done", f"quest:{q}") for i, q in enumerate(quests))

    places = (
        _place("place:1", "spawn", zone_stable_key="zone:jaws", conditions=needs("a", "b")),
        _place("place:2", "spawn", zone_stable_key="zone:jaws", conditions=needs("a", "b", "c")),
        _place("place:3", "spawn", zone_stable_key="zone:garden", conditions=needs("a", "b", "c")),
    )
    fact = replace(_source("acq:boss", item.stable_key, "character_drop", "character:boss"), place_set_key="p")
    details = ItemSectionGenerator()._condition_details(fact, SourceInfo(links=links, places={"p": places}))

    assert details == [
        "in {{ZoneLink|stablekey=zone:jaws}} (requires {{QuestLink|stablekey=quest:a}} and "
        "{{QuestLink|stablekey=quest:b}}) or {{ZoneLink|stablekey=zone:garden}} (requires "
        "{{QuestLink|stablekey=quest:a}}, {{QuestLink|stablekey=quest:b}} and {{QuestLink|stablekey=quest:c}})"
    ]


def test_public_inventory_transfer_route_is_rendered_on_the_item_article() -> None:
    item = Item(stable_key="item:portals", item_name="Box of Portals")
    source = replace(
        _source("source:portals", item.stable_key, "ui_grant"),
        conditions=(PublicCondition(0, 0, 0, "route", "route", value="normal_pointer_inventory_transfer"),),
    )
    text = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=item, stats=[], classes=[], sources=SourceInfo(acquisitions=(source,))),
        "Box of Portals",
    )
    assert "inventory" in text
    assert "normal_pointer_inventory_transfer" not in text


@pytest.mark.parametrize(
    ("minimum", "maximum", "minimum_inclusive", "maximum_inclusive", "gate", "expected"),
    [
        (2, 3, True, True, "equipment_input", "Blessed or Ascended"),
        (11, 15, True, True, "equipment_input", "Improved"),
        (11, 15, False, False, "equipment_input", "Improved +2 to Improved +4"),
        (1, 1, True, True, "result_quality", "Standard"),
        (0, 99, True, True, "equipment_input", "Any quality"),
        (12, 12, True, True, "enhanced_quality", "Improved +2"),
        (1, 3, True, True, "result_quality", "Standard or Blessed or Ascended"),
    ],
)
def test_public_quality_bounds_render_runtime_ids_in_progression_order(
    *,
    minimum: float,
    maximum: float,
    minimum_inclusive: bool,
    maximum_inclusive: bool,
    gate: str,
    expected: str,
) -> None:
    condition = PublicCondition(
        0,
        0,
        0,
        gate,
        "quality",
        minimum=minimum,
        maximum=maximum,
        minimum_inclusive=minimum_inclusive,
        maximum_inclusive=maximum_inclusive,
    )
    assert ItemSectionGenerator()._quality_range(condition) == expected


def test_fishing_keeps_public_day_night_rates() -> None:
    item = Item(stable_key="item:fish", item_name="Fish")
    facts = tuple(
        replace(
            _source(f"acq:{period}", item.stable_key, "fishing", chance=chance),
            probability_basis="per_successful_catch",
            conditions=(PublicCondition(0, 0, 0, "time", "time_of_day", value=period),),
        )
        for period, chance in (("day", 10), ("night", 30))
    )
    sources = SourceInfo(acquisitions=facts)
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=item, stats=[], classes=[], sources=sources),
        "Fish",
    )
    # Each period keeps its own rate.
    assert re.search(r"10% per catch, [^,)]*day", result)
    assert re.search(r"30% per catch, [^,)]*night", result)


@pytest.mark.parametrize(
    ("kind", "basis", "noun"),
    (("mining", "per_node", "node"), ("fishing", "per_successful_catch", "spot"), ("item_bag", None, "bag")),
)
def test_gathering_groups_sites_by_zone_and_every_displayed_detail(kind: str, basis: str | None, noun: str) -> None:
    item = Item(stable_key="item:gathered", item_name="Gathered")
    night = PublicCondition(0, 0, 0, "time", "time_of_day", value="night")
    facts = []
    places = {}
    for index, (zone, chance, maximum, conditions, place_conditions, quantity) in enumerate(
        (
            ("azure", 10.5, 14, (), (), 1),
            ("azure", 10.5, 14, (), (), 1),
            ("bellwain", 10.5, 14, (), (), 1),
            ("azure", 10.5, 14, (night,), (), 1),
            ("azure", 10.5, 14, (), (night,), 1),
            ("azure", 18.3, 18.3, (), (), 1),
            ("azure", 10.5, 14, (), (), 2),
        )
    ):
        place_set = f"places:{index}"
        facts.append(
            replace(
                _source(f"source:{index}", item.stable_key, kind, f"site:{index}", chance),
                probability_kind="bounded",
                probability_max=maximum,
                probability_basis=basis,
                quantity_min=quantity,
                quantity_max=quantity,
                conditions=conditions,
                place_set_key=place_set,
            )
        )
        places[place_set] = (
            _place(
                f"place:{index}",
                "fixed",
                place_set_key=place_set,
                zone_stable_key=f"zone:{zone}",
                marker_stable_key=f"marker:{index}",
                conditions=place_conditions,
            ),
        )
    sources = SourceInfo(
        acquisitions=tuple(facts),
        places=places,
        links={
            zone: ZoneLink(name, name, stable_key=zone)
            for zone, name in (("zone:azure", "Port Azure"), ("zone:bellwain", "Bellwain Island"))
        },
    )
    generator = ItemSectionGenerator()
    manifest = generator.provenance_manifest(sources)
    text = generator._format_sources(EnrichedItemData(item=item, stats=[], classes=[], sources=sources), (kind,))

    chance_basis = {"per_node": " per node", "per_successful_catch": " per catch"}.get(basis or "", "")
    # Sites of a zone with the same conditions and amount share one entry and a chance range.
    assert f"{{{{ZoneLink|stablekey=zone:azure}}}} (3 {noun}s, 10.5% to 18.3%{chance_basis})" in text
    assert f"{{{{ZoneLink|stablekey=zone:bellwain}}}} (1 {noun}, 10.5% to 14%" in text
    # A condition on the source and the same condition on its place read the same.
    assert text.count("only at night (10 PM to 6 AM)") == 1
    assert f"(2 {noun}s, 10.5% to 14%{chance_basis}, only at night" in text
    assert "2 items" in text
    assert generator.provenance_manifest(sources) == manifest


def test_ground_bags_show_zone_and_count_without_a_chance() -> None:
    item = Item(stable_key="item:coal", item_name="Coal")
    fact = replace(_source("source:bag", item.stable_key, "item_bag"), place_set_key="places:fixture")
    sources = SourceInfo(
        acquisitions=(fact,),
        places={"places:fixture": (_place("place:bag", "fixed", zone_stable_key="zone:bellwain"),)},
        links={"zone:bellwain": ZoneLink("Bellwain Island", "Bellwain Island", stable_key="zone:bellwain")},
    )

    assert (
        ItemSectionGenerator()._format_item_bags(EnrichedItemData(item=item, stats=[], classes=[], sources=sources))
        == "{{ZoneLink|stablekey=zone:bellwain}} (1 bag)"
    )


def test_ground_bag_can_require_a_spoken_word_at_the_wall() -> None:
    item = Item(stable_key="item:ledger", item_name="Pirate's Ledger")
    zone = "zone:glowmere"
    fact = replace(_source("source:bag", item.stable_key, "item_bag"), place_set_key="places:fixture")
    place = _place(
        "place:bag",
        "fixed",
        zone_stable_key=zone,
        conditions=(PublicCondition(0, 0, 0, "wall", "spoken_word", reference_stable_key=zone, value="respite"),),
    )
    sources = SourceInfo(
        acquisitions=(fact,),
        places={"places:fixture": (place,)},
        links={zone: ZoneLink("Glowmere Grotto", "Glowmere Grotto", stable_key=zone)},
    )
    text = ItemSectionGenerator()._format_item_bags(EnrichedItemData(item=item, stats=[], classes=[], sources=sources))
    assert text == '{{ZoneLink|stablekey=zone:glowmere}} (1 bag, say "respite" at the wall)'


def test_gathering_counts_each_marker_once_and_separates_one_sources_zones() -> None:
    item = Item(stable_key="item:ore", item_name="Ore")
    fact = replace(
        _source("source:node", item.stable_key, "mining", chance=18.3),
        probability_basis="per_node",
        place_set_key="places:fixture",
    )
    sources = SourceInfo(
        acquisitions=(fact,),
        places={
            "places:fixture": (
                _place("place:a", "fixed", zone_stable_key="zone:a", marker_stable_key="marker:a"),
                _place("place:duplicate", "fixed", zone_stable_key="zone:a", marker_stable_key="marker:a"),
                _place("place:b", "fixed", zone_stable_key="zone:b", marker_stable_key="marker:b"),
            )
        },
        links={f"zone:{zone}": ZoneLink(zone, zone, stable_key=f"zone:{zone}") for zone in ("a", "b")},
    )
    text = ItemSectionGenerator()._format_mining(EnrichedItemData(item=item, stats=[], classes=[], sources=sources))

    assert text.count("(1 node, 18.3% per node)") == 2
    assert text.count("{{ZoneLink|stablekey=zone:a}}") == 1
    assert text.count("{{ZoneLink|stablekey=zone:b}}") == 1


def test_article_assembler_enumerates_every_canonical_recipe_without_raw_sql() -> None:
    item = Item(stable_key="item:reward", item_name="Reward")
    mold_a = ItemLink("Mold A", "Mold A", stable_key="item:mold_a")
    mold_b = ItemLink("Mold B", "Mold B", stable_key="item:mold_b")
    material_a = ItemLink("Ore A", "Ore A", stable_key="item:ore_a")
    material_b = ItemLink("Ore B", "Ore B", stable_key="item:ore_b")
    facts = [
        _source("acq:a", item.stable_key, "crafting", "item:mold_a"),
        _source("acq:b", item.stable_key, "crafting", "item:mold_b"),
    ]
    recipes = {
        "item:mold_a": CraftingRecipe(materials=[(material_a, 2)]),
        "item:mold_b": CraftingRecipe(materials=[(material_b, 3)]),
    }
    generator = EntityPageGenerator.__new__(EntityPageGenerator)
    generator.item_generator = ItemSectionGenerator()
    generator.item_provenance_manifest = {}
    generator._item_source_links = {"item:mold_a": mold_a, "item:mold_b": mold_b}
    generator.context = SimpleNamespace(
        item_public_view=SimpleNamespace(
            sources_for_item=lambda _key: facts,
            uses_for_item=lambda _key: [],
            status=lambda key: ItemStatus(
                key,
                "current",
                reason="Current exported identity",
                current_pages=("Reward",),
                former_pages=("Former Reward",),
            ),
        ),
        item_repo=SimpleNamespace(get_crafting_recipe=recipes.get),
    )
    sources = generator._assemble_source_info(item)
    assert sources.disposition is not None
    assert generator.item_provenance_manifest[item.stable_key]["disposition"] == asdict(sources.disposition)
    enriched = EnrichedItemData(item=item, stats=[], classes=[], sources=sources)
    text = generator.item_generator._format_crafting_sources(enriched)[0]
    assert str(mold_a) in text and str(mold_b) in text
    assert f"2x {material_a}" in text and f"3x {material_b}" in text
    assert generator.item_provenance_manifest[item.stable_key]["acquisitions"] == [asdict(fact) for fact in facts]


def test_container_pool_guarantee_does_not_guarantee_its_individual_item() -> None:
    item = Item(stable_key="item:container", item_name="Container")
    outcome = _source("acq:drop", "item:reward", "item_drop", item.stable_key, 25)
    use = _use("use:drop", item.stable_key, "item:reward", "item_drop", outcome_key=outcome.source_key)
    sources = SourceInfo(
        uses=(use,),
        outcomes={outcome.source_key: outcome},
        links={"item:reward": ItemLink("Reward", "Reward", stable_key="item:reward")},
    )
    enriched = EnrichedItemData(item=item, stats=[], classes=[], sources=sources)
    generator = ItemSectionGenerator()
    assert generator._format_guaranteed_drops(enriched) == ""
    assert "25%" in generator._format_drop_rates(enriched)


@pytest.mark.parametrize(
    "dimension",
    [
        "conditions",
        "place_set_key",
        "probability_min",
        "quantity_min",
        "source_stable_key",
        "source_copy_stable_key",
    ],
)
def test_article_provenance_coverage_rejects_lost_fact_dimensions(dimension: str) -> None:
    fact = replace(
        _source("acq:copy", "item:reward", "vendor", "character:vendor"),
        source_copy_stable_key="character:vendor_copy",
        quantity_min=2,
        quantity_max=2,
        quantity_kind="exact",
        conditions=(PublicCondition(0, 0, 0, "quest", "quest_done", "quest:unlock"),),
        place_set_key="places:fixture",
    )
    sources = SourceInfo(acquisitions=(fact,))
    generator = ItemSectionGenerator()
    manifest = generator.provenance_manifest(sources)
    del manifest["acquisitions"][0][dimension]
    with pytest.raises(ValueError, match="coverage differs"):
        generator.validate_provenance_manifest(sources, manifest)


def test_article_provenance_coverage_rejects_lost_source_kind() -> None:
    sources = SourceInfo(acquisitions=(_source("acq:grant", "item:token", "ui_grant"),))
    generator = ItemSectionGenerator()
    manifest = generator.provenance_manifest(sources)
    manifest["acquisitions"] = []
    with pytest.raises(ValueError, match="coverage differs"):
        generator.validate_provenance_manifest(sources, manifest)


def test_public_ui_source_keeps_familiar_label() -> None:
    item = Item(stable_key="item:token", item_name="Token")
    fact = replace(
        _source("acq:ui", item.stable_key, "ui_grant", "ui:scene:path:ReplenishTMOGHide"),
        mechanic="cosmetic_panel",
    )
    sources = SourceInfo(acquisitions=(fact,))
    result = ItemSectionGenerator().generate_template(
        EnrichedItemData(item=item, stats=[], classes=[], sources=sources),
        "Token",
    )
    assert result.count("Cosmetic panel") == 1
    assert "ReplenishTMOGHide" not in result
    assert "ui:scene:path" not in result


def _global_fishing_sources() -> SourceInfo:
    item_key = "item:map"
    global_source = replace(
        _source("source:global", item_key, "fishing", chance=1.25),
        mechanic="fishing_global_replacement",
        probability_basis="per_successful_catch",
    )
    local_sources = tuple(
        replace(
            _source(f"source:brake:{period}", item_key, "fishing", "water:brake_topright", chance),
            probability_basis="per_successful_catch",
            conditions=(PublicCondition(0, 0, 0, "time", "time_of_day", value=period),),
            place_set_key="places:fixture",
        )
        for period, chance in (("day", 7.1875), ("night", 7.583333))
    )
    return SourceInfo(
        acquisitions=(global_source, *local_sources),
        places={"places:fixture": (_place("location:brake", "fixed", zone_stable_key="zone:brake"),)},
        links={"zone:brake": ZoneLink("Brake", "Brake", stable_key="zone:brake")},
    )


def test_global_fishing_roll_has_one_summary_while_native_overlap_keeps_local_time_rates() -> None:
    sources = _global_fishing_sources()
    item = Item(stable_key="item:map", item_name="Map")
    text = ItemSectionGenerator()._format_fishing(
        EnrichedItemData(item=item, stats=[], classes=[], sources=sources),
    )
    assert text.count("Any water (1.25% per catch)") == 1
    assert text.count("1.25%") == 1
    assert re.search(r"7\.19% per catch, [^,)]*day", text)
    assert re.search(r"7\.58% per catch, [^,)]*night", text)
    assert text.count("{{ZoneLink|stablekey=zone:brake}}") == 2


def test_public_fishing_sources_and_places_keep_their_identities_in_the_manifest() -> None:
    sources = _global_fishing_sources()
    generator = ItemSectionGenerator()
    manifest = generator.provenance_manifest(sources)
    assert manifest["acquisitions"] == [asdict(fact) for fact in sources.acquisitions]
    assert manifest["places"] == {key: [asdict(place) for place in places] for key, places in sources.places.items()}
    manifest["places"]["places:fixture"] = []
    with pytest.raises(ValueError, match="coverage differs for places"):
        generator.validate_provenance_manifest(sources, manifest)


def test_article_assembler_rejects_an_entity_without_canonical_lifecycle() -> None:
    generator = EntityPageGenerator.__new__(EntityPageGenerator)
    generator.context = SimpleNamespace(
        item_public_view=SimpleNamespace(status=lambda _key: None),
    )
    with pytest.raises(ValueError, match="Public item status is missing: item:missing"):
        generator._assemble_source_info(Item(stable_key="item:missing", item_name="Missing"))


@pytest.mark.parametrize(
    "dimension",
    ["item_stable_key", "disposition", "reason", "current_pages", "former_pages"],
)
def test_article_provenance_coverage_rejects_a_lost_lifecycle_dimension(dimension: str) -> None:
    disposition = ItemStatus(
        "item:map",
        "current",
        reason="Reviewed item identity",
        current_pages=("Map",),
        former_pages=("Old Map",),
    )
    sources = _global_fishing_sources()
    sources.disposition = disposition
    generator = ItemSectionGenerator()
    manifest = generator.provenance_manifest(sources)
    assert manifest["disposition"] == asdict(disposition)
    del manifest["disposition"][dimension]
    with pytest.raises(ValueError, match="coverage differs for disposition"):
        generator.validate_provenance_manifest(sources, manifest)


def test_article_provenance_coverage_rejects_a_lost_lifecycle_record() -> None:
    sources = SourceInfo(disposition=ItemStatus("item:map", "current", reason=None))
    generator = ItemSectionGenerator()
    manifest = generator.provenance_manifest(sources)
    manifest["disposition"] = None
    with pytest.raises(ValueError, match="coverage differs for disposition"):
        generator.validate_provenance_manifest(sources, manifest)


@pytest.mark.parametrize("state", ["removed", "unobtainable", "unused"])
def test_noncurrent_public_status_without_sources_keeps_empty_source_fields(state: str) -> None:
    sources = SourceInfo(disposition=ItemStatus("item:map", state, reason=None))
    generator = ItemSectionGenerator()
    enriched = EnrichedItemData(
        item=Item(stable_key="item:map", item_name="Map"),
        stats=[],
        classes=[],
        sources=sources,
    )
    assert generator._format_vendor_sources(enriched) == ""
    assert generator._format_fishing(enriched) == ""
    assert generator.provenance_manifest(sources)["disposition"] == asdict(sources.disposition)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("false", "before"), ("true", "claimed")],
)
def test_account_availability_uses_familiar_state_label_without_exposing_metadata(
    value: str,
    expected: str,
) -> None:
    item = Item(stable_key="item:arbitrary", item_name="Arbitrary")
    location_key = "location:account-gated-vendor"
    condition = PublicCondition(
        0,
        0,
        0,
        "account",
        "account_state",
        "account_state:reliquary_claimed",
        actor="account",
        value=value,
    )
    fact = replace(
        _source("acq:account", item.stable_key, "vendor", "character:vendor"),
        place_set_key="places:fixture",
    )
    sources = SourceInfo(
        acquisitions=(fact,),
        places={
            "places:fixture": (
                _place(location_key, "interaction", zone_stable_key="zone:hall", conditions=(condition,)),
            )
        },
        links={
            "character:vendor": CharacterLink("Vendor", "Vendor", stable_key="character:vendor"),
            "zone:hall": ZoneLink("Hall", "Hall", stable_key="zone:hall"),
        },
    )
    generator = ItemSectionGenerator()
    text = generator._format_vendor_sources(
        EnrichedItemData(item=item, stats=[], classes=[], sources=sources),
    )
    assert expected in text and "Reliquary" in text
    assert "account_state" not in text
    assert location_key not in text
    assert "availability" not in text
    assert generator.provenance_manifest(sources)["acquisitions"] == [asdict(fact)]


def test_blessing_removal_byproduct_is_not_an_ordinary_recipe_and_resolves_its_actual_outcome() -> None:
    shard = Item(stable_key="item:planar_shard", item_name="Planar Shard")
    equipment = Item(stable_key="item:equipment", item_name="Equipment")
    diamond_key = "item:diamond"
    diamond = ItemLink("Diamond", "Diamond", stable_key=diamond_key)
    byproduct = replace(
        _source("acq:blessing_shard", shard.stable_key, "crafting", diamond_key),
        mechanic="remove_blessing",
        variant_key="blessing_removal_byproduct",
        quantity_min=1,
        quantity_max=1,
        quantity_kind="exact",
        probability_kind="not_applicable",
        probability_basis="not_applicable",
        conditions=(
            PublicCondition(
                0,
                0,
                0,
                "equipment_input",
                "quality",
                minimum=2,
                maximum=3,
                phase="operation_input",
            ),
        ),
    )
    use = _use(
        "use:remove_blessing",
        equipment.stable_key,
        diamond_key,
        "smithing",
        mechanic="remove_blessing",
        outcome_key=byproduct.source_key,
        quantity_min=1,
        quantity_max=1,
        quantity_kind="exact",
    )

    def acquisitions(key: str) -> list[PublicSource]:
        assert key != diamond_key, "The operation target is not the byproduct's item identity."
        return [byproduct] if key == shard.stable_key else []

    def recipe(key: str) -> CraftingRecipe | None:
        assert key != diamond_key, "Blessing removal must not require an ordinary mold recipe."
        return None

    generator = EntityPageGenerator.__new__(EntityPageGenerator)
    generator.item_generator = ItemSectionGenerator()
    generator.item_provenance_manifest = {}
    generator._item_source_links = {diamond_key: diamond}
    generator.context = SimpleNamespace(
        item_public_view=SimpleNamespace(
            status=lambda key: ItemStatus(key, "current", reason=None),
            sources_for_item=acquisitions,
            uses_for_item=lambda key: [use] if key == equipment.stable_key else [],
            source=lambda key: byproduct if key == byproduct.source_key else None,
        ),
        item_repo=SimpleNamespace(get_crafting_recipe=recipe),
    )
    shard_sources = generator._assemble_source_info(shard)
    assert shard_sources.recipes == []
    text = generator.item_generator._format_crafting_sources(
        EnrichedItemData(item=shard, stats=[], classes=[], sources=shard_sources),
    )[0]
    assert str(diamond) in text
    assert generator.item_provenance_manifest[shard.stable_key]["acquisitions"] == [asdict(byproduct)]

    equipment_sources = generator._assemble_source_info(equipment)
    assert equipment_sources.outcomes[use.outcome_key] is byproduct
    manifest = generator.item_provenance_manifest[equipment.stable_key]
    assert manifest["uses"] == [asdict(use)]
    assert manifest["outcomes"] == [asdict(byproduct)]


def test_each_crafting_source_keeps_its_own_quality_conditions() -> None:
    mold = ItemLink("Mold", "Mold", stable_key="item:mold")
    material = ItemLink("Ore", "Ore", stable_key="item:ore")
    sources = SourceInfo(
        acquisitions=tuple(
            replace(
                _source(f"source:{quality}", "item:reward", "crafting", mold.stable_key),
                conditions=(PublicCondition(0, 0, 0, "equipment_input", "quality", value=quality),),
            )
            for quality in ("standard", "11")
        ),
        recipes=[(mold, CraftingRecipe(materials=[(material, 2)]))],
    )
    text, _components = ItemSectionGenerator()._format_crafting_sources(
        EnrichedItemData(item=Item(stable_key="item:reward"), stats=[], classes=[], sources=sources)
    )
    assert text.count(str(mold)) == 2
    assert "Standard" in text
    assert "Improved +1" in text


def test_a_recipe_sums_a_material_that_fills_several_slots() -> None:
    mold = ItemLink("Mold", "Mold", stable_key="item:mold")
    ore = ItemLink("Ore", "Ore", stable_key="item:ore")
    coal = ItemLink("Coal", "Coal", stable_key="item:coal")
    sources = SourceInfo(
        acquisitions=(_source("source:craft", "item:reward", "crafting", mold.stable_key),),
        recipes=[(mold, CraftingRecipe(materials=[(ore, 1), (coal, 1), (ore, 2)]))],
    )
    text, _components = ItemSectionGenerator()._format_crafting_sources(
        EnrichedItemData(item=Item(stable_key="item:reward"), stats=[], classes=[], sources=sources)
    )
    assert text == f"{mold} + 3x {ore} + 1x {coal}"


@pytest.mark.parametrize(
    "kind",
    ["crafting_material", "spell_created", "item_conversion"],
)
def test_public_component_uses_render_source_and_place_conditions(kind: str) -> None:
    use = _use(
        "use:fixture",
        "item:fixture",
        "item:target",
        kind,
        place_set_key="places:fixture",
        conditions=(PublicCondition(0, 0, 0, "equipment_input", "quality", minimum=2, maximum=3),),
    )
    sources = SourceInfo(
        uses=(use,),
        places={
            "places:fixture": (
                _place(
                    "place:fixture",
                    "interaction",
                    zone_stable_key="zone:hall",
                    conditions=(PublicCondition(0, 0, 0, "time", "time_of_day", value="night"),),
                ),
            ),
        },
        links={"zone:hall": ZoneLink("Hall", "Hall", stable_key="zone:hall")},
    )
    _recipes, text = ItemSectionGenerator()._format_crafting_sources(
        EnrichedItemData(item=Item(stable_key="item:fixture"), stats=[], classes=[], sources=sources)
    )
    assert "Blessed" in text and "Ascended" in text
    assert re.search(r"in \{\{ZoneLink\|stablekey=zone:hall\}\} \([^)]*night", text)


@pytest.mark.parametrize("kind", ["smithing", "quality_offering"])
def test_quality_operations_on_material_pages_name_only_the_operation(kind: str) -> None:
    use = _use(
        "use:fixture",
        "item:fixture",
        "item:target",
        kind,
        conditions=(PublicCondition(0, 0, 0, "equipment_input", "quality", minimum=2, maximum=3),),
    )
    _recipes, text = ItemSectionGenerator()._format_crafting_sources(
        EnrichedItemData(item=Item(stable_key="item:fixture"), stats=[], classes=[], sources=SourceInfo(uses=(use,)))
    )
    assert text.startswith(("Smithing with", "Offer to"))
    assert "Blessed" not in text
    assert "(" not in text


def test_a_recipe_taking_the_item_in_two_slots_is_listed_once() -> None:
    target = ItemLink("Bronze Sword", "Bronze Sword", stable_key="item:target")
    uses = tuple(_use(f"use:slot{slot}", "item:fixture", "item:target", "crafting_material") for slot in (3, 4))
    _recipes, text = ItemSectionGenerator()._format_crafting_sources(
        EnrichedItemData(
            item=Item(stable_key="item:fixture"),
            stats=[],
            classes=[],
            sources=SourceInfo(uses=uses, links={"item:target": target}),
        )
    )
    assert text == str(target)


@pytest.mark.parametrize("slot", ["Primary", "Head"])
def test_equipment_quality_operations_share_one_link_and_retain_every_manifest_use(slot: str) -> None:
    item = Item(stable_key="item:equipment", item_name="Equipment", required_slot=slot)
    material = ItemLink("Crafted item", "Crafted item", stable_key="item:crafted")
    uses = (
        *(
            _use(
                f"use:{index}",
                item.stable_key,
                "item:quality_material",
                kind,
                conditions=(PublicCondition(0, 0, 0, "time", "time_of_day", value="night"),),
                place_set_key="places:fixture",
            )
            for index, kind in enumerate(("smithing", "quality_offering", "smithing", "quality_offering"))
        ),
        _use("use:crafting", item.stable_key, material.stable_key, "crafting_material"),
    )
    sources = SourceInfo(
        uses=uses,
        places={"places:fixture": (_place("place:well", "interaction", zone_stable_key="zone:hall"),)},
        links={
            material.stable_key: material,
            "zone:hall": ZoneLink("Hall", "Hall", stable_key="zone:hall"),
        },
    )
    generator = ItemSectionGenerator()
    _recipes, components = generator._format_crafting_sources(
        EnrichedItemData(item=item, stats=[], classes=[], sources=sources)
    )

    assert components == f"[[Item Quality|Quality upgrades]]<br>{material}"
    manifest = generator.provenance_manifest(sources)
    assert manifest["uses"] == [asdict(use) for use in uses]
    assert manifest["places"] == {key: [asdict(place) for place in places] for key, places in sources.places.items()}
    assert all(manifest["presentation"][use.use_key] == {"field": "componentfor", "reason": None} for use in uses)


def test_legacy_zone_restriction_omission_remains_explicit_in_manifest() -> None:
    use = _use("use:zone", "item:fixture", "zone:hall", "zone_restriction")
    manifest = ItemSectionGenerator().provenance_manifest(SourceInfo(uses=(use,)))
    assert manifest["uses"] == [asdict(use)]
    assert manifest["presentation"][use.use_key] == {
        "field": None,
        "reason": "The legacy item template has no zone-restriction parameter.",
    }


def test_mold_reward_preserves_its_public_use_condition() -> None:
    reward = ItemLink("Reward", "Reward", stable_key="item:reward")
    sources = SourceInfo(
        uses=(
            _use(
                "use:reward",
                "item:mold",
                "item:reward",
                "crafting_recipe",
                variant_key="1",
                conditions=(PublicCondition(0, 0, 0, "result_quality", "quality", minimum=11, maximum=15),),
            ),
        ),
        crafting_results=[(reward, 2)],
    )
    text = ItemSectionGenerator()._generate_mold_page(
        EnrichedItemData(item=Item(stable_key="item:mold"), stats=[], classes=[], sources=sources)
    )
    assert f"2x {reward} (Result quality Improved)" in text
