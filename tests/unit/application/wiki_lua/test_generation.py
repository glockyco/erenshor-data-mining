from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

import pytest
from tests.unit.application.wiki_lua.fakes import (
    FakeCharacterRepository,
    FakeClassDisplayService,
    FakeFactionRepository,
    FakeItemPublicViewRepository,
    FakeItemRepository,
    FakeProgressionRepository,
    FakeQuestRepository,
    FakeSkillRepository,
    FakeSpellRepository,
    FakeStanceRepository,
    FakeZoneRepository,
    make_character,
    make_item,
    make_quest,
    make_skill,
    make_spell,
    make_stance,
    make_zone,
    public_source,
    public_use,
)

from erenshor.application.wiki_lua.generation import (
    LuaDataModuleGenerationResult,
    LuaValidator,
    generate_lua_data_modules,
    planned_top_level_module_paths,
)
from erenshor.domain.value_objects.item_public_view import ItemStatus
from erenshor.domain.value_objects.progression import ProgressionNode, ProgressionWay
from erenshor.domain.value_objects.treasure import ChestWave, GuardianScaling, TreasureGuardian
from erenshor.infrastructure.content_lifecycle import ContentLifecycle, LifecyclePage, load_content_lifecycle


class FakeBuildRepository:
    def get_build_metadata(self) -> tuple[str, str]:
        return "24405256", "2026-07-27T12:34:56+00:00"


class FakeTreasureRepository:
    def get_treasure_guardians(self) -> list[TreasureGuardian]:
        return [TreasureGuardian("character:ancient horror", "Ancient Horror", "Ancient Horror")]

    def get_guardian_scaling(self) -> list[GuardianScaling]:
        return [GuardianScaling("character:ancient horror", 1, 2, 4, 858, 858, 3, 3, 147, 147, 30, 60, 2, 4)]

    def get_chest_waves(self) -> list[ChestWave]:
        return [ChestWave(0, 0.0, 3, 4, 5.0), ChestWave(1, 1.0, None, None, None)]


def test_generation_validates_nonnull_blank_item_catalog_pages(tmp_path: Path) -> None:
    item = make_item()
    malformed_catalog_item = make_item(stable_key="item:malformed", wiki_page_name="")
    item_repo = FakeItemRepository(
        items=[item],
        catalog_items=[item, malformed_catalog_item],
        stats={},
        classes={},
    )

    with pytest.raises(ValueError, match="Blank link catalog page"):
        generate_lua_data_modules(
            build_repo=FakeBuildRepository(),
            progression_repo=FakeProgressionRepository((), {}),
            treasure_repo=FakeTreasureRepository(),
            item_repo=item_repo,
            public_view=FakeItemPublicViewRepository([item.stable_key]),
            character_repo=FakeCharacterRepository([make_character()]),
            spell_repo=FakeSpellRepository([make_spell()]),
            skill_repo=FakeSkillRepository([make_skill()]),
            stance_repo=FakeStanceRepository([make_stance()]),
            quest_repo=FakeQuestRepository([make_quest()]),
            zone_repo=FakeZoneRepository([make_zone()], {}),
            faction_repo=FakeFactionRepository(),
            class_display=FakeClassDisplayService(),
            output_root=tmp_path,
            max_page_bytes=4194304,
            max_part_bytes=262144,
            lifecycle=ContentLifecycle({}, {}, {}),
            map_scenes=(),
            validate=lambda paths: None,
        )


