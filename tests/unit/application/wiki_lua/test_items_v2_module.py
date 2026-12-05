from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest
from tests.unit.application.wiki_lua.fakes import FakeItemRepository, make_item, public_source, public_use

from erenshor.application.wiki_lua.datasets import NUMBER, TEXT, Field, Record
from erenshor.application.wiki_lua.items_v2 import (
    build_item_datasets,
    item_dataset_modules,
    write_item_dataset_modules,
)
from erenshor.domain.value_objects.item_public_view import (
    ItemStatus,
    MechanismParameter,
    PublicCondition,
    PublicPlace,
    PublicPlaceZone,
    PublicSource,
    PublicUse,
    place_zones,
)
from erenshor.infrastructure.content_lifecycle import ContentLifecycle, LifecyclePage

BUDGET = 262_144
KEY = "item:sword_of_flames"
CATALOG = {
    "item:furniture": {"name": "Reliquary Furniture"},
    "quest:offering": {"name": "An Offering", "page": "An Offering"},
    "item:hidden": {"name": "Hidden Reward"},
    "item:sword_of_flames": {"name": "Sword of Flames", "page": "Sword of Flames"},
    "spell:worn": {"name": "Worn Spell", "page": "Worn Spell"},
    "zone:lake": {"name": "The Lake", "page": "The Lake"},
    "character:angler (1)": {"name": "An Angler"},
}


def linked(catalog: dict[str, dict[str, str]]) -> frozenset[str]:
    """The keys of the link catalog: every entry with a page."""
    return frozenset(key for key, entry in catalog.items() if "page" in entry)


class CompleteItems(FakeItemRepository):
    def get_item_renders(self, stable_key: str) -> dict[str | None, str]:
        return {"male": "Sword of Flames render (male).png", "female": "Sword of Flames render (female).png"}


class PublicView:
    """One item with a fishing source at two places of a lake and a quest use."""

    def __init__(self, key: str = KEY) -> None:
        self.status_records = [ItemStatus(key, "current", None, former_pages=("Former Sword",))]
        room = PublicCondition(0, 0, 0, "gate:room", "room_furnished", "item:furniture", reference_slot="1")
        self.source_records = [
            public_source(
                "source:fishing:day",
                key,
                "fishing",
                "water:lake",
                variant_key="day:slot:2",
                mechanic="fishing",
                probability_kind="exact",
                probability_min=0.002,
                probability_max=0.002,
                probability_basis="per_successful_catch",
                quantity_min=2,
                quantity_max=2,
                quantity_kind="exact",
                place_set_key="places:lake",
                conditions=(room, PublicCondition(1, 0, 0, "gate:time", "time_of_day", value="day")),
            )
        ]
        self.use_records = [public_use("use:quest:slot:3", key, "quest:offering", "quest_requirement", material_slot=3)]
        self.place_records = [
            PublicPlace("places:lake", name, "fixed", "Lake", "zone:lake", name, 1.5, 2.5, 3.5, None, None, copy)
            for name, copy in (("spot:a", None), ("spot:b", None), ("spot:c", "character:angler (1)"))
        ]
        self.parameter_records = [
            MechanismParameter(
                "fishing", 0, "formula", "formula_operand", "fuel_level", 1.0, None, "mechanic_parameter"
            )
        ]

    def statuses(self) -> list[ItemStatus]:
        return self.status_records

    def sources(self) -> list[PublicSource]:
        return self.source_records

    def uses(self) -> list[PublicUse]:
        return self.use_records

    def place_zones(self, key: str | None) -> tuple[PublicPlaceZone, ...]:
        return place_zones(place for place in self.place_records if place.place_set_key == key)

    def parameters(self, key: str | None) -> tuple[MechanismParameter, ...]:
        return tuple(parameter for parameter in self.parameter_records if parameter.mechanic_key == key)


def repository(*keys: str) -> CompleteItems:
    items = [
        make_item(stable_key=key).model_copy(update={"item_db_index": index, "worn_effect_stable_key": "spell:worn"})
        for index, key in enumerate(keys or (KEY,))
    ]
    return CompleteItems(items=items, stats={}, classes={})


def modules(repo: CompleteItems, view: PublicView, budget: int = BUDGET) -> dict[str, str]:
    return item_dataset_modules(repo, view, native_catalog=CATALOG, known_keys=linked(CATALOG), part_budget=budget)


