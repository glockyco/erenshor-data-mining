"""North-up detail maps with the same projection as the zone articles."""

import json
import math
import sqlite3
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

from landmark_maps import ROOT, rotation, terrain

BOUNDS = {
    # Include the central junction and both paths to the platform.
    "PlaneOfSoluna": (-590, 775, -150, 1215),
    "FernallaField": (30, -1000, 630, -400),
    "Silkengrass": (-1500, -960, -900, -360),
}


Bounds = tuple[int, int, int, int]


def filename(scene: str, bounds: Bounds) -> str:
    return f"Erenshor {scene} north-up {' '.join(map(str, bounds))}.jpg"


def crop(points: list[tuple[float, float]]) -> Bounds:
    xs, ys = zip(*points, strict=True)
    width = max(240, math.ceil(max(max(xs) - min(xs), max(ys) - min(ys)) * 1.3))
    left = round((min(xs) + max(xs) - width) / 2)
    top = round((min(ys) + max(ys) - width) / 2)
    return left, top, left + width, top + width


def sites(db: sqlite3.Connection, key: str) -> dict[str, list[tuple[float, float]]]:
    groups: dict[str, list[tuple[float, float]]] = {}
    for scene, x, z in db.execute(
        """SELECT DISTINCT s.scene,s.x,s.z FROM wiki_character_spawns s
           JOIN character_deduplications member ON member.member_stable_key=s.character_stable_key
           JOIN character_deduplications rep ON rep.group_key=member.group_key
           WHERE rep.member_stable_key=? AND s.spawn_chance>0
           ORDER BY s.scene,s.x,s.z""",
        (key,),
    ):
        groups.setdefault(scene, []).append((x, z))
    return groups


def project(db: sqlite3.Connection, scene: str, points: list[tuple[float, float]]) -> tuple[Bounds, list[str]]:
    c, s = rotation(db, scene)
    positions = [(c * x + s * z, s * x - c * z) for x, z in points]
    bounds = BOUNDS.get(scene)
    if not bounds or not all(bounds[0] < x < bounds[2] and bounds[1] < y < bounds[3] for x, y in positions):
        bounds = crop(positions)
    left, top, right, bottom = bounds
    return bounds, [
        f"{100 * (x - left) / (right - left):.4f},{100 * (y - top) / (bottom - top):.4f}" for x, y in positions
    ]


@cache
def world_positions() -> dict[str, dict[str, float]]:
    return json.loads((ROOT / "src/maps/src/lib/data/zone-positions.json").read_text())


def map_camera(scene: str, bounds: Bounds) -> tuple[float, float, float]:
    """Fit the north-up detail crop in a 280px map viewport at deck.gl's 2**zoom scale."""
    offset = world_positions()[scene]
    left, top, right, bottom = bounds
    x = offset["worldX"] + (left + right) / 2
    y = offset["worldY"] + (top + bottom) / 2
    zoom = math.log2(280 / max(right - left, bottom - top))
    if not all(map(math.isfinite, (x, y, zoom))) or not -6 <= zoom <= 4:
        raise ValueError(f"Invalid interactive map view for {scene}")
    return round(x, 2), round(y, 2), round(zoom, 2)


def spawn_maps(key: str, counts: dict[str, int]) -> str:
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        by_scene = sites(db, key)
        if not by_scene:
            raise ValueError(f"No sites for {key}")
        maps = {}
        for scene, coords in by_scene.items():
            bounds, points = project(db, scene, coords)
            (page,) = db.execute("SELECT wiki_page_name FROM zones WHERE scene_name=?", (scene,)).fetchone()
            if counts.get(page) != len(points) or page in maps:
                raise ValueError(f"Check {key} site count in {page}")
            maps[page] = (
                "{{#invoke:Erenshor/Character profile|spawns|"
                + key
                + "|"
                + page
                + "|"
                + filename(scene, bounds)
                + "|"
                + ";".join(points)
                + "|"
                + "|".join(map(str, map_camera(scene, bounds)))
                + "}}"
            )
        if maps.keys() != counts.keys():
            raise ValueError(f"Check zones for {key}")
        layout = "cp-areas cp-trio" if len(maps) == 3 else "cp-areas"
        return f'<div class="{layout}">' + "".join(maps[name] for name in counts) + "</div>"
    finally:
        db.close()


def locator_files(folder: Path) -> dict[str, Path]:
    sources = {}
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        reviews = json.loads((ROOT / "wiki-dev/hubs/profiles/review.json").read_text())
        for info in reviews.values():
            if "map_key" not in info:
                continue
            for scene, points in sites(db, info["map_key"]).items():
                bounds, _ = project(db, scene, points)
                path = Path(folder) / filename(scene, bounds)
                terrain(scene, path, bounds=bounds)
                sources[path.name] = path
    finally:
        db.close()
    return sources


if __name__ == "__main__":
    from seed_reader_maps import upload

    with TemporaryDirectory() as folder:
        upload(8088, locator_files(Path(folder)))
