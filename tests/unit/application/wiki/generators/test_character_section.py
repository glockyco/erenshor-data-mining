from __future__ import annotations

from dataclasses import replace

import pytest
from tests.unit.application.wiki_lua.fakes import make_character

from erenshor.application.wiki.generators.sections.categories import CategoryGenerator
from erenshor.application.wiki.generators.sections.character import CharacterSectionGenerator
from erenshor.domain.enriched_data.character import EnrichedCharacterData
from erenshor.domain.value_objects.loot import LootDropDisplayInfo
from erenshor.domain.value_objects.spawn import CharacterSpawnInfo
from erenshor.domain.value_objects.wiki_link import ItemLink, ZoneLink
from erenshor.infrastructure.wiki.template_parser import TemplateParser


def _spawn(
    *,
    chance: float | None,
    x: float,
    source_script: str | None = None,
) -> CharacterSpawnInfo:
    return CharacterSpawnInfo(
        zone_link=ZoneLink(page_title="Plane of Fernalla", display_name="Plane of Fernalla"),
        base_respawn=None,
        x=x,
        y=24.6,
        z=1151.0,
        spawn_chance=chance,
        is_rare=False,
        source_script=source_script,
    )


def _render(spawn_infos: list[CharacterSpawnInfo]) -> str:
    character = make_character(
        display_name="Faerie Trickster",
        npc_name="Faerie Trickster",
        wiki_page_name="Faerie Trickster",
        encounter_tier="boss",
    )
    return CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(character=character, spawn_infos=spawn_infos, spells=[]),
        page_title="Faerie Trickster",
    )


def test_elite_type_and_rare_placement_chance_are_independent() -> None:
    character = make_character(encounter_tier="elite")
    spawn = _spawn(chance=25.0, x=700.0)
    content = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(character=character, spawn_infos=[spawn], spells=[]),
        page_title="Faerie Trickster",
    )

    assert "|type=Elite" in content
    assert "|spawnchance=25%" in content


def test_ordinary_enemy_shows_rare_placement_chance() -> None:
    character = make_character(encounter_tier="enemy")
    spawn = _spawn(chance=10.0, x=700.0)

    content = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(character=character, spawn_infos=[replace(spawn, is_rare=True)], spells=[]),
        page_title="Faerie Trickster",
    )

    assert "|type=Enemy" in content
    assert "|spawnchance=10%" in content


def test_a_spawn_that_starts_over_on_zone_entry_says_so_instead_of_its_timer() -> None:
    spawn = replace(_spawn(chance=100.0, x=700.0), base_respawn=1200.0, resets_on_zone_entry=True)
    other = replace(
        spawn,
        zone_link=ZoneLink(page_title="Stowaway's Step", display_name="Stowaway's Step"),
        resets_on_zone_entry=False,
    )

    assert "|respawn=A few seconds after you enter Plane of Fernalla\n" in _render([spawn])
    assert "|respawn=A few seconds after you enter Plane of Fernalla<br>20 minutes (Stowaway's Step)\n" in _render(
        [spawn, other]
    )


def test_character_categories_follow_encounter_tier() -> None:
    generator = CategoryGenerator()
    for tier, expected in (
        ("npc", ["Characters"]),
        ("boss", ["Enemies", "Bosses"]),
        ("elite", ["Enemies", "Elites"]),
        ("enemy", ["Enemies"]),
        ("chest", ["Chests"]),
    ):
        enriched = EnrichedCharacterData(character=make_character(encounter_tier=tier), spawn_infos=[], spells=[])
        assert generator.generate_character_categories(enriched) == expected


def test_dynamic_only_spawn_has_no_fabricated_chance() -> None:
    content = _render([_spawn(chance=None, x=1124.2, source_script="SprinklesEvent")])

    assert "|spawnchance=" in content
    assert "|spawnchance=1%" not in content
    assert "|spawntype=Event spawn" in content
    assert "|coordinates=1124.2 x 24.6 x 1151.0" in content
    assert "SprinklesEvent" not in content


def test_dynamic_only_multiple_spawns_keep_all_coordinates() -> None:
    content = _render(
        [
            _spawn(chance=None, x=1124.2, source_script="SprinklesEvent"),
            _spawn(chance=None, x=1180.5, source_script="SprinklesEvent"),
        ]
    )

    assert "|coordinates=1124.2 x 24.6 x 1151.0<br>1180.5 x 24.6 x 1151.0" in content


