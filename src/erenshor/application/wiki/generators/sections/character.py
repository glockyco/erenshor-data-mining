"""Character section generator for wiki content.

This module generates MediaWiki {{Character}} template wikitext for individual
characters including NPCs, enemies, vendors, and other in-game entities.

This section generator produces templates for single characters. Multi-entity page
assembly is handled by PageGenerator classes.

Template structure:
- {{Character}} template + category tags
"""

from loguru import logger

from erenshor.application.wiki.generators.formatting import safe_str
from erenshor.application.wiki.generators.link_lists import (
    format_chance,
    format_visible_links,
    group_by_page_and_label,
)
from erenshor.application.wiki.generators.sections.base import SectionGeneratorBase
from erenshor.domain.enriched_data.character import EnrichedCharacterData
from erenshor.domain.entities.character import Character
from erenshor.domain.value_objects.faction import FactionModifier
from erenshor.domain.value_objects.loot import LootDropDisplayInfo
from erenshor.domain.value_objects.npc_level import npc_level_bounds
from erenshor.domain.value_objects.spawn import CharacterSpawnInfo
from erenshor.domain.value_objects.wiki_filename import picture_file_title
from erenshor.domain.value_objects.wiki_link import CharacterLink, FactionLink, StandardLink, ZoneLink
from erenshor.shared.game_constants import WIKITEXT_LINE_SEPARATOR

_TREASURE_HUNT_SPAWN_TYPE = "[[Treasure Hunting|Treasure hunt]]"
_SCALES_WITH_PLAYER_LEVEL = "Scales with the player's level"
# The template that renders the stats of a treasure guardian by player level.
TREASURE_GUARDIAN_STATS_TEMPLATE = "TreasureGuardianStats"