def test_generation_wires_canonical_provenance_and_persists_offline_coverage(tmp_path: Path) -> None:
    item = make_item()
    acquisition = public_source(
        "world:slot:3",
        item.stable_key,
        "special_world_drop",
        None,
        variant_key="slot:3",
        probability_kind="exact",
        probability_min=0.05,
        probability_max=0.05,
    )
    use = public_use("use:quest:2", item.stable_key, "quest:magical_sword", "quest_requirement", material_slot=2)
    provenance = FakeItemPublicViewRepository([item.stable_key], sources=[acquisition], uses=[use])

    result = generate_lua_data_modules(
        build_repo=FakeBuildRepository(),
        progression_repo=FakeProgressionRepository((), {}),
        treasure_repo=FakeTreasureRepository(),
        item_repo=FakeItemRepository(items=[item], stats={}, classes={}),
        public_view=provenance,
        character_repo=FakeCharacterRepository([make_character()]),
        spell_repo=FakeSpellRepository([make_spell()]),
        skill_repo=FakeSkillRepository([make_skill()]),
        stance_repo=FakeStanceRepository([make_stance()]),
        quest_repo=FakeQuestRepository([make_quest()]),
        zone_repo=FakeZoneRepository([make_zone()], {}),
        faction_repo=FakeFactionRepository(),
        class_display=FakeClassDisplayService(),
        max_page_bytes=4194304,
        max_part_bytes=262144,
        output_root=tmp_path,
        lifecycle=ContentLifecycle({}, {}, {}),
        map_scenes=(),
        validate=lambda paths: None,
    )

    data_dir = tmp_path / "Erenshor" / "Data"
    assert not (data_dir / "Items.lua").exists()
    assert not (data_dir / "Items").exists()
    [part] = (data_dir / "ItemProvenanceV2").glob("*.lua")
    canonical = part.read_text(encoding="utf-8")
    assert acquisition.source_key in canonical
    assert use.use_key in canonical
    assert '["material_slot"] = 2' in canonical
    manifest = json.loads(result.manifest_paths[0].read_text(encoding="utf-8"))
    assert manifest["acquisitions"][0]["fact"] == json.loads(json.dumps(asdict(acquisition)))


def _run_generation(
    tmp_path: Path,
    *,
    max_page_bytes: int = 4194304,
    max_part_bytes: int = 262144,
    item_key: str = "item:sword_of_flames",
    public_view: FakeItemPublicViewRepository | None = None,
    lifecycle: ContentLifecycle | None = None,
    stance_repo: FakeStanceRepository | None = None,
    character_repo: FakeCharacterRepository | None = None,
    progression_repo: FakeProgressionRepository | None = None,
    validate: LuaValidator | None = None,
) -> LuaDataModuleGenerationResult:
    item_repo = FakeItemRepository(items=[make_item(stable_key=item_key)], stats={}, classes={})
    return generate_lua_data_modules(
        build_repo=FakeBuildRepository(),
        progression_repo=progression_repo or FakeProgressionRepository((), {}),
        treasure_repo=FakeTreasureRepository(),
        item_repo=item_repo,
        public_view=public_view or FakeItemPublicViewRepository([item_key]),
        character_repo=character_repo or FakeCharacterRepository([make_character()]),
        spell_repo=FakeSpellRepository([make_spell()]),
        skill_repo=FakeSkillRepository([make_skill()]),
        stance_repo=stance_repo or FakeStanceRepository([make_stance()]),
        quest_repo=FakeQuestRepository([make_quest()]),
        zone_repo=FakeZoneRepository([make_zone()], {}),
        faction_repo=FakeFactionRepository(),
        class_display=FakeClassDisplayService(),
        output_root=tmp_path,
        max_page_bytes=max_page_bytes,
        max_part_bytes=max_part_bytes,
        lifecycle=lifecycle if lifecycle is not None else ContentLifecycle({}, {}, {}),
        map_scenes=(),
        validate=validate or (lambda paths: None),
    )


def test_generation_writes_and_validates_persisted_progression_rows(tmp_path: Path) -> None:
    key = "item:sword_of_flames"
    graph = FakeProgressionRepository(
        (ProgressionNode(key, "item", "Sword", True, 1, "available"),),
        {key: (ProgressionWay("available", ()),)},
    )
    result = _run_generation(tmp_path, progression_repo=graph)
    path = tmp_path / "Erenshor" / "Data" / "Progression.lua"
    assert path in result.written_paths
    content = path.read_text()
    assert key in content
    assert '["milestone"] = true' in content
    assert '["first"] = 1' in content
    assert '["ways"] = {' in content and """'["Nothing is needed."]'""" in content
    assert '["type"]' not in content


