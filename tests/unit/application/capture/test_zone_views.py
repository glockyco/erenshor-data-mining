"""A capture of places goes on where it stopped, and its pictures follow their recipe."""

from __future__ import annotations

import json
from contextlib import nullcontext
from typing import TYPE_CHECKING, Any

import pytest
from PIL import Image

from erenshor.application.capture import landscapes, zone_views
from erenshor.application.capture.article_pictures import RecipeError, load_recipe
from erenshor.application.capture.zone_views import capture_views, develop, plans

if TYPE_CHECKING:
    from pathlib import Path


def view(file: str, scene: str = "Azure", **changes: Any) -> dict[str, Any]:
    camera = {"scene": scene, "landing": [1, 2, 3], "origin": [0, 0, 0], "target": [1, 0, 0], "fov": 60}
    return {**zone_views.OPTIONAL, "file": file, **camera, **changes}


def test_views_share_a_zone_load_only_when_the_player_stands_at_the_same_place() -> None:
    views = [view("a.jpg"), view("b.jpg", landing=[9, 9, 9]), view("c.jpg")]
    assert [[v["file"] for v in group] for _, group in plans(views)] == [["a.jpg", "c.jpg"], ["b.jpg"]]


def test_a_second_capture_takes_only_the_zones_that_are_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    taken: list[str] = []
    broken = {"Brake"}

    def capture(plan: dict[str, Any], directory: Path) -> None:
        folder = directory / plan["scene"]
        folder.mkdir(parents=True)
        taken.append(plan["scene"])
        if plan["scene"] in broken:
            raise RuntimeError("The game closed")
        for index in range(len(plan["views"])):
            Image.new("RGB", (16, 9), "blue").save(folder / f"{index:02}.png")
        (folder / "result.jsonl").write_text(json.dumps({"type": "views_complete"}))

    monkeypatch.setattr(landscapes, "capture", capture)
    views = [view("a.jpg"), view("b.jpg", "Brake"), view("c.jpg", "Hidden")]
    with pytest.raises(RuntimeError):
        capture_views(views, tmp_path, nullcontext, taken.append)
    broken.clear()
    taken.clear()
    assert set(capture_views(views, tmp_path, nullcontext, lambda _: None)) == {"a.jpg", "b.jpg", "c.jpg"}
    assert taken == ["Brake", "Hidden"]


def test_a_view_is_cropped_and_brightened_as_its_recipe_says() -> None:
    shot = Image.new("RGB", (16, 9), (16, 16, 16))
    picture = develop(shot, view("a.jpg", crop=[0, 0, 8, 4], brighten=0.6))
    assert picture.size == (8, 4)
    assert picture.getpixel((0, 0)) == (48, 48, 48)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[[view]]\nfile = "a.jpg"\n', "view 1: lacks fov, landing"),
        ('[[view]]\nfile = "a.jpg"\nzoom = 2\n', "unknown zoom"),
        ('[[view]]\nfile = "a.jpg"\n[textures]\n"b.png" = "B.png"\n', "either steps, textures or views"),
    ],
)
def test_a_mistake_in_a_view_is_named(tmp_path: Path, text: str, message: str) -> None:
    path = tmp_path / "a.toml"
    path.write_text('pages = ["A"]\n' + text)
    with pytest.raises(RecipeError, match=message):
        load_recipe(path)
