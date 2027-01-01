"""Recipes are checked before the game starts, and pictures before anyone reviews them."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PIL import Image

from erenshor.application.capture.article_pictures import (
    MARK_COLOR,
    Picture,
    PictureError,
    RecipeError,
    compose,
    load_recipe,
    load_recipes,
    unmet,
)
from erenshor.application.capture.mod_pictures import load_mod_recipe

REPO = Path(__file__).parents[4]
HEAD = 'pages = ["A"]\n[character]\nname = "New"\nclass = "Arcanist"\n'
SHOT = '[[step]]\ndo = "picture"\nfile = "A.png"\nexpect = { level = 1 }\n'


def write(tmp_path: Path, text: str, name: str = "a.toml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def picture(**changes: object) -> Picture:
    values: dict[str, object] = {
        "file": "A.png",
        "step": 1,
        "steps_sha256": "x",
        "size": (1040, 585),
        "crop": {},
        "marks": (),
        "expect": {},
    }
    return Picture(**(values | changes))  # type: ignore[arg-type]


def test_the_recipes_of_the_wiki_load() -> None:
    assert load_recipes(REPO / "wiki" / "pictures")


def test_the_mod_knows_every_step_and_window_of_the_recipes() -> None:
    """The mod checks both lists only after the game has started."""
    protocol = (REPO / "src/mods/MapTileCapture/src/Protocol/StageMessages.cs").read_text(encoding="utf-8")
    kinds = protocol.split("> Kinds = new()", 1)[1].split("\n    };", 1)[0]
    names = protocol.split("class StageWindow\n", 1)[1].split("\n    };", 1)[0]
    recipes = load_recipes(REPO / "wiki" / "pictures")
    recipes += [load_mod_recipe(path).recipe for path in (REPO / "src/mods").glob("*/pictures.toml")]
    steps = [step for recipe in recipes for step in recipe.request.get("steps", [])]
    windows = {window["name"] for step in steps for window in step.get("windows", [])}
    assert {step["do"] for step in steps} - set(re.findall(r'\["([a-z]+)"\] =', kinds)) == set()
    assert windows - set(re.findall(r'"([a-z ]+)"', names)) == set()
    opens = protocol.split('["open"] =', 1)[1].split("?", 1)[0]
    assert {step["window"] for step in steps if step["do"] == "open"} - set(re.findall(r'"([a-z ]+)"', opens)) == set()


def test_the_mod_receives_only_what_it_performs(tmp_path: Path) -> None:
    extra = 'marks = ["button:Give Items"]\ncrop = { around = ["player"] }\ncamera = { look_up = 1.2 }\n'
    recipe = load_recipe(write(tmp_path, HEAD + SHOT + extra))
    assert recipe.request["steps"] == [
        {"do": "picture", "locate": ["button:Give Items", "player"], "camera": {"lookUp": 1.2}}
    ]


def test_the_size_of_the_window_reaches_the_mod(tmp_path: Path) -> None:
    recipe = load_recipe(write(tmp_path, HEAD + '[[step]]\ndo = "screen"\nsize = [1920, 1080]\n' + SHOT))
    assert recipe.request["steps"][0] == {"do": "screen", "size": [1920, 1080]}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (HEAD + '[[step]]\ndo = "greet"\nwhom = "Guard"\n' + SHOT, "step 1: unknown whom"),
        (HEAD + '[[step]]\ndo = "fly"\n' + SHOT, "unknown step fly"),
        (HEAD + SHOT.replace("expect = { level = 1 }", ""), "what must be true"),
        (HEAD, "at least one picture"),
        (HEAD + SHOT + "crop = { part = [0, 1, 1, 0] }\n", "a part is"),
    ],
)
def test_a_mistake_in_a_recipe_is_named(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(RecipeError, match=message):
        load_recipe(write(tmp_path, text))


def test_two_recipes_cannot_make_the_same_file(tmp_path: Path) -> None:
    write(tmp_path, HEAD + SHOT)
    write(tmp_path, HEAD + SHOT, "b.toml")
    with pytest.raises(RecipeError, match=r"A.png is in both a and b"):
        load_recipes(tmp_path)


def test_facts_that_differ_are_listed() -> None:
    facts = {"level": 7, "items": ["Bread"], "conversation": "Guard says: Hello"}
    assert unmet({"items": ["Bread"], "conversation": ["Hello"], "no_items": ["Dock Pass"]}, facts) == []
    assert unmet({"level": 1, "items": ["Water"], "no_items": ["Bread"]}, facts) == [
        "level is 7, not 1",
        "items lacks Water: ['Bread']",
        "items has Bread: ['Bread']",
    ]
    with pytest.raises(RecipeError, match="does not report mana"):
        unmet({"mana": 1}, facts)


def test_a_crop_surrounds_its_subjects_and_keeps_the_shape() -> None:
    shot = Image.new("RGB", (3200, 1800))
    # The subject is red, in the corner of a screen half as large as the screenshot.
    shot.paste((255, 0, 0), (0, 0, 400, 400))
    places = {"player": [0.0, 0.0, 200.0, 200.0]}
    result = compose(shot, picture(crop={"around": ["player"], "margin": 0}), (1600, 900), places)
    assert result.size == (1040, 585)
    # 400 of the box's 711 pixels are red, from its left edge.
    assert result.getpixel((560, 300)) == (255, 0, 0)
    assert result.getpixel((620, 300)) == (0, 0, 0)


def test_a_part_shows_only_that_part_of_its_subjects() -> None:
    shot = Image.new("RGB", (3200, 1800))
    # The upper half of the window is red, the lower half blue.
    shot.paste((255, 0, 0), (400, 0, 1440, 585))
    shot.paste((0, 0, 255), (400, 585, 1440, 1170))
    crop = {"around": ["window:song"], "margin": 0, "part": [0, 0, 1, 0.5]}
    result = compose(shot, picture(crop=crop), (1600, 900), {"window:song": [200.0, 0.0, 520.0, 585.0]})
    assert result.getpixel((5, 5)) == result.getpixel((1030, 575)) == (255, 0, 0)


def test_a_part_of_the_screen_needs_no_subject() -> None:
    shot = Image.new("RGB", (1600, 900))
    shot.paste((255, 0, 0), (0, 0, 800, 450))
    result = compose(shot, picture(crop={"part": [0, 0, 0.5, 0.5]}, size=(800, 450)), (1600, 900), {})
    assert result.getpixel((795, 445)) == (255, 0, 0)


def test_a_mark_frames_its_button_and_must_be_on_the_screen() -> None:
    shot = Image.new("RGB", (3200, 1800))
    marked = picture(marks=("button:Give Items",))
    result = compose(shot, marked, (1600, 900), {"button:Give Items": [800.0, 450.0, 160.0, 45.0]})
    assert result.getpixel((570, 290)) == MARK_COLOR
    assert result.getpixel((570, 305)) == (0, 0, 0)
    with pytest.raises(PictureError, match="outside the screen"):
        compose(shot, marked, (1600, 900), {"button:Give Items": [1500.0, 450.0, 160.0, 45.0]})


def test_a_dark_place_is_brightened_as_its_recipe_says(tmp_path: Path) -> None:
    recipe = load_recipe(write(tmp_path, HEAD + SHOT + "brighten = 0.5\n"))
    shot = Image.new("RGB", (1040, 585), (64, 64, 64))
    assert compose(shot, recipe.pictures[0], (1040, 585), {}).getpixel((5, 5)) == (128, 128, 128)
    assert "brighten" not in recipe.request["steps"][0]
