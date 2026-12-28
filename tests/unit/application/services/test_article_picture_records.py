"""Every article picture has a source, and only reviewed captures of the current recipe are published."""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path

import pytest
from PIL import Image

from erenshor.application.capture.article_pictures import OTHER_SOURCES, load_recipe, load_recipes
from erenshor.application.services.article_picture_records import (
    RECORD_FILE,
    PictureRecord,
    approve,
    load_records,
    shown_files,
    staged_pictures,
    statuses,
    waiting_for_review,
    with_article_pictures,
)
from erenshor.application.services.image_publication import Catalog

REPO = Path(__file__).parents[4]
RECIPES = REPO / "wiki" / "pictures"
PAGES = REPO / "wiki-dev" / "theme" / "pages"
# The guide and class pages with recipes. Drafts of other pages lie beside them.
ARTICLES = (
    "Arcanist",
    "Ascension Skills",
    "Auction House",
    "Auras",
    "Bard",
    "Combat",
    "Commands",
    "Controls",
    "Cosmetic Items",
    "Crafting",
    "Death",
    "Druid",
    "Fishing",
    "History of mods",
    "Installing mods with BepInEx",
    "Installing mods with r2modman",
    "Inventory",
    "Keys and locked doors",
    "Leveling",
    "Mods",
    "Paladin",
    "Player Guide",
    "Raids",
    "Reaver",
    "Server Admin Panel",
    "Simulated Players",
    "Stormcaller",
    "Teleportation",
    "Treasure Hunting",
    "Where to go next",
    "Willow Seeds",
    "Windblade",
)


def test_every_picture_of_an_article_has_one_source() -> None:
    shown = shown_files([PAGES / f"{name}.wiki" for name in ARTICLES])
    recipes = {picture.file for recipe in load_recipes(RECIPES) for picture in recipe.pictures}
    listed = tomllib.loads((RECIPES / OTHER_SOURCES).read_text(encoding="utf-8"))
    others = set(listed["sources"])
    assert set(shown) - recipes - others == set(), "Write a recipe for each of these in wiki/pictures/"
    assert (recipes | others) - set(shown) == set(), "No article shows these, so remove their recipe or source"
    assert recipes & others == set(), f"These have a recipe, so remove them from {OTHER_SOURCES}"


def recipe_file(directory: Path, wait: int = 1, after: str = "") -> Path:
    path = directory / "guide.toml"
    path.write_text(
        'pages = ["Guide"]\n[character]\nname = "New"\nclass = "Bard"\n'
        f'[[step]]\ndo = "wait"\nseconds = {wait}\n'
        f'[[step]]\ndo = "picture"\nfile = "A.png"\nexpect = {{ level = 1 }}\n{after}',
        encoding="utf-8",
    )
    return path


def capture(tmp_path: Path) -> Path:
    """What a capture of the recipe leaves in the staging directory."""
    recipe = load_recipe(recipe_file(tmp_path))
    directory = tmp_path / "staging" / "guide"
    directory.mkdir(parents=True)
    Image.new("RGB", (4, 4), "red").save(directory / "A.png")
    entry = {
        "file": "A.png",
        "sha256": hashlib.sha256((directory / "A.png").read_bytes()).hexdigest(),
        "steps_sha256": recipe.pictures[0].steps_sha256,
    }
    (directory / RECORD_FILE).write_text(json.dumps({"game_build": "7", "pictures": [entry]}), encoding="utf-8")
    return tmp_path / "staging"


def test_an_approved_picture_is_recorded_and_joins_the_publication(tmp_path: Path) -> None:
    staging, approved, record = capture(tmp_path), tmp_path / "approved", tmp_path / RECORD_FILE
    recipe = load_recipe(tmp_path / "guide.toml")
    assert statuses([recipe], {}, "7", approved) == {"A.png": "new"}
    staged = staged_pictures(recipe, staging)
    assert waiting_for_review(staged, {}) == staged
    approve(staged, ["A.png"], staging, approved, record)
    records = load_records(record)
    assert waiting_for_review(staged, records) == {}
    assert statuses([recipe], records, "7", approved) == {"A.png": "approved"}
    assert statuses([recipe], records, "8", approved) == {"A.png": "older build"}

    catalog = with_article_pictures(Catalog("7", {}, {}, {}), records, approved)
    picture = catalog.pictures[catalog.titles["File:A.png"]]
    assert (picture.kind, picture.source, picture.approved_build) == ("article", "wiki/pictures/guide.toml", "7")

    (approved / "A.png").unlink()
    assert statuses([recipe], records, "7", approved) == {"A.png": "file missing"}
    with pytest.raises(FileNotFoundError, match=r"Capture A\.png again with recipe guide"):
        with_article_pictures(Catalog("7", {}, {}, {}), records, approved)


def test_only_an_earlier_step_outdates_a_picture(tmp_path: Path) -> None:
    staging, approved, record = capture(tmp_path), tmp_path / "approved", tmp_path / RECORD_FILE
    recipe = load_recipe(tmp_path / "guide.toml")
    records = approve(staged_pictures(recipe, staging), ["A.png"], staging, approved, record)
    later = load_recipe(recipe_file(tmp_path, after='[[step]]\ndo = "close"\n'))
    assert statuses([later], records, "7", approved) == {"A.png": "approved"}
    earlier = load_recipe(recipe_file(tmp_path, wait=2))
    assert statuses([earlier], records, "7", approved) == {"A.png": "recipe changed"}
    with pytest.raises(ValueError, match="changed after its capture"):
        staged_pictures(earlier, staging)


def test_a_picture_that_the_recipe_dropped_does_not_wait_for_review(tmp_path: Path) -> None:
    staging = capture(tmp_path)
    path = recipe_file(tmp_path)
    path.write_text(path.read_text(encoding="utf-8").replace("A.png", "B.png"), encoding="utf-8")
    assert staged_pictures(load_recipe(path), staging) == {}


def test_an_approved_picture_that_changed_is_not_published(tmp_path: Path) -> None:
    Image.new("RGB", (4, 4), "red").save(tmp_path / "A.png")
    records = {"A.png": PictureRecord("A.png", "guide", "x", "7", "another hash")}
    with pytest.raises(ValueError, match="changed after its approval"):
        with_article_pictures(Catalog("7", {}, {}, {}), records, tmp_path)