def test_mixed_dynamic_and_ordinary_spawns_keep_ordinary_chance_and_coords() -> None:
    content = _render(
        [
            _spawn(chance=25.0, x=700.0),
            _spawn(chance=None, x=1124.2, source_script="SprinklesEvent"),
        ]
    )

    assert "|spawnchance=25%" in content
    assert "|coordinates=700.0 x 24.6 x 1151.0" in content
    assert "|spawntype=" in content
    assert "|spawntype=World and dynamic event spawns" not in content
    assert "1%" not in content


def test_character_loot_renders_public_rates_without_inventing_pool_or_equipped_guarantees() -> None:
    character = make_character(
        display_name="Faerie Trickster",
        npc_name="Faerie Trickster",
        wiki_page_name="Faerie Trickster",
        encounter_tier="boss",
    )
    drops = [
        LootDropDisplayInfo(
            item_link=ItemLink(page_title="Beta Blade", display_name="Beta Blade"),
            drop_probability=15.0,
            is_guaranteed=True,
            is_visible=True,
            item_unique=False,
        ),
        LootDropDisplayInfo(
            item_link=ItemLink(page_title="Alpha Armor", display_name="Alpha Armor"),
            drop_probability=30.0,
            is_guaranteed=False,
            is_visible=False,
            item_unique=True,
        ),
        LootDropDisplayInfo(
            item_link=ItemLink(page_title="Common Coin", display_name="Common Coin"),
            drop_probability=5.0,
            is_guaranteed=False,
            is_visible=False,
            item_unique=False,
        ),
    ]

    content = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(character=character, spawn_infos=[], spells=[], loot_drops=drops),
        page_title="Faerie Trickster",
    )

    rates = content.split("|droprates=", 1)[1].split("\n", 1)[0]
    assert rates.index("Alpha Armor") < rates.index("Beta Blade") < rates.index("Common Coin")
    assert "equipped, it is guaranteed to drop" not in content
    assert (
        "If the player is already holding {{ItemLink|Alpha Armor|image=Alpha Armor icon.png}} in their inventory, "
        "another will not drop." in content
    )
    assert "|guaranteeddrops=\n" in content
    assert "|guaranteedrolls=" not in content


def _treasure_site(zone: str, role: str) -> CharacterSpawnInfo:
    return CharacterSpawnInfo(
        zone_link=ZoneLink(page_title=zone, display_name=zone),
        base_respawn=None,
        x=None,
        y=None,
        z=None,
        spawn_chance=None,
        is_rare=False,
        treasure_role="guardian" if role == "guardian" else "chest",
    )


def test_treasure_guardian_scales_with_the_player_and_takes_its_stats_table() -> None:
    character = make_character(
        stable_key="character:ancient horror",
        display_name="Ancient Horror",
        encounter_tier="elite",
        level_scales_with_player=1,
        effective_hp=None,
        effective_ac=None,
        effective_min_mr=None,
        effective_max_mr=None,
    )
    content = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(
            character=character,
            spawn_infos=[_treasure_site("The Blight", "guardian"), _treasure_site("Hidden Hills", "guardian")],
            spells=[],
        ),
        page_title="Ancient Horror",
    )

    assert "|zones=[[Hidden Hills]]<br>[[The Blight]]\n|coordinates=\n" in content
    assert "|spawntype=[[Treasure Hunting|Treasure hunt]]\n" in content
    assert "|level=Scales with the player's level\n" in content
    assert "|health=\n" in content
    assert "|ac=\n" in content
    assert "|magic=\n" in content
    assert content.endswith("|spells=\n}}\n\n{{TreasureGuardianStats|stablekey=character:ancient horror}}\n")


@pytest.mark.parametrize("treasure", [False, True])
def test_chest_roots_leave_combat_rows_blank(treasure: bool) -> None:
    name = "Lost Treasure (1-10)" if treasure else "Vithean Chest (Round 2)"
    character = make_character(display_name=name, encounter_tier="chest", treasure_chest=int(treasure))
    spawn_infos = [_treasure_site("Hidden Hills", "chest")] if treasure else []
    content = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(character=character, spawn_infos=spawn_infos, spells=[]),
        page_title=name,
    )

    parser = TemplateParser()
    [root] = parser.parse(content).filter_templates(recursive=False)
    fields = parser.get_params(root)
    if treasure:
        assert fields["spawntype"] == "[[Treasure Hunting|Treasure hunt]]"
    combat_fields = (
        "level",
        "levelmodmin",
        "levelmodmax",
        "levelvariancemin",
        "levelvariancemax",
        "xpmultiplier",
        "health",
        "mana",
        "ac",
        "strength",
        "endurance",
        "dexterity",
        "agility",
        "intelligence",
        "wisdom",
        "charisma",
        "magic",
        "poison",
        "elemental",
        "void",
    )
    assert all(fields[field] == "" for field in combat_fields)
    assert "TreasureGuardianStats" not in content


