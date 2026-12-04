"""The item datasets of the wiki: item records, their public sources and uses, and the places of sources.

The generator writes the public view in the declared formats of `schema.py`. It selects and groups nothing.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Protocol

from erenshor.application.wiki_lua.datasets import dataset_modules
from erenshor.application.wiki_lua.item_records import ItemDataRepository, item_kind, item_record
from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.application.wiki_lua.schema import (
    GATE,
    ITEM,
    ITEM_FACTS,
    ITEM_PROVENANCE,
    ITEMS,
    PARAMETER,
    PLACES,
    schema_data,
)
from erenshor.application.wiki_lua.views import native_reference
from erenshor.domain.value_objects.wiki_filename import picture_file_title
from erenshor.shared.game_constants import ticks_to_seconds

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping
    from pathlib import Path

    from erenshor.domain.entities.item import Item
    from erenshor.domain.value_objects.item_public_view import ItemStatus, PublicCondition, PublicSource, PublicUse
    from erenshor.infrastructure.content_lifecycle import ContentLifecycle, LifecyclePage
    from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository

# The kinds of stable key that name something a page can show by name.
NAMED_KINDS = frozenset({"item", "character", "quest", "zone", "class", "faction", "spell", "skill", "stance"})


class CompleteItemDataRepository(ItemDataRepository, Protocol):
    def get_item_renders(self, stable_key: str) -> dict[str | None, str]: ...


@dataclass(frozen=True, slots=True)
class ItemDatasets:
    """Encoded records by key, with the tables that parts share."""

    items: dict[str, dict[str, object]]
    facts: dict[str, dict[str, object]]
    places: dict[str, dict[str, object]]
    # Each item's sets of conditions by id, and each mechanism's parameters.
    conditions: dict[str, dict[str, list[dict[str, object]]]]
    parameters: dict[str, list[dict[str, object]]]
    outcomes: dict[str, str]


def gates(conditions: Iterable[PublicCondition]) -> list[dict[str, object]]:
    """Nest condition rows as gates of alternatives of conditions, in their stored order."""
    nested: dict[int, dict[int, list[PublicCondition]]] = defaultdict(lambda: defaultdict(list))
    for condition in conditions:
        nested[condition.gate_index][condition.alternative_index].append(condition)
    result: list[dict[str, object]] = []
    for _, alternatives in sorted(nested.items()):
        atoms = [atom for _, group in sorted(alternatives.items()) for atom in group]
        if len({(atom.gate_key, atom.phase) for atom in atoms}) != 1:
            raise ValueError(f"Gate {atoms[0].gate_key} mixes gate keys or phases")
        gate = {
            "gate_key": atoms[0].gate_key,
            "phase": atoms[0].phase,
            "alternatives": [
                [
                    {
                        field: value
                        for field, value in asdict(atom).items()
                        if field not in {"gate_index", "alternative_index", "atom_index", "gate_key", "phase"}
                    }
                    for atom in sorted(group, key=lambda atom: atom.atom_index)
                ]
                for _, group in sorted(alternatives.items())
            ],
        }
        result.append(GATE.encode(gate))
    return result


def _condition_id(encoded: list[dict[str, object]]) -> str:
    return hashlib.sha256(json.dumps(encoded, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _names(keys: Iterable[str], catalog: Mapping[str, Mapping[str, object]]) -> dict[str, str]:
    """The names of the keys that have no page, which the link catalog therefore lacks."""
    names: dict[str, str] = {}
    for key in sorted(set(keys)):
        kind = key.partition(":")[0]
        if kind not in NAMED_KINDS:
            continue
        reference = native_reference(key, catalog, kind=kind)
        name = reference["name"]
        if not isinstance(name, str) or not name:
            raise ValueError(f"{key}: missing name")
        if "page" not in reference:
            names[key] = name
        elif not isinstance(reference["page"], str) or not reference["page"]:
            raise ValueError(f"{key}: invalid page")
    return names


def _effects(item: Item) -> list[dict[str, object]]:
    effects: list[dict[str, object]] = []
    weapon_trigger = (
        "Cast"
        if item.required_slot == "Bracer"
        else "Bash"
        if item.shield
        else "Attack"
        if item.required_slot in {"Primary", "Secondary", "PrimaryOrSecondary"}
        else None
    )
    fields = (
        ("weaponProc", "weapon_proc_on_hit_stable_key", "weapon_proc_chance", weapon_trigger),
        ("wandEffect", "wand_effect_stable_key", "wand_proc_chance", "Attack"),
        ("bowEffect", "bow_effect_stable_key", "bow_proc_chance", "Attack"),
        ("clickEffect", "item_effect_on_click_stable_key", None, "Click"),
        ("skillUse", "item_skill_use_stable_key", None, "Click"),
        ("teachesSpell", "teach_spell_stable_key", None, "Learn"),
        ("teachesSkill", "teach_skill_stable_key", None, "Learn"),
        ("aura", "aura_stable_key", None, "Aura"),
        ("wornEffect", "worn_effect_stable_key", None, "Worn"),
    )
    for kind, attribute, chance_attribute, trigger in fields:
        key = getattr(item, attribute)
        if key is None:
            continue
        row: dict[str, object] = {
            "kind": kind,
            "skillKey" if kind in {"skillUse", "teachesSkill"} else "spellKey": key,
        }
        if trigger is not None:
            row["trigger"] = trigger
        if chance_attribute is not None:
            chance = getattr(item, chance_attribute)
            if chance is not None:
                row["chance"] = chance
        if kind == "clickEffect":
            # Clicking casts for the item's own time, not the spell's (design D14).
            row["castTimeSeconds"] = ticks_to_seconds(item.spell_cast_time or 0)
        effects.append(row)
    return effects


def _notices(lifecycle: ContentLifecycle | None) -> dict[str, LifecyclePage]:
    pages: dict[str, LifecyclePage] = {}
    for page in lifecycle.pages.values() if lifecycle is not None else ():
        if page.stable_key is not None and page.stable_key.startswith("item:"):
            if page.stable_key in pages and pages[page.stable_key] != page:
                raise ValueError(f"{page.stable_key}: conflicting reviewed lifecycle notices")
            pages[page.stable_key] = page
    return pages


def build_item_datasets(
    item_repo: CompleteItemDataRepository,
    public_view: ItemPublicViewRepository,
    *,
    class_display_names: Mapping[str, str] | None = None,
    lifecycle: ContentLifecycle | None = None,
) -> ItemDatasets:
    """Encode the public view and the item records without selecting or wording their facts."""
    article_items = sorted(item_repo.get_items_for_wiki_generation(), key=lambda value: value.stable_key)
    sources_by_item: defaultdict[str, list[PublicSource]] = defaultdict(list)
    uses_by_item: defaultdict[str, list[PublicUse]] = defaultdict(list)
    fact_keys: set[str] = set()
    referenced_outcomes: set[str] = set()
    for use in public_view.uses():
        if use.use_key in fact_keys:
            raise ValueError(f"{use.item_stable_key}: duplicate canonical fact identity")
        fact_keys.add(use.use_key)
        uses_by_item[use.item_stable_key].append(use)
        if use.outcome_key is not None:
            referenced_outcomes.add(use.outcome_key)
    outcomes: dict[str, str] = {}
    for source in public_view.sources():
        if source.source_key in fact_keys:
            raise ValueError(f"{source.item_stable_key}: duplicate canonical fact identity")
        fact_keys.add(source.source_key)
        sources_by_item[source.item_stable_key].append(source)
        if source.source_key in referenced_outcomes:
            outcomes[source.source_key] = source.item_stable_key
    missing_outcomes = referenced_outcomes - outcomes.keys()
    if missing_outcomes:
        raise ValueError(f"Missing canonical acquisition outcomes: {', '.join(sorted(missing_outcomes))}")
    statuses: dict[str, ItemStatus] = {}
    for found in public_view.statuses():
        if found.item_stable_key in statuses:
            raise ValueError(f"{found.item_stable_key}: duplicate canonical disposition identity")
        statuses[found.item_stable_key] = found

    facts: dict[str, dict[str, object]] = {}
    conditions: dict[str, dict[str, list[dict[str, object]]]] = {}
    parameters: dict[str, list[dict[str, object]]] = {}
    place_sets: set[str] = set()
    for key in sorted(
        set(sources_by_item) | set(uses_by_item) | set(statuses) | {item.stable_key for item in article_items}
    ):
        status = statuses.get(key)
        if status is None:
            raise ValueError(f"{key}: missing canonical disposition")
        sets: dict[str, list[dict[str, object]]] = {}

        def row(fact: PublicSource | PublicUse, sets: dict[str, list[dict[str, object]]] = sets) -> dict[str, object]:
            values = asdict(fact)
            del values["item_stable_key"]
            encoded = gates(fact.conditions)
            values["conditions"] = None
            if encoded:
                values["conditions"] = _condition_id(encoded)
                sets[values["conditions"]] = encoded
            if fact.place_set_key is not None:
                place_sets.add(fact.place_set_key)
            if fact.mechanic is not None and fact.mechanic not in parameters:
                parameters[fact.mechanic] = [
                    PARAMETER.encode(
                        {field: value for field, value in asdict(parameter).items() if field not in _PARAMETER_ORDER}
                    )
                    for parameter in public_view.parameters(fact.mechanic)
                ]
            return values

        status_record = asdict(status)
        del status_record["item_stable_key"]
        facts[key] = ITEM_PROVENANCE.encode(
            key,
            {
                "sources": [row(value) for value in sorted(sources_by_item[key], key=lambda value: value.source_key)],
                "usages": [row(value) for value in sorted(uses_by_item[key], key=lambda value: value.use_key)],
                "status": status_record,
            },
        )
        conditions[key] = sets

    notices = _notices(lifecycle)
    items: dict[str, dict[str, object]] = {}
    for item in article_items:
        if not item.wiki_page_name:
            continue
        key = item.stable_key
        if key in items:
            raise ValueError(f"Duplicate ItemsV2 identity: {key}")
        if item.item_db_index is None:
            raise ValueError(f"{key}: missing item_db_index")
        record = item_record(
            item,
            item_repo.get_item_stats(key),
            item_repo.get_item_classes(key),
            item_repo.get_crafting_recipe(key),
            class_display_names,
            zone_restrictions=[
                (use.target_stable_key, use.mechanic or "")
                for use in uses_by_item[key]
                if use.kind == "zone_restriction" and use.target_stable_key is not None
            ],
        )
        record.update(
            stableKey=key,
            kind=str(item_kind(item)),
            itemDbIndex=item.item_db_index,
            aliases=list(statuses[key].former_pages),
            screenshot=picture_file_title("screenshot", item.image_name, item.display_name, item.item_name),
            renders=[
                {"title": title, **({"body": body} if body is not None else {})}
                for body, title in sorted(item_repo.get_item_renders(key).items(), key=lambda pair: pair[1])
            ],
            effects=_effects(item),
            fuelLevel=item.fuel_level,
            mining=item.mining,
            cosmeticEffect=item.cosmetic_effect,
            furnitureSet=None if item.furniture_set is None else bool(item.furniture_set),
            auctionable=None if item.is_auctionable is None else bool(item.is_auctionable),
        )
        notice = notices.get(key)
        if notice is not None:
            if notice.state != statuses[key].disposition:
                raise ValueError(f"{key}: reviewed notice disagrees with canonical disposition")
            record["notice"] = {
                "update": notice.update,
                "date": notice.date,
                "url": notice.patch_notes_url,
                "chat": True if notice.chat else None,
            }
        items[key] = ITEMS.encode(key, record)

    places = {
        key: PLACES.encode(
            key,
            {
                "zones": [
                    {
                        "relation": zone.relation,
                        "scene": zone.scene,
                        "zone_stable_key": zone.zone_stable_key,
                        "player_level_min": zone.player_level_min,
                        "player_level_max": zone.player_level_max,
                        "source_copy_stable_key": zone.source_copy_stable_key,
                        "place_count": zone.place_count,
                        "marker_stable_key": zone.marker_stable_key,
                        "conditions": gates(zone.conditions),
                    }
                    for zone in public_view.place_zones(key)
                ]
            },
        )
        for key in sorted(place_sets)
    }
    return ItemDatasets(items, facts, places, conditions, parameters, dict(sorted(outcomes.items())))


# A parameter's mechanism is the key of its table, and its index is its position in the list.
_PARAMETER_ORDER = frozenset({"mechanic_key", "parameter_index"})


def item_dataset_modules(
    item_repo: CompleteItemDataRepository,
    public_view: ItemPublicViewRepository,
    *,
    native_catalog: Mapping[str, Mapping[str, object]],
    known_keys: Collection[str],
    class_display_names: Mapping[str, str] | None = None,
    lifecycle: ContentLifecycle | None = None,
    part_budget: int,
) -> dict[str, str]:
    """Return every module of the item datasets and of the published declarations by path."""
    data = build_item_datasets(item_repo, public_view, class_display_names=class_display_names, lifecycle=lifecycle)

    def item_part(rows: dict[str, dict[str, object]]) -> dict[str, object]:
        return {"names": _names((key for row in rows.values() for key in ITEM.keys(row)), native_catalog)}

    def facts_part(rows: dict[str, dict[str, object]]) -> dict[str, object]:
        sets = {id_: gates_ for key in rows for id_, gates_ in data.conditions[key].items()}
        mechanics = {
            str(fact["mechanic"])
            for row in rows.values()
            for fact in (*_rows(row, "sources"), *_rows(row, "usages"))
            if "mechanic" in fact
        }
        keys = [key for row in rows.values() for key in ITEM_FACTS.keys(row)]
        keys += [key for gates_ in sets.values() for gate in gates_ for key in GATE.keys(gate)]
        return {
            "conditions": dict(sorted(sets.items())),
            "mechanism_parameters": {
                mechanic: data.parameters[mechanic] for mechanic in sorted(mechanics) if data.parameters[mechanic]
            },
            "names": _names(keys, native_catalog),
        }

    def places_part(rows: dict[str, dict[str, object]]) -> dict[str, object]:
        return {"names": _names((key for row in rows.values() for key in PLACES.record.keys(row)), native_catalog)}

    modules = dataset_modules(ITEMS, data.items, part_budget, known_keys=known_keys, part=item_part)
    modules |= dataset_modules(
        ITEM_PROVENANCE,
        data.facts,
        part_budget,
        known_keys=known_keys,
        part=facts_part,
        index={"outcomes": data.outcomes},
    )
    modules |= dataset_modules(PLACES, data.places, part_budget, known_keys=known_keys, part=places_part)
    modules["Schema.lua"] = module_text(schema_data())
    return dict(sorted(modules.items()))


def _rows(record: Mapping[str, object], field: str) -> list[dict[str, object]]:
    value = record.get(field, [])
    return value if isinstance(value, list) else []


def write_item_dataset_modules(
    item_repo: CompleteItemDataRepository,
    public_view: ItemPublicViewRepository,
    output_root: Path,
    *,
    native_catalog: Mapping[str, Mapping[str, object]],
    known_keys: Collection[str],
    class_display_names: Mapping[str, str] | None = None,
    lifecycle: ContentLifecycle | None = None,
    part_budget: int,
) -> list[Path]:
    """Write the item datasets to the generation staging tree."""
    modules = item_dataset_modules(
        item_repo,
        public_view,
        native_catalog=native_catalog,
        known_keys=known_keys,
        class_display_names=class_display_names,
        lifecycle=lifecycle,
        part_budget=part_budget,
    )
    paths: list[Path] = []
    for relative, content in modules.items():
        path = output_root / "Erenshor" / "Data" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        paths.append(path)
    return paths
