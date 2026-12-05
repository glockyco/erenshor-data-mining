"""The item lists of the wiki, such as all weapons, as one dataset keyed by list.

A list row carries the values of its columns, taken from the records that `ItemsV2` and `ItemProvenanceV2`
publish, so a page that shows a list loads its list's parts instead of every item record. Wording and
order belong to `Module:Erenshor/ItemList`.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from erenshor.application.wiki_lua.datasets import NAMED_KINDS, dataset_modules
from erenshor.application.wiki_lua.item_records import classify_uses
from erenshor.application.wiki_lua.schema import ITEM_LISTS

if TYPE_CHECKING:
    from erenshor.domain.value_objects.progression import ProgressionQuestItem

Record = Mapping[str, object]

# The smithing uses whose template has no recipe: Smithing.Combine handles each of these templates by its id.
_TEMPLATE_USES = frozenset({"quality_upgrade", "remove_blessing", "combine_matching"})

# The relations by which a quest needs an item that `Module:Erenshor/Requirement` has a wording for.
# A relation outside this list fails generation, so that the quest item list never meets a use it cannot word.
ITEM_USE_RELATIONS = frozenset(
    {
        "required item",
        "read",
        "held",
        "equipped",
        "key",
        "material",
        "mold",
        "summoned with",
        "casts",
        "release",
        "created by",
        "room furnished",
        "planning slot",
        "contained in",
        "converted from",
        "teaches",
    }
)


@dataclass(frozen=True, slots=True)
class ItemUses:
    """What the item datasets say about how items are used, read once for every list."""

    kinds: Mapping[str, set[str]]
    molds: set[str]
    # The quests that require each item, and the items that a vendor sells once each quest is done.
    required_by: Mapping[str, tuple[str, ...]]
    unlocks: Mapping[str, tuple[str, ...]]
    # What each forge template without a recipe does to the item put in with it, such as quality_upgrade.
    template_uses: Mapping[str, str]
    # How each quest that needs an item on every way uses it: (quest, relation, node of the use).
    quest_needs: Mapping[str, tuple[tuple[str, str, str], ...]]

    @classmethod
    def from_facts(
        cls,
        facts: Mapping[str, Record],
        conditions: Mapping[str, Mapping[str, Sequence[object]]],
        quest_items: Sequence[ProgressionQuestItem] = (),
    ) -> ItemUses:
        """Read the published facts and the quest items of the progression graph.

        `conditions` holds each item's condition sets by id, as its part does.
        """
        rows: list[tuple[str, str, str | None, str | None]] = []
        required_by: defaultdict[str, set[str]] = defaultdict(set)
        unlocks: defaultdict[str, set[str]] = defaultdict(set)
        template_uses: dict[str, str] = {}
        for item, record in facts.items():
            for use in _rows(record, "usages"):
                target = use.get("target_stable_key")
                target = target if isinstance(target, str) else None
                mechanic = use.get("mechanic")
                rows.append((item, str(use.get("kind")), mechanic if isinstance(mechanic, str) else None, target))
                if use.get("kind") == "quest_requirement" and target is not None:
                    required_by[item].add(target)
                if (
                    use.get("kind") == "smithing"
                    and isinstance(mechanic, str)
                    and mechanic in _TEMPLATE_USES
                    and target is not None
                ):
                    template_uses[target] = mechanic
            for source in _rows(record, "sources"):
                if source.get("kind") == "vendor":
                    for unlocking in _required_quests(conditions.get(item, {}).get(str(source.get("conditions")), [])):
                        unlocks[unlocking].add(item)
        kinds, molds = classify_uses(rows)
        quest_needs: defaultdict[str, set[tuple[str, str, str]]] = defaultdict(set)
        for need in quest_items:
            if need.relation not in ITEM_USE_RELATIONS:
                raise ValueError(f"ItemLists: no wording for the use {need.relation!r} of {need.item_stable_key}")
            quest_needs[need.item_stable_key].add((need.quest_stable_key, need.relation, need.user_stable_key))
        return cls(
            kinds=kinds,
            molds=molds,
            required_by={item: tuple(sorted(quests)) for item, quests in required_by.items()},
            unlocks={quest: tuple(sorted(items)) for quest, items in unlocks.items()},
            template_uses=template_uses,
            quest_needs={item: tuple(sorted(needs)) for item, needs in quest_needs.items()},
        )

    def quests(self, key: str, record: Record) -> list[str]:
        """The quests that require the item or that inspecting it starts or completes."""
        quests = set(self.required_by.get(key, ()))
        for field in ("assignQuestOnRead", "completeQuestOnRead"):
            quest = record.get(field)
            if isinstance(quest, str):
                quests.add(quest)
        return sorted(quests)

    def needs(self, key: str, record: Record) -> list[dict[str, str]]:
        """How each quest needs the item: the uses that the progression graph finds on every way of the
        quest, and a quest that requires the item or that inspecting it starts or completes, which the
        graph leaves out when no way of the quest can be done."""
        found = set(self.quest_needs.get(key, ()))
        covered = {quest for quest, _relation, _user in found}
        for quest in self.required_by.get(key, ()):
            if quest not in covered:
                found.add((quest, "required item", quest))
        starts, completes = record.get("assignQuestOnRead"), record.get("completeQuestOnRead")
        if isinstance(starts, str) and starts not in covered:
            found.add((starts, "read", f"quest_start:{starts}"))
        if isinstance(completes, str) and completes not in covered:
            found.add((completes, "read", completes))
        return [{"quest": quest, "relation": relation, "key": user} for quest, relation, user in sorted(found)]

    def furniture(self, key: str, items: Mapping[str, Record]) -> list[str]:
        """The furniture sets that a vendor sells once a quest that requires the blueprint is done."""
        return sorted(
            reward
            for quest in self.required_by.get(key, ())
            for reward in self.unlocks.get(quest, ())
            if items.get(reward, {}).get("furnitureSet") is True
        )


@dataclass(frozen=True, slots=True)
class ItemList:
    """A list: which items it holds, the row fields its columns read, and the record field that splits
    it into groups, if it is large."""

    name: str
    holds: Callable[[str, Record, ItemUses, Mapping[str, Record]], bool]
    fields: frozenset[str]
    group: str | None = None


def _kind(kind: str) -> Callable[[str, Record, ItemUses, Mapping[str, Record]], bool]:
    return lambda _key, record, _uses, _items: record.get("kind") == kind


_EQUIPMENT = frozenset({"slot", "itemLevel", "stats", "effects", "classes"})

# A list is published in groups keyed `<list>/<group>` when it would outgrow a part. The armor list alone
# is about 600 KB of Lua, so the weapon and armor lists group their rows by slot.
LISTS: tuple[ItemList, ...] = (
    ItemList(
        "weapons",
        _kind("weapon"),
        _EQUIPMENT | {"weaponType", "shield", "wand", "bow", "damage", "weaponDelay", "harmonyMod", "dissonanceMod"},
        group="slot",
    ),
    ItemList("armor", _kind("armor"), _EQUIPMENT, group="slot"),
    ItemList("auras", _kind("aura"), frozenset({"effects", "classes"})),
    ItemList("consumables", _kind("consumable"), frozenset({"effects"})),
    ItemList("cosmetics", _kind("cosmetic"), frozenset({"cosmeticEffect"})),
    # A mold is in the list when smithing uses it: it has a recipe, or a smithing use puts it in the template slot.
    ItemList(
        "molds",
        lambda key, record, uses, _items: "ingredients" in record or key in uses.molds,
        frozenset({"ingredients", "rewards", "smithing"}),
    ),
    ItemList(
        "blueprints",
        lambda key, _record, uses, items: bool(uses.furniture(key, items)),
        frozenset({"quests", "furniture"}),
    ),
    ItemList("quest items", lambda key, record, uses, _items: bool(uses.needs(key, record)), frozenset({"needs"})),
)


def list_row(
    key: str, record: Record, uses: ItemUses, items: Mapping[str, Record], fields: Collection[str]
) -> dict[str, object]:
    """The row of one item with the fields of its list: record values as they are, the Standard stats,
    the class keys, the quests that require it, how each quest needs it, the furniture sets that a
    blueprint's quests make a vendor sell, and what a template without a recipe does."""
    values: dict[str, Callable[[], object]] = {
        "stats": lambda: _standard_stats(record),
        "classes": lambda: [
            link["stablekey"] for link in _rows(record, "classLinks") if isinstance(link.get("stablekey"), str)
        ],
        "quests": lambda: uses.quests(key, record),
        "needs": lambda: uses.needs(key, record),
        "furniture": lambda: uses.furniture(key, items),
        "smithing": lambda: uses.template_uses.get(key),
    }
    row: dict[str, object] = {"item": key}
    for field in sorted(fields):
        value = values[field]() if field in values else record.get(field)
        if value is not None:
            row[field] = value
    return row


