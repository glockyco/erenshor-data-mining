"""Item section generator for wiki content.

This module generates MediaWiki template wikitext for individual items including
weapons, armor, consumables, and other item types.

This section generator produces templates for single items. Multi-entity page
assembly is handled by PageGenerator classes.

Template structure:
- Equipment (weapons, armor): {{Item}} infobox + one parameterized {{ItemTooltip}}
  carrying the Standard-quality stats; quality variants derive inside Lua.
- All other kinds: {{Item}} infobox + their legacy template ({{Item/General}},
  {{Item/Aura}}, ...), which the live gadget CSS already styles.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, replace
from html import escape
from typing import TYPE_CHECKING

from loguru import logger

from erenshor.application.wiki.generators.formatting import (
    format_description,
    join_requirements,
    safe_str,
)
from erenshor.application.wiki.generators.item_type_display import build_item_types
from erenshor.application.wiki.generators.link_lists import fold_long_list
from erenshor.application.wiki.generators.sections.base import SectionGeneratorBase
from erenshor.domain.entities.item_kind import ItemKind, classify_item_kind
from erenshor.domain.value_objects.item_provenance import PROVENANCE_SCHEMA_VERSION
from erenshor.domain.value_objects.spell_type import game_spell_type
from erenshor.domain.value_objects.wiki_filename import picture_file_title
from erenshor.domain.value_objects.wiki_link import AbilityLink
from erenshor.shared.game_constants import WIKITEXT_LINE_SEPARATOR

if TYPE_CHECKING:
    from collections.abc import Sequence

    from erenshor.application.wiki.services.class_display_service import ClassDisplayNameService
    from erenshor.domain.enriched_data.item import EnrichedItemData
    from erenshor.domain.entities.item import Item
    from erenshor.domain.entities.item_stats import ItemStats
    from erenshor.domain.entities.spell import Spell
    from erenshor.domain.value_objects.item_public_view import PublicCondition, PublicPlace, PublicSource, PublicUse
    from erenshor.domain.value_objects.source_info import SourceInfo
    from erenshor.domain.value_objects.wiki_link import ItemLink

_QUALITY_RUNTIME_IDS = (
    ("Standard", 1),
    *((f"Improved +{level}", 10 + level) for level in range(1, 6)),
    ("Blessed", 2),
    ("Ascended", 3),
)
_QUALITY_NAMES = {
    "normal": "Standard",
    "divine": "Ascended",
    "matching": "Matching qualities",
    **{name.lower(): name for name, _runtime_id in _QUALITY_RUNTIME_IDS},
    **{str(runtime_id): name for name, runtime_id in _QUALITY_RUNTIME_IDS},
}
# Quality gates that name what an operation makes, not what a player must bring.
_QUALITY_OUTCOME_GATES = frozenset({"result_quality", "enhanced_quality", "output_quality"})
_BOOK_WIKITEXT_ESCAPES = str.maketrans({"|": "&#124;", "{": "&#123;", "}": "&#125;", "[": "&#91;", "]": "&#93;"})


def item_image_file(item: Item) -> str:
    """The file title of an item's icon, which its tooltip template shows."""
    return picture_file_title("icon", item.image_name, item.display_name, item.item_name)


def _without_rooms(place: PublicPlace) -> tuple[str | None, str | None, tuple[PublicCondition, ...]]:
    """A place's zone and conditions without the room each furnishing stands in."""
    conditions = tuple(
        replace(atom, gate_key="", reference_slot=None if atom.predicate == "room_furnished" else atom.reference_slot)
        for atom in place.conditions
    )
    return (place.zone_stable_key, place.scene, conditions)


def _totals(materials: Sequence[tuple[ItemLink, int]]) -> list[tuple[ItemLink, int]]:
    """Sum a recipe's quantities per material, in slot order, since a reader cares about totals."""
    totals: dict[str, tuple[ItemLink, int]] = {}
    for link, quantity in materials:
        previous = totals.get(str(link))
        totals[str(link)] = (link, quantity + (previous[1] if previous else 0))
    return list(totals.values())


def _copy_identity(fact: PublicSource) -> tuple[object, ...]:
    """Everything an entry shows except its places, so copies of one source read as one entry."""
    return (
        fact.kind,
        fact.source_stable_key,
        fact.mechanic,
        fact.probability_kind,
        fact.probability_min,
        fact.probability_max,
        fact.probability_basis,
        fact.quantity_min,
        fact.quantity_max,
        fact.conditions,
    )


def _level_range(atom: PublicCondition) -> str:
    """Level bounds in the map's wording: a closed range joined by an en dash, or "above 30" for an open one."""
    low, high = atom.minimum, atom.maximum
    if low is not None and high is not None and atom.minimum_inclusive and atom.maximum_inclusive:
        return f"{low:g}" if low == high else f"{low:g}\u2013{high:g}"
    parts = []
    if low is not None:
        parts.append(f"{low:g} or higher" if atom.minimum_inclusive else f"above {low:g}")
    if high is not None:
        parts.append(f"{high:g} or lower" if atom.maximum_inclusive else f"below {high:g}")
    return " and ".join(parts)