def part_of(modules: dict[str, str], dataset: str, key: str) -> str:
    """The path of the part that the dataset's index names for a key."""
    route = re.search(re.escape(f'["{key}"] = "') + "([0-9a-f]+)", modules[f"{dataset}.lua"])
    assert route is not None, f"{dataset} has no part for {key}"
    return f"{dataset}/{route.group(1)}.lua"


def test_a_fact_holds_its_own_values_and_refers_to_what_it_shares() -> None:
    data = build_item_datasets(repository(), PublicView())

    [source] = data.facts[KEY]["sources"]
    [condition_id] = data.conditions[KEY]
    assert source == {
        "source_key": "source:fishing:day",
        "kind": "fishing",
        "source_stable_key": "water:lake",
        "variant_key": "day:slot:2",
        "mechanic": "fishing",
        "probability_kind": "exact",
        "probability_min": 0.002,
        "probability_max": 0.002,
        "probability_basis": "per_successful_catch",
        "quantity_kind": "exact",
        "quantity_min": 2,
        "quantity_max": 2,
        "place_set_key": "places:lake",
        "conditions": condition_id,
    }
    assert data.conditions[KEY][condition_id] == [
        {
            "gate_key": "gate:room",
            "alternatives": [
                [{"predicate": "room_furnished", "reference_stable_key": "item:furniture", "reference_slot": "1"}]
            ],
        },
        {"gate_key": "gate:time", "alternatives": [[{"predicate": "time_of_day", "value": "day"}]]},
    ]
    assert data.parameters["fishing"] == [
        {
            "gate_key": "formula",
            "predicate": "formula_operand",
            "value": "fuel_level",
            "minimum": 1.0,
            "phase": "mechanic_parameter",
        }
    ]
    assert data.facts[KEY]["usages"] == [
        {
            "use_key": "use:quest:slot:3",
            "kind": "quest_requirement",
            "target_stable_key": "quest:offering",
            "material_slot": 3,
            "quantity_kind": "unknown",
        }
    ]
    assert data.facts[KEY]["status"] == {"disposition": "current", "former_pages": ["Former Sword"]}


def test_alternatives_of_a_gate_nest_in_their_stored_order() -> None:
    view = PublicView()
    view.source_records[0] = replace(
        view.source_records[0],
        conditions=(
            PublicCondition(0, 1, 0, "gate:time", "time_of_day", value="night"),
            PublicCondition(0, 0, 1, "gate:time", "actor_level", actor="player", minimum=5, maximum_inclusive=False),
            PublicCondition(0, 0, 0, "gate:time", "time_of_day", value="day"),
        ),
    )

    data = build_item_datasets(repository(), view)

    [gates] = data.conditions[KEY].values()
    assert gates == [
        {
            "gate_key": "gate:time",
            "alternatives": [
                [
                    {"predicate": "time_of_day", "value": "day"},
                    {"predicate": "actor_level", "actor": "player", "minimum": 5, "maximum_inclusive": False},
                ],
                [{"predicate": "time_of_day", "value": "night"}],
            ],
        }
    ]


def test_places_are_zone_rows_without_points() -> None:
    data = build_item_datasets(repository(), PublicView())

    assert data.places == {
        "places:lake": {
            "zones": [
                {"relation": "fixed", "scene": "Lake", "zone_stable_key": "zone:lake", "place_count": 2},
                {
                    "relation": "fixed",
                    "scene": "Lake",
                    "zone_stable_key": "zone:lake",
                    "source_copy_stable_key": "character:angler (1)",
                    "place_count": 1,
                    "marker_stable_key": "spot:c",
                },
            ]
        }
    }


def test_a_part_names_only_the_keys_without_a_page() -> None:
    written = modules(repository(), PublicView())

    facts = written[part_of(written, "ItemProvenanceV2", KEY)]
    places = written[part_of(written, "Places", "places:lake")]
    assert '["item:furniture"] = "Reliquary Furniture"' in facts
    assert '["character:angler (1)"] = "An Angler"' in places
    for text in (facts, places):
        assert "An Offering" not in text
        assert "The Lake" not in text
        assert "Sword of Flames" not in text


