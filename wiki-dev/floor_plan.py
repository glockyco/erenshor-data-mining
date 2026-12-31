"""Draws the ground of a landmark map from a zone's walking mesh.

The map tiles of a building show its roof. The walking mesh has the floors
instead, so rooms, bridges and stairs are visible on every level.
"""

import math
import struct
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).parents[1]
NAV_MESHES = ROOT / "variants/main/unity/ExportedProject/Assets/NavMeshData"
BACKGROUND = (19, 16, 34)
OUTLINE = (168, 160, 220)
# A floor hides what is below it, so higher floors are drawn later and lighter.
LOW, HIGH = (58, 62, 122), (164, 124, 196)
HEADER, VERTEX, POLYGON = 72, 12, 32
OTHER_TILE = 0x8000  # Marks an edge that continues in the next tile.
Point = tuple[float, float, float]


def _read(mesh: Path) -> tuple[list[list[Point]], dict[int, set[int]]]:
    """Read the floors of a Unity walking mesh and which of them touch each other."""
    data = mesh.read_bytes()
    floors: list[list[Point]] = []
    touching: dict[int, set[int]] = defaultdict(set)
    borders = defaultdict(list)
    tiles = set()
    start = data.find(b"VAND")
    while start >= 0:
        head = struct.unpack_from("<7i", data, start)
        version, tile, floor_count, point_count = head[1], head[2:4], head[5], head[6]
        if version == 16 and tile not in tiles:
            tiles.add(tile)
            at, first = start + HEADER, len(floors)
            points = [struct.unpack_from("<3f", data, at + VERTEX * n) for n in range(point_count)]
            at += VERTEX * point_count
            for n in range(floor_count):
                fields = struct.unpack_from("<12HI2BH", data, at + POLYGON * n)
                floor = [points[p] for p in fields[: fields[13]]]
                for edge, neighbour in enumerate(fields[6 : 6 + len(floor)]):
                    a, b = floor[edge], floor[(edge + 1) % len(floor)]
                    if neighbour & OTHER_TILE:
                        axis = 0 if abs(a[0] - b[0]) < 0.05 else 2
                        borders[axis, round(a[axis])].append((len(floors), a, b))
                    elif neighbour:
                        touching[len(floors)].add(first + neighbour - 1)
                floors.append(floor)
        start = data.find(b"VAND", start + 1)
    for (axis, _), edges in borders.items():
        along = 2 - axis
        for n, (one, a, b) in enumerate(edges):
            for two, d, e in edges[n + 1 :]:
                low = max(min(a[along], b[along]), min(d[along], e[along]))
                high = min(max(a[along], b[along]), max(d[along], e[along]))
                level = abs((a[1] + b[1]) - (d[1] + e[1])) / 2
                if high - low > 0.05 and level < 3:
                    touching[one].add(two)
                    touching[two].add(one)
    return floors, touching


def reachable(mesh: Path, arrival: Point) -> list[list[Point]]:
    """Floors you can walk to from the arrival point, which leaves out roofs and statues."""
    floors, touching = _read(mesh)
    first = min(range(len(floors)), key=lambda n: min(math.dist(p, arrival) for p in floors[n]))
    seen, waiting = {first}, [first]
    while waiting:
        for n in touching[waiting.pop()] - seen:
            seen.add(n)
            waiting.append(n)
    return [floors[n] for n in seen]


def draw(
    mesh: str,
    arrival: Point,
    output: Path,
    rotation: tuple[float, float],
    bounds: tuple[int, int, int, int],
) -> None:
    """Draw the floors with the projection of the pins on the map."""
    left, top, right, bottom = bounds
    c, s = rotation
    scale = 4
    canvas = Image.new("RGB", (scale * (right - left), scale * (bottom - top)), BACKGROUND)
    pen = ImageDraw.Draw(canvas)
    floors = [
        (
            sum(y for _, y, _ in floor) / len(floor),
            [(scale * (c * x + s * z - left), scale * (s * x - c * z - top)) for x, _, z in floor],
        )
        for floor in reachable(NAV_MESHES / mesh, arrival)
    ]
    low, high = min(h for h, _ in floors), max(h for h, _ in floors)
    step = 12
    for base in range(int(low), int(high) + 1, step):
        level = [(h, floor) for h, floor in floors if base <= h < base + step]
        for _, floor in level:
            pen.line([*floor, floor[0]], fill=OUTLINE, width=8, joint="curve")
        for h, floor in level:
            share = (h - low) / ((high - low) or 1)
            color = tuple(round(a + (b - a) * share) for a, b in zip(LOW, HIGH, strict=True))
            pen.polygon(floor, fill=color)
    size = canvas.width // 2, canvas.height // 2
    canvas.resize(size, Image.Resampling.LANCZOS).save(output, quality=94, subsampling=0)
