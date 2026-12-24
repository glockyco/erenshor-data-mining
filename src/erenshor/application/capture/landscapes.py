"""Plan and photograph zone views using the local MapTileCapture server."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageStat
from websockets.sync.client import connect

from .constants import WS_PORT
from .wine import wine_path

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path


def plan_zone(db: sqlite3.Connection, scene: str) -> dict[str, Any]:
    """Visit a high-traffic landing, scout every entrance, then frame boss approaches and panoramas."""
    arrivals = db.execute(
        """
        SELECT landing_position_x, landing_position_y, landing_position_z, use_sun_in_new_zone
        FROM zone_line_connections
        WHERE is_usable=1 AND destination_zone_stable_key=(SELECT stable_key FROM zones WHERE scene_name=?)
          AND landing_position_x IS NOT NULL AND landing_position_y IS NOT NULL AND landing_position_z IS NOT NULL
        GROUP BY 1,2,3,4 ORDER BY count(*) DESC,1,2,3,4
    """,
        (scene,),
    ).fetchall()
    if not arrivals:
        raise ValueError(f"{scene} has no known usable landing")
    actors = db.execute(
        """
        SELECT s.x,s.y,s.z,c.encounter_tier,c.display_name FROM wiki_character_spawns s
        JOIN characters c ON c.stable_key=s.character_stable_key
        WHERE s.scene=? AND s.x IS NOT NULL AND s.y IS NOT NULL AND s.z IS NOT NULL
        ORDER BY c.display_name,s.x,s.y,s.z
    """,
        (scene,),
    ).fetchall()
    if not actors:
        raise ValueError(f"{scene} has no recorded subjects")
    center = [sum(a[i] for a in actors) / len(actors) for i in range(3)]
    landing = list(arrivals[0][:3])
    sun = bool(arrivals[0][3])
    views: list[dict[str, Any]] = []

    def add(label: str, origin: list[float], target: list[float], height: float, approach: float = 0) -> None:
        if origin != target:
            views.append(
                {
                    "label": label,
                    "origin": origin,
                    "target": target,
                    "height": height,
                    "approach": approach,
                    "width": 960,
                    "fov": 55,
                    "hour": 12 if sun else -1,
                }
            )

    for x, y, z, _ in arrivals:
        for h in (1.65, 32, 72) if sun else (1.65, 8):
            add("Arrival", [x, y, z], center, h)
    # Multiple encounters can use exactly the same spawn point. Keep all candidates
    # in the plan without spending the view budget on identical camera paths.
    approaches: dict[tuple[float, float, float], set[str]] = {}
    for x, y, z, tier, name in actors:
        if tier == "boss":
            approaches.setdefault((x, y, z), set()).add(name)
    for position, names in approaches.items():
        label = "Approach to " + " / ".join(sorted(names))
        for distance in (18, 55):
            add(label, landing, list(position), distance * 0.32 if sun else 4, distance)
    x, y, z = center
    radius = min(490 if sun else 100, max(12, max(math.hypot(a[0] - x, a[2] - z) for a in actors) * 0.6))
    for i in range(6):
        angle = i * math.pi / 3
        add("Panorama", [x + radius * math.cos(angle), y, z + radius * math.sin(angle)], center, min(85, radius * 0.42))
    return {"type": "capture_view", "scene": scene, "landing": landing, "sun": sun, "views": views}


def plan_encounter(
    db: sqlite3.Connection, scene: str, character: str, landing: tuple[float, float, float], spawn: str | None = None
) -> dict[str, Any]:
    """Scout around one spawn with the player on reviewed nearby ground for native point lights."""
    if len(landing) != 3 or not all(math.isfinite(v) for v in landing):
        raise ValueError("Supply finite player coordinates")
    rows = db.execute(
        """
        SELECT DISTINCT s.x,s.y,s.z,c.display_name FROM wiki_character_spawns s
        JOIN characters c ON c.stable_key=s.character_stable_key
        WHERE s.scene=? AND s.character_stable_key=? AND (? IS NULL OR s.spawn_point_stable_key=?)
          AND (s.spawn_chance IS NULL OR s.spawn_chance>0)
          AND s.x IS NOT NULL AND s.y IS NOT NULL AND s.z IS NOT NULL
        """,
        (scene, character, spawn, spawn),
    ).fetchall()
    if len(rows) != 1:
        raise ValueError(
            f"Expected one eligible placement for {character} in {scene}, found {len(rows)}. Check --spawn."
        )
    x, y, z, name = rows[0]
    sun = db.execute(
        """SELECT DISTINCT use_sun_in_new_zone FROM zone_line_connections
           WHERE is_usable=1 AND destination_zone_stable_key=(SELECT stable_key FROM zones WHERE scene_name=?)""",
        (scene,),
    ).fetchall()
    if len(sun) != 1 or sun[0][0] is None:
        raise ValueError(f"Ambiguous or missing arrival lighting for {scene}")
    views = []
    for i in range(8):
        angle = i * math.pi / 4
        for radius, height in ((8, 2.4), (14, 3.8)):
            views.append(
                {
                    "label": f"{name} from angle {i + 1} at {radius} units",
                    "origin": [x + radius * math.cos(angle), y + height, z + radius * math.sin(angle)],
                    "target": [x, y + 1.2, z],
                    "height": 0,
                    "approach": 0,
                    "width": 960,
                    "fov": 46,
                    "hour": 12 if sun[0][0] else -1,
                }
            )
    return {"type": "capture_view", "scene": scene, "landing": list(landing), "sun": bool(sun[0][0]), "views": views}


def inspect_frame(path: Path, width: int, result: dict[str, Any]) -> dict[str, Any]:
    """Flag likely obstructions and exposure problems without discarding the original."""
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != (width, width * 9 // 16):
            raise ValueError(f"Unexpected frame dimensions or format for {path}")
        image.thumbnail((320, 180))
        stats = ImageStat.Stat(image.convert("L"))
    flags = []
    if result["clearance"] < 3:
        flags.append("Near obstruction")
    if result["method"] == "straight":
        flags.append("No walking path")
    if stats.mean[0] < 32:
        flags.append("Dark")
    if stats.mean[0] > 220:
        flags.append("Bright")
    if stats.stddev[0] < 12:
        flags.append("Low contrast")
    return {"flags": flags, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def capture(plan: dict[str, Any], directory: Path) -> None:
    """Assign fresh paths locally. Never trust a filename returned by the mod."""
    scene = plan["scene"]
    if not re.fullmatch(r"[a-zA-Z0-9_ -]+", scene) or not 1 <= len(plan["views"]) <= 100:
        raise ValueError("Invalid scene or view count")
    dest = directory / scene
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    shots: list[dict[str, Any]] = [
        dict(v, outputPath=wine_path(dest / f"{i:02}.png")) for i, v in enumerate(plan["views"])
    ]
    with (
        connect(f"ws://127.0.0.1:{WS_PORT}", ping_timeout=None) as ws,
        (dest / "result.jsonl").open("x", encoding="utf-8") as log,
    ):
        ws.send(json.dumps(dict(plan, type="capture_view", views=shots)))
        try:
            for i, shot in enumerate(shots):
                msg = json.loads(ws.recv(timeout=180))
                if msg["type"] != "view_saved" or msg["path"] != shot["outputPath"]:
                    raise RuntimeError(msg.get("error", "Unexpected frame response"))
                msg.update(inspect_frame(dest / f"{i:02}.png", shot["width"], msg["result"]))
                print(json.dumps(msg), file=log, flush=True)
            end = json.loads(ws.recv(timeout=180))
            if end["type"] != "views_complete" or end["scene"] != scene or end["cancelled"]:
                raise RuntimeError(end.get("error", "Incomplete session"))
            print(json.dumps(end), file=log)
        except (KeyboardInterrupt, Exception):
            ws.send(json.dumps({"type": "cancel_capture"}))
            raise
