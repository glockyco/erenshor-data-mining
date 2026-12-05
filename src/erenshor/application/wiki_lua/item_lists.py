"""The item lists of the wiki, such as all weapons, as one dataset keyed by list.

A list row carries the values of its columns, taken from the records that `ItemsV2` and `ItemProvenanceV2`
publish, so a page that shows a list loads its list's parts instead of every item record. Wording and
order belong to `Module:Erenshor/ItemList`.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass

from erenshor.application.wiki_lua.datasets import dataset_modules
from erenshor.application.wiki_lua.item_records import classify_uses
from erenshor.application.wiki_lua.schema import ITEM_LISTS

Record = Mapping[str, object]

# The smithing uses whose template has no recipe: Smithing.Combine handles each of these templates by its id.
_TEMPLATE_USES = frozenset({"quality_upgrade", "remove_blessing", "combine_matching"})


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

    @classmethod
    def from_facts(cls, facts: Mapping[str, Record], conditions: Mapping[str, Mapping[str, list]]) -> ItemUses:
        """Read the published facts. `conditions` holds each item's condition sets by id, as its part does."""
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
        return cls(
            kinds=kinds,
            molds=molds,
            required_by={item: tuple(sorted(quests)) for item, quests in required_by.items()},
            unlocks={quest: tuple(sorted(items)) for quest, items in unlocks.items()},
            template_uses=template_uses,
        )

    def quests(self, key: str, record: Record) -> list[str]:
        """The quests that require the item or that reading it starts or completes."""
        quests = set(self.required_by.get(key, ()))
        for field in ("assignQuestOnRead", "completeQuestOnRead"):
            quest = record.get(field)
            if isinstance(quest, str):
                quests.add(quest)
        return sorted(quests)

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
    """A list: which items it holds, and the record field that splits it into groups, if it is large."""

    name: str
    holds: Callable[[str, Record, ItemUses, Mapping[str, Record]], bool]
    group: str | None = None


def _kind(kind: str) -> Callable[[str, Record, ItemUses, Mapping[str, Record]], bool]:
    return lambda _key, record, _uses, _items: record.get("kind") == kind


# A list is published in groups keyed `<list>/<group>` when it would outgrow a part. The armor list alone
# is about 600 KB of Lua, so the weapon and armor lists group their rows by slot.
LISTS: tuple[ItemList, ...] = (
    ItemList("weapons", _kind("weapon"), group="slot"),
    ItemList("armor", _kind("armor"), group="slot"),
    ItemList("auras", _kind("aura")),
    ItemList("consumables", _kind("consumable")),
    ItemList("cosmetics", _kind("cosmetic")),
    # A mold is in the list when smithing uses it: it has a recipe, or a smithing use puts it in the template slot.
    ItemList("molds", lambda key, record, uses, _items: "ingredients" in record or key in uses.molds),
    ItemList("blueprints", lambda key, _record, uses, items: bool(uses.furniture(key, items))),
    ItemList("quest items", lambda key, record, uses, _items: bool(uses.quests(key, record))),
)

# Record fields that a row copies as they are.
_COPIED = (
    "slot",
    "weaponType",
    "shield",
    "wand",
    "bow",
    "itemLevel",
    "damage",
    "weaponDelay",
    "harmonyMod",
    "dissonanceMod",
    "cosmeticEffect",
    "effects",
    "ingredients",
    "rewards",
)


def list_row(key: str, record: Record, uses: ItemUses, items: Mapping[str, Record]) -> dict[str, object]:
    """The row of one item: its record's column values, its Standard stats, its class keys, its quests,
    and for a blueprint the furniture sets that its quests make a vendor sell."""
    row: dict[str, object] = {"item": key}
    for field in _COPIED:
        if field in record:
            row[field] = record[field]
    stats = record.get("stats")
    if isinstance(stats, list):
        standard = next(
            (entry for entry in stats if isinstance(entry, dict) and entry.get("quality") == "Standard"), None
        )
        if standard is not None:
            row["stats"] = standard
    links = record.get("classLinks")
    if isinstance(links, list):
        row["classes"] = [link["stablekey"] for link in links if isinstance(link, dict) and "stablekey" in link]
    row["quests"] = uses.quests(key, record)
    row["furniture"] = uses.furniture(key, items)
    if key in uses.template_uses:
        row["smithing"] = uses.template_uses[key]
    return row


def item_list_records(
    items: Mapping[str, Record], facts: Mapping[str, Record], conditions: Mapping[str, Mapping[str, list]]
) -> dict[str, dict[str, object]]:
    """Return the encoded record of each list, or of each group of a grouped list, rows in key order."""
    uses = ItemUses.from_facts(facts, conditions)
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
            records.setdefault(name, []).append(list_row(key, record, uses, items))
    return {key: ITEM_LISTS.encode(key, {"rows": rows}) for key, rows in sorted(records.items())}


def item_list_modules(
    items: Mapping[str, Record],
    facts: Mapping[str, Record],
    conditions: Mapping[str, Mapping[str, list]],
    *,
    native_catalog: Mapping[str, Mapping[str, object]],
    known_keys: Collection[str],
    part_budget: int,
) -> dict[str, str]:
    """Return the modules of the ItemLists dataset by path."""
    return dataset_modules(
        ITEM_LISTS,
        item_list_records(items, facts, conditions),
        part_budget,
        known_keys=known_keys,
        catalog=native_catalog,
    )


def _rows(record: Record, field: str) -> list[Mapping[str, object]]:
    value = record.get(field, [])
    return [row for row in value if isinstance(row, Mapping)] if isinstance(value, list) else []


def _required_quests(gates: list) -> list[str]:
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
