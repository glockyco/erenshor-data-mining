"""Recipes for the pictures of guide and class pages, and their capture.

A recipe in ``wiki/pictures/`` describes one new character and the steps it
performs in the capture copy of the game. Its ``picture`` steps name the wiki
file, what the picture shows and which facts must be true at that moment. The
mod performs the steps and reports the facts and where things are on the
screen. This module checks the facts, crops the picture and draws the marks,
so a picture that doesn't match its recipe never reaches a review.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageDraw
from websockets.sync.client import connect

from . import zone_views
from .constants import WS_PORT
from .wine import wine_path

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

# Loading a zone for the first time takes the longest.
# Longer than the mod waits for the SimPlayers to load, so that its own error arrives first.
STEP_TIMEOUT_SECS = 300.0
# The size at which Template:Step shows a picture on a desktop, doubled for sharp displays.
PICTURE_SIZE = (1040, 585)
MARK_COLOR = (255, 183, 51)
MARK_WIDTH = 5
REVIEW_ROWS = 3
# Lists the article pictures that no recipe makes.
OTHER_SOURCES = "other-sources.toml"
REVIEW_WIDTH = 780

_CHARACTER_KEYS = {"name", "class", "start", "hair", "hair_color", "skin_color"}
_STEP_KEYS: dict[str, set[str]] = {
    "travel": {"scene", "at", "sun"},
    "stand": {"who", "at", "distance", "bearing", "turn"},
    "greet": {"who"},
    "say": {"text"},
    "give": {"who", "item"},
    "accept": set(),
    "use": {"item"},
    "open": {"window"},
    "select": {"item"},
    "details": {"item"},
    "finish": {"quest"},
    "portals": {"items"},
    "song": {"items"},
    "fight": set(),
    "hold": {"who"},
    "invite": {"who", "forward", "side"},
    "inspect": {"who"},
    "click": {"text"},
    "level": {"level"},
    "carry": {"items", "count"},
    "smith": {"items"},
    "price": {"item", "count"},
    "search": {"text"},
    "wear": {"items"},
    "enemies": {"who", "count", "distance", "turned_away"},
    "summon": {"spell", "forward", "side"},
    "treasure": {"at"},
    "dig": set(),
    "guardians": {"items", "distance"},
    "fish": {"at", "bearing"},
    "assign": {"items"},
    "spawn": {"who"},
    "kill": {"who"},
    "screen": {"size"},
    "guide": {"track", "follow", "number", "path", "page"},
    "close": set(),
    "light": {"hour", "sun_angle"},
    "wait": {"seconds"},
    "picture": {"camera", "windows", "names", "ring", "alone", "interface_scale", "pose", "cast"},
}
# Keys of a picture step that stay on this side.
_LOCAL_KEYS = {"file", "size", "crop", "marks", "expect", "brighten"}
_CROP_KEYS = {"around", "margin", "part"}


class RecipeError(ValueError):
    """A recipe that cannot be captured as it is written."""


class PictureError(RuntimeError):
    """A picture that the game took but that does not show what its recipe says."""


@dataclass(frozen=True, slots=True)
class Picture:
    """One wiki file and what must be true of it."""

    file: str
    step: int
    # The character and every step up to the picture, so that a later step doesn't outdate it.
    steps_sha256: str
    size: tuple[int, int]
    crop: Mapping[str, Any]
    marks: tuple[str, ...]
    expect: Mapping[str, Any]
    # Below 1 for a place that is nearly black in the game, as in zone_views.
    brighten: float = 1


@dataclass(frozen=True, slots=True)
class Recipe:
    """One session of the game."""

    name: str
    pages: tuple[str, ...]
    request: Mapping[str, Any]
    pictures: tuple[Picture, ...]
    # For pictures that the game holds as files: the texture of each picture, by wiki file.
    textures: Mapping[str, str]
    # For pictures of places: the camera of each picture. See zone_views.
    views: tuple[Mapping[str, Any], ...] = ()


def load_recipes(directory: Path) -> list[Recipe]:
    """Every recipe of the directory. Each wiki file comes from exactly one of them."""
    recipes = [load_recipe(path) for path in sorted(directory.glob("*.toml")) if path.name != OTHER_SOURCES]
    seen: dict[str, str] = {}
    for recipe in recipes:
        for picture in recipe.pictures:
            if picture.file in seen:
                raise RecipeError(f"{picture.file} is in both {seen[picture.file]} and {recipe.name}")
            seen[picture.file] = recipe.name
    return recipes


def load_recipe(path: Path) -> Recipe:
    return parse_recipe(path, tomllib.loads(path.read_text(encoding="utf-8")))


def parse_recipe(path: Path, data: Mapping[str, Any]) -> Recipe:
    _known(data, {"pages", "character", "step", "textures", "view"}, path.stem)
    if len({"textures", "view", "step"} & set(data)) > 1:
        raise RecipeError(f"{path.stem}: a recipe has either steps, textures or views")
    if "textures" in data:
        return _texture_recipe(path.stem, data)
    if "view" in data:
        return _view_recipe(path.stem, data)
    character = data.get("character", {})
    _known(character, _CHARACTER_KEYS, f"{path.stem}, character")
    steps: list[dict[str, Any]] = []
    pictures: list[Picture] = []
    for number, step in enumerate(data.get("step", []), start=1):
        where = f"{path.stem}, step {number}"
        kind = step.get("do")
        if kind not in _STEP_KEYS:
            raise RecipeError(f"{where}: unknown step {kind}")
        local = _LOCAL_KEYS if kind == "picture" else set()
        _known(step, {"do"} | _STEP_KEYS[kind] | local, where)
        wire = {_camel(key): value for key, value in step.items() if key not in local}
        if kind == "picture":
            made_by = json.dumps([character, data["step"][:number]], sort_keys=True)
            picture = _picture(step, number, where, hashlib.sha256(made_by.encode()).hexdigest())
            pictures.append(picture)
            wire["locate"] = sorted({*picture.crop.get("around", ()), *picture.marks})
            for part in {"camera", "pose", "cast"} & set(step):
                wire[part] = {_camel(key): value for key, value in step[part].items()}
        steps.append(wire)
    if not pictures or not data.get("pages"):
        raise RecipeError(f"{path.stem}: a recipe names its pages and takes at least one picture")
    return Recipe(
        name=path.stem,
        pages=tuple(data["pages"]),
        request={"character": {_camel(key): value for key, value in character.items()}, "steps": steps},
        pictures=tuple(pictures),
        textures={},
    )


def _texture_recipe(name: str, data: Mapping[str, Any]) -> Recipe:
    if "character" in data or not data.get("pages"):
        raise RecipeError(f"{name}: a recipe with textures has no character, and names its pages")
    pictures = tuple(
        Picture(file, 0, hashlib.sha256(texture.encode()).hexdigest(), PICTURE_SIZE, {}, (), {})
        for file, texture in data["textures"].items()
    )
    return Recipe(name, tuple(data["pages"]), {}, pictures, data["textures"])


def _view_recipe(name: str, data: Mapping[str, Any]) -> Recipe:
    if "character" in data or not data.get("pages"):
        raise RecipeError(f"{name}: a recipe with views has no character, and names its pages")
    views, pictures = [], []
    for number, view in enumerate(data["view"], start=1):
        where = f"{name}, view {number}"
        _known(view, zone_views.REQUIRED | set(zone_views.OPTIONAL), where)
        if missing := sorted(zone_views.REQUIRED - set(view)):
            raise RecipeError(f"{where}: lacks {', '.join(missing)}")
        if not view["file"].endswith(".jpg") or "/" in view["file"]:
            raise RecipeError(f"{where}: a view names a .jpg file of the wiki")
        views.append({**zone_views.OPTIONAL, **view})
        made_by = json.dumps(views[-1], sort_keys=True)
        pictures.append(
            Picture(view["file"], number, hashlib.sha256(made_by.encode()).hexdigest(), PICTURE_SIZE, {}, (), {})
        )
    if len({view["file"] for view in views}) != len(views):
        raise RecipeError(f"{name}: two views make the same file")
    return Recipe(name, tuple(data["pages"]), {}, tuple(pictures), {}, tuple(views))


def copy_textures(recipe: Recipe, texture_dir: Path, directory: Path) -> list[dict[str, Any]]:
    """Copy the recipe's textures from the export to an empty directory."""
    directory.mkdir(parents=True, exist_ok=False)
    records = []
    for picture in recipe.pictures:
        path = directory / picture.file
        shutil.copyfile(texture_dir / recipe.textures[picture.file], path)
        records.append(
            {
                "file": picture.file,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "steps_sha256": picture.steps_sha256,
            }
        )
    return records


