"""The item lists of the wiki, such as all weapons, as one dataset keyed by list.

A list row carries the values of its columns, taken from the item record that `ItemsV2` publishes, so a
page that shows a list loads one part instead of every item record. Wording and order belong to
`Module:Erenshor/ItemList`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from erenshor.application.wiki_lua.datasets import dataset_modules
from erenshor.application.wiki_lua.schema import ITEM_LISTS

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

# The item kind of the records whose items each list holds.
LIST_KINDS: Mapping[str, str] = {"weapons": "weapon", "armor": "armor"}

# A list is published in groups, keyed `<list>/<group>`, so that no record outgrows a part. The armor list
# alone is about 600 KB of Lua. Each list groups its rows by the slot, which readers can also filter by.
GROUP_FIELD = "slot"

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
    "effects",
)


def list_row(key: str, record: Mapping[str, object]) -> dict[str, object]:
    """The row of one item: its record's column values, its Standard stats and its class keys."""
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
    return row


def item_list_records(items: Mapping[str, Mapping[str, object]]) -> dict[str, dict[str, object]]:
    """Return the encoded record of each group of each list, keyed `<list>/<group>`, rows in key order."""
    groups: dict[str, list[dict[str, object]]] = {}
    for name, kind in LIST_KINDS.items():
        for key, record in sorted(items.items()):
            if record.get("kind") != kind:
                continue
            group = record.get(GROUP_FIELD)
            if not isinstance(group, str) or not group:
                raise ValueError(f"ItemLists: {key} has no {GROUP_FIELD} to group the {name} list by")
            groups.setdefault(f"{name}/{group}", []).append(list_row(key, record))
    return {key: ITEM_LISTS.encode(key, {"rows": rows}) for key, rows in sorted(groups.items())}


def item_list_modules(
    items: Mapping[str, Mapping[str, object]],
    *,
    native_catalog: Mapping[str, Mapping[str, object]],
    known_keys: Collection[str],
    part_budget: int,
) -> dict[str, str]:
    """Return the modules of the ItemLists dataset by path."""
    return dataset_modules(
        ITEM_LISTS, item_list_records(items), part_budget, known_keys=known_keys, catalog=native_catalog
    )