def test_generation_exports_dialogue_only_for_wiki_characters(tmp_path: Path) -> None:
    character = make_character()
    line = {"dialog_index": 0, "dialog_text": "A visible greeting.", "keywords": None}
    characters = FakeCharacterRepository(
        [character],
        dialogs=[
            {"character_stable_key": character.stable_key, **line},
            {**line, "character_stable_key": "character:unlisted", "dialog_text": "An unlisted greeting."},
        ],
    )
    result = _run_generation(tmp_path, character_repo=characters)
    path = tmp_path / "Erenshor" / "Data" / "Dialogs.lua"
    assert path in result.written_paths
    content = path.read_text(encoding="utf-8")
    assert character.stable_key in content
    assert "A visible greeting." in content
    assert "An unlisted greeting." not in content


def test_invalid_progression_does_not_replace_previous_modules(tmp_path: Path) -> None:
    key = "item:unknown"
    graph = FakeProgressionRepository(
        (ProgressionNode(key, "item", "Unknown", True, 1, "available"),),
        {key: (ProgressionWay("available", ()),)},
    )
    previous = tmp_path / "Erenshor" / "Data" / "Progression.lua"
    previous.parent.mkdir(parents=True)
    previous.write_text("previous")
    with pytest.raises(ValueError, match="unknown native identity"):
        _run_generation(tmp_path, progression_repo=graph)
    assert previous.read_text() == "previous"


def test_generated_modules_are_byte_for_byte_deterministic(tmp_path: Path) -> None:
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"

    first_result = _run_generation(first_root)
    second_result = _run_generation(second_root)

    first_modules = {path.relative_to(first_root): path.read_bytes() for path in first_result.written_paths}
    second_modules = {path.relative_to(second_root): path.read_bytes() for path in second_result.written_paths}
    assert first_modules == second_modules


def test_generation_stages_validates_and_manages_page_keys_module(tmp_path: Path) -> None:
    validated_names: list[str] = []

    def capture_validation(paths: Sequence[Path]) -> None:
        validated_names.extend(path.name for path in paths)

    result = _run_generation(tmp_path, validate=capture_validation)
    path = tmp_path / "Erenshor" / "Data" / "PageKeys.lua"
    assert path in result.written_paths
    assert path in planned_top_level_module_paths(tmp_path)
    assert "PageKeys.lua" in validated_names
    text = path.read_text(encoding="utf-8")
    assert '["Sword of Flames"]' in text
    assert "item:sword_of_flames" in text


def test_generation_rejects_oversize_module_without_changing_output(tmp_path: Path) -> None:
    reference_root = tmp_path / "reference"
    item_key = "item:épée"
    _run_generation(reference_root, item_key=item_key, character_repo=FakeCharacterRepository([]))
    module = reference_root / "Erenshor" / "Data" / "ItemsV2.lua"
    size = module.stat().st_size
    character_limit = len(module.read_text(encoding="utf-8"))
    assert size > character_limit
    output_root = tmp_path / "output"
    data_dir = output_root / "Erenshor" / "Data"
    data_dir.mkdir(parents=True)
    existing_module = data_dir / "ItemsV2.lua"
    existing_module.write_text("return { old = true }\n", encoding="utf-8")
    previous_manifest = output_root / "world-drops-provenance.json"
    previous_manifest.write_text('{"previous": true}\n', encoding="utf-8")

    with pytest.raises(ValueError, match=r"ItemsV2 record cannot fit its 40-byte part budget: item:épée"):
        _run_generation(
            output_root,
            max_part_bytes=40,
            item_key=item_key,
            character_repo=FakeCharacterRepository([]),
        )

    assert existing_module.read_text(encoding="utf-8") == "return { old = true }\n"
    assert list(data_dir.rglob("*.lua")) == [existing_module]
    assert previous_manifest.read_text(encoding="utf-8") == '{"previous": true}\n'