def _standard_stats(record: Record) -> Mapping[str, object] | None:
    return next((entry for entry in _rows(record, "stats") if entry.get("quality") == "Standard"), None)


def item_list_records(
    items: Mapping[str, Record],
    facts: Mapping[str, Record],
    conditions: Mapping[str, Mapping[str, Sequence[object]]],
    quest_items: Sequence[ProgressionQuestItem] = (),
) -> dict[str, dict[str, object]]:
    """Return the encoded record of each list, or of each group of a grouped list, rows in key order."""
    uses = ItemUses.from_facts(facts, conditions, quest_items)
    records: dict[str, list[dict[str, object]]] = {}
    for item_list in LISTS:
        for key, record in sorted(items.items()):
            if not item_list.holds(key, record, uses, items):
                continue
            name = item_list.name
            if item_list.group is not None:
                group = record.get(item_list.group)
                if not isinstance(group, str) or not group:
                    raise ValueError(f"ItemLists: {key} has no {item_list.group} to group the {name} list by")
                name = f"{name}/{group}"
            records.setdefault(name, []).append(list_row(key, record, uses, items, item_list.fields))
    return {key: ITEM_LISTS.encode(key, {"rows": rows}) for key, rows in sorted(records.items())}


def item_list_modules(
    items: Mapping[str, Record],
    facts: Mapping[str, Record],
    conditions: Mapping[str, Mapping[str, Sequence[object]]],
    quest_items: Sequence[ProgressionQuestItem] = (),
    *,
    native_catalog: Mapping[str, Mapping[str, object]],
    node_names: Mapping[str, str],
    known_keys: Collection[str],
    part_budget: int,
) -> dict[str, str]:
    """Return the modules of the ItemLists dataset by path.

    `node_names` names the progression nodes that a quest's use of an item names and that have no
    native identity, such as a door or a faction standing.
    """

    def part(rows: dict[str, dict[str, object]]) -> dict[str, object]:
        nodes = {
            key
            for row in rows.values()
            for list_row in _rows(row, "rows")
            for need in _rows(list_row, "needs")
            if isinstance(key := need.get("key"), str) and key.partition(":")[0] not in NAMED_KINDS
        }
        return {"names": {key: node_names[key] for key in sorted(nodes)}}

    return dataset_modules(
        ITEM_LISTS,
        item_list_records(items, facts, conditions, quest_items),
        part_budget,
        known_keys=known_keys,
        catalog=native_catalog,
        part=part,
    )


def _rows(record: Record, field: str) -> list[Mapping[str, object]]:
    value = record.get(field, [])
    return [row for row in value if isinstance(row, Mapping)] if isinstance(value, list) else []


def _required_quests(gates: Sequence[object]) -> list[str]:
    """The quests that a set of conditions requires: each gate with one alternative that needs a quest done."""
    quests: list[str] = []
    for gate in gates:
        alternatives = gate.get("alternatives", []) if isinstance(gate, Mapping) else []
        if len(alternatives) != 1:
            continue
        for atom in alternatives[0]:
            reference = atom.get("reference_stable_key") if isinstance(atom, Mapping) else None
            if atom.get("predicate") == "quest_done" and isinstance(reference, str):
                quests.append(reference)
    return quests