def test_a_key_that_nothing_names_fails_generation() -> None:
    view = PublicView()
    view.use_records[0] = replace(view.use_records[0], target_stable_key="quest:unknown")

    with pytest.raises(ValueError, match="quest:unknown"):
        modules(repository(), view)


def test_records_carry_no_build_and_no_copy_of_their_item() -> None:
    written = modules(repository(), PublicView())

    assert not any("gameBuildId" in text or "item_stable_key" in text for text in written.values())
    item = written[part_of(written, "ItemsV2", KEY)]
    assert '["itemDbIndex"] = 0' in item
    assert "Sword of Flames render (female).png" in item
    assert "Sword of Flames screenshot.png" in item
    assert "Former Sword" in item


def test_changing_one_fact_changes_only_the_parts_of_its_item() -> None:
    keys = [f"item:fixture:{number}" for number in range(40)]
    catalog_view = PublicView(keys[0])
    for key in keys[1:]:
        catalog_view.status_records.append(ItemStatus(key, "current", None))
        catalog_view.source_records.append(
            replace(catalog_view.source_records[0], source_key=f"source:{key}", item_stable_key=key)
        )
    repo = repository(*keys)
    catalog = CATALOG | {key: {"name": key, "page": key} for key in keys}

    def generate() -> dict[str, str]:
        # A budget that spreads the items over several parts.
        return item_dataset_modules(
            repo, catalog_view, native_catalog=catalog, known_keys=linked(catalog), part_budget=6000
        )

    before = generate()
    changed = keys[7]
    position = next(i for i, source in enumerate(catalog_view.source_records) if source.item_stable_key == changed)
    catalog_view.source_records[position] = replace(catalog_view.source_records[position], probability_max=0.5)
    after = generate()

    assert len([path for path in before if path.startswith("ItemProvenanceV2/")]) > 3
    assert {path for path in before if before[path] != after.get(path)} == {
        part_of(before, "ItemProvenanceV2", changed)
    }
    assert set(before) == set(after)


def test_every_key_is_in_the_one_part_its_index_names() -> None:
    keys = [f"item:fixture:{number}" for number in range(40)]
    view = PublicView(keys[0])
    view.status_records += [ItemStatus(key, "current", None) for key in keys[1:]]
    catalog = CATALOG | {key: {"name": key, "page": key} for key in keys}

    written = item_dataset_modules(
        repository(*keys), view, native_catalog=catalog, known_keys=linked(catalog), part_budget=6000
    )

    parts = {path: text for path, text in written.items() if path.startswith("ItemsV2/")}
    assert len(parts) > 3
    assert all(len(text.encode()) <= 6000 for text in parts.values())
    for key in keys:
        holders = [path for path, text in parts.items() if f'["stableKey"] = "{key}"' in text]
        assert holders == [part_of(written, "ItemsV2", key)]


def test_a_record_larger_than_the_part_budget_fails() -> None:
    with pytest.raises(ValueError, match=r"ItemsV2 record cannot fit its 100-byte part budget: item:sword_of_flames"):
        modules(repository(), PublicView(), budget=100)


def test_generation_is_deterministic_for_any_order_of_the_view() -> None:
    view = PublicView()
    view.source_records.append(
        replace(view.source_records[0], source_key="source:fishing:night", variant_key="night:slot:2")
    )
    first = modules(repository(), view)
    view.source_records.reverse()

    assert modules(repository(), view) == first
    assert "source:fishing:night" in first[part_of(first, "ItemProvenanceV2", KEY)]


@pytest.mark.parametrize("defect", ["missing_status", "duplicate_fact", "duplicate_status", "missing_index"])
def test_an_incomplete_or_ambiguous_view_fails(defect: str) -> None:
    repo = repository()
    view = PublicView()
    if defect == "missing_status":
        view.status_records.clear()
    elif defect == "duplicate_fact":
        view.source_records *= 2
    elif defect == "duplicate_status":
        view.status_records *= 2
    elif defect == "missing_index":
        repo.get_items_for_wiki_generation()[0].item_db_index = None

    with pytest.raises(ValueError):
        modules(repo, view)


