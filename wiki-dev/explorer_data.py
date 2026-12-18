"""Generate the local Explorer search index from the same clean game export as the wiki."""

from collections import Counter, defaultdict
from pathlib import Path

from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.domain.value_objects.npc_level import npc_level_bounds
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.zones import ZoneRepository


def coverage(spawns: list[dict[str, object]]) -> dict[str, dict[str, int]]:
    """Count distinct hostile identities at each possible fixed level, keeping gaps."""
    levels: dict[tuple[str, str], set[int]] = defaultdict(set)
    scaling = set()
    for spawn in spawns:
        if spawn["tier"] not in {"enemy", "elite", "boss"} or spawn["friendly"] or not spawn["damageable"]:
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


def explorer_data(path: Path) -> str:
    with DatabaseConnection(path, read_only=True) as db:
        repo = ZoneRepository(db)
        counts = coverage(repo.get_zone_overview_spawns())
        values: dict[str, dict[str, list[str | dict[str, str]]]] = {
            z.stable_key: {"vendors": [], "drops": []} for z in repo.get_all_zones() if z.wiki_page_name is not None
        }
        with db.connect() as conn:
            rows = conn.execute("""
                WITH placed AS (
                    SELECT DISTINCT s.zone_stable_key AS zone,c.stable_key AS actor,
                           c.display_name AS name,c.is_vendor,c.encounter_tier
                    FROM wiki_character_spawns s JOIN characters c ON c.stable_key=s.character_stable_key
                    WHERE s.spawn_chance>0 OR s.source_script IS NOT NULL OR s.is_directly_placed=1
                )
                SELECT zone,'vendors',name,NULL,NULL FROM placed WHERE is_vendor=1
                UNION
                SELECT p.zone,'drops',i.display_name,i.stable_key,p.name FROM placed p
                JOIN loot_drops d ON d.character_stable_key=p.actor
                JOIN items i ON i.stable_key=d.item_stable_key
                WHERE p.encounter_tier IN ('boss','elite') AND d.is_visible=1
                AND d.source_component_is_enabled=1 AND d.drop_probability>0
                AND d.is_common_world_item=0 AND i.wiki_page_name IS NOT NULL
                ORDER BY 1,2,3,4,5
            """)
            for zone, field, value, item, source in rows:
                if zone in values:
                    values[zone][field].append({"key": item, "name": value, "source": source} if item else value)
    return module_text({key: {**fields, "levels": counts.get(key, {})} for key, fields in values.items()})