def _picture(step: Mapping[str, Any], number: int, where: str, steps_sha256: str) -> Picture:
    file = step.get("file", "")
    if not file.endswith(".png") or "/" in file:
        raise RecipeError(f"{where}: a picture names a .png file of the wiki")
    crop = step.get("crop", {})
    _known(crop, _CROP_KEYS, f"{where}, crop")
    part = crop.get("part", (0, 0, 1, 1))
    if len(part) != 4 or not (0 <= part[0] < part[2] <= 1 and 0 <= part[1] < part[3] <= 1):
        raise RecipeError(f"{where}: a part is the left, top, right and bottom edge as fractions")
    size = tuple(step.get("size", PICTURE_SIZE))
    if len(size) != 2 or not all(isinstance(side, int) and 100 <= side <= 2000 for side in size):
        raise RecipeError(f"{where}: a size is a width and a height in pixels")
    if not step.get("expect"):
        raise RecipeError(f"{where}: a picture says what must be true when it is taken")
    return Picture(
        file=file,
        step=number,
        steps_sha256=steps_sha256,
        size=(size[0], size[1]),
        crop=crop,
        marks=tuple(step.get("marks", ())),
        expect=step["expect"],
        brighten=step.get("brighten", 1),
    )


def _known(data: Mapping[str, Any], keys: set[str], where: str) -> None:
    if unknown := sorted(set(data) - keys):
        raise RecipeError(f"{where}: unknown {', '.join(unknown)}")