def test_a_reviewed_notice_must_agree_with_the_status() -> None:
    view = PublicView()
    view.status_records[0] = replace(view.status_records[0], disposition="removed")
    page = LifecyclePage(
        title="Sword of Flames",
        stable_key=KEY,
        state="removed",
        thing="item",
        update="The Update",
        date="2026-10-01",
        patch_notes_url="https://example.com/patch",
        source="Reviewed shipped item identity",
    )
    lifecycle = ContentLifecycle({"Sword of Flames": page}, {}, {})

    item = build_item_datasets(repository(), view, lifecycle=lifecycle).items[KEY]

    assert item["notice"] == {"update": "The Update", "date": "2026-10-01", "url": "https://example.com/patch"}
    view.status_records[0] = replace(view.status_records[0], disposition="current")
    with pytest.raises(ValueError, match="disagrees with canonical"):
        build_item_datasets(repository(), view, lifecycle=lifecycle)


def test_every_effect_survives_without_inventing_an_attack_trigger_for_other_slots() -> None:
    repo = repository()
    item = repo.get_items_for_wiki_generation()[0]
    item.required_slot = "Ring"
    item.weapon_proc_on_hit_stable_key = "spell:proc"
    item.weapon_proc_chance = 0.0
    item.item_effect_on_click_stable_key = "spell:click"
    item.item_skill_use_stable_key = "skill:use"
    item.teach_spell_stable_key = "spell:learn"
    item.teach_skill_stable_key = "skill:learn"
    item.aura_stable_key = "spell:aura"

    effects = {effect["kind"]: effect for effect in build_item_datasets(repo, PublicView()).items[KEY]["effects"]}

    assert set(effects) == {
        "weaponProc",
        "clickEffect",
        "skillUse",
        "teachesSpell",
        "teachesSkill",
        "aura",
        "wornEffect",
    }
    assert effects["weaponProc"] == {"kind": "weaponProc", "spellKey": "spell:proc", "chance": 0.0}
    assert effects["skillUse"]["skillKey"] == "skill:use"


def test_an_outcome_is_indexed_by_the_item_it_yields_even_without_an_item_page() -> None:
    view = PublicView()
    outcome = public_source(
        "acquisition:hidden:slot:1",
        "item:hidden",
        "item_drop",
        KEY,
        probability_kind="exact",
        probability_min=12.5,
        probability_max=12.5,
    )
    view.source_records.append(outcome)
    view.use_records.append(public_use("use:hidden", KEY, "item:hidden", "item_drop", outcome_key=outcome.source_key))
    view.status_records.append(ItemStatus("item:hidden", "current", None))

    data = build_item_datasets(repository(), view)

    assert data.outcomes == {outcome.source_key: "item:hidden"}
    assert "item:hidden" not in data.items
    assert [source["source_key"] for source in data.facts["item:hidden"]["sources"]] == [outcome.source_key]


@pytest.mark.parametrize("outcome_key", ["acquisition:missing", "use:quest:slot:3"])
def test_an_outcome_that_no_source_has_fails(outcome_key: str) -> None:
    view = PublicView()
    view.use_records.append(public_use("use:missing-outcome", KEY, KEY, "smithing", outcome_key=outcome_key))

    with pytest.raises(ValueError, match="Missing canonical acquisition outcomes"):
        modules(repository(), view)


def test_a_field_that_the_format_does_not_declare_fails() -> None:
    record = Record("fixture", (Field("name", TEXT), Field("count", NUMBER, default=1)))

    assert record.encode({"name": "A", "count": 1}) == {"name": "A"}
    assert record.encode({"name": None, "count": 2}) == {"count": 2}
    with pytest.raises(ValueError, match=r"fixture: undeclared fields \['renamed'\]"):
        record.encode({"renamed": "A"})
    with pytest.raises(ValueError, match=r"fixture\.count: expected number"):
        record.encode({"count": "2"})


def test_the_written_files_are_the_generated_modules(tmp_path: Path) -> None:
    written = modules(repository(), PublicView())

    paths = write_item_dataset_modules(
        repository(), PublicView(), tmp_path, native_catalog=CATALOG, known_keys=linked(CATALOG), part_budget=BUDGET
    )

    root = tmp_path / "Erenshor" / "Data"
    files = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8") for path in paths}
    # The written files also hold the item lists, which copy the item records.
    assert {path: text for path, text in files.items() if not path.startswith("ItemLists")} == written
    assert {"ItemsV2.lua", "ItemProvenanceV2.lua", "Places.lua", "ItemLists.lua"} <= set(files)
