"""Draw a square, north-up map of its zone for every wishing well on Death.wiki, with the well marked.

The wells and their places come from the map links on the page, the terrain from the tiles of the
interactive map: `uv run python wiki-dev/well_maps.py OUTPUT_DIRECTORY`.
"""

import re
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from landmark_maps import BOUNDS, MAPS, ROOT, rotation, terrain
from PIL import Image, ImageChops, ImageDraw, ImageFont

PAGE = ROOT / "wiki-dev/theme/pages/Death.wiki"
BACKGROUND = "#1c1c1c"
SIZE = 720
MARGIN = 0.03
PIN = 34


def wells() -> list[tuple[str, str, float, float]]:
    """File name, scene and place of each well on the page."""
    found = []
    pattern = r"\[\[File:(Wishing well [^|\]]+ map\.jpg)\|[^\]]*?sel=(marker%3Awell%3A[^|\]]+)"
    for file, selection in re.findall(pattern, PAGE.read_text(encoding="utf-8")):
        _, _, scene, x, _, z = unquote(selection).split(":")
        found.append((file, scene, float(x), float(z)))
    return found


def scene_key(scene: str) -> str:
    """The tile folder of a scene, which the map link writes in lower case."""
    return next(path.name for path in (MAPS / "static/tiles").iterdir() if path.name.lower() == scene)


def bounds(scene: str, folder: Path) -> tuple[int, int, int, int]:
    """The part of the projection that has terrain, as a square."""
    if scene in BOUNDS:
        left, top, right, bottom = BOUNDS[scene]
    else:
        reach = 2400
        whole = folder / "whole.png"
        terrain(scene, whole, bounds=(-reach, -reach, reach, reach))
        with Image.open(whole) as image:
            scale = image.width / (2 * reach)
            empty = Image.new("RGB", image.size, BACKGROUND)
            mask = ImageChops.difference(image.convert("RGB"), empty).convert("L").point(lambda v: 255 * (v > 24))
            box = mask.getbbox()
        if box is None:
            raise ValueError(f"No terrain for {scene}")
        left, top, right, bottom = (round(v / scale - reach) for v in box)
    side = max(right - left, bottom - top) * (1 + 2 * MARGIN)
    middle_x, middle_y = (left + right) / 2, (top + bottom) / 2
    left, top = round(middle_x - side / 2), round(middle_y - side / 2)
    return left, top, left + round(side), top + round(side)


def font(size: int) -> ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def draw(file: str, scene: str, x: float, z: float, output: Path) -> None:
    with sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True) as db:
        with TemporaryDirectory() as folder:
            left, top, right, bottom = bounds(scene, Path(folder))
            plain = Path(folder) / "map.png"
            terrain(scene, plain, bounds=(left, top, right, bottom))
            with Image.open(plain) as source:
                image = source.convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
        c, s = rotation(db, scene)
    u, v = c * x + s * z, s * x - c * z
    if not (left < u < right and top < v < bottom):
        raise ValueError(f"{file}: the well is outside the map")
    px, py = SIZE * (u - left) / (right - left), SIZE * (v - top) / (bottom - top)
    canvas = ImageDraw.Draw(image)
    # The gold circle of a landmark on the zone pages, large enough for a tile.
    canvas.ellipse((px - PIN - 5, py - PIN - 5, px + PIN + 5, py + PIN + 5), fill="#1b1408")
    canvas.ellipse((px - PIN, py - PIN, px + PIN, py + PIN), fill="#f6d879")
    canvas.text((px, py), "W", font=font(44), fill="#1b1408", anchor="mm", stroke_width=1, stroke_fill="#1b1408")
    canvas.text((SIZE - 34, 36), "N", font=font(36), fill="#f6d879", anchor="mm", stroke_width=4, stroke_fill="#1b1408")
    canvas.polygon([(SIZE - 34, 62), (SIZE - 46, 92), (SIZE - 22, 92)], fill="#f6d879", outline="#1b1408")
    image.save(output / file, quality=90, subsampling=0)


def main() -> None:
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    for file, scene, x, z in wells():
        draw(file, scene_key(scene), x, z, output)
        print(file)


if __name__ == "__main__":
    main()