class ItemSectionGenerator(SectionGeneratorBase):
    """Render one item from canonical facts and resolved presentation links.

    Multi-entity page assembly is handled by PageGenerator classes.
    """

    def __init__(self, class_display: ClassDisplayNameService | None = None) -> None:
        super().__init__()
        self._class_display = class_display

    def _display_classes(self, class_names: list[str]) -> list[str]:
        if not class_names:
            return []
        if self._class_display is None:
            raise ValueError("Item class rendering requires ClassDisplayNameService")
        return self._class_display.map_class_list(class_names)

    def _class_restrictions(self, class_names: list[str]) -> str:
        return ", ".join(self._display_classes(class_names))

    def _class_level_rows(self, class_levels: dict[str, int]) -> str:
        if not class_levels:
            return ""
        if self._class_display is None:
            raise ValueError("Item class rendering requires ClassDisplayNameService")
        # ItemInfoWindow lists the taught skill's class requirements in this order.
        game_order = ("Duelist", "Druid", "Arcanist", "Paladin", "Stormcaller", "Reaver", "Bard")
        class_names = (*game_order, *sorted(class_levels.keys() - set(game_order)))
        rows = (
            (self._class_display.get_display_name(name), class_levels[name])
            for name in class_names
            if class_levels.get(name, 0) > 0
        )
        return ", ".join(f"{name}: {level}" for name, level in rows)

    def generate_template(self, enriched: EnrichedItemData, page_title: str) -> str:
        """Generate template wikitext for a single item."""
        item = enriched.item
        kind = self._classify(item)
        logger.debug(f"Generating template for item: {item.item_name} (kind: {kind})")

        if kind in (ItemKind.WEAPON, ItemKind.ARMOR):
            template_wikitext = self._generate_equipment_page(enriched, kind)
        elif kind == ItemKind.CHARM:
            template_wikitext = self._generate_charm_page(enriched)
        elif kind == ItemKind.AURA:
            template_wikitext = self._generate_aura_page(enriched)
        elif kind == ItemKind.SPELL_SCROLL:
            template_wikitext = self._generate_spellscroll_page(enriched)
        elif kind == ItemKind.SKILL_BOOK:
            template_wikitext = self._generate_skillbook_page(enriched)
        elif kind == ItemKind.CONSUMABLE:
            template_wikitext = self._generate_consumable_page(enriched)
        elif kind == ItemKind.MOLD:
            template_wikitext = self._generate_mold_page(enriched)
        else:
            template_wikitext = self._generate_general_page(enriched)

        return self.normalize_wikitext(template_wikitext)

    def _classify(self, item: Item) -> ItemKind:
        return classify_item_kind(
            required_slot=item.required_slot,
            teach_spell=item.teach_spell_stable_key,
            teach_skill=item.teach_skill_stable_key,
            template_flag=item.template,
            click_effect=item.item_effect_on_click_stable_key,
            disposable=bool(item.disposable),
            cosmetic=item.cosmetic_effect is not None,
        )

    # ------------------------------------------------------------------
    # Equipment (parameterized quality tooltip)
    # ------------------------------------------------------------------

    def _generate_equipment_page(self, enriched: EnrichedItemData, kind: ItemKind) -> str:
        if not enriched.stats:
            item = enriched.item
            raise ValueError(
                f"{kind.capitalize()} '{item.item_name}' ({item.stable_key}) has no ItemStats"
                " - this should NEVER happen!"
            )
        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)
        tooltip_context = self._build_parameterized_tooltip_context(enriched, kind)
        tooltip_template = self.render_template("item_tooltip.jinja2", tooltip_context)
        return f"{item_template}\n\n{tooltip_template}"

    def _build_parameterized_tooltip_context(self, enriched: EnrichedItemData, kind: ItemKind) -> dict[str, str]:
        """Build the Standard/base parameter contract consumed by ItemTooltip.

        Values are display-ready: they match what the legacy generator wrote
        into explicit Item/Weapon and Item/Armor invocations, so the Lua
        renderer can forward them to those templates untouched.
        """
        item = enriched.item
        stats = self._normal_stats(enriched)
        display_name = item.display_name or item.item_name or ""

        context: dict[str, str] = {
            "kind": "Weapon" if kind == ItemKind.WEAPON else "Armor",
            "icon": item_image_file(item),
            "name": display_name,
            "slot": safe_str(item.required_slot),
            "type": self._weapon_type_display(item.required_slot, item.this_weapon_type)
            if kind == ItemKind.WEAPON
            else "",
            "two_handed": "True"
            if kind == ItemKind.WEAPON and item.this_weapon_type in ("TwoHandMelee", "TwoHandStaff", "TwoHandBow")
            else "",
            "relic": "True" if item.relic else "",
            "must_equip": "True" if item.must_be_equipped_to_click and item.item_effect_on_click_stable_key else "",
            "value": self._item_window_value(item),
            "damage": safe_str(stats.weapon_dmg) if stats.weapon_dmg else "",
            "delay": safe_str(item.weapon_dly) if item.weapon_dly else "",
            "range": self._get_weapon_range(item, stats.weapon_dmg),
            "str": safe_str(stats.str_),
            "end": safe_str(stats.end_),
            "dex": safe_str(stats.dex),
            "agi": safe_str(stats.agi),
            "int": safe_str(stats.int_),
            "wis": safe_str(stats.wis),
            "cha": safe_str(stats.cha),
            "res": safe_str(stats.res),
            "health": safe_str(stats.hp),
            "mana": safe_str(stats.mana),
            "armor": safe_str(stats.ac),
            "magic": safe_str(stats.mr),
            "poison": safe_str(stats.pr),
            "elemental": safe_str(stats.er),
            "void": safe_str(stats.vr),
            "harmony": "",
            "dissonance": "",
            "description": format_description(safe_str(item.lore)) if item.lore else "",
        }
        if item.has_song_modifiers:
            context["harmony"] = f"{item.harmony_mod or 0:g}"
            context["dissonance"] = f"{item.dissonance_mod or 0:g}"
        context["classes"] = self._class_restrictions(enriched.classes)
        context.update(self._build_proc_tooltip_context(enriched))
        return context

    def _item_window_value(self, item: Item) -> str:
        if item.item_value is not None and item.item_value > 0 and not item.no_trade_no_destroy:
            return safe_str(item.item_value)
        return "Unsellable"

    def _normal_stats(self, enriched: EnrichedItemData) -> ItemStats:
        for stats in enriched.stats:
            if stats.quality == "Standard":
                return stats
        # The exporter always emits Standard for equipment.  Falling back to
        # the first row keeps the fail-fast weapon/armor invariant for records
        # that arrive in an unexpected order.
        return enriched.stats[0]

    def _weapon_type_display(self, required_slot: str | None, this_weapon_type: str | None) -> str:
        slot = (required_slot if required_slot is not None else "").strip()
        if slot == "PrimaryOrSecondary":
            slot = "Primary or Secondary"
        weapon_kind = (this_weapon_type if this_weapon_type is not None else "").strip()
        two_handed = weapon_kind in ("TwoHandMelee", "TwoHandStaff")
        if two_handed:
            slot += " - 2-Handed"
        return slot

    def _get_weapon_range(self, item: Item, damage: int | None) -> str:
        if not (damage or item.weapon_dly):
            return ""
        if item.is_wand:
            return safe_str(item.wand_range or 0)
        if item.is_bow:
            return safe_str(item.bow_range or 0)
        return "1"

    @staticmethod
    def _effect_cast_time(enriched: EnrichedItemData, spell_cast_time: str) -> str:
        """Return the cast time an item's shown effect really takes.

        Clicking an item casts its spell for the item's own cast time (ItemIcon passes
        SpellCastTime to CastSpell.StartSpell). The game's details window shows the
        spell's charge time instead, which is wrong. A worn effect is never cast.
        """
        style = enriched.proc.proc_style if enriched.proc else ""
        if style == "Worn":
            return ""
        if style == "Activatable":
            return f"{math.floor((enriched.item.spell_cast_time or 0) / 6 + 0.5) / 10:.1f}"
        return spell_cast_time

    def _build_proc_tooltip_context(self, enriched: EnrichedItemData) -> dict[str, str]:
        proc = enriched.proc
        spell = proc.spell if proc else None
        context = self._build_spell_details_context(spell, prefix="proc")
        context["proc_cast_time"] = self._effect_cast_time(enriched, context["proc_cast_time"])
        context["proc_style"] = safe_str(proc.proc_style) if proc else ""
        context["proc_chance"] = safe_str(proc.proc_chance) if proc else ""
        # The game's window hides a worn effect behind an activatable one, although both apply.
        context["worn_spell_name"] = str(proc.worn_link) if proc and proc.worn_link else ""
        return context

    # ------------------------------------------------------------------
    # Non-equipment kinds (legacy templates)
    # ------------------------------------------------------------------

    def _generate_charm_page(self, enriched: EnrichedItemData) -> str:
        stats = enriched.stats
        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)
        if stats:
            charm_context = self._build_charm_context(enriched, stats[0])
            charm_template = self.render_template("charm.jinja2", charm_context)
            return f"{item_template}\n\n{charm_template}"
        return item_template

    def _build_charm_context(self, enriched: EnrichedItemData, stat: ItemStats) -> dict[str, str]:
        item = enriched.item

        def format_scaling(value: float | None) -> str:
            return format(value, ".7g") if value is not None and value > 0 else ""

        display_name = item.item_name or item.display_name or ""
        return {
            "icon": item_image_file(item),
            "name": display_name,
            "value": self._item_window_value(item),
            "tier": "0",
            "strscaling": format_scaling(stat.str_scaling),
            "endscaling": format_scaling(stat.end_scaling),
            "dexscaling": format_scaling(stat.dex_scaling),
            "agiscaling": format_scaling(stat.agi_scaling),
            "intscaling": format_scaling(stat.int_scaling),
            "wisscaling": format_scaling(stat.wis_scaling),
            "chascaling": format_scaling(stat.cha_scaling),
            "resistscaling": format_scaling(stat.resist_scaling),
            "mitigationscaling": format_scaling(stat.mitigation_scaling),
            "classes": self._class_restrictions(enriched.classes),
        }

    def _generate_aura_page(self, enriched: EnrichedItemData) -> str:
        item = enriched.item
        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)

        display_name = item.item_name or item.display_name or ""
        spell_details = self._build_spell_details_context(enriched.aura_spell, prefix="aura")

        aura_context = {
            "icon": item_image_file(item),
            "name": display_name,
            "value": self._item_window_value(item),
            "classes": self._class_restrictions(enriched.classes),
            "aura_spell_desc": format_description(enriched.aura_spell.spell_desc)
            if enriched.aura_spell and enriched.aura_spell.spell_desc
            else "",
            "description": format_description(safe_str(item.lore)) if item.lore else "",
            **spell_details,
        }

        aura_template = self.render_template("aura.jinja2", aura_context)
        return f"{item_template}\n\n{aura_template}"

    def _generate_spellscroll_page(self, enriched: EnrichedItemData) -> str:
        item = enriched.item
        spell = enriched.taught_spell

        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)

        display_name = item.item_name or item.display_name or ""
        # Reading a scroll is gated on the scroll's own class restrictions, not on
        # the taught spell's UsedBy list (which only drives SimPlayer behaviour).
        class_levels = (
            dict.fromkeys(enriched.classes, spell.required_level)
            if spell and spell.required_level and spell.required_level > 0
            else {}
        )

        spellscroll_context = {
            "icon": item_image_file(item),
            "name": display_name,
            "value": self._item_window_value(item),
            "lore": format_description(safe_str(item.lore)) if item.lore else "",
            "classes": self._class_restrictions(enriched.classes),
            "class_levels": self._class_level_rows(class_levels),
            "required_level": safe_str(spell.required_level) if spell else "",
            "mana_cost": safe_str(spell.mana_cost) if spell else "",
            "spell_type": game_spell_type(spell.type or "") if spell else "",
            "spell_desc": format_description(spell.spell_desc) if spell and spell.spell_desc else "",
            "sims_need_help": "True" if spell and spell.sims_need_help_to_learn else "",
        }

        spellscroll_template = self.render_template("spellscroll.jinja2", spellscroll_context)
        return f"{item_template}\n\n{spellscroll_template}"

    def _generate_skillbook_page(self, enriched: EnrichedItemData) -> str:
        item = enriched.item
        skill = enriched.taught_skill

        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)

        display_name = item.item_name or item.display_name or ""
        description = skill.skill_desc if skill else ""
        if stance := enriched.taught_stance:
            name = "normal" if stance.stable_key == "stance:normal" else stance.display_name
            description = f"CHANGE STANCE - {name}: {stance.stance_desc or ''}"

        skillbook_context = {
            "icon": item_image_file(item),
            "name": display_name,
            "value": self._item_window_value(item),
            "lore": format_description(safe_str(item.lore)) if item.lore else "",
            "classes": self._class_restrictions(enriched.classes),
            "class_levels": self._class_level_rows(skill.class_levels) if skill else "",
            "skill_type": skill.type_of_skill if skill and skill.type_of_skill else "",
            "skill_desc": format_description(description) if description else "",
            "simplayers_autolearn": str(bool(skill.sim_players_autolearn)).lower() if skill else "",
        }

        skillbook_template = self.render_template("skillbook.jinja2", skillbook_context)
        return f"{item_template}\n\n{skillbook_template}"

    def _generate_consumable_page(self, enriched: EnrichedItemData) -> str:
        item = enriched.item
        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)

        display_name = item.item_name or item.display_name or ""
        effect_spell = enriched.proc.spell if enriched.proc else None
        spell_details = self._build_spell_details_context(effect_spell, prefix="effect")
        spell_details["effect_cast_time"] = self._effect_cast_time(enriched, spell_details["effect_cast_time"])

        consumable_context = {
            "icon": item_image_file(item),
            "name": display_name,
            "value": self._item_window_value(item),
            "classes": self._class_restrictions(enriched.classes),
            "description": format_description(safe_str(item.lore)) if item.lore else "",
            "disposable": "True" if item.disposable else "",
            **spell_details,
        }

        consumable_template = self.render_template("consumable.jinja2", consumable_context)
        return f"{item_template}\n\n{consumable_template}"

    def _generate_mold_page(self, enriched: EnrichedItemData) -> str:
        item = enriched.item
        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)

        display_name = item.item_name or item.display_name or ""
        ingredients = ""
        rewards = ""
        if enriched.sources:
            ingredients = "<br>".join(
                f"{quantity}x {link!s}" for link, quantity in _totals(enriched.sources.recipe_ingredients)
            )

            reward_uses = sorted(
                (use for use in enriched.sources.uses if use.kind == "crafting_recipe"),
                key=lambda use: (int(use.variant_key or ""), use.use_key),
            )
            rewards = "<br>".join(
                self._qualified_entry(f"{quantity}x {link}", use, enriched.sources)
                for (link, quantity), use in zip(enriched.sources.crafting_results, reward_uses, strict=True)
            )

        mold_context = {
            "icon": item_image_file(item),
            "name": display_name,
            "value": self._item_window_value(item),
            "description": format_description(safe_str(item.lore)) if item.lore else "",
            "ingredients": ingredients,
            "rewards": rewards,
        }

        mold_template = self.render_template("mold.jinja2", mold_context)
        return f"{item_template}\n\n{mold_template}"

    def _generate_general_page(self, enriched: EnrichedItemData) -> str:
        item = enriched.item
        item_context = self._build_item_infobox_context(enriched)
        item_template = self.render_template("item.jinja2", item_context)

        display_name = item.item_name or item.display_name or ""
        spell = enriched.proc.spell if enriched.proc else None
        spell_details = self._build_spell_details_context(spell, prefix="effect")
        spell_details["effect_cast_time"] = self._effect_cast_time(enriched, spell_details["effect_cast_time"])

        if enriched.proc:
            spell_details["effect_style"] = safe_str(enriched.proc.proc_style)
            spell_details["effect_chance"] = safe_str(enriched.proc.proc_chance)
        else:
            spell_details["effect_style"] = ""
            spell_details["effect_chance"] = ""

        book_text = "\n".join(
            f"<p>{escape(page).translate(_BOOK_WIKITEXT_ESCAPES)}</p>" for page in enriched.book_pages
        )
        general_context = {
            "icon": item_image_file(item),
            "value": self._item_window_value(item),
            "name": display_name,
            "classes": self._class_restrictions(enriched.classes),
            "description": format_description(safe_str(item.lore)) if item.lore else "",
            "stack_size": "",
            "disposable": "True" if item.disposable else "",
            "book_text": book_text,
            "song_mechanics": bool(book_text) and item.book_title == "Songwriting",
            **spell_details,
        }

        general_template = self.render_template("general.jinja2", general_context)
        return f"{item_template}\n\n{general_template}"

    # ------------------------------------------------------------------
    # Shared spell/proc display contract
    # ------------------------------------------------------------------

    def _build_spell_details_context(self, spell: Spell | None, prefix: str = "proc") -> dict[str, str]:
        """Build template context for spell details fields using entity attributes directly."""
        empty_context: dict[str, str] = {
            f"{prefix}_spell_icon": "",
            f"{prefix}_spell_name": "",
            f"{prefix}_spell_level": "",
            f"{prefix}_spell_duration_ticks": "",
            f"{prefix}_spell_type": "",
            f"{prefix}_spell_line": "",
            f"{prefix}_target_damage": "",
            f"{prefix}_target_healing": "",
            f"{prefix}_shielding_amt": "",
            f"{prefix}_damage_type": "",
            f"{prefix}_cast_time": "",
            f"{prefix}_cooldown": "",
            f"{prefix}_spell_range": "",
            f"{prefix}_lifetap": "",
            f"{prefix}_group_effect": "",
            f"{prefix}_stun_target": "",
            f"{prefix}_charm_target": "",
            f"{prefix}_root_target": "",
            f"{prefix}_taunt_spell": "",
            f"{prefix}_aggro": "",
            f"{prefix}_status_effect_name": "",
            f"{prefix}_hp": "",
            f"{prefix}_ac": "",
            f"{prefix}_mana": "",
            f"{prefix}_str": "",
            f"{prefix}_dex": "",
            f"{prefix}_end": "",
            f"{prefix}_agi": "",
            f"{prefix}_wis": "",
            f"{prefix}_int": "",
            f"{prefix}_cha": "",
            f"{prefix}_mr": "",
            f"{prefix}_er": "",
            f"{prefix}_pr": "",
            f"{prefix}_vr": "",
            f"{prefix}_movement_speed": "",
            f"{prefix}_damage_shield": "",
            f"{prefix}_haste": "",
            f"{prefix}_percent_lifesteal": "",
            f"{prefix}_atk_roll_modifier": "",
            f"{prefix}_resonate_chance": "",
            f"{prefix}_add_proc_name": "",
            f"{prefix}_add_proc_chance": "",
            f"{prefix}_special_descriptor": "",
            f"{prefix}_xp_bonus": "",
        }

        if spell is None:
            return empty_context

        def bool_str(val: int | None) -> str:
            return "True" if val else ""

        def num_str(val: int | float | None) -> str:
            if val is None or val == 0:
                return ""
            return str(val)

        # add_proc name: use pre-built link on spell entity
        add_proc_name = str(spell.add_proc_link) if spell.add_proc_link else ""

        # status_effect name: use pre-built link on spell entity
        status_effect_name = ""
        if spell.status_effect_link:
            status_effect_name = str(spell.status_effect_link)

        # Spell display name and icon from entity attributes
        spell_display_name = spell.display_name or spell.spell_name or ""
        spell_icon = picture_file_title("icon", spell.image_name)

        # Wiki link for spell name
        spell_name_link = str(
            AbilityLink(
                page_title=spell.wiki_page_name,
                display_name=spell_display_name,
                image_name=spell.image_name,
                stable_key=spell.stable_key,
            )
        )
        if spell.spell_name and spell.spell_name != spell_display_name:
            spell_name_link = (
                f"{{{{AbilityLink|stablekey={spell.stable_key}|text={spell.spell_name}}}}}"
                if spell.wiki_page_name
                else spell.spell_name
            )

        return {
            f"{prefix}_spell_icon": spell_icon,
            f"{prefix}_spell_name": spell_name_link,
            f"{prefix}_spell_level": num_str(spell.required_level),
            f"{prefix}_spell_duration_ticks": num_str(spell.spell_duration_in_ticks),
            f"{prefix}_spell_type": game_spell_type(spell.type or ""),
            f"{prefix}_spell_line": spell.line or "",
            f"{prefix}_target_damage": num_str(spell.target_damage),
            f"{prefix}_target_healing": num_str(spell.target_healing),
            f"{prefix}_shielding_amt": num_str(spell.shielding_amt),
            f"{prefix}_damage_type": spell.damage_type or "",
            f"{prefix}_cast_time": f"{math.floor((spell.spell_charge_time or 0) / 6 + 0.5) / 10:.1f}",
            f"{prefix}_cooldown": num_str(spell.cooldown),
            f"{prefix}_spell_range": num_str(spell.spell_range),
            f"{prefix}_lifetap": bool_str(spell.lifetap),
            f"{prefix}_group_effect": bool_str(spell.group_effect),
            f"{prefix}_stun_target": bool_str(spell.stun_target),
            f"{prefix}_charm_target": bool_str(spell.charm_target),
            f"{prefix}_root_target": bool_str(spell.root_target),
            f"{prefix}_taunt_spell": bool_str(spell.taunt_spell),
            f"{prefix}_aggro": num_str(spell.aggro),
            f"{prefix}_status_effect_name": status_effect_name,
            f"{prefix}_hp": num_str(spell.hp),
            f"{prefix}_ac": num_str(spell.ac),
            f"{prefix}_mana": num_str(spell.mana),
            f"{prefix}_str": num_str(spell.str_),
            f"{prefix}_dex": num_str(spell.dex),
            f"{prefix}_end": num_str(spell.end_),
            f"{prefix}_agi": num_str(spell.agi),
            f"{prefix}_wis": num_str(spell.wis),
            f"{prefix}_int": num_str(spell.int_),
            f"{prefix}_cha": num_str(spell.cha),
            f"{prefix}_mr": num_str(spell.mr),
            f"{prefix}_er": num_str(spell.er),
            f"{prefix}_pr": num_str(spell.pr),
            f"{prefix}_vr": num_str(spell.vr),
            f"{prefix}_movement_speed": num_str(spell.movement_speed),
            f"{prefix}_damage_shield": num_str(spell.damage_shield),
            f"{prefix}_haste": num_str(spell.haste),
            f"{prefix}_percent_lifesteal": num_str(spell.percent_lifesteal),
            f"{prefix}_atk_roll_modifier": num_str(spell.atk_roll_modifier),
            f"{prefix}_resonate_chance": num_str(spell.resonate_chance),
            f"{prefix}_add_proc_name": add_proc_name,
            f"{prefix}_add_proc_chance": num_str(spell.add_proc_chance),
            f"{prefix}_special_descriptor": spell.special_descriptor or "",
            f"{prefix}_xp_bonus": str(round(spell.xp_bonus * 100))
            if spell.xp_bonus and spell.line == "XPBonus"
            else "",
        }

    # ------------------------------------------------------------------
    # Infobox
    # ------------------------------------------------------------------

    def _build_item_infobox_context(self, enriched: EnrichedItemData) -> dict[str, str]:
        """Build context for {{Item}} infobox template."""
        item = enriched.item
        kind = self._classify(item)

        quest_requirement_links = enriched.sources.quest_requirements if enriched.sources else []
        component_for_links = enriched.sources.component_for if enriched.sources else []

        # build_item_types needs string lists; pass display names
        quest_req_strs = [link.display_name for link in quest_requirement_links]
        component_for_strs = [link.display_name for link in component_for_links]

        item_type = build_item_types(
            item=item,
            item_kind=kind,
            quest_requirements=quest_req_strs,
            component_for=component_for_strs,
        )

        display_name = item.display_name or item.item_name or ""

        vendor_sources = self._format_vendor_sources(enriched)
        drop_sources = self._format_drop_sources(enriched)
        quest_rewards_str, quest_requirements_str = self._format_quest_sources(enriched)
        craft_sources, component_for_str = self._format_crafting_sources(enriched)

        # Taught spell link — use AbilityLink-style wikitext directly
        taughtspell = ""
        if item.teach_spell_stable_key and enriched.taught_spell:
            sp = enriched.taught_spell
            taughtspell = str(
                AbilityLink(
                    page_title=sp.wiki_page_name,
                    display_name=sp.display_name or sp.spell_name or "",
                    image_name=sp.image_name,
                    stable_key=sp.stable_key,
                )
            )

        # Taught skill link
        taughtskill = ""
        if item.teach_skill_stable_key and enriched.taught_skill:
            sk = enriched.taught_skill
            taughtskill = str(
                AbilityLink(
                    page_title=sk.wiki_page_name,
                    display_name=sk.display_name or sk.skill_name or "",
                    image_name=sk.image_name,
                    stable_key=sk.stable_key,
                )
            )

        return {
            "title": display_name,
            "stablekey": item.stable_key,
            "icon": item_image_file(item),
            # The infobox shows the renders and the editors' screenshot where
            # their files exist, and the icon otherwise.
            "render": enriched.renders.get(None, ""),
            "render_male": enriched.renders.get("male", ""),
            "render_female": enriched.renders.get("female", ""),
            "screenshot": picture_file_title("screenshot", item.image_name, item.display_name, item.item_name),
            "type": item_type,
            "vendorsource": fold_long_list(vendor_sources),
            "source": fold_long_list(drop_sources),
            "dialogsource": fold_long_list(self._format_givers(enriched)),
            "questsource": quest_rewards_str,
            "craftsource": craft_sources,
            "itemusesource": fold_long_list(self._format_item_uses(enriched)),
            "miningsource": fold_long_list(self._format_mining(enriched)),
            "fishingsource": fold_long_list(self._format_fishing(enriched)),
            "itembagsource": fold_long_list(self._format_item_bags(enriched)),
            "startingsource": self._format_starting_classes(enriched),
            # A flag: Template:Item holds the wording, so one edit changes every page.
            "auctionhousesource": (
                "yes"
                if enriched.sources and any(source.kind == "auction_house" for source in self._acquisitions(enriched))
                else ""
            ),
            "othersource": "",
            "relatedquest": quest_requirements_str,
            "componentfor": fold_long_list(component_for_str),
            "buy": safe_str(item.item_value) if item.item_value else "",
            # Vendors refuse items the game marks unsellable, so they have no sell price.
            "sell": safe_str(item.sell_value)
            if item.sell_value and not item.no_trade_no_destroy and not item.player_cannot_sell
            else "",
            "taughtspell": taughtspell,
            "taughtskill": taughtskill,
            "guaranteeddrops": self._format_guaranteed_drops(enriched),
            "droprates": self._format_drop_rates(enriched),
        }

    @staticmethod
    def _acquisitions(enriched: EnrichedItemData) -> tuple[PublicSource, ...]:
        return enriched.sources.acquisitions if enriched.sources is not None else ()

    @staticmethod
    def _link(sources: SourceInfo, key: str | None, fallback: str) -> str:
        link = sources.links.get(key or "")
        return str(link) if link is not None else fallback

    @staticmethod
    def _quality_range(atom: PublicCondition) -> str:
        names = [
            name
            for name, runtime_id in _QUALITY_RUNTIME_IDS
            if (
                atom.minimum is None
                or runtime_id > atom.minimum
                or (runtime_id == atom.minimum and atom.minimum_inclusive)
            )
            and (
                atom.maximum is None
                or runtime_id < atom.maximum
                or (runtime_id == atom.maximum and atom.maximum_inclusive)
            )
        ]
        if not names:
            raise ValueError("Unsupported canonical item quality bounds")
        if len(names) == len(_QUALITY_RUNTIME_IDS):
            return "Any quality"
        if len(names) == 1:
            return names[0]
        if all(name.startswith("Improved +") for name in names):
            return "Improved" if len(names) == 5 else f"{names[0]} to {names[-1]}"
        return " or ".join(names)

    def _condition(self, atom: PublicCondition, sources: SourceInfo, fact: PublicSource | PublicUse) -> str:
        """Word one stored requirement with the phrases the map uses, starting lowercase inside an entry."""
        if atom.predicate == "account_state":
            return self._account_label(atom)
        if atom.predicate == "quality":
            return self._quality_label(atom)
        return self._requirement(atom, sources, fact)

    @staticmethod
    def _account_label(atom: PublicCondition) -> str:
        labels: dict[tuple[str | None, str | None], str] = {
            ("account_state:reliquary_claimed", "false"): "only before claiming your Reliquary",
            ("account_state:reliquary_claimed", "true"): "requires a claimed Reliquary",
        }
        label = labels.get((atom.reference_stable_key, atom.value))
        if label is None:
            raise ValueError("Unsupported canonical account-state display label")
        return label

    def _quality_label(self, atom: PublicCondition) -> str:
        if atom.phase != "operation_outcome" and atom.gate_key not in _QUALITY_OUTCOME_GATES:
            quality = _QUALITY_NAMES.get((atom.value or "").lower()) if atom.value else self._quality_range(atom)
            if quality is None:
                raise ValueError(f"Unsupported canonical item quality: {atom.value}")
            if quality == "Any quality":
                return "requires an item of any quality"
            quality = quality.replace(" to Improved +", " to +")
            article = "an" if quality[0] in "AEIOU" else "a"
            return f"requires {article} {quality} item"
        label = "Improved result quality" if atom.gate_key == "enhanced_quality" else "Result quality"
        if atom.actor:
            label += f" for {atom.actor.replace('_', ' ')}"
        if atom.value is not None:
            quality = _QUALITY_NAMES.get(atom.value.lower())
            if quality is None:
                raise ValueError(f"Unsupported canonical item quality: {atom.value}")
            label += f": {quality}"
        if atom.minimum is not None or atom.maximum is not None:
            label += f" {self._quality_range(atom)}"
        return label

    def _requirement(self, atom: PublicCondition, sources: SourceInfo, fact: PublicSource | PublicUse) -> str:
        if atom.predicate == "route" and atom.value == "normal_pointer_inventory_transfer":
            return "drag it into your inventory"
        if atom.predicate == "spoken_word":
            return f'say "{atom.value}" at the wall'
        if atom.predicate == "actor_level":
            actor = {
                "enemy": "enemy level",
                "sim": "simulated player level",
                "sim_player": "simulated player level",
            }.get(atom.actor or "", "level")
            return f"requires {actor} {_level_range(atom)}"
        # A reward quest that must not be done yet only means its reward comes once.
        own_quest = fact.kind == "quest_reward" and atom.reference_stable_key == getattr(
            fact, "source_stable_key", None
        )
        if atom.predicate == "quest_not_done" and own_quest:
            return "once per character"
        reference = self._link(sources, atom.reference_stable_key, "the required condition")
        if atom.predicate == "item_not_owned" and atom.reference_stable_key == fact.item_stable_key:
            reference = "one"
        count = f" ×{atom.minimum:g}" if atom.minimum is not None and atom.minimum > 1 else ""
        room = f"room {atom.reference_slot}" if atom.reference_slot else "its room"
        predicates = {
            "quest_done": f"requires {reference}",
            "quest_not_done": f"only before {reference}",
            "item_held": f"requires {reference}{count}",
            "key_held": f"requires {reference}{count}",
            "item_not_owned": f"only if you don't have {reference}",
            "room_furnished": f"requires the {reference} in {room}",
            "encounter_won": f"requires defeating {reference}",
            "zone_use": f"only in {reference}",
            "time_of_day": {
                "day": "only during the day (6 AM to 10 PM)",
                "night": "only at night (10 PM to 6 AM)",
            }.get(atom.value or "", f"only during {atom.value}"),
            "never": "never",
        }
        if atom.predicate not in predicates:
            raise ValueError(f"Unsupported canonical item condition: {atom.predicate}")
        return predicates[atom.predicate]

    def _conditions(
        self, atoms: tuple[PublicCondition, ...], sources: SourceInfo, fact: PublicSource | PublicUse
    ) -> str:
        gates: dict[int, dict[int, list[str]]] = {}
        for atom in atoms:
            text = self._condition(atom, sources, fact)
            gates.setdefault(atom.gate_index, {}).setdefault(atom.alternative_index, []).append(text)
        parts = []
        for groups in gates.values():
            alternatives = [join_requirements(texts) for _index, texts in sorted(groups.items())]
            if len(alternatives) == 1:
                parts.append(alternatives[0])
            elif all(text.startswith("requires ") and " and " not in text for text in alternatives):
                parts.append("requires " + " or ".join(text.removeprefix("requires ") for text in alternatives))
            else:
                parts.append("(" + " or ".join(alternatives) + ")")
        return join_requirements(parts)

    @staticmethod
    def _chance(fact: PublicSource, *, basis: bool = True) -> str:
        if fact.probability_min is None or fact.probability_kind not in ("exact", "bounded"):
            return ""
        chance = f"{fact.probability_min:.3g}%"
        if fact.probability_max is not None and fact.probability_max != fact.probability_min:
            chance += f" to {fact.probability_max:.3g}%"
        basis_text = {
            "per_kill": "per kill",
            "per_use": "per use",
            "per_node": "per node",
            "per_successful_catch": "per catch",
        }.get(fact.probability_basis or "", "")
        return f"{chance} {basis_text}".strip() if basis else chance

    def _source_entry(
        self, facts: list[PublicSource], sources: SourceInfo, places: tuple[PublicPlace, ...] | None = None
    ) -> str:
        """One source with its chance or a vendor's zone, or one zone's gathering sites with their chance range.

        An infobox entry names only the source and its chance, because conditions and
        quantities repeated for every source made the field unreadable.
        """
        fact = facts[0]
        fallback = {
            "character_drop": "Enemy drop",
            "common_world_item": "Any enemy with common drops",
            "special_world_drop": "Any enemy",
            "vendor": "Vendor",
            "dialog": "Dialog reward",
            "quest_reward": "Quest reward",
            "item_drop": "Using an item",
            "spell_created": "Using an item",
            "item_conversion": "Item conversion",
            "mining": "Mining",
            "fishing": "Fishing",
            "item_bag": "Ground pickup",
            "starting_class": "Starting inventory",
            "ui_grant": "Interface grant",
        }.get(fact.kind)
        if fallback is None:
            raise ValueError(f"Unsupported canonical item source: {fact.kind}")
        if fact.kind == "ui_grant":
            fallback = {
                "cosmetic_panel": "Cosmetic panel",
                "planning_table": "Planning table",
            }.get(fact.mechanic or "", fallback)
        if fact.mechanic == "fishing_global_replacement":
            fallback = "Any water"
        entry = self._link(sources, fact.source_stable_key, fallback)
        if places is not None:
            location = places[0]
            entry = self._link(sources, location.zone_stable_key, location.scene or "")
            if fact.probability_min is not None:
                # A zone's sites can differ in chance, so the entry gives their range.
                low = min(copy.probability_min or 0 for copy in facts)
                high = max(copy.probability_max or copy.probability_min or 0 for copy in facts)
                fact = replace(fact, probability_min=low, probability_max=high)
        chance = self._chance(fact, basis=False)
        if fact.kind == "vendor":
            # A vendor stands in one place, so its zone tells the reader where to buy.
            zones = dict.fromkeys(
                self._link(sources, place.zone_stable_key, place.scene or "")
                for copy in facts
                for place in sources.places.get(copy.place_set_key or "", ())
                if place.zone_stable_key or place.scene
            )
            if zones:
                return f"{entry} (in {' or '.join(zones)})"
        return f"{entry} ({chance})" if chance else entry

    def _condition_details(
        self, fact: PublicSource | PublicUse, sources: SourceInfo, places: tuple[PublicPlace, ...] | None = None
    ) -> list[str]:
        details = []
        if conditions := self._conditions(fact.conditions, sources, fact):
            details.append(conditions)
        locations = []
        if places is None:
            places = sources.places.get(fact.place_set_key or "", ())
        # Places of one zone that differ only in the room a furnishing stands in read as one place.
        rooms: dict[tuple[str | None, str | None, tuple[PublicCondition, ...]], set[tuple[str | None, ...]]] = {}
        for location in places:
            slots = tuple(atom.reference_slot for atom in location.conditions if atom.predicate == "room_furnished")
            rooms.setdefault(_without_rooms(location), set()).add(slots)
        candidates = []
        for location in places:
            key = _without_rooms(location)
            needs = key[2] if len(rooms[key]) > 1 else location.conditions
            candidates.append((self._link(sources, location.zone_stable_key, location.scene or ""), needs))
        # A place in the same zone that needs everything another place needs and more adds nothing.
        conjunctive = {
            index: frozenset(self._condition(atom, sources, fact) for atom in needs)
            for index, (_place, needs) in enumerate(candidates)
            if len({(atom.gate_index, atom.alternative_index) for atom in needs})
            == len({atom.gate_index for atom in needs})
        }
        for index, (link, needs) in enumerate(candidates):
            if index in conjunctive and any(
                other != index and candidates[other][0] == link and atoms < conjunctive[index]
                for other, atoms in conjunctive.items()
            ):
                continue
            place = link
            if condition := self._conditions(needs, sources, fact):
                place = f"{link} ({condition})" if link else condition
            if place and place not in locations:
                locations.append(place)
        if locations:
            details.append("in " + " or ".join(locations))
        elif places and all(location.relation == "unlocated" for location in places):
            details.append("location unknown")
        return details

    def _qualified_entry(self, entry: str, fact: PublicSource | PublicUse, sources: SourceInfo) -> str:
        details = self._condition_details(fact, sources)
        return f"{entry} ({', '.join(details)})" if details else entry

    def _format_sources(self, enriched: EnrichedItemData, kinds: tuple[str, ...]) -> str:
        if enriched.sources is None:
            return ""
        copies: dict[tuple[object, ...], list[PublicSource]] = {}
        gathering: dict[tuple[object, ...], tuple[list[PublicSource], list[PublicPlace]]] = {}
        for fact in sorted(self._acquisitions(enriched), key=lambda fact: fact.source_key):
            if fact.kind not in kinds:
                continue
            places = enriched.sources.places.get(fact.place_set_key or "", ())
            if (
                fact.kind in ("mining", "fishing", "item_bag")
                and places
                and all(place.zone_stable_key or place.scene for place in places)
            ):
                for place in places:
                    # A zone's gathering sites share one entry with their chance range.
                    key = (fact.kind, place.zone_stable_key)
                    facts, locations = gathering.setdefault(key, ([], []))
                    facts.append(fact)
                    locations.append(place)
            else:
                copies.setdefault(_copy_identity(fact), []).append(fact)
        entries = [self._source_entry(facts, enriched.sources) for facts in copies.values()]
        entries.extend(
            self._source_entry(facts, enriched.sources, tuple(places)) for facts, places in gathering.values()
        )
        # Copies with different keys can render alike, such as two variants that link one page.
        return WIKITEXT_LINE_SEPARATOR.join(dict.fromkeys(entries))

    def _format_guaranteed_drops(self, enriched: EnrichedItemData) -> str:
        """A guaranteed pool roll does not guarantee an individual item."""
        if enriched.sources is None:
            return ""
        return "<br>".join(
            self._qualified_entry(self._link(enriched.sources, use.target_stable_key, "Item"), use, enriched.sources)
            for use in enriched.sources.uses
            if use.kind == "item_drop"
            and (outcome := enriched.sources.outcomes.get(use.outcome_key or "")) is not None
            and outcome.guaranteed
        )

    def _format_drop_rates(self, enriched: EnrichedItemData) -> str:
        if enriched.sources is None:
            return ""
        entries = []
        for use in enriched.sources.uses:
            if use.kind != "item_drop":
                continue
            outcome = enriched.sources.outcomes.get(use.outcome_key or "")
            if outcome is None:
                raise ValueError(f"Canonical item-drop use has no outcome: {use.use_key}")
            entry = self._link(enriched.sources, use.target_stable_key, "Item")
            chance = self._chance(outcome)
            details = ([chance] if chance else []) + self._condition_details(use, enriched.sources)
            entries.append(f"{entry} ({', '.join(details)})" if details else entry)
        return "<br>".join(entries)

    def _format_vendor_sources(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("vendor",))

    def _format_drop_sources(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("character_drop", "common_world_item", "special_world_drop"))

    def _format_givers(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("dialog",))

    def _format_item_uses(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("item_drop", "spell_created", "item_conversion", "ui_grant"))

    def _format_mining(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("mining",))

    def _format_fishing(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("fishing",))

    def _format_item_bags(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("item_bag",))

    def _format_starting_classes(self, enriched: EnrichedItemData) -> str:
        return self._format_sources(enriched, ("starting_class",))

    def _format_quest_sources(self, enriched: EnrichedItemData) -> tuple[str, str]:
        if enriched.sources is None:
            return ("", "")
        requirements = [
            self._qualified_entry(self._link(enriched.sources, use.target_stable_key, "Quest"), use, enriched.sources)
            for use in enriched.sources.uses
            if use.kind == "quest_requirement"
        ]
        return (self._format_sources(enriched, ("quest_reward",)), "<br>".join(requirements))

    def _format_crafting_sources(self, enriched: EnrichedItemData) -> tuple[str, str]:
        if enriched.sources is None:
            return ("", "")
        # The mold and each material on a line of its own, as the mold card lists them.
        recipe_entries = {
            mold.stable_key: "<br>".join(
                [
                    f"Mold: {mold}",
                    "Materials:",
                    *(f"{quantity}x {link}" for link, quantity in _totals(recipe.materials)),
                ]
            )
            for mold, recipe in enriched.sources.recipes
        }
        recipes = []
        for fact in self._acquisitions(enriched):
            if fact.kind != "crafting":
                continue
            if fact.mechanic == "remove_blessing":
                source = self._link(enriched.sources, fact.source_stable_key, "")
                entry = f"From removing a blessing with {source}" if source else "From removing a blessing"
            else:
                recipe_entry = recipe_entries.get(fact.source_stable_key)
                if recipe_entry is None:
                    raise ValueError(f"Canonical crafting source has no recipe presentation: {fact.source_key}")
                entry = recipe_entry
            recipes.append(self._qualified_entry(entry, fact, enriched.sources))
        components = []
        prefixes = {
            "crafting_material": "",
            "spell_created": "Creates ",
            "item_conversion": "Converts to ",
            "smithing": "Smithing with ",
            "quality_offering": "Offer to ",
        }
        # Every weapon, armor item and charm can be blessed, upgraded and merged, so Item Quality
        # explains those uses once instead of each infobox listing them.
        equipment = self._classify(enriched.item) in (ItemKind.WEAPON, ItemKind.ARMOR, ItemKind.CHARM)
        for use in enriched.sources.uses:
            if equipment and use.kind in ("smithing", "quality_offering"):
                continue
            if use.kind in prefixes:
                link = self._link(enriched.sources, use.target_stable_key, "item")
                entry = prefixes[use.kind] + link
                # The Item quality page explains quality operations, so their lines only name them.
                if use.kind not in ("smithing", "quality_offering"):
                    entry = self._qualified_entry(entry, use, enriched.sources)
                # A recipe that takes the item in several slots is one use for the reader.
                if entry not in components:
                    components.append(entry)
        return ("<br>".join(recipes), "<br>".join(components))

    def provenance_manifest(self, sources: SourceInfo) -> dict[str, object]:
        """Retain public source identities, conditions and places outside published articles."""
        acquisition_fields = {
            "character_drop": "source",
            "common_world_item": "source",
            "special_world_drop": "source",
            "vendor": "vendorsource",
            "dialog": "dialogsource",
            "quest_reward": "questsource",
            "crafting": "craftsource",
            "item_drop": "itemusesource",
            "spell_created": "itemusesource",
            "mining": "miningsource",
            "fishing": "fishingsource",
            "auction_house": "auctionhousesource",
            "item_bag": "itembagsource",
            "starting_class": "startingsource",
            "ui_grant": "itemusesource",
            "item_conversion": "itemusesource",
        }
        use_fields = {
            "crafting_material": "componentfor",
            "crafting_recipe": "rewards",
            "quest_requirement": "relatedquest",
            "item_drop": "droprates",
            "spell_created": "componentfor",
            "item_conversion": "componentfor",
            "smithing": "componentfor",
            "quality_offering": "componentfor",
            "zone_restriction": None,
        }
        presentation = {}
        for fact in sources.acquisitions:
            if fact.kind not in acquisition_fields:
                raise ValueError(f"Unsupported canonical item source: {fact.kind}")
            field = acquisition_fields[fact.kind]
            presentation[fact.source_key] = {"field": field, "reason": None}
        for use in sources.uses:
            if use.kind not in use_fields:
                raise ValueError(f"Unsupported canonical item use: {use.kind}")
            use_field = use_fields[use.kind]
            presentation[use.use_key] = {
                "field": use_field,
                "reason": None if use_field else "The legacy item template has no zone-restriction parameter.",
            }
        manifest: dict[str, object] = {
            "schema_version": PROVENANCE_SCHEMA_VERSION,
            "disposition": asdict(sources.disposition) if sources.disposition is not None else None,
            "acquisitions": [asdict(fact) for fact in sources.acquisitions],
            "outcomes": [asdict(fact) for _key, fact in sorted(sources.outcomes.items())],
            "uses": [asdict(fact) for fact in sources.uses],
            "places": {key: [asdict(place) for place in places] for key, places in sorted(sources.places.items())},
            "presentation": presentation,
        }
        self.validate_provenance_manifest(sources, manifest)
        return manifest

    @classmethod
    def validate_provenance_manifest(cls, sources: SourceInfo, manifest: dict[str, object]) -> None:
        """Fail offline coverage when any canonical fact or dimension is lost."""
        expected = {
            "disposition": asdict(sources.disposition) if sources.disposition is not None else None,
            "acquisitions": [asdict(fact) for fact in sources.acquisitions],
            "uses": [asdict(fact) for fact in sources.uses],
            "outcomes": [asdict(fact) for _key, fact in sorted(sources.outcomes.items())],
            "places": {key: [asdict(place) for place in places] for key, places in sorted(sources.places.items())},
        }
        for family, facts in expected.items():
            if json.dumps(manifest.get(family), sort_keys=True) != json.dumps(facts, sort_keys=True):
                raise ValueError(f"Legacy wiki provenance coverage differs for {family}")
