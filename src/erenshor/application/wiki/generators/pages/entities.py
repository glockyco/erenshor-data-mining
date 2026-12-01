"""Entity page generator.

Generates wiki pages for all game entities (items, characters, spells, skills, stances).
Handles multi-entity pages where multiple entities share the same wiki_page_name.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import cached_property
from itertools import chain
from typing import TYPE_CHECKING

from loguru import logger

from erenshor.application.wiki.generators.base import GeneratedPage, PageGenerator, PageMetadata
from erenshor.application.wiki.generators.sections.categories import CategoryGenerator
from erenshor.application.wiki.generators.sections.character import CharacterSectionGenerator
from erenshor.application.wiki.generators.sections.item import ItemSectionGenerator
from erenshor.application.wiki.generators.sections.skill import SkillSectionGenerator
from erenshor.application.wiki.generators.sections.spell import SpellSectionGenerator
from erenshor.application.wiki.generators.sections.stance import StanceSectionGenerator
from erenshor.domain.enriched_data.character import EnrichedCharacterData
from erenshor.domain.enriched_data.item import EnrichedItemData
from erenshor.domain.enriched_data.skill import EnrichedSkillData
from erenshor.domain.enriched_data.spell import EnrichedSpellData
from erenshor.domain.enriched_data.stance import EnrichedStanceData
from erenshor.domain.entities import Character, Item, Skill, Spell, Stance
from erenshor.domain.value_objects.proc_info import ProcInfo
from erenshor.domain.value_objects.source_info import SourceInfo
from erenshor.domain.value_objects.wiki_link import (
    AbilityLink,
    CharacterLink,
    ClassLink,
    ItemLink,
    QuestLink,
    StandardLink,
    WikiLink,
    ZoneLink,
)

if TYPE_CHECKING:
    from erenshor.application.wiki.generators.context import GeneratorContext
    from erenshor.domain.value_objects.item_public_view import PublicSource, PublicUse

AnyEnriched = EnrichedItemData | EnrichedCharacterData | EnrichedSpellData | EnrichedSkillData | EnrichedStanceData


class EntityPageGenerator(PageGenerator):
    """Generates wiki pages for all game entities.

    Groups entities by wiki_page_name and generates one page per unique title.
    Each page contains templates for ALL entities sharing that wiki_page_name.
    Data is assembled inline from direct repository calls — no enricher classes.
    """

    def __init__(self, context: GeneratorContext) -> None:
        self.item_generator = ItemSectionGenerator(class_display=context.class_display)
        self.character_generator = CharacterSectionGenerator()
        self.spell_generator = SpellSectionGenerator(context.class_display)
        self.skill_generator = SkillSectionGenerator(context.class_display)
        self.stance_generator = StanceSectionGenerator()
        self.category_generator = CategoryGenerator()
        super().__init__(context)

        self._cached_entities: list[Item | Character | Spell | Skill | Stance] | None = None
        self.item_provenance_manifest: dict[str, object] = {}
        self._reward_chest_boxes: dict[str, str] = {}

    def _load_entities(self) -> list[Item | Character | Spell | Skill | Stance]:
        if self._cached_entities is not None:
            return self._cached_entities

        all_entities: list[Item | Character | Spell | Skill | Stance] = []
        all_entities.extend(self.context.item_repo.get_items_for_wiki_generation())
        all_entities.extend(self.context.character_repo.get_characters_for_wiki_generation())
        all_entities.extend(self.context.spell_repo.get_spells_for_wiki_generation())
        all_entities.extend(self.context.skill_repo.get_skills_for_wiki_generation())
        all_entities.extend(self.context.stance_repo.get_all())

        self._cached_entities = all_entities
        return all_entities

    def get_pages_to_fetch(self) -> list[str]:
        all_entities = self._load_entities()

        page_titles = list({entity.wiki_page_name for entity in all_entities if entity.wiki_page_name is not None})

        items_count = sum(1 for e in all_entities if isinstance(e, Item))
        characters_count = sum(1 for e in all_entities if isinstance(e, Character))
        spells_count = sum(1 for e in all_entities if isinstance(e, Spell))
        skills_count = sum(1 for e in all_entities if isinstance(e, Skill))
        stances_count = sum(1 for e in all_entities if isinstance(e, Stance))

        logger.info(
            f"EntityPageGenerator: {len(page_titles)} unique pages from {len(all_entities)} entities "
            f"(items={items_count}, characters={characters_count}, spells={spells_count}, "
            f"skills={skills_count}, stances={stances_count})"
        )

        return page_titles

    def generate_pages(self, *, page_titles: frozenset[str] | None = None) -> Iterator[GeneratedPage]:
        all_entities = self._load_entities()

        # Group entities by wiki_page_name (all entities in clean DB have one)
        page_groups: dict[str, list[Item | Character | Spell | Skill | Stance]] = {}
        for entity in all_entities:
            page_title = entity.wiki_page_name
            if page_title is None:
                logger.debug(f"Skipping entity with no wiki_page_name: {entity.stable_key}")
                continue
            if page_titles is not None and page_title not in page_titles:
                continue
            if page_title not in page_groups:
                page_groups[page_title] = []
            page_groups[page_title].append(entity)

        logger.info(f"Generating {len(page_groups)} pages from {len(all_entities)} entities")

        for page_title, entities in page_groups.items():
            entities.sort(key=self._entity_sort_key)

            # Assemble enriched data inline for each entity
            enriched_entities: list[AnyEnriched] = []
            for entity in entities:
                if isinstance(entity, Item):
                    enriched_entities.append(self._assemble_item(entity))
                elif isinstance(entity, Character):
                    enriched_entities.append(self._assemble_character(entity))
                elif isinstance(entity, Spell):
                    enriched_entities.append(self._assemble_spell(entity))
                elif isinstance(entity, Skill):
                    enriched_entities.append(self._assemble_skill(entity))
                elif isinstance(entity, Stance):
                    enriched_entities.append(self._assemble_stance(entity))
                else:
                    logger.warning(f"Unknown entity type: {type(entity)}")

            # Generate templates for each enriched entity
            templates = []
            for enriched in enriched_entities:
                if isinstance(enriched, EnrichedItemData):
                    template = self.item_generator.generate_template(enriched, page_title)
                elif isinstance(enriched, EnrichedCharacterData):
                    template = self.character_generator.generate_template(enriched, page_title)
                elif isinstance(enriched, EnrichedSpellData):
                    template = self.spell_generator.generate_template(enriched, page_title)
                elif isinstance(enriched, EnrichedSkillData):
                    template = self.skill_generator.generate_template(enriched, page_title)
                elif isinstance(enriched, EnrichedStanceData):
                    template = self.stance_generator.generate_template(enriched, page_title)
                else:
                    continue
                templates.append(template)

            entity_content = (
                "\n\n----\n\n".join(templates) if len(templates) > 1 else (templates[0] if templates else "")
            )
            boss_keys = {
                entity.stable_key
                for entity in entities
                if isinstance(entity, Character) and entity.encounter_tier == "boss"
            }
            if boss_keys:
                entity_content = "\n\n".join((entity_content, *self._reward_boxes_for(boss_keys)))

            all_categories: list[str] = []
            for enriched in enriched_entities:
                all_categories.extend(self.category_generator.generate_categories(enriched))
            categories = list(dict.fromkeys(all_categories))
            category_wikitext = self.category_generator.format_category_tags(categories)

            full_content = f"{entity_content}\n\n{category_wikitext}".strip()

            stable_keys = [entity.stable_key for entity in entities]

            yield GeneratedPage(
                title=page_title,
                content=full_content,
                metadata=PageMetadata(
                    summary="Update entity data from game export",
                    minor=False,
                ),
                stable_keys=stable_keys,
            )

        logger.info(f"EntityPageGenerator: Generated {len(page_groups)} pages")

    def _entity_sort_key(self, entity: Item | Character | Spell | Skill | Stance) -> tuple[int, str, int, str]:
        """Sort key for ordering entities within a multi-entity page.

        Spells with class restrictions sort before those without (the
        player-castable version is the "primary" spell). Characters sort
        by zone then level descending. All ties break on stable_key.
        """
        if isinstance(entity, Spell):
            has_classes = 0 if self.context.spell_repo.get_spell_classes(entity.stable_key) else 1
            return (has_classes, "", 0, entity.stable_key)
        if isinstance(entity, Character):
            zone = entity.scene or ""
            level = -(entity.level or 0)
            return (0, zone, level, entity.stable_key)
        return (0, "", 0, entity.stable_key)

    # -------------------------------------------------------------------------
    # Inline assembly — replaces enricher classes
    # -------------------------------------------------------------------------

    def _assemble_character(self, character: Character) -> EnrichedCharacterData:
        spawn_infos = self.context.spawn_repo.get_spawn_info_for_character(character.stable_key)
        loot_drops = self.context.character_repo.get_character_loot_drops(character.stable_key)
        spells = self.context.spell_repo.get_spells_used_by_character(character.stable_key)
        return EnrichedCharacterData(
            character=character,
            spawn_infos=spawn_infos,
            loot_drops=loot_drops,
            spells=spells,
        )

    @cached_property
    def _reward_chests(self) -> dict[CharacterLink, tuple[CharacterLink, ...]]:
        return self.context.character_repo.get_reward_chests()

    def _reward_boxes_for(self, boss_keys: set[str]) -> Iterator[str]:
        for chest, bosses in self._reward_chests.items():
            chest_key = chest.stable_key
            if chest_key is None or not any(boss.stable_key in boss_keys for boss in bosses):
                continue
            if chest_key not in self._reward_chest_boxes:
                loot_drops = self.context.character_repo.get_character_loot_drops(chest_key)
                self._reward_chest_boxes[chest_key] = self.character_generator.generate_reward_chest(
                    chest, bosses, loot_drops
                )
            yield self._reward_chest_boxes[chest_key]

    def _assemble_item(self, item: Item) -> EnrichedItemData:
        stats = self.context.item_repo.get_item_stats(item.stable_key)
        classes = self.context.item_repo.get_item_classes(item.stable_key)
        proc = self._extract_proc(item)
        sources = self._assemble_source_info(item)

        aura_spell = None
        if item.aura_stable_key:
            aura_spell = self.context.spell_repo.get_spell_by_stable_key(item.aura_stable_key)

        taught_spell = None
        if item.teach_spell_stable_key:
            taught_spell = self.context.spell_repo.get_spell_by_stable_key(item.teach_spell_stable_key)

        taught_skill = None
        if item.teach_skill_stable_key:
            taught_skill = self.context.skill_repo.get_skill_by_stable_key(item.teach_skill_stable_key)
        taught_stance = (
            self.context.stance_repo.get_by_stable_key(taught_skill.stance_to_use_stable_key)
            if taught_skill and taught_skill.stance_to_use_stable_key
            else None
        )

        return EnrichedItemData(
            item=item,
            stats=stats,
            classes=classes,
            proc=proc,
            sources=sources,
            aura_spell=aura_spell,
            taught_spell=taught_spell,
            taught_skill=taught_skill,
            renders=self.context.item_repo.get_item_renders(item.stable_key),
            book_pages=self.context.item_repo.get_book_pages(item.book_title) if item.book_title else (),
            taught_stance=taught_stance,
            ingredient_names=self.context.item_repo.get_template_ingredient_names(item.template_ingredient_ids)
            if item.template_ingredient_ids
            else (),
        )

    def _extract_proc(self, item: Item) -> ProcInfo | None:
        """Extract proc information from item fields, returning a ProcInfo with pre-built link."""
        is_weapon_slot = item.required_slot in ("Primary", "Secondary", "PrimaryOrSecondary")

        def _make_proc(stable_key: str, chance: str, style: str) -> ProcInfo | None:
            spell = self.context.spell_repo.get_spell_by_stable_key(stable_key)
            if spell is None:
                return None
            proc_link = AbilityLink(
                page_title=spell.wiki_page_name,
                display_name=spell.display_name or spell.spell_name or "",
                image_name=spell.image_name,
                stable_key=spell.stable_key,
            )
            return ProcInfo(
                proc_link=proc_link,
                description=spell.spell_desc or "",
                proc_chance=chance,
                proc_style=style,
                spell=spell,
            )

        if item.weapon_proc_on_hit_stable_key and (item.weapon_proc_chance or 0) > 0:
            # code-fact: iteminfo.proc_trigger_attack
            # code-fact: iteminfo.proc_trigger_bash
            # code-fact: iteminfo.proc_trigger_cast
            # ItemInfoWindow.DisplayItem labels a weapon proc CAST on a bracer,
            # BASH on a shield, and ATTACK on any other weapon. It shows no
            # label in any other slot, so such an item needs a review.
            if item.required_slot == "Bracer":
                style = "Cast"
            elif item.shield:
                style = "Bash"
            elif is_weapon_slot:
                style = "Attack"
            else:
                raise ValueError(
                    f"{item.stable_key}: the item window shows no trigger for a weapon proc "
                    f"in slot {item.required_slot}"
                )
            chance = str(int(item.weapon_proc_chance)) if item.weapon_proc_chance is not None else "0"
            return _make_proc(item.weapon_proc_on_hit_stable_key, chance, style)

        if item.wand_effect_stable_key and (item.wand_proc_chance or 0) > 0:
            chance = str(int(item.wand_proc_chance)) if item.wand_proc_chance is not None else "0"
            return _make_proc(item.wand_effect_stable_key, chance, "Attack")

        if item.bow_effect_stable_key and (item.bow_proc_chance or 0) > 0:
            chance = str(int(item.bow_proc_chance)) if item.bow_proc_chance is not None else "0"
            return _make_proc(item.bow_effect_stable_key, chance, "Attack")

        if item.item_effect_on_click_stable_key:
            proc = _make_proc(item.item_effect_on_click_stable_key, "", "Activatable")
            worn = _make_proc(item.worn_effect_stable_key, "", "Worn") if item.worn_effect_stable_key else None
            if proc is not None and worn is not None:
                proc.worn_link = worn.proc_link
            return proc

        if item.worn_effect_stable_key:
            return _make_proc(item.worn_effect_stable_key, "", "Worn")

        return None

    def _assemble_source_info(self, item: Item) -> SourceInfo:
        """Resolve presentation links without selecting acquisition facts again."""
        repo = self.context.item_public_view
        disposition = repo.status(item.stable_key)
        if disposition is None:
            raise ValueError(f"Public item status is missing: {item.stable_key}")
        acquisitions = repo.sources_for_item(item.stable_key)
        uses = repo.uses_for_item(item.stable_key)
        if not hasattr(self, "_item_source_links"):
            link_types = {
                "item": ItemLink,
                "character": CharacterLink,
                "quest": QuestLink,
                "zone": ZoneLink,
                "class": ClassLink,
                "ability": AbilityLink,
            }
            self._item_source_links: dict[str, WikiLink] = {
                entry.key: link_types.get(entry.kind, StandardLink)(
                    page_title=entry.page,
                    display_name=entry.name,
                    stable_key=entry.key,
                )
                for entry in self.context.link_catalog_entries()
            }
            for candidate in self.context.item_repo.get_items_for_link_catalog():
                self._item_source_links.setdefault(
                    candidate.stable_key,
                    ItemLink(
                        candidate.wiki_page_name,
                        candidate.display_name or candidate.item_name or "Item",
                        candidate.image_name,
                        candidate.stable_key,
                    ),
                )
        links = self._item_source_links
        for fact in acquisitions:
            key = fact.source_stable_key
            if (
                key
                and key.startswith("character:")
                and key not in links
                and (character_link := self.context.character_repo.get_character_link(key))
            ):
                links[key] = character_link
        item_facts: Iterator[PublicSource | PublicUse] = chain(acquisitions, uses)
        sources = SourceInfo(
            acquisitions=acquisitions,
            uses=uses,
            links=links,
            disposition=disposition,
            places={
                fact.place_set_key: repo.places(fact.place_set_key)
                for fact in item_facts
                if fact.place_set_key is not None
            },
        )
        for use in uses:
            link = links.get(use.target_stable_key or "")
            if use.kind == "quest_requirement" and isinstance(link, QuestLink):
                sources.quest_requirements.append(link)
            elif use.kind == "crafting_material" and isinstance(link, ItemLink):
                sources.component_for.append(link)
            if use.outcome_key:
                # A use can target a fuel or tool rather than its resulting item.
                outcome = repo.source(use.outcome_key)
                if outcome is None:
                    raise ValueError(f"Canonical item use outcome is missing: {use.use_key}")
                sources.outcomes[use.outcome_key] = outcome
                if outcome.place_set_key is not None:
                    sources.places[outcome.place_set_key] = repo.places(outcome.place_set_key)
        recipe_keys = sorted(
            {
                fact.source_stable_key
                for fact in acquisitions
                if fact.kind == "crafting" and fact.mechanic != "remove_blessing" and fact.source_stable_key is not None
            }
        )
        for recipe_key in recipe_keys:
            recipe = self.context.item_repo.get_crafting_recipe(recipe_key)
            link = links.get(recipe_key)
            if recipe is None or not isinstance(link, ItemLink):
                raise ValueError(f"Canonical crafting source has no recipe presentation: {recipe_key}")
            sources.recipes.append((link, recipe))
        own_recipe = self.context.item_repo.get_crafting_recipe(item.stable_key)
        if own_recipe is not None:
            sources.crafting_results = own_recipe.results
            sources.recipe_ingredients = own_recipe.materials
        self.item_provenance_manifest[item.stable_key] = self.item_generator.provenance_manifest(sources)
        return sources

    def _assemble_spell(self, spell: Spell) -> EnrichedSpellData:
        obtainable_teaching_items = self.context.item_repo.get_obtainable_items_that_teach_spell(spell.stable_key)

        # Scroll class restrictions decide who can learn a spell in game, so the
        # spell's own UsedBy list is not authoritative here.
        classes: list[str] = []
        if obtainable_teaching_items:
            classes = self.context.item_repo.get_classes_that_can_learn_spell(spell.stable_key)

        items_with_effect = self.context.item_repo.get_items_with_spell_effect(spell.stable_key)
        used_by_characters = self.context.character_repo.get_characters_using_spell(spell.stable_key)

        pet_to_summon = None
        if spell.pet_to_summon_stable_key:
            pet_to_summon = self.context.character_repo.get_character_link(spell.pet_to_summon_stable_key)

        return EnrichedSpellData(
            spell=spell,
            classes=classes,
            items_with_effect=items_with_effect,
            teaching_items=obtainable_teaching_items,
            used_by_characters=used_by_characters,
            pet_to_summon=pet_to_summon,
        )

    def _assemble_skill(self, skill: Skill) -> EnrichedSkillData:
        obtainable_teaching_items = self.context.item_repo.get_obtainable_items_that_teach_skill(skill.stable_key)
        items_with_effect = self.context.item_repo.get_items_with_skill_effect(skill.stable_key)

        activated_stance: AbilityLink | None = None
        stance_description: str | None = None
        if skill.stance_to_use_stable_key:
            stance = self.context.stance_repo.get_by_stable_key(skill.stance_to_use_stable_key)
            if stance is not None:
                stance_description = stance.stance_desc
                activated_stance = AbilityLink(
                    page_title=stance.wiki_page_name,
                    display_name=stance.display_name or "",
                    image_name=stance.image_name,
                    stable_key=stance.stable_key,
                )

        effect_to_apply: AbilityLink | None = None
        if skill.effect_to_apply_stable_key:
            spell = self.context.spell_repo.get_spell_by_stable_key(skill.effect_to_apply_stable_key)
            if spell is not None:
                effect_to_apply = AbilityLink(
                    page_title=spell.wiki_page_name,
                    display_name=spell.display_name or spell.spell_name or "",
                    image_name=spell.image_name,
                    stable_key=spell.stable_key,
                )

        cast_on_target: AbilityLink | None = None
        if skill.cast_on_target_stable_key:
            spell = self.context.spell_repo.get_spell_by_stable_key(skill.cast_on_target_stable_key)
            if spell is not None:
                cast_on_target = AbilityLink(
                    page_title=spell.wiki_page_name,
                    display_name=spell.display_name or spell.spell_name or "",
                    image_name=spell.image_name,
                    stable_key=spell.stable_key,
                )

        spawn_on_use = None
        if skill.spawn_on_use_stable_key:
            spawn_on_use = self.context.character_repo.get_character_link(skill.spawn_on_use_stable_key)

        return EnrichedSkillData(
            skill=skill,
            items_with_effect=items_with_effect,
            teaching_items=obtainable_teaching_items,
            activated_stance=activated_stance,
            effect_to_apply=effect_to_apply,
            cast_on_target=cast_on_target,
            spawn_on_use=spawn_on_use,
            stance_description=stance_description,
        )

    def _assemble_stance(self, stance: Stance) -> EnrichedStanceData:
        activated_by_skills = self.context.skill_repo.get_skills_using_stance(stance.stable_key)
        return EnrichedStanceData(
            stance=stance,
            activated_by_skills=activated_by_skills,
        )