def test_generation_requires_faction_and_class_dependencies(tmp_path: Path) -> None:
    with pytest.raises(TypeError) as error:
        generate_lua_data_modules(
            build_repo=FakeBuildRepository(),
            progression_repo=FakeProgressionRepository((), {}),
            treasure_repo=FakeTreasureRepository(),
            item_repo=FakeItemRepository(items=[make_item()], stats={}, classes={}),
            public_view=FakeItemPublicViewRepository([make_item().stable_key]),
            character_repo=FakeCharacterRepository([make_character()]),
            spell_repo=FakeSpellRepository([make_spell()]),
            skill_repo=FakeSkillRepository([make_skill()]),
            stance_repo=FakeStanceRepository([make_stance()]),
            quest_repo=FakeQuestRepository([make_quest()]),
            zone_repo=FakeZoneRepository([make_zone()], {}),
            output_root=tmp_path,
            max_page_bytes=4194304,
            max_part_bytes=262144,
            lifecycle=ContentLifecycle({}, {}, {}),
            map_scenes=(),
            validate=lambda paths: None,
        )

    assert "faction_repo" in str(error.value)
    assert "class_display" in str(error.value)


def test_top_level_written_paths_match_declared_plan(tmp_path: Path) -> None:
    """The declared dry-run plan stays in sync with what generation actually writes."""
    from erenshor.application.wiki_lua.generation import planned_top_level_module_paths

    result = _run_generation(tmp_path)

    data_dir = tmp_path / "Erenshor" / "Data"
    written_top_level = [path for path in result.written_paths if path.parent == data_dir]
    assert written_top_level == planned_top_level_module_paths(tmp_path)


def test_generation_removes_stale_data_modules(tmp_path: Path) -> None:
    """Files left by a previous generation that are no longer produced are removed."""
    data_dir = tmp_path / "Erenshor" / "Data"
    stale_shard = data_dir / "Items" / "001.lua"
    stale_module = data_dir / "Obsolete.lua"
    stale_legacy_module = data_dir / "AbilityLinks.lua"
    stale_shard.parent.mkdir(parents=True)
    stale_shard.write_text("return {}\n", encoding="utf-8")
    stale_module.write_text("return {}\n", encoding="utf-8")
    stale_legacy_module.write_text("return {}\n", encoding="utf-8")

    result = _run_generation(tmp_path)

    assert not stale_shard.exists()
    assert not stale_module.exists()
    assert not stale_legacy_module.exists()
    assert not stale_shard.parent.exists()
    assert (data_dir / "ItemsV2.lua") in result.written_paths


def test_item_records_hold_the_reviewed_notice_and_no_build(tmp_path: Path) -> None:
    key = "item:sword_of_flames"
    disposition = ItemStatus(key, "removed", reason="Removed content")
    notice = LifecyclePage(
        title="Sword of Flames",
        stable_key=key,
        state="removed",
        thing="item",
        update="The Update",
        date=None,
        patch_notes_url=None,
        source="Reviewed item lifecycle",
    )
    _run_generation(
        tmp_path,
        public_view=FakeItemPublicViewRepository([key], statuses=[disposition]),
        lifecycle=ContentLifecycle({notice.title: notice}, {}, {}),
    )
    data_dir = tmp_path / "Erenshor" / "Data"
    [item_part] = (data_dir / "ItemsV2").glob("*.lua")
    [facts_part] = (data_dir / "ItemProvenanceV2").glob("*.lua")
    assert '["update"] = "The Update"' in item_part.read_text(encoding="utf-8")
    assert '["disposition"] = "removed"' in facts_part.read_text(encoding="utf-8")
    # The build is in Data/Build only, so a part changes with its facts and not with each game update.
    for path in (*data_dir.glob("Item*V2/*.lua"), *data_dir.glob("Item*V2.lua")):
        assert "24405256" not in path.read_text(encoding="utf-8")


