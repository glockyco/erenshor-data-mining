"""The files for a mod's pages, and the mod in the capture copy."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from PIL import Image

from erenshor.application.capture.article_pictures import RecipeError
from erenshor.application.capture.isolated_game import CaptureGame, CaptureGameError, mod_installed
from erenshor.application.capture.mod_pictures import GAP, load_mod_recipe, write_outputs

HEAD = """pages = ["/a"]
config = ["a.cfg"]
[character]
name = "New"
class = "Arcanist"
"""
STEP = '[[step]]\ndo = "picture"\nfile = "{}.png"\nexpect = {{ level = 1 }}\n'


def recipe_file(tmp_path: Path, outputs: str) -> Path:
    path = tmp_path / "pictures.toml"
    path.write_text(HEAD + STEP.format("a") + STEP.format("b") + outputs, encoding="utf-8")
    return path


def test_a_grid_shows_its_pictures_in_order(tmp_path: Path) -> None:
    for name, color in (("a", "red"), ("b", "blue")):
        Image.new("RGB", (100, 50), color).save(tmp_path / f"{name}.png")
    recipe = load_mod_recipe(
        recipe_file(tmp_path, '[[output]]\nfile = "grid.png"\npictures = ["a.png", "b.png"]\ncolumns = 2\n')
    )
    (path,) = write_outputs(recipe, tmp_path, tmp_path / "out")
    with Image.open(path) as grid:
        assert grid.size == (200 + GAP, 50)
        assert grid.getpixel((5, 5)) == (255, 0, 0)
        assert grid.getpixel((105 + GAP, 5)) == (0, 0, 255)


def test_an_output_needs_a_picture_that_a_step_takes(tmp_path: Path) -> None:
    with pytest.raises(RecipeError, match=r"no step takes c\.png"):
        load_mod_recipe(recipe_file(tmp_path, '[[output]]\nfile = "x.png"\npictures = ["c.png"]\n'))


def copy_of_the_game(tmp_path: Path) -> tuple[CaptureGame, Path]:
    game = tmp_path / "game"
    (game / "BepInEx/plugins/HotRepl").mkdir(parents=True)
    (game / "BepInEx/config").mkdir()
    (game / "BepInEx/config/a.cfg").write_text("changed")
    (tmp_path / "user.reg").write_text('[Mac]\n"AllowSetGamma"=dword:00000000\n')
    package = tmp_path / "mod.zip"
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("plugins/A/A.dll", "dll")
        archive.writestr("README.md", "text")
    return CaptureGame(tmp_path, game, "1"), package


def test_a_mod_starts_with_its_defaults_and_leaves_nothing_behind(tmp_path: Path) -> None:
    game, package = copy_of_the_game(tmp_path)
    registry = (tmp_path / "user.reg").read_text()
    with pytest.raises(RuntimeError, match="crash"), mod_installed(game, package, ["a.cfg"]):
        assert (game.path / "BepInEx/plugins/A/A.dll").is_file()
        assert not (game.path / "BepInEx/config/a.cfg").exists()
        assert "RetinaMode" in (tmp_path / "user.reg").read_text()
        (game.path / "BepInEx/config/new.cfg").write_text("written by the mod")
        raise RuntimeError("crash")
    assert [path.name for path in (game.path / "BepInEx/plugins").iterdir()] == ["HotRepl"]
    assert [path.name for path in (game.path / "BepInEx/config").iterdir()] == ["a.cfg"]
    assert (game.path / "BepInEx/config/a.cfg").read_text() == "changed"
    assert (tmp_path / "user.reg").read_text() == registry


def test_a_mod_that_is_still_there_stops_the_capture(tmp_path: Path) -> None:
    game, package = copy_of_the_game(tmp_path)
    (game.path / "BepInEx/plugins/A").mkdir()
    with pytest.raises(CaptureGameError, match="still has the mod"), mod_installed(game, package, ["a.cfg"]):
        pass
    assert (game.path / "BepInEx/plugins/A").is_dir()
