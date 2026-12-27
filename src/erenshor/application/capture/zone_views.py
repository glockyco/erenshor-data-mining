"""Pictures of places, taken by fixed cameras that a recipe in ``wiki/pictures/`` lists.

Each ``view`` names a wiki file, the zone, where the player stands and the camera.
Lights only burn near the player, so views share a zone load only when the player
stands at the same place.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from itertools import batched
from typing import TYPE_CHECKING, Any

from PIL import Image

from . import landscapes

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from contextlib import AbstractContextManager
    from pathlib import Path

WIDTH = 3840
# The game's memory grows with each zone it has loaded and reaches 10 GB after about 17 of them.
ZONES_PER_GAME = 15
REQUIRED = {"file", "scene", "landing", "origin", "target", "fov"}
OPTIONAL = {"sun": False, "height": 0, "approach": 0, "hour": -1, "fill_light": 0, "brighten": 1, "crop": None}
_CAMERA = ("origin", "target", "height", "approach", "fov", "hour")


def plans(views: Sequence[Mapping[str, Any]]) -> list[tuple[dict[str, Any], list[Mapping[str, Any]]]]:
    """One zone load for all views with the same place of the player, with the views in its order."""
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for view in views:
        groups.setdefault(json.dumps([view["scene"], view["landing"], view["sun"]]), []).append(view)
    return [
        (
            {
                "type": "capture_view",
                "scene": group[0]["scene"],
                "landing": group[0]["landing"],
                "sun": group[0]["sun"],
                "views": [
                    {
                        "label": v["file"],
                        "width": WIDTH,
                        "fillLight": v["fill_light"],
                        **{key: v[key] for key in _CAMERA},
                    }
                    for v in group
                ],
            },
            group,
        )
        for group in groups.values()
    ]


def capture_views(
    views: Sequence[Mapping[str, Any]],
    directory: Path,
    game: Callable[[], AbstractContextManager[None]],
    report: Callable[[str], None],
) -> dict[str, str]:
    """Write every view to the directory and return the digest of each file.

    Keeps the zones that an interrupted capture has finished, so that a second call takes only the rest.
    """
    zones = [(plan, group, directory / "raw" / _digest(json.dumps(plan).encode())[:12]) for plan, group in plans(views)]
    missing = [(plan, raw) for plan, _, raw in zones if not _finished(plan, raw)]
    for batch in batched(missing, ZONES_PER_GAME, strict=False):
        with game():
            for plan, raw in batch:
                if raw.exists():
                    shutil.rmtree(raw)
                landscapes.capture(plan, raw)
                report(plan["scene"])
    result = {}
    for plan, group, raw in zones:
        for index, view in enumerate(group):
            path = directory / view["file"]
            with Image.open(raw / plan["scene"] / f"{index:02}.png") as shot:
                develop(shot, view).save(path, quality=94, subsampling=0)
            result[view["file"]] = _digest(path.read_bytes())
    return result


def develop(shot: Image.Image, view: Mapping[str, Any]) -> Image.Image:
    """Crop a screenshot to the part that its view keeps, and brighten a place that is nearly black in the game."""
    picture = shot.convert("RGB")
    if view["crop"]:
        picture = picture.crop(tuple(view["crop"]))
    if view["brighten"] != 1:
        picture = picture.point([round(255 * (value / 255) ** view["brighten"]) for value in range(256)] * 3)
    return picture


def _finished(plan: Mapping[str, Any], raw: Path) -> bool:
    folder = raw / plan["scene"]
    log = folder / "result.jsonl"
    if not log.is_file():
        return False
    lines = log.read_text(encoding="utf-8").splitlines()
    return bool(lines) and json.loads(lines[-1])["type"] == "views_complete"


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