class CharacterSectionGenerator(SectionGeneratorBase):
    """Generator for character wiki sections.

    Generates {{Character}} template wikitext for a SINGLE character entity.
    All name/page resolution uses pre-built link objects and direct entity
    attribute access — no resolver.

    Multi-entity page assembly is handled by PageGenerator classes, not here.
    """

    def __init__(self) -> None:
        super().__init__()

    def generate_template(
        self,
        enriched: EnrichedCharacterData,
        page_title: str,
    ) -> str:
        """Generate template wikitext for a single character."""
        logger.debug(f"Generating template for character: {enriched.character.npc_name}")

        character = enriched.character

        display_name = character.display_name or character.npc_name or ""
        image_name = character.image_name or display_name

        context = {
            "name": display_name,
            "stable_key": character.stable_key,
            "render": picture_file_title("render", image_name, display_name),
            "screenshot": picture_file_title("screenshot", image_name, display_name),
            # The hidden Needs Image category differs for summons and chests.
            "imagekind": "summon" if character.is_summon else "",
            "imagecaption": "",
            "type": self._format_enemy_type(character),
            "faction": self._format_faction(character),
            "faction_change": self._format_faction_modifiers(character.faction_modifiers or []),
            "zones": self._format_zones(enriched.spawn_infos),
            "coordinates": self._format_coordinates(enriched.spawn_infos),
            # Editor-owned landmark description. The export has no source for it.
            "location": "",
            "spawn_chance": self._format_spawn_chance(enriched.spawn_infos, character.encounter_tier),
            "spawn_type": self._format_spawn_type(enriched.spawn_infos),
            "respawn": self._format_respawn(enriched.spawn_infos),
            **self._loot_context(enriched.loot_drops),
            "combat": self._combat_stats(character, enriched.spawn_infos),
            "spells": format_visible_links(enriched.spells),
        }

        template_wikitext = self.render_template("character.jinja2", context)
        if any(info.treasure_role == "guardian" for info in enriched.spawn_infos):
            companion = f"{{{{{TREASURE_GUARDIAN_STATS_TEMPLATE}|stablekey={character.stable_key}}}}}"
            template_wikitext = f"{template_wikitext.rstrip()}\n\n{companion}\n"
        return self.normalize_wikitext(template_wikitext)

    def generate_reward_chest(
        self,
        chest: CharacterLink,
        bosses: tuple[CharacterLink, ...],
        loot_drops: list[LootDropDisplayInfo],
    ) -> str:
        """Show the same chest loot on the pages of the bosses that award it."""
        context = {
            "chest_key": chest.stable_key,
            "chest_link": str(StandardLink(chest.page_title, chest.display_name)),
            "opened_by": " and ".join(str(boss) for boss in bosses),
            **self._loot_context(loot_drops),
        }
        return self.normalize_wikitext(self.render_template("reward_chest.jinja2", context))

    def _format_ac(self, character: Character) -> str:
        """The AC, and for a training dummy with a hand-set AC, when that AC applies.

        An AC that depends on the player's level shows as that many times it.
        A dummy spawns with the AC that its stats give, because Stats.Start
        recalculates the hand-set AC away.
        """
        computed = (
            f"{character.ac_per_player_level} × the player's level"
            if character.ac_per_player_level is not None
            else safe_str(character.effective_ac)
        )
        hand_set = character.test_dummy_hand_set_ac
        if not hand_set:
            return computed
        # code-fact: test_dummy.recording_ac
        # code-fact: test_dummy.reset_ac
        # code-fact: npc.status_effect_recalc.add
        # code-fact: npc.status_effect_recalc.add_caster
        # code-fact: npc.status_effect_recalc.add_duration
        # code-fact: npc.status_effect_recalc.add_no_checks
        # code-fact: npc.status_effect_recalc.remove
        # code-fact: npc.status_effect_expiry
        # code-fact: test_dummy.delete_key_recalc
        return (
            f"{computed}, or {hand_set} in a DPS recording<ref>A training dummy gets {hand_set} AC when a DPS "
            "recording starts and again when it resets afterward. It keeps that AC until a status effect lands "
            "on it or wears off or the player presses Delete. Each of these recalculates its AC as "
            f"{computed}.</ref>"
        )

    def _format_enemy_type(self, character: Character) -> str:
        """Use the character's stored encounter tier for the template type."""
        return "NPC" if character.encounter_tier == "npc" else character.encounter_tier.capitalize()

    def _format_faction(self, character: Character) -> str:
        """Format faction field using pre-built link fields on the character entity."""
        if character.my_world_faction_stable_key:
            # Use pre-populated display/wiki fields from the JOIN in the repository
            display = character.my_world_faction_display_name or character.my_world_faction_stable_key
            wiki = character.my_world_faction_wiki_page_name
            link = FactionLink(
                page_title=wiki,
                display_name=display,
                stable_key=character.my_world_faction_stable_key,
            )
            return str(link)

        if character.my_faction in ("Villager", "GoodHuman", "GoodGuard", "OtherGood", "PreyAnimal"):
            return str(
                FactionLink(
                    page_title="The Followers of Good",
                    display_name="The Followers of Good",
                    stable_key="faction:good",
                )
            )

        if character.my_faction and character.my_faction not in ("Player", "PC", "DEBUG"):
            return str(
                FactionLink(
                    page_title="The Followers of Evil",
                    display_name="The Followers of Evil",
                    stable_key="faction:evil",
                )
            )

        return ""

    def _format_faction_modifiers(self, faction_modifiers: list[FactionModifier]) -> str:
        """Format faction modifiers using pre-built display/wiki fields."""
        nonzero_mods = [m for m in faction_modifiers if m.modifier_value != 0]
        if not nonzero_mods:
            return ""

        entries: list[tuple[str, str]] = []
        for mod in nonzero_mods:
            display = mod.faction_display_name
            wiki = mod.faction_wiki_page_name
            link = FactionLink(
                page_title=wiki,
                display_name=display,
                stable_key=mod.faction_stable_key,
            )
            sign = "+" if mod.modifier_value > 0 else ""
            formatted = f"{sign}{mod.modifier_value} {link}"
            entries.append((display, formatted))

        entries.sort(key=lambda x: x[0])
        return WIKITEXT_LINE_SEPARATOR.join(line for _, line in entries)

    def _format_zones(self, spawn_infos: list[CharacterSpawnInfo]) -> str:
        """Format zone list using pre-built zone_link on each spawn info."""
        if not spawn_infos:
            return ""

        seen: dict[str, ZoneLink] = {}
        for info in spawn_infos:
            key = info.zone_link.display_name
            if key not in seen:
                seen[key] = info.zone_link

        zone_links = sorted(seen.values(), key=lambda lnk: lnk.display_name.lower())
        return WIKITEXT_LINE_SEPARATOR.join(str(link) for link in zone_links)

    def _format_coordinates(self, spawn_infos: list[CharacterSpawnInfo]) -> str:
        """Format coordinates for wiki template.

        Only shown when all spawns resolve to a single unique location.
        """
        unique_coords: set[tuple[float, float, float]] = set()
        ordinary_coords: set[tuple[float, float, float]] = set()
        for info in spawn_infos:
            if info.x is None or info.y is None or info.z is None:
                continue
            coord = (info.x, info.y, info.z)
            unique_coords.add(coord)
            if info.source_script is None:
                ordinary_coords.add(coord)

        if len(unique_coords) == 1:
            x, y, z = next(iter(unique_coords))
            return f"{x:.1f} x {y:.1f} x {z:.1f}"
        if unique_coords and all(info.source_script is not None for info in spawn_infos):
            return WIKITEXT_LINE_SEPARATOR.join(f"{x:.1f} x {y:.1f} x {z:.1f}" for x, y, z in sorted(unique_coords))
        if len(ordinary_coords) != 1:
            return ""

        x, y, z = next(iter(ordinary_coords))
        return f"{x:.1f} x {y:.1f} x {z:.1f}"

    def _format_spawn_chance(self, spawn_infos: list[CharacterSpawnInfo], encounter_tier: str) -> str:
        """Show non-guaranteed chances for named encounters and rare placements."""
        if not spawn_infos or (
            encounter_tier not in ("boss", "elite") and not any(info.is_rare for info in spawn_infos)
        ):
            return ""

        chances_by_zone: dict[str, list[float]] = {}
        for info in spawn_infos:
            if info.spawn_chance is None:
                continue
            zone_display = info.zone_link.display_name
            chances_by_zone.setdefault(zone_display, []).append(info.spawn_chance)

        if not chances_by_zone:
            return ""

        if all(chance == 100.0 for chances in chances_by_zone.values() for chance in chances):
            return ""

        zones_sorted = sorted(chances_by_zone.keys())

        formatted_chances: list[str] = []
        for zone in zones_sorted:
            zone_chances = chances_by_zone[zone]
            min_chance = min(zone_chances)
            max_chance = max(zone_chances)

            if min_chance == max_chance:
                display = f"{round(min_chance)}%"
            else:
                display = f"{round(min_chance)}-{round(max_chance)}%"

            if len(zones_sorted) > 1:
                formatted_chances.append(f"{display} ({zone})")
            else:
                formatted_chances.append(display)

        return WIKITEXT_LINE_SEPARATOR.join(formatted_chances)

    def _format_spawn_type(self, spawn_infos: list[CharacterSpawnInfo]) -> str:
        if spawn_infos and all(info.treasure_role is not None for info in spawn_infos):
            return _TREASURE_HUNT_SPAWN_TYPE
        # A furnishing stands at its spot in the Reliquary's rooms that hold its
        # furniture set. The label scopes the sets to the Reliquary, so it stays
        # true when the character also stands elsewhere.
        furniture = sorted({info.furniture for info in spawn_infos if info.furniture is not None})
        if furniture:
            return "Reliquary furniture: " + ", ".join(str(link) for link in furniture)
        has_dynamic = any(info.source_script is not None for info in spawn_infos)
        has_ordinary = any(info.source_script is None and info.treasure_role is None for info in spawn_infos)
        if has_dynamic and not has_ordinary:
            return "Event spawn"
        return ""

    def _format_respawn(self, spawn_infos: list[CharacterSpawnInfo]) -> str:
        """Format respawn time using zone_link.display_name."""
        spawn_infos = [s for s in spawn_infos if s.base_respawn is not None]

        if not spawn_infos:
            return ""

        respawns_by_zone: dict[str, list[int]] = {}
        resets_by_zone: dict[str, bool] = {}
        for spawn in spawn_infos:
            zone_display = spawn.zone_link.display_name
            base_respawn = spawn.base_respawn or 0.0
            minutes = round(base_respawn / 60.0)
            respawns_by_zone.setdefault(zone_display, []).append(minutes)
            resets_by_zone[zone_display] = resets_by_zone.get(zone_display, True) and spawn.resets_on_zone_entry

        zones_sorted = sorted(respawns_by_zone.keys())

        # Each entry: the zone, its time, and whether the time already names the zone.
        respawn_strs: list[tuple[str, str, bool]] = []
        for zone in zones_sorted:
            if resets_by_zone[zone]:
                respawn_strs.append((zone, f"A few seconds after you enter {zone}", True))
                continue
            zone_minutes = respawns_by_zone[zone]
            min_minutes = min(zone_minutes)
            max_minutes = max(zone_minutes)

            if min_minutes == max_minutes:
                time_str = self._minutes_to_duration(min_minutes)
            else:
                time_str = f"{min_minutes}-{max_minutes} minutes"

            respawn_strs.append((zone, time_str, False))

        if len(respawn_strs) == 1:
            return respawn_strs[0][1]

        unique_times = {time_str for _, time_str, _ in respawn_strs}
        if len(unique_times) == 1:
            return respawn_strs[0][1]

        formatted = [time_str if named else f"{time_str} ({zone})" for zone, time_str, named in respawn_strs]
        return WIKITEXT_LINE_SEPARATOR.join(formatted)

    def _minutes_to_duration(self, minutes: int) -> str:
        if minutes <= 0:
            return ""
        if minutes == 1:
            return "1 minute"
        return f"{minutes} minutes"

    def _loot_context(self, loot_drops: list[LootDropDisplayInfo]) -> dict[str, str]:
        return {
            "guaranteed_drops": "",
            "guaranteed_rolls": "",
            "drop_rates": self._format_loot_drops(loot_drops),
        }

    def _format_loot_drops(self, loot_drops: list[LootDropDisplayInfo]) -> str:
        """Format a character's public item drop rates.

        Items that share a page and a label, such as variants of one item, form
        one entry with their chance, or with the lowest and highest chance when
        the chances differ. Entries are sorted by highest chance, then by name.
        """
        drops = [drop for drop in loot_drops if drop.item_link.page_title is not None]
        drops.sort(key=lambda drop: (-drop.drop_probability, drop.item_link.display_name.lower(), str(drop.item_link)))

        rates: list[str] = []
        for group in group_by_page_and_label(drops, lambda drop: drop.item_link):
            item_link = group[0].item_link
            entry = f"{item_link} ({format_chance([drop.drop_probability for drop in group], decimals=1)})"
            if any(drop.item_unique for drop in group):
                entry += (
                    f"<ref>If the player is already holding {item_link} in their "
                    f"inventory, another will not drop.</ref>"
                )
            rates.append(entry)

        return WIKITEXT_LINE_SEPARATOR.join(rates)

    def _calculate_level_mod_range(
        self,
        spawn_infos: list[CharacterSpawnInfo],
    ) -> tuple[int, int]:
        if not spawn_infos:
            return (0, 0)
        level_mods = [info.level_mod for info in spawn_infos]
        return (min(level_mods), max(level_mods))

    def _combat_stats(self, character: Character, spawn_infos: list[CharacterSpawnInfo]) -> dict[str, str]:
        # Chests are not combatants. In particular, treasure chests cannot take damage.
        # code-fact: treasure.chest_immune.damage
        # code-fact: treasure.chest_immune.magic
        # code-fact: treasure.chest_immune.bleed
        if character.encounter_tier == "chest":
            return {}

        level_mod_min, level_mod_max = self._calculate_level_mod_range(spawn_infos)
        base_level = character.level or 0
        low_level = base_level + level_mod_min
        high_level = base_level + level_mod_max
        level_min, _ = npc_level_bounds(low_level, bool(character.group_encounter))
        _, level_max = npc_level_bounds(high_level, bool(character.group_encounter))

        def _format_resistance(min_val: int | None, max_val: int | None) -> str:
            if min_val is None or max_val is None:
                return ""
            return f"{min_val}-{max_val}" if min_val != max_val else str(min_val)

        return {
            "level": _SCALES_WITH_PLAYER_LEVEL if character.level_scales_with_player else safe_str(character.level),
            "level_mod_min": str(level_mod_min),
            "level_mod_max": str(level_mod_max),
            "variance_min": str(level_min - low_level),
            "variance_max": str(level_max - high_level),
            "xp_multiplier": str(character.boss_xp_multiplier or 1.0),
            "health": safe_str(character.effective_hp),
            "mana": safe_str(character.base_mana),
            "ac": self._format_ac(character),
            "strength": safe_str(character.base_str),
            "endurance": safe_str(character.base_end),
            "dexterity": safe_str(character.base_dex),
            "agility": safe_str(character.base_agi),
            "intelligence": safe_str(character.base_int),
            "wisdom": safe_str(character.base_wis),
            "charisma": safe_str(character.base_cha),
            "magic": _format_resistance(character.effective_min_mr, character.effective_max_mr),
            "poison": _format_resistance(character.effective_min_pr, character.effective_max_pr),
            "elemental": _format_resistance(character.effective_min_er, character.effective_max_er),
            "void": _format_resistance(character.effective_min_vr, character.effective_max_vr),
        }