def _camel(key: str) -> str:
    first, *rest = key.split("_")
    return first + "".join(part.capitalize() for part in rest)


def unmet(expect: Mapping[str, Any], facts: Mapping[str, Any]) -> list[str]:
    """Which expected facts were not true.

    A list expects each of its entries among the reported ones, a text
    expects itself within a reported conversation, and anything else expects
    an equal value. A key that starts with ``no_`` expects the absence of its
    entries.
    """
    problems = []
    for key, wanted in expect.items():
        absent = key.startswith("no_")
        name = key.removeprefix("no_")
        if name not in facts:
            raise RecipeError(f"The game does not report {name}")
        actual = facts[name]
        if isinstance(wanted, list):
            wrong = [entry for entry in wanted if (entry in actual) == absent]
            if wrong:
                problems.append(f"{name} {'has' if absent else 'lacks'} {', '.join(map(str, wrong))}: {actual}")
        elif actual != wanted:
            problems.append(f"{name} is {actual}, not {wanted}")
    return problems


def compose(
    shot: Image.Image, picture: Picture, screen: tuple[int, int], places: Mapping[str, list[float]]
) -> Image.Image:
    """Crop the screenshot around the recipe's subjects, scale it and draw the marks."""
    scale = shot.width / screen[0]
    boxes = {
        target: (left * scale, top * scale, (left + width) * scale, (top + height) * scale)
        for target, (left, top, width, height) in places.items()
    }
    for target in picture.marks:
        left, top, right, bottom = boxes[target]
        if left < 0 or top < 0 or right > shot.width or bottom > shot.height:
            raise PictureError(f"{picture.file}: {target} is partly outside the screen")
    crop = _crop_box(shot.size, picture, [boxes[target] for target in picture.crop.get("around", ())])
    result = shot.convert("RGB").crop(crop).resize(picture.size, Image.Resampling.LANCZOS)
    if picture.brighten != 1:
        result = result.point([round(255 * (value / 255) ** picture.brighten) for value in range(256)] * 3)
    factor = picture.size[0] / (crop[2] - crop[0])
    draw = ImageDraw.Draw(result)
    for target in picture.marks:
        left, top, right, bottom = boxes[target]
        draw.rounded_rectangle(
            (
                (left - crop[0]) * factor - MARK_WIDTH,
                (top - crop[1]) * factor - MARK_WIDTH,
                (right - crop[0]) * factor + MARK_WIDTH,
                (bottom - crop[1]) * factor + MARK_WIDTH,
            ),
            radius=9,
            outline=MARK_COLOR,
            width=MARK_WIDTH,
        )
    return result


