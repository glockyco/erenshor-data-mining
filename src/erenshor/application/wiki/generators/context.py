"""Generator context for sharing dependencies across wiki generators.

This module defines GeneratorContext, which provides all generators with
access to repositories and storage without passing them individually.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from erenshor.application.wiki.generators.pages.zones import load_map_keys
from erenshor.application.wiki_lua.link_catalog import build_link_catalog_entries, build_map_selections

if TYPE_CHECKING:
    from erenshor.application.wiki.services.class_display_service import ClassDisplayNameService
    from erenshor.application.wiki.services.storage import WikiStorage
    from erenshor.application.wiki_lua.link_catalog import LinkCatalogEntry
    from erenshor.infrastructure.database.repositories.characters import CharacterRepository
    from erenshor.infrastructure.database.repositories.factions import FactionRepository
    from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository
    from erenshor.infrastructure.database.repositories.items import ItemRepository
    from erenshor.infrastructure.database.repositories.quests import QuestRepository
    from erenshor.infrastructure.database.repositories.skills import SkillRepository
    from erenshor.infrastructure.database.repositories.spawn_points import SpawnPointRepository
    from erenshor.infrastructure.database.repositories.spells import SpellRepository
    from erenshor.infrastructure.database.repositories.stances import StanceRepository
    from erenshor.infrastructure.database.repositories.zones import ZoneRepository


@dataclass
class GeneratorContext:
    """Shared context for all wiki generators.

    Provides access to all repositories and storage needed for wiki page generation.
    Link resolution happens in repositories, without a registry resolver.

    Attributes:
        item_repo: Repository for item entities
        item_public_view: Public item sources, uses, places and lifecycle
        character_repo: Repository for character entities
        spell_repo: Repository for spell entities
        skill_repo: Repository for skill entities
        stance_repo: Repository for stance entities
        faction_repo: Repository for faction data
        spawn_repo: Repository for spawn point data
        quest_repo: Repository for quest data
        zone_repo: Repository for zone entities and connections
        storage: Wiki storage for reading fetched pages
        class_display: Service for mapping class names to display names
        maps_base_url: Base URL for the interactive map website
        zone_positions_path: Selected variant's maps zone-positions.json path
    """

    item_repo: ItemRepository
    item_public_view: ItemPublicViewRepository
    character_repo: CharacterRepository
    spell_repo: SpellRepository
    skill_repo: SkillRepository
    stance_repo: StanceRepository
    faction_repo: FactionRepository
    spawn_repo: SpawnPointRepository
    quest_repo: QuestRepository
    zone_repo: ZoneRepository
    storage: WikiStorage
    class_display: ClassDisplayNameService
    maps_base_url: str
    zone_positions_path: Path

    def link_catalog_entries(self) -> tuple[LinkCatalogEntry, ...]:
        """Build the semantic link catalog that ``Module:Erenshor/Data/Links`` publishes."""
        return build_link_catalog_entries(
            items=self.item_repo.get_items_for_link_catalog(),
            characters=self.character_repo.get_characters_for_wiki_generation(),
            quests=self.quest_repo.get_quests_for_wiki_generation(),
            zones=self.zone_repo.get_all_zones(),
            spells=self.spell_repo.get_spells_for_wiki_generation(),
            skills=self.skill_repo.get_skills_for_wiki_generation(),
            stances=self.stance_repo.get_all(),
            factions=self.faction_repo.get_factions_for_wiki_generation(),
            class_display=self.class_display,
            map_selections=build_map_selections(
                self.character_repo, self.item_public_view, load_map_keys(self.zone_positions_path)
            ),
        )
