"""Generate wiki-dev landmark maps from the same world bounds and tiles as the interactive map."""

import argparse
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "src/maps"
# Bounds in world X/Z, left, bottom, right, top. Each numeric pin links to an article photograph.
BOUNDS = {"Azure": (-32, 54, 418, 462), "Stowaway": (135, 230, 903, 878)}
POINTS = {
    "Azure": [
        ("Dig site", "character:foreman hauck", "#Dig_site", "up"),
        ("Captain Kilkay", "character:guard captain azure", "#Azure_Guard", "up"),
        ("Furniture stall", "character:breena carpenter", "#Furniture_stall", ""),
        ("Lighthouse walk", "character:cerbantias flameward combined", "#Lighthouse_walk", "up"),
        ("Lost Cellar", "zoneline:azure:undercity:330.90:14.90:377.38", "Lost Cellar", "down"),
        ("Vitheo's Rest", "zoneline:azure:vitheosend:34.86:13.71:315.27", "Vitheo's Rest", "down"),
        ("Vitheo's Rest", "zoneline:azure:vitheosend:207.39:14.95:333.52", "Vitheo's Rest", ""),
        ("Reliquary Hall", "zoneline:azure:reliquary:343.23:19.47:151.00", "Reliquary Hall", ""),
    ],
    "Stowaway": [
        ("Wickliff", "character:timothy allorn:stowaway:545.20:72.09:442.80", "#Village", ""),
        ("Coastal ruins", "character:aragath swellsteer", "#Coastal_ruins", ""),
        ("Vevillo Polter", "character:vevillo polter", "#Vevillo_Polter", ""),
        ("Plaxitheris", "character:plaxitheris", "#Plaxitheris", ""),
        ("Island Tomb", "zoneline:stowaway:tutorial:809.72:19.36:645.26", "Island Tomb", ""),
        ("Island Tomb", "zoneline:stowaway:tutorial:407.55:10.20:312.47", "Island Tomb", ""),
        ("Shivering Step", "zoneline:stowaway:shiveringstep:592.39:41.07:672.77", "Shivering Step", ""),
        ("Hidden Hills", "zoneline:stowaway:hidden:424.04:10.79:820.42", "Hidden Hills", ""),
    ],
}


def filename(scene: str) -> str:
    return f"Erenshor {scene} terrain.jpg"


def terrain(scene: str, output: Path) -> None:
    from PIL import Image

    cfg = json.loads((MAPS / "src/lib/data/zone-capture-config.json").read_text())[scene]
    size = cfg["tileSize"]
    cols, rows = cfg["baseTilesX"] * 2, cfg["baseTilesY"] * 2
    canvas = Image.new("RGB", (cols * size, rows * size))
    for col in range(cols):
        for row in range(rows):
            tile = MAPS / f"static/tiles/{scene}/1/{col}/{row - rows}.webp"
            with Image.open(tile) as im:
                if im.size != (size, size):
                    raise ValueError(tile)
                canvas.paste(im, (col * size, row * size))
    x, z = cfg["originX"], cfg["originY"] + rows * size // 2
    left, bottom, right, top = BOUNDS[scene]
    box = (2 * (left - x), 2 * (z - top), 2 * (right - x), 2 * (z - bottom))
    if min(box) < 0 or box[2] > canvas.width or box[3] > canvas.height:
        raise ValueError(f"{scene} crop extends beyond the tiles")
    canvas.crop(box).save(output, quality=94, subsampling=0)


def render(db: sqlite3.Connection, scene: str) -> str:
    left, bottom, right, top = BOUNDS[scene]
    pins, keys = [], []
    for mark, (name, key, target, offset) in zip("1234ABCD", POINTS[scene], strict=True):
        query = (
            "SELECT x,z FROM wiki_character_spawns WHERE scene=? AND character_stable_key=?"
            if key.startswith("character:")
            else "SELECT x,z FROM zone_line_connections WHERE scene=? AND stable_key=?"
        )
        points = db.execute(query, (scene, key)).fetchall()
        if len(points) != 1:
            raise ValueError(f"Expected one location for {key}, found {len(points)}")
        x, z = points[0]
        if not (left < x < right and bottom < z < top):
            raise ValueError(f"{key} outside {scene} map")
        label = name
        if sum(item[2] == target for item in POINTS[scene]) > 1:
            label += f" · X {x:.0f}"
        pos = f"left:{100 * (x - left) / (right - left):.3f}%;top:{100 * (top - z) / (top - bottom):.3f}%"
        kind = "photo" if mark.isdigit() else "exit"
        shift = f" lm-{offset}" if offset else ""
        pins.append(
            f'<span class="lm-pin lm-{kind}{shift}" style="{pos}">[[{target}|{mark}'
            f'<span class="lm-hidden"> {label}</span>]]</span>'
        )
        if mark in ("1", "A"):
            keys.append("<strong>" + ("Landmarks" if mark == "1" else "Entrances") + "</strong>")
        keys.append(f'<div class="lm-{kind}"><span>{mark}</span> [[{target}|{label}]]</div>')
    alt = "Port Azure city center" if scene == "Azure" else "Stowaway's Step island"
    return (
        f'<div class="lm-layout"><div class="lm-map">[[File:{filename(scene)}|1000px|link=|alt={alt}]]'
        + "".join(pins)
        + '</div><div class="lm-key">'
        + "".join(keys)
        + "</div></div>"
    )


def template() -> str:
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        cases = "\n".join(f"|{scene}={render(db, scene)}" for scene in POINTS)
    finally:
        db.close()
    return (
        "<includeonly>{{#switch:{{{1|}}}\n" + cases + "\n}}</includeonly><noinclude>"
        "Use <code><nowiki>{{Zone landmarks|Azure}}</nowiki></code> or "
        "<code><nowiki>{{Zone landmarks|Stowaway}}</nowiki></code> with Reader drafts/styles.css. "
        "Numbers jump to photographs. Letters open destination articles. "
        "Generated by wiki-dev/landmark_maps.py.</noinclude>"
    )


if __name__ == "__main__":
    from seed_reader_maps import upload

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        sources = {}
        for scene in POINTS:
            path = Path(folder) / filename(scene)
            terrain(scene, path)
            sources[path.name] = path
        upload(args.port, sources)