def _crop_box(
    shot: tuple[int, int], picture: Picture, around: list[tuple[float, float, float, float]]
) -> tuple[int, int, int, int]:
    """The smallest box of the picture's shape around the subjects, moved to lie within the screenshot."""
    aspect = picture.size[0] / picture.size[1]
    if around:
        margin = float(picture.crop.get("margin", 0.03)) * shot[0]
        left = max(min(box[0] for box in around) - margin, 0)
        top = max(min(box[1] for box in around) - margin, 0)
        right = min(max(box[2] for box in around) + margin, shot[0])
        bottom = min(max(box[3] for box in around) + margin, shot[1])
        # A large window is easier to read when the picture shows only the part that the text is about.
        part = picture.crop.get("part", (0, 0, 1, 1))
        width, height = right - left, bottom - top
        left, right = left + part[0] * width, left + part[2] * width
        top, bottom = top + part[1] * height, top + part[3] * height
    else:
        part = picture.crop.get("part", (0, 0, 1, 1))
        left, right = part[0] * shot[0], part[2] * shot[0]
        top, bottom = part[1] * shot[1], part[3] * shot[1]
    if right <= left or bottom <= top:
        raise PictureError(f"{picture.file}: its subjects are outside the screen")
    # Without subjects the picture is the largest box of its shape, with subjects the smallest around them.
    grow = max if around else min
    width = min(grow(right - left, (bottom - top) * aspect), shot[0], shot[1] * aspect)
    height = width / aspect
    x = min(max((left + right - width) / 2, 0), shot[0] - width)
    y = min(max((top + bottom - height) / 2, 0), shot[1] - height)
    return round(x), round(y), round(x + width), round(y + height)


def capture_recipe(recipe: Recipe, directory: Path, report: Callable[[str], None]) -> list[dict[str, Any]]:
    """Perform the recipe in the running capture copy and write its checked pictures to an empty directory."""
    directory.mkdir(parents=True, exist_ok=False)
    raw = directory / "raw"
    raw.mkdir()
    pictures = {picture.step: picture for picture in recipe.pictures}
    steps = [
        dict(step, outputPath=wine_path(raw / pictures[number].file)) if number in pictures else step
        for number, step in enumerate(recipe.request["steps"], start=1)
    ]
    records = []
    with connect(f"ws://127.0.0.1:{WS_PORT}", ping_timeout=None) as ws:
        ws.send(json.dumps({"type": "capture_stage", **recipe.request, "steps": steps}))
        try:
            while (message := json.loads(ws.recv(timeout=STEP_TIMEOUT_SECS)))["type"] != "stage_complete":
                if message["type"] == "stage_error":
                    raise PictureError(f"{recipe.name}, step {message['step']}: {message['error']}")
                if message["type"] == "stage_picture":
                    records.append(_accept(pictures[message["step"]], message["result"], directory))
                    report(f"{records[-1]['file']}")
        except (KeyboardInterrupt, Exception):
            ws.send(json.dumps({"type": "cancel_capture"}))
            raise
    if len(records) != len(pictures):
        raise PictureError(f"{recipe.name}: the game took {len(records)} of {len(pictures)} pictures")
    return records


def _accept(picture: Picture, result: Mapping[str, Any], directory: Path) -> dict[str, Any]:
    if problems := unmet(picture.expect, result["facts"]):
        raise PictureError(f"{picture.file}: " + "; ".join(problems))
    with Image.open(directory / "raw" / picture.file) as shot:
        if list(shot.size) != result["size"]:
            raise PictureError(f"{picture.file}: the screenshot has another size than the game reported")
        image = compose(shot, picture, (result["screen"][0], result["screen"][1]), result["places"])
    path = directory / picture.file
    image.save(path, optimize=True)
    return {
        "file": picture.file,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "steps_sha256": picture.steps_sha256,
        "facts": dict(result["facts"]),
    }


def write_review(pictures: Mapping[str, tuple[Path, bytes | None]], directory: Path) -> list[Path]:
    """Draw each new picture on the right and the one on the wiki on the left, three to a sheet."""
    shutil.rmtree(directory, ignore_errors=True)
    directory.mkdir(parents=True)
    sheets = []
    names = sorted(pictures)
    for start in range(0, len(names), REVIEW_ROWS):
        rows = names[start : start + REVIEW_ROWS]
        height = REVIEW_WIDTH * PICTURE_SIZE[1] // PICTURE_SIZE[0]
        sheet = Image.new("RGB", (2 * REVIEW_WIDTH + 30, len(rows) * (height + 34) + 10), (32, 32, 32))
        draw = ImageDraw.Draw(sheet)
        for row, name in enumerate(rows):
            y = 10 + row * (height + 34)
            new, live = pictures[name]
            draw.text((10, y), f"{name}: on the wiki now", fill="white", font_size=16)
            draw.text((REVIEW_WIDTH + 20, y), "new", fill="white", font_size=16)
            for x, source in ((10, None if live is None else io.BytesIO(live)), (REVIEW_WIDTH + 20, new)):
                if source is not None:
                    with Image.open(source) as image:
                        shown = image.convert("RGB")
                    shown.thumbnail((REVIEW_WIDTH, height))
                    sheet.paste(shown, (x, y + 24))
        sheets.append(directory / f"review-{start // REVIEW_ROWS + 1:02}.png")
        sheet.save(sheets[-1])
    return sheets
