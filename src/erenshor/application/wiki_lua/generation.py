"""Application service for local wiki Lua data module generation."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from erenshor.application.wiki_lua.build import BuildDataRepository, write_build_module
from erenshor.application.wiki_lua.class_abilities import ClassAbilityRepository, write_class_abilities_module
from erenshor.application.wiki_lua.dialogs import CharacterDialogRepository, write_dialogs_module
from erenshor.application.wiki_lua.entity_lifecycle import write_entity_lifecycle_module
from erenshor.application.wiki_lua.explorer import ExplorerRepository, write_explorer_module
from erenshor.application.wiki_lua.game_board import GameBoardRepository, write_game_board_module
from erenshor.application.wiki_lua.items_v2 import CompleteItemDataRepository, write_item_dataset_modules
from erenshor.application.wiki_lua.link_catalog import (
    CharacterDataRepository as LinkCatalogCharacterRepository,
)
from erenshor.application.wiki_lua.link_catalog import (
    ClassDisplayNameService,
    FactionDataRepository,
    build_link_catalog_entries,
    build_map_selections,
    write_links_module,
    write_page_keys_module,
)
from erenshor.application.wiki_lua.link_catalog import (
    ItemDataRepository as LinkCatalogItemDataRepository,
)
from erenshor.application.wiki_lua.link_catalog import (
    QuestDataRepository as LinkCatalogQuestRepository,
)
from erenshor.application.wiki_lua.link_catalog import (
    ZoneDataRepository as LinkCatalogZoneRepository,
)
from erenshor.application.wiki_lua.prerequisites import PrerequisiteRepository, write_prerequisites_modules
from erenshor.application.wiki_lua.progression import ProgressionDataRepository, write_progression_module
from erenshor.application.wiki_lua.quests import QuestPanelRepository, write_quests_module
from erenshor.application.wiki_lua.schema import DATASETS, write_schema_module
from erenshor.application.wiki_lua.skills import (
    SkillDataRepository as SkillModuleRepository,
)
from erenshor.application.wiki_lua.skills import (
    SkillRelationshipItemRepository,
    write_skills_module,
)
from erenshor.application.wiki_lua.spawns import SpawnPlacementRepository, write_spawn_modules
from erenshor.application.wiki_lua.spells import (
    SpellDataRepository,
    SpellRelationshipCharacterRepository,
    SpellRelationshipItemRepository,
    write_spells_module,
)
from erenshor.application.wiki_lua.stance_relations import StanceActivationRepository, write_stance_relations_module
from erenshor.application.wiki_lua.stances import StanceDataRepository, write_stances_module
from erenshor.application.wiki_lua.treasure import TreasureDataRepository, write_treasure_guardians_module
from erenshor.application.wiki_lua.validation import validate_lua_modules
from erenshor.application.wiki_lua.vendor_stock import VendorStockRepository, write_vendor_stock_module
from erenshor.application.wiki_lua.world_drops import write_world_drops_module
from erenshor.application.wiki_lua.zone_rosters import ZoneRosterRepository, write_zone_rosters_module
from erenshor.application.wiki_lua.zones import write_zones_module

if TYPE_CHECKING:
    from erenshor.domain.value_objects.progression import ProgressionQuestItem
    from erenshor.infrastructure.content_lifecycle import ContentLifecycle
    from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository


class WikiItemRepository(
    LinkCatalogItemDataRepository,
    CompleteItemDataRepository,
    Protocol,
):
    """Item repository contract needed by full Lua data generation."""


class WikiCharacterRepository(
    LinkCatalogCharacterRepository,
    CharacterDialogRepository,
    VendorStockRepository,
    ZoneRosterRepository,
    SpawnPlacementRepository,
    GameBoardRepository,
    Protocol,
):
    """Character metadata and exact copy relationships needed by generated wiki data."""

    def get_character_data_catalog(self) -> dict[str, dict[str, object]]: ...


class WikiQuestRepository(LinkCatalogQuestRepository, QuestPanelRepository, Protocol):
    """Quest repository contract for links and quest panels."""


class WikiZoneRepository(LinkCatalogZoneRepository, ExplorerRepository, Protocol):
    """Zone metadata, hostile populations and conditional exits needed by generated wiki data."""


class WikiSpellItemRepository(
    WikiItemRepository,
    SpellRelationshipItemRepository,
    SkillRelationshipItemRepository,
    Protocol,
):
    """Item repository contract needed by spell and skill Lua data generation."""


class WikiSpellCharacterRepository(WikiCharacterRepository, SpellRelationshipCharacterRepository, Protocol):
    """Character repository contract needed by spell Lua data generation."""


@dataclass(frozen=True)
class LuaDataModuleGenerationResult:
    """Generated Lua modules and offline provenance sidecars."""

    written_paths: list[Path]
    manifest_paths: tuple[Path, ...] = ()


class SkillGenerationRepository(SkillModuleRepository, StanceActivationRepository, Protocol):
    """Skill repository methods needed by all generated Lua data modules."""


LuaValidator = Callable[[Sequence[Path]], None]


class WikiSpellRepository(SpellDataRepository, ClassAbilityRepository, Protocol):
    """Spell repository contract including class learning relationships."""


class WikiProgressionRepository(ProgressionDataRepository, PrerequisiteRepository, Protocol):
    """The progression graph, the prerequisites derived from it, and the items that quests need."""

    def quest_items(self) -> tuple[ProgressionQuestItem, ...]: ...


class WikiFactionRepository(FactionDataRepository, Protocol):
    """Faction repository contract needed for semantic link catalog generation."""


_DATA_SUBDIR = ("Erenshor", "Data")
# The directories of the datasets that split into parts by size (design D19 of adopt-data-backed-wiki).
SPLIT_DATASETS = frozenset(dataset.title for dataset in DATASETS)

# Top-level data modules generation always writes, in deploy/validation order.
# Entity shards are discovered during generation rather than included in the dry-run plan.
TOP_LEVEL_DATA_MODULES: tuple[str, ...] = (
    "ItemLists.lua",
    "ItemProvenanceV2.lua",
    "ItemsV2.lua",
    "Places.lua",
    "Links.lua",
    "Schema.lua",
    "PageKeys.lua",
    "Spells.lua",
    "Skills.lua",
    "Stances.lua",
    "StanceRelations.lua",
    "EntityLifecycle.lua",
    "Build.lua",
    "TreasureGuardians.lua",
    "VendorStock.lua",
    "WorldDrops.lua",
    "ZoneRosters.lua",
    "ClassAbilities.lua",
    "Quests.lua",
    "Dialogs.lua",
    "Progression.lua",
    "Prerequisites.lua",
    "Spawns.lua",
    "GameBoard.lua",
    "ExplorerIndex.lua",
    "Zones.lua",
)


def _data_dir(output_root: Path) -> Path:
    return output_root.joinpath(*_DATA_SUBDIR)


def planned_top_level_module_paths(output_root: Path) -> list[Path]:
    """Return the always-written top-level data module paths for an output root.

    This is the single source of truth shared by ``generate-lua`` dry-run output
    and generation, so the reported plan cannot drift from what is written.
    """
    data_dir = _data_dir(output_root)
    return [data_dir / name for name in TOP_LEVEL_DATA_MODULES]


def dataset_part_dirs(output_root: Path) -> list[Path]:
    """Return the directories that hold the parts of the split datasets."""
    return [_data_dir(output_root) / title for title in sorted(SPLIT_DATASETS)]


def _remove_stale_data_modules(output_root: Path, written_paths: list[Path]) -> None:
    """Delete previously generated data modules no longer produced by this run.

    Generation is the sole owner of ``Erenshor/Data``: a renamed shard scheme or a
    removed module must not leave orphan pages that later get deployed.
    """
    data_dir = _data_dir(output_root)
    if not data_dir.exists():
        return
    kept = {path.resolve() for path in written_paths}
    for path in data_dir.rglob("*.lua"):
        if path.is_file() and path.resolve() not in kept:
            path.unlink()
    for path in sorted(data_dir.rglob("*"), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def generate_lua_data_modules(
    *,
    build_repo: BuildDataRepository,
    item_repo: WikiSpellItemRepository,
    character_repo: WikiSpellCharacterRepository,
    spell_repo: WikiSpellRepository,
    skill_repo: SkillGenerationRepository,
    stance_repo: StanceDataRepository,
    quest_repo: WikiQuestRepository,
    zone_repo: WikiZoneRepository,
    public_view: ItemPublicViewRepository,
    treasure_repo: TreasureDataRepository,
    progression_repo: WikiProgressionRepository,
    output_root: Path,
    faction_repo: WikiFactionRepository,
    class_display: ClassDisplayNameService,
    max_page_bytes: int,
    max_part_bytes: int,
    lifecycle: ContentLifecycle,
    map_scenes: Collection[str],
    validate: LuaValidator = validate_lua_modules,
) -> LuaDataModuleGenerationResult:
    """Generate Lua modules after checking that every page fits the wiki limit.

    ``map_scenes`` are the scenes on the interactive map, which decide the map links of the catalog.
    """
    items = item_repo.get_items_for_wiki_generation()
    class_display_names = {
        internal_name: class_display.get_display_name(internal_name)
        for internal_name in class_display.get_all_internal_names()
    }
    link_entries = build_link_catalog_entries(
        items=item_repo.get_items_for_link_catalog(),
        characters=character_repo.get_characters_for_wiki_generation(),
        quests=quest_repo.get_quests_for_wiki_generation(),
        zones=zone_repo.get_all_zones(),
        spells=spell_repo.get_spells_for_wiki_generation(),
        skills=skill_repo.get_skills_for_wiki_generation(),
        stances=stance_repo.get_all(),
        factions=faction_repo.get_factions_for_wiki_generation(),
        class_display=class_display,
        map_selections=build_map_selections(character_repo, public_view, map_scenes),
    )
    known_keys = frozenset(entry.key for entry in link_entries)
    copies = character_repo.get_wiki_character_copies()
    # Module:Erenshor/Link resolves a copy to the copy its page shows, so a copy's key is a named key too.
    linked_keys = known_keys | {copy for copy, shown in copies.items() if shown in known_keys}
    character_catalog = character_repo.get_character_data_catalog() | {
        entry.key: entry.primitive() for entry in link_entries
    }
    with tempfile.TemporaryDirectory(prefix="erenshor-wiki-lua-") as temporary:
        staging_root = Path(temporary)
        staged_paths = [
            *write_item_dataset_modules(
                item_repo,
                public_view,
                staging_root,
                native_catalog=character_catalog,
                known_keys=linked_keys,
                quest_items=progression_repo.quest_items(),
                node_names={node.stable_key: node.name for node in progression_repo.get_nodes()},
                class_display_names=class_display_names,
                lifecycle=lifecycle,
                part_budget=max_part_bytes,
            ),
            write_links_module(link_entries, staging_root, copies=copies),
            write_schema_module(staging_root),
            write_page_keys_module(link_entries, staging_root),
            write_spells_module(
                spell_repo,
                staging_root,
                item_repo,
                character_repo,
                class_display_names=class_display_names,
            ),
            write_skills_module(skill_repo, staging_root, item_repo),
            write_stances_module(stance_repo, staging_root),
            write_stance_relations_module(stance_repo, skill_repo, staging_root),
            write_entity_lifecycle_module(lifecycle, staging_root),
            write_build_module(build_repo, staging_root),
            write_treasure_guardians_module(treasure_repo, staging_root),
            write_vendor_stock_module(character_repo, items, public_view, known_keys, staging_root),
            write_world_drops_module(public_view, known_keys, staging_root),
            write_zone_rosters_module(character_repo, known_keys, staging_root, quest_catalog=character_catalog),
            write_class_abilities_module(spell_repo, public_view, known_keys, staging_root),
            write_quests_module(quest_repo, known_keys, staging_root, native_catalog=character_catalog),
            write_dialogs_module(character_repo, known_keys, staging_root, native_catalog=character_catalog),
            write_progression_module(
                progression_repo,
                known_keys,
                staging_root,
                native_catalog=character_catalog,
                max_page_bytes=max_page_bytes,
            ),
            *write_prerequisites_modules(progression_repo, known_keys, staging_root, part_budget=max_part_bytes),
            *write_spawn_modules(character_repo, known_keys, staging_root, part_budget=max_part_bytes),
            write_game_board_module(
                character_repo,
                public_view,
                known_keys,
                staging_root,
                reference_catalog=character_catalog,
            ),
            write_explorer_module(zone_repo, staging_root),
            write_zones_module(zone_repo, known_keys, staging_root, native_catalog=character_catalog),
        ]
        validate(staged_paths)
        for path in staged_paths:
            size = path.stat().st_size
            page_budget = max_part_bytes if path.parent.name in SPLIT_DATASETS else max_page_bytes
            if size > page_budget:
                title = "Module:" + path.relative_to(staging_root).with_suffix("").as_posix()
                raise ValueError(f"{title} is {size} bytes. Limit: {page_budget} bytes.")
        written_paths = []
        for path in staged_paths:
            output_path = output_root / path.relative_to(staging_root)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, output_path)
            written_paths.append(output_path)
        manifest_paths = []
        for path in sorted(staging_root.glob("*-provenance.json")):
            output_path = output_root / path.name
            shutil.copyfile(path, output_path)
            manifest_paths.append(output_path)
    _remove_stale_data_modules(output_root, written_paths)

    return LuaDataModuleGenerationResult(written_paths=written_paths, manifest_paths=tuple(manifest_paths))
