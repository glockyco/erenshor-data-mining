"""Exact title selection happens before entity assembly and table rendering."""

from __future__ import annotations

from unittest.mock import MagicMock, call

import pytest
from tests.unit.application.wiki_lua.fakes import make_character

from erenshor.application.wiki.generators.pages.armor_overview import ArmorOverviewPageGenerator
from erenshor.application.wiki.generators.pages.entities import EntityPageGenerator
from erenshor.application.wiki.generators.pages.weapons_overview import WeaponsOverviewPageGenerator
from erenshor.domain.entities.stance import Stance
from erenshor.domain.value_objects.loot import LootDropDisplayInfo
from erenshor.domain.value_objects.wiki_link import CharacterLink, ItemLink
from erenshor.infrastructure.wiki.template_parser import TemplateParser


def test_selected_entity_page_assembles_every_root_but_no_other_page() -> None:
    context = MagicMock()
    context.item_repo.get_items_for_wiki_generation.return_value = []
    context.character_repo.get_characters_for_wiki_generation.return_value = []
    context.spell_repo.get_spells_for_wiki_generation.return_value = []
    context.skill_repo.get_skills_for_wiki_generation.return_value = []
    context.stance_repo.get_all.return_value = [
        Stance(stable_key="stance:second", wiki_page_name="Shared"),
        Stance(stable_key="stance:excluded", wiki_page_name="Other"),
        Stance(stable_key="stance:first", wiki_page_name="Shared"),
    ]
    context.skill_repo.get_skills_using_stance.return_value = []
    generator = EntityPageGenerator(context)
    generator.stance_generator.generate_template = MagicMock(
        side_effect=lambda enriched, _: "{{Stance|stablekey=" + enriched.stance.stable_key + "}}",
    )
    generator.category_generator.generate_categories = MagicMock(return_value=[])
    generator.category_generator.format_category_tags = MagicMock(return_value="")

    [page] = generator.generate_pages(page_titles=frozenset({"Shared"}))

    assert page.title == "Shared"
    assert page.stable_keys == ["stance:first", "stance:second"]
    assert "stance:first" in page.content
    assert "stance:second" in page.content
    assert "stance:excluded" not in page.content
    assert context.skill_repo.get_skills_using_stance.call_args_list == [
        call("stance:first"),
        call("stance:second"),
    ]
    assert generator.stance_generator.generate_template.call_count == 2


def test_boss_page_shows_current_chest_loot_after_all_character_roots() -> None:
    boss = make_character(stable_key="character:tojokom", wiki_page_name="Tojokom", encounter_tier="boss")
    other = make_character(stable_key="character:tojokom copy", wiki_page_name="Tojokom", encounter_tier="boss")
    chest = make_character(
        stable_key="character:arenachest 2",
        display_name="Vithean Chest (Round 2)",
        wiki_page_name="Vithean Chest",
        encounter_tier="chest",
    )
    context = MagicMock()
    context.item_repo.get_items_for_wiki_generation.return_value = []
    context.character_repo.get_characters_for_wiki_generation.return_value = [boss, other, chest]
    context.spell_repo.get_spells_for_wiki_generation.return_value = []
    context.skill_repo.get_skills_for_wiki_generation.return_value = []
    context.stance_repo.get_all.return_value = []
    context.spawn_repo.get_spawn_info_for_character.return_value = []
    context.spell_repo.get_spells_used_by_character.return_value = []
    context.character_repo.get_reward_chests.return_value = {
        CharacterLink(chest.wiki_page_name, chest.display_name, stable_key=chest.stable_key): (
            CharacterLink("Tojokom", "Tojokom", stable_key=boss.stable_key),
        ),
    }
    drops = [
        LootDropDisplayInfo(ItemLink(name, name), 100 / 3, False, False, False)
        for name in ("Gladiator's Axe", "Screeching Lute")
    ]
    context.character_repo.get_character_loot_drops.side_effect = {chest.stable_key: drops}.get
    pages = {
        page.title: page
        for page in EntityPageGenerator(context).generate_pages(page_titles=frozenset({"Tojokom", "Vithean Chest"}))
    }
    parser = TemplateParser()
    boss_roots = parser.parse(pages["Tojokom"].content).filter_templates(recursive=False)
    assert [str(template.name).strip() for template in boss_roots] == ["Character", "Character", "Reward chest"]
    box = parser.get_params(boss_roots[-1])
    assert box["chestkey"] == "character:arenachest 2"
    assert box["chest"] == "[[Vithean Chest|Vithean Chest (Round 2)]]"
    assert box["openedby"] == "{{CharacterLink|stablekey=character:tojokom}}"
    assert "Gladiator's Axe icon.png}} (33.3%)" in box["droprates"]
    assert "Screeching Lute icon.png}} (33.3%)" in box["droprates"]

    [chest_root] = parser.parse(pages["Vithean Chest"].content).filter_templates(recursive=False)
    chest_fields = parser.get_params(chest_root)
    assert box["droprates"] == chest_fields["droprates"]
    assert box["guaranteeddrops"] == chest_fields["guaranteeddrops"]


@pytest.mark.parametrize("generator_type", [ArmorOverviewPageGenerator, WeaponsOverviewPageGenerator])
def test_excluded_overview_does_not_query_or_render_items(generator_type: type) -> None:
    context = MagicMock()
    context.item_repo.get_items_for_wiki_generation.side_effect = AssertionError("Excluded overview queried items")

    assert list(generator_type(context).generate_pages(page_titles=frozenset({"Shared"}))) == []
    context.item_repo.get_items_for_wiki_generation.assert_not_called()


@pytest.mark.parametrize("generator_type", [ArmorOverviewPageGenerator, WeaponsOverviewPageGenerator])
def test_selected_overview_still_generates_its_complete_table(generator_type: type) -> None:
    context = MagicMock()
    context.item_repo.get_items_for_wiki_generation.return_value = []

    [page] = generator_type(context).generate_pages(page_titles=frozenset({generator_type.PAGE_TITLE}))

    assert page.title == generator_type.PAGE_TITLE
    assert '{| class="wikitable' in page.content
    context.item_repo.get_items_for_wiki_generation.assert_called_once_with()