def test_generation_retains_historical_only_canonical_dispositions(tmp_path: Path) -> None:
    visible_key = "item:sword_of_flames"
    historical_key = "item:historical-only"
    result = _run_generation(
        tmp_path,
        public_view=FakeItemPublicViewRepository(
            [visible_key],
            statuses=[
                ItemStatus(visible_key, "current", None),
                ItemStatus(historical_key, "removed", None, former_pages=("Historical Item",)),
            ],
        ),
    )
    data_dir = tmp_path / "Erenshor" / "Data"
    parts = [path for path in (data_dir / "ItemProvenanceV2").glob("*.lua") if path in result.written_paths]
    assert any(historical_key in path.read_text(encoding="utf-8") for path in parts)
    assert historical_key in (data_dir / "ItemProvenanceV2.lua").read_text(encoding="utf-8")
    assert historical_key not in (data_dir / "ItemsV2.lua").read_text(encoding="utf-8")
    assert all(historical_key not in path.read_text(encoding="utf-8") for path in (data_dir / "ItemsV2").glob("*.lua"))


def test_orchestration_writes_reviewed_nonitem_lifecycle_supplement(tmp_path: Path) -> None:
    page = LifecyclePage(
        title="Former Skill",
        stable_key="skill:former",
        state="removed",
        thing="skill",
        update="The Update",
        date=None,
        patch_notes_url=None,
        source="Reviewed shipped skill lifecycle",
    )
    _run_generation(tmp_path, lifecycle=ContentLifecycle({page.title: page}, {}, {}))

    content = (tmp_path / "Erenshor" / "Data" / "EntityLifecycle.lua").read_text(encoding="utf-8")
    assert '["skill:former"] = {' in content
    assert '["state"] = "removed"' in content
    assert '["update"] = "The Update"' in content
    assert "item:sword_of_flames" not in content


def test_generation_emits_every_stance_relation_and_current_removed_mana_notices(tmp_path: Path) -> None:
    lifecycle = load_content_lifecycle(Path(__file__).resolve().parents[4] / "content-lifecycle.json")
    stances = [
        make_stance(
            stable_key=f"stance:fixture:{index}", display_name=f"Fixture {index}", wiki_page_name=f"Fixture {index}"
        )
        for index in range(7)
    ]
    _run_generation(tmp_path, lifecycle=lifecycle, stance_repo=FakeStanceRepository(stances))

    data_dir = tmp_path / "Erenshor" / "Data"
    relations = (data_dir / "StanceRelations.lua").read_text(encoding="utf-8")
    assert relations.count('["activatedBy"] = {') == len(stances)
    for stance in stances:
        assert f'["{stance.stable_key}"] = {{' in relations
    notices = (data_dir / "EntityLifecycle.lua").read_text(encoding="utf-8")
    for title in ("Mana Burst", "Mana Call"):
        page = lifecycle.pages[title]
        assert page.state == "removed"
        assert f'["{page.stable_key}"] = {{' in notices


def test_entity_lifecycle_supplement_uses_the_normal_generation_size_limit(tmp_path: Path) -> None:
    page = LifecyclePage(
        title="Former Skill",
        stable_key="skill:former",
        state="removed",
        thing="skill",
        update="Reviewed lifecycle " * 20000,
        date=None,
        patch_notes_url=None,
        source="Reviewed skill lifecycle",
    )
    lifecycle = ContentLifecycle({page.title: page}, {}, {})
    reference_root = tmp_path / "reference"
    result = _run_generation(reference_root, lifecycle=lifecycle)
    supplement = reference_root / "Erenshor" / "Data" / "EntityLifecycle.lua"
    limit = supplement.stat().st_size - 1
    assert all(path.stat().st_size <= limit for path in result.written_paths if path != supplement)

    with pytest.raises(ValueError, match="Module:Erenshor/Data/EntityLifecycle"):
        _run_generation(tmp_path / "rejected", lifecycle=lifecycle, max_page_bytes=limit)
    assert not (tmp_path / "rejected").exists()
