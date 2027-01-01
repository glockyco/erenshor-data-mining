"""Pictures of a released mod for its pages on our website and on Nexus Mods.

``src/mods/<mod>/pictures.toml`` is a recipe as in ``article_pictures``, so each
picture has a new character, the same light and no interface of the game. Its
``output`` entries build the files for the pages from the pictures.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .article_pictures import Recipe, RecipeError, parse_recipe

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

GAP = 8
GAP_COLOR = (11, 14, 20)
TITLE_FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
TEXT_FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
_OUTPUT_KEYS = {"file", "pictures", "columns", "size", "title", "text"}


@dataclass(frozen=True, slots=True)
class ModRecipe:
    recipe: Recipe
    outputs: tuple[Mapping[str, Any], ...]
    # The mod's own files and folders in BepInEx/config, which start with their defaults.
    config: tuple[str, ...]


def load_mod_recipe(path: Path) -> ModRecipe:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    outputs, config = tuple(data.pop("output", ())), tuple(data.pop("config", ()))
    recipe = parse_recipe(path, data)
    taken = {picture.file for picture in recipe.pictures}
    for output in outputs:
        if unknown := sorted(set(output) - _OUTPUT_KEYS):
            raise RecipeError(f"{output.get('file')}: unknown {', '.join(unknown)}")
        if missing := sorted(set(output["pictures"]) - taken):
            raise RecipeError(f"{output['file']}: no step takes {', '.join(missing)}")
    if not outputs or not config:
        raise RecipeError(f"{path}: a mod recipe names its outputs and the mod's settings files")
    return ModRecipe(recipe, outputs, config)


def write_outputs(recipe: ModRecipe, pictures: Path, directory: Path) -> list[Path]:
    """Build each output as WebP or PNG, by its name, in the directory."""
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for output in recipe.outputs:
        tiles = []
        for name in output["pictures"]:
            with Image.open(pictures / name) as image:
                tiles.append(image.convert("RGB"))
        result = _grid(tiles, output.get("columns", 1))
        if size := output.get("size"):
            result = ImageOps.fit(result, tuple(size), Image.Resampling.LANCZOS)
        if "title" in output:
            _caption(result, output["title"], output.get("text", ""))
        path = directory / output["file"]
        if path.suffix == ".webp":
            result.save(path, quality=86, method=6)
        else:
            result.save(path, optimize=True)
        written.append(path)
    return written


def _grid(tiles: list[Image.Image], columns: int) -> Image.Image:
    width, height = tiles[0].size
    if any(tile.size != (width, height) for tile in tiles):
        raise RecipeError("The pictures of a grid have different sizes")
    rows = -(-len(tiles) // columns)
    grid = Image.new("RGB", (columns * (width + GAP) - GAP, rows * (height + GAP) - GAP), GAP_COLOR)
    for number, tile in enumerate(tiles):
        grid.paste(tile, (number % columns * (width + GAP), number // columns * (height + GAP)))
    return grid


def _caption(image: Image.Image, title: str, text: str) -> None:
    """Darken the lower quarter of the picture and write the name of the mod on it."""
    top = image.height * 3 // 4
    shade = Image.linear_gradient("L").resize((image.width, image.height - top))
    shade = shade.point([value * 9 // 10 for value in range(256)])
    image.paste((8, 10, 18), (0, top), shade)
    draw = ImageDraw.Draw(image)
    unit = image.height / 630
    draw.text((40 * unit, 520 * unit), title, font=ImageFont.truetype(TITLE_FONT, round(50 * unit)), fill="white")
    draw.text((42 * unit, 582 * unit), text, font=ImageFont.truetype(TEXT_FONT, round(27 * unit)), fill=(225, 228, 235))
