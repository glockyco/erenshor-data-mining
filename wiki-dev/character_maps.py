"""North-up detail maps with the same projection as the zone articles."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from landmark_maps import ROOT, rotation, terrain

BOUNDS = {
    "FernallaField": (30, -1000, 630, -400),
    "Silkengrass": (-1500, -960, -900, -360),
}


def filename(scene: str) -> str:
    return f"Erenshor {scene} north-up {' '.join(map(str, BOUNDS[scene]))}.jpg"


def spawn_maps(key: str) -> str:
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        by_scene: dict[str, list[str]] = {}
        for scene, x, z in db.execute(
            """SELECT DISTINCT s.scene,s.x,s.z FROM wiki_character_spawns s
               JOIN character_deduplications member ON member.member_stable_key=s.character_stable_key
               JOIN character_deduplications rep ON rep.group_key=member.group_key
               WHERE rep.member_stable_key=? AND s.spawn_chance>0
               ORDER BY s.scene,s.x,s.z""",
            (key,),
        ):
            left, top, right, bottom = BOUNDS[scene]
            c, s = rotation(db, scene)
            u, v = (c * x + s * z - left) / (right - left), (s * x - c * z - top) / (bottom - top)
            if not (0 < u < 1 and 0 < v < 1):
                raise ValueError(f"{key} outside {scene} crop")
            by_scene.setdefault(scene, []).append(f"{100 * u:.4f},{100 * v:.4f}")
        if len(by_scene) < 2:
            raise ValueError(f"Expected multiple scenes for {key}")
        maps = []
        for scene, points in by_scene.items():
            (page,) = db.execute("SELECT wiki_page_name FROM zones WHERE scene_name=?", (scene,)).fetchone()
            maps.append(
                "{{#invoke:Erenshor/Character profile|spawns|"
                + key
                + "|"
                + page
                + "|"
                + filename(scene)
                + "|"
                + ";".join(points)
                + "}}"
            )
        return '<div class="cp-areas">' + "".join(maps) + "</div>"
    finally:
        db.close()


if __name__ == "__main__":
    from seed_reader_maps import upload

    with TemporaryDirectory() as folder:
        sources = {}
        for scene, bounds in BOUNDS.items():
            path = Path(folder) / filename(scene)
            terrain(scene, path, bounds=bounds)
            sources[path.name] = path
        upload(8088, sources)
