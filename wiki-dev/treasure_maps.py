"""Draw one map per treasure hunting zone from the tiles of the interactive map.

The numbers follow the spots of `treasure_locations` in ascending X, which is the
order of the list on *Treasure Hunting*. Run it again after a game update:

    uv run python wiki-dev/treasure_maps.py output/treasure-maps
"""

import argparse
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from landmark_maps import ROOT, rotation, terrain
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

SIZE = 1000
MARGIN = 95
RADIUS = 33
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
GOLD, DARK, TEAL = "#ffd24a", "#17130a", "#9fe8e0"
# The game keeps these zones dark. Brighten them so that paths and rocks show.
BRIGHTNESS = {"Blight": 1.9, "Loomingwood": 1.35, "Brake": 1.25}
# Raid portals and quest doors. Nobody arrives through them on a hunt.
SKIPPED = {"zone:fernallaportal", "zone:duskenportal"}

Point = tuple[float, float]


def project(db: sqlite3.Connection, scene: str, x: float, z: float) -> Point:
    c, s = rotation(db, scene)
    return c * x + s * z, s * x - c * z


def spots(db: sqlite3.Connection, scene: str) -> list[tuple[float, float, float]]:
    rows = db.execute("SELECT x, y, z FROM treasure_locations WHERE scene=? ORDER BY x", (scene,)).fetchall()
    if not rows:
        raise ValueError(f"No treasure spots in {scene}")
    return rows


def exits(db: sqlite3.Connection, scene: str) -> list[tuple[str, float, float]]:
    return [
        (name.partition(" (")[0], x, z)
        for key, name, x, z in db.execute(
            """SELECT z.stable_key, z.display_name, c.x, c.z FROM zone_line_connections c
               JOIN zones z ON z.stable_key = c.destination_zone_stable_key
               WHERE c.scene=? AND c.is_usable=1 AND c.y > -300""",
            (scene,),
        )
        if key not in SKIPPED
    ]


def square(points: list[Point]) -> tuple[int, int, int, int]:
    """The smallest square around all points with a margin."""
    us, vs = [p[0] for p in points], [p[1] for p in points]
    half = max(max(us) - min(us), max(vs) - min(vs)) / 2 + MARGIN
    u, v = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
    return round(u - half), round(v - half), round(u + half), round(v + half)


def spread(points: list[Point]) -> list[Point]:
    """Move markers that cover each other apart along the line between them."""
    placed = list(points)
    for i in range(len(placed)):
        for j in range(i):
            du, dv = placed[i][0] - placed[j][0], placed[i][1] - placed[j][1]
            distance = max((du * du + dv * dv) ** 0.5, 0.1)
            push = (2 * RADIUS + 4 - distance) / 2
            if push > 0:
                step = du / distance * push, dv / distance * push
                placed[i] = placed[i][0] + step[0], placed[i][1] + step[1]
                placed[j] = placed[j][0] - step[0], placed[j][1] - step[1]
    return placed


Box = tuple[float, float, float, float]


def places(at: Point, size: tuple[float, float]) -> list[Box]:
    """Where the name of an exit can stand, best first: near before far, and centered before aside."""
    (x, y), (w, h) = at, size
    options = []
    for gap in (22, 36, 54):
        options += [(x - w / 2, y + gap), (x - w / 2, y - gap - h), (x + gap, y - h / 2), (x - gap - w, y - h / 2)]
        options += [(left, top) for left in (x - 14, x + 14 - w) for top in (y + gap, y - gap - h)]
    options += [(side, y - h / 2 + shift) for side in (x + 22, x - 22 - w) for shift in range(-24, 25, 3)]
    corners = [(min(max(a, 7), SIZE - 7 - w), min(max(b, 7), SIZE - 7 - h)) for a, b in options]
    return [(a, b, a + w, b + h) for a, b in corners]


def clear(box: Box, others: list[Box]) -> bool:
    """Whether the name and the outline of its letters stay off everything else."""
    return all(
        box[2] + 6 <= other[0] or box[0] - 6 >= other[2] or box[3] + 6 <= other[1] or box[1] - 6 >= other[3]
        for other in others
    )


def label_places(options: list[list[Box]], covered: list[Box]) -> list[Box] | None:
    """One place for every name so that no name covers a marker or another name."""
    if not options:
        return []
    for box in options[0]:
        if clear(box, covered):
            rest = label_places(options[1:], [*covered, box])
            if rest is not None:
                return [box, *rest]
    return None


def draw_map(db: sqlite3.Connection, scene: str, output: Path) -> None:
    marks = [project(db, scene, x, z) for x, _, z in spots(db, scene)]
    doors = [(name, project(db, scene, x, z)) for name, x, z in exits(db, scene)]
    bounds = square(marks + [point for _, point in doors])
    with TemporaryDirectory() as folder:
        base = Path(folder) / "terrain.png"
        terrain(scene, base, bounds=bounds)
        with Image.open(base) as im:
            image = im.convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    image = ImageEnhance.Brightness(image).enhance(BRIGHTNESS.get(scene, 1.0))
    draw = ImageDraw.Draw(image)
    number, names = ImageFont.truetype(FONT, 44), ImageFont.truetype(FONT, 36)
    scale = SIZE / (bounds[2] - bounds[0])

    def place(point: Point) -> Point:
        return (point[0] - bounds[0]) * scale, (point[1] - bounds[1]) * scale

    circles = spread([place(mark) for mark in marks])
    squares = [(name, place(door)) for name, door in doors]
    covered: list[Box] = [(x - RADIUS, y - RADIUS, x + RADIUS, y + RADIUS) for x, y in circles]
    covered += [(x - 14, y - 14, x + 14, y + 14) for _, (x, y) in squares]
    inks = [draw.textbbox((0, 0), name, font=names) for name, _ in squares]
    options = [places(door, (i[2] - i[0], i[3] - i[1])) for (_, door), i in zip(squares, inks, strict=True)]
    boxes = label_places(options, covered)
    if boxes is None:
        raise ValueError(f"Names and markers cover each other on the map of {scene}")
    for (name, (x, y)), ink, box in zip(squares, inks, boxes, strict=True):
        draw.rectangle((x - 13, y - 13, x + 13, y + 13), fill=TEAL, outline=DARK, width=4)
        at = box[0] - ink[0], box[1] - ink[1]
        draw.text(at, name, font=names, fill=TEAL, stroke_width=5, stroke_fill=DARK)
    for index, (x, y) in enumerate(circles, 1):
        draw.ellipse((x - RADIUS, y - RADIUS, x + RADIUS, y + RADIUS), fill=GOLD, outline=DARK, width=5)
        draw.text((x, y), str(index), font=number, fill=DARK, anchor="mm")
    image.save(output, quality=90)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder: Path = parser.parse_args().folder
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        for (scene,) in db.execute("SELECT zone_name FROM treasure_hunting ORDER BY zone_name").fetchall():
            path = folder / f"Erenshor {scene} - Treasure spots.jpg"
            draw_map(db, scene, path)
            print(path)
    finally:
        db.close()


if __name__ == "__main__":
    main()
