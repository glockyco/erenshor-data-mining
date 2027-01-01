"""The public data release holds the released game only, and a checkout gets back exactly what was released."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from erenshor.application.maps import github_deploy, published_data


def _project(root: Path) -> tuple[Path, Path]:
    maps_dir = root / "maps"
    for name, text in {
        "tiles/Zone/0/0.webp": "tile",
        "tiles/tiles-manifest.json": "generated",
        "items/a.webp": "icon",
        "characters/b.webp": "portrait",
    }.items():
        path = maps_dir / "static" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    database = root / "variants" / "main" / published_data.DATABASE_NAME
    database.parent.mkdir(parents=True)
    database.write_text("database")
    return maps_dir, database


def test_install_restores_what_release_uploaded(tmp_path: Path) -> None:
    maps_dir, database = _project(tmp_path / "from")
    store = tmp_path / "store"
    store.mkdir()
    uploads: list[list[str]] = []

    def publish(_tag: str, archives: list[Path], _title: str) -> None:
        uploads.append([path.name for path in archives])
        for path in archives:
            shutil.copy(path, store / path.name)

    published_data.release(maps_dir, database, "main", "1", publish=publish)
    (maps_dir / "static/items/a.webp").write_text("new icon")
    with pytest.raises(ValueError, match="names other data"):
        published_data.assert_recorded(maps_dir, database)
    published_data.release(maps_dir, database, "main", "1", publish=publish)
    published_data.release(maps_dir, database, "main", "1", publish=publish)
    assert uploads == [["map-tiles.tar.gz", "map-data.tar.gz"], ["map-data.tar.gz"]]

    target = tmp_path / "to" / "maps"
    target.mkdir(parents=True)
    shutil.copy(maps_dir / published_data.RECORD_NAME, target)
    installed = tmp_path / "to" / "variants" / "main" / published_data.DATABASE_NAME

    def download(url: str, path: Path) -> None:
        shutil.copy(store / url.rsplit("/", 1)[1], path)

    published_data.install(target, installed, download=download)
    assert installed.read_text() == "database"
    assert {path.relative_to(target / "static").as_posix() for path in (target / "static").rglob("*.*")} == {
        "tiles/Zone/0/0.webp",
        "items/a.webp",
        "characters/b.webp",
    }
    with pytest.raises(ValueError, match="already has map data"):
        published_data.install(target, installed, download=download)


@pytest.mark.parametrize(("variant", "name"), [("playtest", "erenshor-main.sqlite"), ("main", "erenshor-demo.sqlite")])
def test_release_refuses_every_variant_but_main(tmp_path: Path, variant: str, name: str) -> None:
    maps_dir, database = _project(tmp_path)
    other = database.rename(database.with_name(name))
    with pytest.raises(ValueError, match="may become public"):
        published_data.release(maps_dir, other, variant, "1", publish=lambda *_: pytest.fail("uploaded"))


def test_install_refuses_an_archive_that_the_commit_does_not_name(tmp_path: Path) -> None:
    maps_dir = tmp_path / "maps"
    maps_dir.mkdir()
    record = {name: {"release": "r", "sha256": "0" * 64} for name in published_data.ARCHIVES}
    (maps_dir / published_data.RECORD_NAME).write_text(json.dumps(record))
    database = tmp_path / published_data.DATABASE_NAME
    with pytest.raises(ValueError, match="is not the archive"):
        published_data.install(maps_dir, database, download=lambda _url, path: path.write_text("other"))
    assert not database.exists()


@pytest.mark.parametrize(
    ("file", "address"),
    [
        ("index.html", "/"),
        ("maps/index.html", "/maps/"),
        ("maps/Azure's End.html", "/maps/Azure%27s%20End"),
        ("404.html", "/an-address-without-a-page"),
        ("_app/version.json", "/_app/version.json"),
    ],
)
def test_addresses_are_those_cloudflare_serves(file: str, address: str) -> None:
    assert github_deploy.address_of(file) == address
