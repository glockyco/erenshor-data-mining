"""Build the zone search index from the same export as the directory."""

from collections import Counter, defaultdict
from pathlib import Path
from typing import Protocol

from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.application.wiki_lua.zones import ZoneOverviewRepository
from erenshor.domain.value_objects.npc_level import npc_level_bounds


class ExplorerRepository(ZoneOverviewRepository, Protocol):
    def get_explorer_entries(self) -> list[tuple[str, str, str, str | None, str | None]]: ...


def coverage(spawns: list[dict[str, object]]) -> dict[str, dict[str, int]]:
    """Count distinct hostile identities at each possible fixed level, keeping gaps."""
    levels: dict[tuple[str, str], set[int]] = defaultdict(set)
    scaling = set()
    for spawn in spawns:
        if spawn["tier"] not in {"enemy", "elite", "boss"} or spawn["friendly"] or not spawn["damageable"]:
            continue
        if spawn["incidental"]:
            continue
        key = (str(spawn["zone"]), str(spawn["character"]))
        if spawn["scales"]:
            scaling.add(key)
            continue
        base = int(str(spawn["level"])) + int(str(spawn["levelMod"]))
        low, high = npc_level_bounds(base, bool(spawn["group"]))
        levels[key].update(range(low, high + 1))
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for key, possible in levels.items():
        if key not in scaling:
            counts[key[0]].update(map(str, possible))
    return dict(counts)


def explorer_data(repo: ExplorerRepository) -> str:
    counts = coverage(repo.get_zone_overview_spawns())
    values: dict[str, dict[str, list[str | dict[str, str]]]] = {
        z.stable_key: {"vendors": [], "drops": []} for z in repo.get_all_zones() if z.wiki_page_name is not None
    }
    for zone, field, value, item, source in repo.get_explorer_entries():
        if zone not in values:
            continue
        if field == "vendors":
            values[zone][field].append(value)
        elif field == "drops" and item and source:
            values[zone][field].append({"key": item, "name": value, "source": source})
        else:
            raise ValueError(f"Malformed Explorer entry for {zone}: {value}")
    return module_text({key: {**fields, "levels": counts.get(key, {})} for key, fields in values.items()})


def write_explorer_module(repo: ExplorerRepository, output_root: Path) -> Path:
    path = output_root / "Erenshor" / "Data" / "ExplorerIndex.lua"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(explorer_data(repo), encoding="utf-8")
    return path
