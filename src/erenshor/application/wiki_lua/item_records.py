"""The item record that `Module:Erenshor/Data/ItemsV2` publishes, and the kind, label and uses of an item."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol

from erenshor.application.wiki_lua.links import class_link_refs, link_ref
from erenshor.domain.entities.item_kind import ItemKind, classify_item_kind
from erenshor.domain.value_objects.wiki_filename import picture_file_title
from erenshor.shared.game_constants import TIER_ORDER_MAP, TIER_SORT_DEFAULT

if TYPE_CHECKING:
    from erenshor.domain.entities.item import Item
    from erenshor.domain.entities.item_stats import ItemStats
    from erenshor.domain.value_objects.crafting_recipe import CraftingRecipe
    from erenshor.domain.value_objects.wiki_link import ItemLink
    from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository


class ItemDataRepository(Protocol):
    """Repository methods needed to build the item data module."""

    def get_items_for_wiki_generation(self) -> Sequence[Item]: ...

    def get_item_stats(self, stable_key: str) -> list[ItemStats]: ...

    def get_item_classes(self, stable_key: str) -> list[str]: ...

    def get_crafting_recipe(self, stable_key: str, /) -> CraftingRecipe | None: ...


LuaData = dict[str, object]

_ITEM_FIELD_MAP = (
    ("name", "display_name"),
    ("page", "wiki_page_name"),
    ("description", "lore"),
    ("bookTitle", "book_title"),
    ("slot", "required_slot"),
    ("weaponType", "this_weapon_type"),
    ("itemLevel", "item_level"),
    ("weaponDelay", "weapon_dly"),
    ("wandRange", "wand_range"),
    ("bowRange", "bow_range"),
    ("buyValue", "item_value"),
    ("castTime", "spell_cast_time"),
    ("sellValue", "sell_value"),
)

_ITEM_BOOL_FIELD_MAP = (
    ("stackable", "stackable"),
    ("unique", "is_unique"),
    ("shield", "shield"),
    ("wand", "is_wand"),
    ("bow", "is_bow"),
    ("template", "template"),
    ("disposable", "disposable"),
    ("relic", "relic"),
    ("noTradeNoDestroy", "no_trade_no_destroy"),
    ("mustBeEquippedToClick", "must_be_equipped_to_click"),
    ("playerCannotSell", "player_cannot_sell"),
    ("rareItem", "rare_item"),
    ("fuelSource", "fuel_source"),
    ("unavailableToSimPlayers", "sim_players_cant_get"),
)

_ITEM_EFFECT_FIELD_MAP = (
    ("weaponProc", "weapon_proc_on_hit_stable_key"),
    ("wandEffect", "wand_effect_stable_key"),
    ("bowEffect", "bow_effect_stable_key"),
    ("clickEffect", "item_effect_on_click_stable_key"),
    ("skillUse", "item_skill_use_stable_key"),
    ("teachesSpell", "teach_spell_stable_key"),
    ("teachesSkill", "teach_skill_stable_key"),
    ("aura", "aura_stable_key"),
    ("wornEffect", "worn_effect_stable_key"),
    ("assignQuestOnRead", "assign_quest_on_read_stable_key"),
    ("completeQuestOnRead", "complete_on_read_stable_key"),
)

_ITEM_EFFECT_CHANCE_FIELD_MAP = (
    ("weaponProcChance", "weapon_proc_chance"),
    ("wandProcChance", "wand_proc_chance"),
    ("bowProcChance", "bow_proc_chance"),
)


_STAT_FIELD_MAP = (
    ("weaponDamage", "weapon_dmg"),
    ("ac", "ac"),
    ("hp", "hp"),
    ("mana", "mana"),
    ("str", "str_"),
    ("end", "end_"),
    ("dex", "dex"),
    ("agi", "agi"),
    ("int", "int_"),
    ("wis", "wis"),
    ("cha", "cha"),
    ("res", "res"),
    ("mr", "mr"),
    ("er", "er"),
    ("pr", "pr"),
    ("vr", "vr"),
    ("strScaling", "str_scaling"),
    ("endScaling", "end_scaling"),
    ("dexScaling", "dex_scaling"),
    ("agiScaling", "agi_scaling"),
    ("intScaling", "int_scaling"),
    ("wisScaling", "wis_scaling"),
    ("chaScaling", "cha_scaling"),
    ("resistScaling", "resist_scaling"),
    ("mitigationScaling", "mitigation_scaling"),
)


def item_kind(item: Item) -> ItemKind:
    return classify_item_kind(
        required_slot=item.required_slot,
        teach_spell=item.teach_spell_stable_key,
        teach_skill=item.teach_skill_stable_key,
        template_flag=item.template,
        click_effect=item.item_effect_on_click_stable_key,
        disposable=bool(item.disposable) if item.disposable is not None else None,
        cosmetic=item.cosmetic_effect is not None,
    )


def item_kind_label(item: Item) -> str:
    """The kind of an item as the wiki's data modules name it, such as Weapon or Spell Scroll.

    A furniture set is Furniture: the game flags it, and players buy it to furnish Reliquary Hall.
    """
    if item.furniture_set:
        return "Furniture"
    return _item_kind_display(str(item_kind(item)))


def item_type(item: Item, uses: Collection[str], molds: Collection[str]) -> str:
    """The item's kind, or for a general item what it is for: Mold, Crafting, Quest Item, or Lore.

    ``uses`` holds the kinds of the item's uses in the public view,
    and ``molds`` the items that smithing puts in the template slot, such as
    the Merging Vessel, which the game does not flag as a template.
    """
    kind = item_kind_label(item)
    if kind != "General":
        return kind
    if item.stable_key in molds:
        return "Mold"
    if "crafting_material" in uses or item.fuel_source:
        return "Crafting"
    if "quest_requirement" in uses or item.complete_on_read_stable_key or item.assign_quest_on_read_stable_key:
        return "Quest Item"
    if item.book_title:
        return "Lore"
    return kind


def item_uses(public_view: ItemPublicViewRepository) -> tuple[dict[str, set[str]], set[str]]:
    """The kinds of each item's uses, and the items that smithing puts in the template slot."""
    return classify_uses(
        (use.item_stable_key, use.kind, use.mechanic, use.target_stable_key) for use in public_view.uses()
    )