def _training_dummy(**overrides: object) -> str:
    character = make_character(display_name="Training Dummy (400 AC)", encounter_tier="npc", **overrides)
    return CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(character=character, spawn_infos=[], spells=[]), page_title="Training Dummy"
    )


def test_training_dummy_ac_follows_the_player_level_without_a_hand_set_ac() -> None:
    content = _training_dummy(
        level_scales_with_player=1, effective_ac=None, ac_per_player_level=15, test_dummy_hand_set_ac=0
    )

    assert "|level=Scales with the player's level\n" in content
    assert "|ac=15 × the player's level\n" in content


def test_training_dummy_hand_set_ac_says_when_it_applies() -> None:
    following = _training_dummy(
        level_scales_with_player=1, effective_ac=None, ac_per_player_level=15, test_dummy_hand_set_ac=400
    )
    fixed = _training_dummy(level=42, effective_ac=630, test_dummy_hand_set_ac=1000)

    assert "|ac=15 × the player's level, or 400 in a DPS recording<ref>A training dummy gets 400 AC" in following
    assert "recalculates its AC as 15 × the player's level.</ref>\n" in following
    assert "|ac=630, or 1000 in a DPS recording<ref>" in fixed
    assert "recalculates its AC as 630.</ref>\n" in fixed


def _placed(zone: str, furniture: ItemLink | None) -> CharacterSpawnInfo:
    return CharacterSpawnInfo(
        zone_link=ZoneLink(page_title=zone, display_name=zone),
        base_respawn=None,
        x=1.0,
        y=2.0,
        z=3.0,
        spawn_chance=100.0,
        is_rare=False,
        furniture=furniture,
    )


def _furniture(name: str) -> ItemLink:
    return ItemLink(page_title=name, display_name=name, stable_key=f"item:{name.lower()}")


def test_furnishing_spawn_type_names_every_furniture_set_once() -> None:
    content = _render(
        [
            _placed("Reliquary Hall", _furniture("Wood Bank Set")),
            _placed("Reliquary Hall", _furniture("Loomingwood Market Set")),
            _placed("Reliquary Hall", _furniture("Wood Bank Set")),
        ]
    )

    assert (
        "|spawntype=Reliquary furniture: {{ItemLink|stablekey=item:loomingwood market set}}, "
        "{{ItemLink|stablekey=item:wood bank set}}\n"
    ) in content


def test_furnishing_spawn_type_holds_beside_an_ordinary_spawn() -> None:
    content = _render([_placed("Port Azure", None), _placed("Reliquary Hall", _furniture("Wood Training Set"))])

    assert "|spawntype=Reliquary furniture: {{ItemLink|stablekey=item:wood training set}}\n" in content


def test_a_summoned_creature_marks_its_image_as_a_summon_image() -> None:
    summon = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(
            character=make_character(display_name="Summoned: Treant", image_name="Summoned: Treant", is_summon=1),
            spawn_infos=[],
            spells=[],
        ),
        page_title="Summoned: Treant",
    )
    character = _render([])

    assert (
        "|render=Summoned Treant render.png\n|screenshot=Summoned Treant screenshot.png\n|imagekind=summon\n" in summon
    )
    assert "|imagekind=\n" in character


@pytest.mark.parametrize(
    ("level", "group", "modifier", "low", "high"),
    [
        (1, 0, 0, 0, 1),
        (34, 0, 0, -1, 1),
        (35, 0, 0, 0, 0),
        (34, 1, 0, 0, 0),
        (1, 1, 0, 0, 0),
        (35, 1, 0, 0, 0),
        (34, 0, 1, 0, 0),
        (35, 0, -1, -1, 1),
    ],
)
def test_character_level_variance_uses_effective_spawn_level(
    level: int, group: int, modifier: int, low: int, high: int
) -> None:
    content = CharacterSectionGenerator().generate_template(
        EnrichedCharacterData(
            character=make_character(level=level, group_encounter=group),
            spawn_infos=[replace(_spawn(chance=100, x=1), level_mod=modifier)],
            spells=[],
        ),
        page_title="A Grizzly Bear",
    )
    assert f"|levelmodmin={modifier}\n" in content
    assert f"|levelvariancemin={low}\n" in content
    assert f"|levelvariancemax={high}\n" in content
