"""Skill section generator for wiki content.

This module generates MediaWiki {{Ability}} template wikitext for skill entities.

This section generator produces templates for single skills. Multi-entity page
assembly is handled by PageGenerator classes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from loguru import logger

from erenshor.application.wiki.generators.formatting import (
    format_bard_skill_details,
    format_description,
    safe_str,
    seconds_text,
)
from erenshor.application.wiki.generators.link_lists import format_links, format_visible_links
from erenshor.application.wiki.generators.sections.base import SectionGeneratorBase
from erenshor.domain.value_objects.wiki_filename import picture_file_title
from erenshor.domain.value_objects.wiki_link import ClassLink
from erenshor.shared.game_constants import ticks_to_seconds

if TYPE_CHECKING:
    from erenshor.application.wiki.services.class_display_service import ClassDisplayNameService
    from erenshor.domain.enriched_data.skill import EnrichedSkillData


class SkillSectionGenerator(SectionGeneratorBase):
    """Generator for skill wiki sections.

    Generates {{Ability}} template wikitext for a single skill entity.

    Multi-entity page assembly is handled by PageGenerator classes, not here.
    """

    def __init__(self, class_display: ClassDisplayNameService) -> None:
        """Initialize skill template generator.

        Args:
            class_display: Service for mapping class names to display names
        """
        super().__init__()
        self._class_display = class_display

    def generate_template(self, enriched: EnrichedSkillData, page_title: str) -> str:
        """Generate {{Ability}} template wikitext for a single skill."""
        skill = enriched.skill
        logger.debug(f"Generating template for skill: {skill.skill_name}")

        context = self._build_skill_template_context(enriched, page_title)
        template_wikitext = self.render_template("ability.jinja2", context)
        return self.normalize_wikitext(template_wikitext)

    def _build_skill_template_context(
        self,
        enriched: EnrichedSkillData,
        page_title: str,
    ) -> dict[str, str]:
        """Build context for {{Ability}} template from Skill entity."""
        skill = enriched.skill

        def bool_str(value: int | None) -> str:
            return "True" if value else ""

        display_pairs = [
            (
                self._class_display.get_display_name(class_name),
                class_name,
                level,
            )
            for class_name, level in skill.class_levels.items()
            if level > 0
        ]
        display_pairs.sort(key=lambda x: x[0])
        classes_list = [
            f"{
                ClassLink(
                    page_title=display_name,
                    display_name=display_name,
                    stable_key=f'class:{internal_name.casefold()}',
                )
            } ({level})"
            for display_name, internal_name, level in display_pairs
        ]
        classes = "<br>".join(classes_list)

        # Build equipment requirements description
        equipment_reqs = []
        if skill.require_2h:
            equipment_reqs.append("Two-handed weapon")
        if skill.require_dw:
            equipment_reqs.append("Dual wield")
        if skill.require_bow:
            equipment_reqs.append("Bow")
        if skill.require_shield:
            equipment_reqs.append("Shield")
        if skill.require_behind:
            equipment_reqs.append("Behind target")

        equipment_desc = ", ".join(equipment_reqs) if equipment_reqs else ""

        icon = picture_file_title("icon", skill.image_name)

        # Pre-built links from enriched DTO
        pet_to_summon = str(enriched.spawn_on_use) if enriched.spawn_on_use else ""
        effect_links = (enriched.effect_to_apply, enriched.activated_stance, enriched.cast_on_target)
        effects = format_links(link for link in effect_links if link is not None)

        skill_type = skill.type_of_skill or "Passive"
        cast_time = ""
        if skill.bard_song:
            skill_type = "Bard Song"
        elif skill.type_of_skill and skill.type_of_skill != "Innate":
            cast_time = "Instant"

        cooldown = "" if skill.hum else self._format_cooldown(skill.cooldown)
        damage_type = safe_str(skill.damage_type) if skill_type == "Attack" else ""

        # teaching_items are pre-built ItemLink objects
        source = format_visible_links(enriched.teaching_items)

        display_name = skill.display_name or skill.skill_name or page_title
        # The game shows a stance skill's stance description, not the skill's own text.
        description = enriched.stance_description if skill.stance_to_use_stable_key else skill.skill_desc

        context: dict[str, str] = {
            "title": display_name,
            "stable_key": skill.stable_key,
            "tooltip_template": "SkillTooltip",
            "icon": icon,
            "imagecaption": "",
            "description": format_description(safe_str(description)) if description else "",
            "type": skill_type,
            "line": "",
            "classes": classes,
            "required_level": "",
            "manacost": "",
            "aggro": "",
            "is_taunt": "",
            "casttime": cast_time,
            "cooldown": cooldown,
            "duration": "",
            "duration_in_ticks": "",
            "has_unstable_duration": "",
            "is_instant_effect": "",
            "is_reap_and_renew": "",
            "is_sim_usable": bool_str(skill.sim_players_autolearn),
            "range": safe_str(skill.skill_range, zero_as_blank=True),
            "max_level_target": "",
            "is_self_only": bool_str(skill.affect_player and not skill.affect_target),
            "is_group_effect": bool_str(skill.ae_skill),
            "is_applied_to_caster": bool_str(skill.affect_player),
            "effects": effects,
            "bard_skill_details": format_bard_skill_details(skill),
            "damage_type": damage_type,
            "resist_modifier": "",
            # SkillPower multiplies some attacks and is unused by others, so it is never the damage.
            # UseSkill.DoSkill computes skill damage from level, weapon, or bow (see release-findings).
            "target_damage": "",
            "song_capacity": safe_str(skill.song_capacity),
            # Links to Bard#Song mechanics, whose formulas follow these rules. When one
            # changes, review that section and the song pages that link to it.
            # code-fact: bard.song_order
            # code-fact: bard.charisma_curve
            # code-fact: bard.charisma_at_song_base
            # code-fact: bard.charisma_at_song_commit
            # code-fact: bard.charisma_at_song_commit_ae
            "song_mechanics": "1" if skill.bard_song else "",
            "target_healing": "",
            "caster_healing": "",
            "shield_amount": "",
            "pet_to_summon": pet_to_summon,
            "status_effect": "",
            "add_proc": "",
            "add_proc_chance": "",
            "has_lifetap": "",
            "lifesteal": "",
            "damage_shield": "",
            "percent_mana_restoration": "",
            "bleed_damage_percent": "",
            "special_descriptor": equipment_desc,
            "hp": "",
            "ac": "",
            "mana": "",
            "str": "",
            "dex": "",
            "end": "",
            "agi": "",
            "wis": "",
            "int": "",
            "cha": "",
            "mr": "",
            "er": "",
            "vr": "",
            "pr": "",
            "haste": "",
            "resonance": "",
            "movement_speed": "",
            "atk_roll_modifier": "",
            "xp_bonus": "",
            "is_root": "",
            "is_stun": "",
            "is_charm": "",
            "is_broken_on_damage": "",
            "itemswitheffect": "",  # TODO: populate from enriched.items_with_effect when template supports it
            "source": source,
        }

        return context

    def _format_cooldown(self, cooldown: float | None) -> str:
        """Format a skill cooldown in ticks as seconds.

        The game counts cooldowns down by 60 a second. It multiplies a spell's
        cooldown by 60 first but takes a skill's as it is, so only skills are in ticks.
        """
        if not cooldown:
            return ""
        return seconds_text(ticks_to_seconds(cooldown))