def classify_uses(
    uses: Iterable[tuple[str, str, str | None, str | None]],
) -> tuple[dict[str, set[str]], set[str]]:
    """From (item, kind, mechanic, target) rows: the kinds of each item's uses, and the items that a smithing
    use puts in the forge's template slot. These include templates the game does not flag, such as the
    Merging Vessel, the Inert Diamond and Mold: An Otherwordly Box."""
    uses_by_item: defaultdict[str, set[str]] = defaultdict(set)
    molds: set[str] = set()
    for item, kind, _mechanic, target in uses:
        uses_by_item[item].add(kind)
        if kind == "smithing" and target is not None:
            molds.add(target)
    return dict(uses_by_item), molds


def item_record(
    item: Item,
    stats: list[ItemStats],
    classes: list[str],
    recipe: CraftingRecipe | None,
    class_display_names: Mapping[str, str] | None,
    *,
    zone_restrictions: list[tuple[str, str]],
) -> LuaData:
    row: LuaData = {}
    _put(row, "icon", picture_file_title("icon", item.image_name, item.display_name, item.item_name))
    for lua_name, attr_name in _ITEM_FIELD_MAP:
        _put(row, lua_name, getattr(item, attr_name))
    for lua_name, attr_name in _ITEM_BOOL_FIELD_MAP:
        _put_bool(row, lua_name, getattr(item, attr_name))
    for lua_name, attr_name in _ITEM_EFFECT_FIELD_MAP:
        _put(row, lua_name, getattr(item, attr_name))
    for lua_name, attr_name in _ITEM_EFFECT_CHANCE_FIELD_MAP:
        _put(row, lua_name, getattr(item, attr_name))
    if item.has_song_modifiers:
        row["harmonyMod"] = item.harmony_mod or 0
        row["dissonanceMod"] = item.dissonance_mod or 0

    row["type"] = item_kind_label(item)

    summary_stat = _summary_stat(stats)
    if summary_stat is not None:
        _put(row, "damage", summary_stat.weapon_dmg)
        _put(row, "armor", summary_stat.ac)
    if classes:
        ordered_classes = sorted(classes)
        row["classes"] = ordered_classes
        row["classLinks"] = class_link_refs(ordered_classes, class_display_names or {})

    if zone_restrictions:
        row["zoneRestrictions"] = [{"zoneKey": zone, "outcome": outcome} for zone, outcome in zone_restrictions]

    if recipe is not None:
        ingredients = _recipe_links(recipe.materials)
        rewards = _recipe_links(recipe.results)
        if ingredients:
            row["ingredients"] = ingredients
        if rewards:
            row["rewards"] = rewards
    stat_rows = [_stat_record(stat) for stat in sorted(stats, key=lambda candidate: _quality_order(candidate.quality))]
    stat_rows = [stat for stat in stat_rows if len(stat) > 1]
    if stat_rows:
        row["stats"] = stat_rows

    return row


def _quality_order(quality: str) -> int:
    return TIER_ORDER_MAP.get(quality, TIER_SORT_DEFAULT)


def _summary_stat(stats: list[ItemStats]) -> ItemStats | None:
    if not stats:
        return None
    for stat in stats:
        if stat.quality == "Standard":
            return stat
    return stats[0]


def _item_kind_display(kind: str) -> str:
    return {
        "skillbook": "Skill Book",
        "spellscroll": "Spell Scroll",
    }.get(kind, kind.capitalize())


def _recipe_links(links: list[tuple[ItemLink, int]]) -> list[LuaData]:
    return [
        {"quantity": quantity, "link": ref} for link, quantity in links if (ref := link_ref(link, "item")) is not None
    ]


def _stat_record(stat: ItemStats) -> LuaData:
    row: LuaData = {"quality": stat.quality}
    for lua_name, attr_name in _STAT_FIELD_MAP:
        _put(row, lua_name, getattr(stat, attr_name))
    return row


def _put(row: LuaData, key: str, value: object) -> None:
    if value is not None and value not in ("", []):
        row[key] = value


def _put_bool(row: LuaData, key: str, value: Any) -> None:
    if value is not None:
        row[key] = bool(value)
