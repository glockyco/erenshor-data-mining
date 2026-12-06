"""The Spawns dataset: how often each placed character spawns, when it comes back, and where it stands.

Quest steps print these numbers through templates, so the text follows the game data after an update.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from erenshor.application.wiki_lua.datasets import dataset_modules
from erenshor.application.wiki_lua.schema import SPAWNS

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from pathlib import Path


class SpawnPlacementRepository(Protocol):
    def get_character_spawn_placements(self) -> list[dict[str, object]]: ...


def _number(value: object) -> float | None:
    return None if value is None else float(str(value))


def build_spawn_records(placements: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    """Fold the placements of each character key into its record.

    A placement has `character`, `chance`, `respawn` (seconds with a full group), `resetsOnEntry`, `x` and
    `z`, and `eventX` and `eventZ` for a scripted spawn. Coordinates are kept only for a character with one
    placement: a scripted spawn gives the place of its event, which is where the player goes.
    """
    grouped: dict[str, list[Mapping[str, object]]] = {}
    for placement in placements:
        grouped.setdefault(str(placement["character"]), []).append(placement)
    records: dict[str, dict[str, object]] = {}
    for key, rows in sorted(grouped.items()):
        chances = [value for row in rows if (value := _number(row.get("chance"))) is not None]
        on_entry = [bool(row.get("resetsOnEntry")) for row in rows]
        respawns = [
            value
            for row, entry in zip(rows, on_entry, strict=True)
            if not entry and (value := _number(row.get("respawn"))) is not None
        ]
        values: dict[str, object] = {
            "places": len(rows),
            "chanceMin": min(chances) if chances else None,
            "chanceMax": max(chances) if chances else None,
            "respawnMin": round(min(respawns)) if respawns else None,
            "respawnMax": round(max(respawns)) if respawns else None,
            "respawnOnEntry": any(on_entry),
        }
        if len(rows) == 1:
            row = rows[0]
            x, z = _number(row.get("eventX")), _number(row.get("eventZ"))
            if x is None or z is None:
                x, z = _number(row.get("x")), _number(row.get("z"))
            if x is not None and z is not None:
                values |= {"x": round(x), "z": round(z)}
        records[key] = SPAWNS.encode(key, values)
    return records


def spawn_modules(
    repository: SpawnPlacementRepository, known_keys: Collection[str], *, part_budget: int
) -> dict[str, str]:
    """Return the index and the parts of the dataset by module path."""
    records = build_spawn_records(repository.get_character_spawn_placements())
    return dataset_modules(SPAWNS, records, part_budget, known_keys=known_keys)


def write_spawn_modules(
    repository: SpawnPlacementRepository, known_keys: Collection[str], output_root: Path, *, part_budget: int
) -> list[Path]:
    """Write the dataset to the generation staging tree."""
    paths: list[Path] = []
    for relative, content in spawn_modules(repository, known_keys, part_budget=part_budget).items():
        path = output_root / "Erenshor" / "Data" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        paths.append(path)
    return paths
