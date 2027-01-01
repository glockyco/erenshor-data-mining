"""The inputs of the maps build that Git lacks, in public GitHub releases.

``src/maps/published-data.json`` names each archive with its checksum, so a commit fixes its data and
GitHub or another checkout can build it without the game.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from .publication import sha256

RECORD_NAME = "published-data.json"
RELEASES_URL = "https://github.com/glockyco/erenshor-data-mining/releases/download"
# Players see the other variants later, so nothing of them may become public.
PUBLIC_VARIANT = "main"
DATABASE_NAME = "erenshor-main.sqlite"
# The tiles are most of the data and rarely change, so they have an archive of their own.
ARCHIVES = {
    "map-tiles.tar.gz": ("tiles",),
    "map-data.tar.gz": ("items", "characters"),
}
_GENERATED = {"tiles/tiles-manifest.json"}

Publish = Callable[[str, list[Path], str], None]


def _files(maps_dir: Path, database: Path, name: str) -> dict[str, Path]:
    """Every file of an archive by its name in there."""
    static = maps_dir / "static"
    files = {
        path.relative_to(static).as_posix(): path
        for folder in ARCHIVES[name]
        for path in sorted((static / folder).rglob("*"))
        if path.is_file() and not path.name.startswith(".")
    }
    for generated in _GENERATED:
        files.pop(generated, None)
    if not files:
        raise ValueError(f"No files for {name} under {static}. Run `erenshor maps build` first.")
    if name == "map-data.tar.gz":
        files[DATABASE_NAME] = database
    return files


def _contents(files: dict[str, Path]) -> str:
    digest = hashlib.sha256()
    for name, path in sorted(files.items()):
        digest.update(f"{sha256(path)} {name}\n".encode())
    return digest.hexdigest()


def _publish(tag: str, archives: list[Path], title: str) -> None:
    notes = "The data that the maps site is built from. The interactive-map skill explains how a checkout downloads it."
    command = ["gh", "release", "create", tag, *map(str, archives), "--prerelease", "--title", title, "--notes", notes]
    subprocess.run(command, check=True)


def release(maps_dir: Path, database: Path, variant: str, build_id: str, *, publish: Publish = _publish) -> list[str]:
    """Upload each archive whose contents no earlier release has, and record all of them."""
    if variant != PUBLIC_VARIANT or database.name != DATABASE_NAME:
        raise ValueError(f"Only the variant {PUBLIC_VARIANT} may become public, not {variant} ({database.name})")
    record = maps_dir / RECORD_NAME
    previous = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
    recorded: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as folder:
        packed = []
        files = {name: _files(maps_dir, database, name) for name in ARCHIVES}
        contents = {name: _contents(held) for name, held in files.items()}
        changed = [name for name in ARCHIVES if previous.get(name, {}).get("contents") != contents[name]]
        tag = f"map-data-{build_id}-{hashlib.sha256(''.join(contents.values()).encode()).hexdigest()[:12]}"
        for name in ARCHIVES:
            if name not in changed:
                recorded[name] = previous[name]
                continue
            path = Path(folder) / name
            with tarfile.open(path, "w:gz", compresslevel=6) as archive:
                for member, source in files[name].items():
                    archive.add(source, member, filter=_anonymous)
            packed.append(path)
            recorded[name] = {
                "release": tag,
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
                "contents": contents[name],
            }
        if packed:
            publish(tag, packed, f"Map data for build {build_id}")
    record.write_text(json.dumps(recorded, indent=4) + "\n", encoding="utf-8")
    return changed


def _anonymous(member: tarfile.TarInfo) -> tarfile.TarInfo:
    """Leave out the account of this computer."""
    member.uid = member.gid = 0
    member.uname = member.gname = ""
    return member


def _download(url: str, target: Path) -> None:
    request = Request(url, headers={"User-Agent": "erenshor-cli"})
    with urlopen(request, timeout=300) as response, target.open("wb") as output:
        shutil.copyfileobj(response, output)


def install(maps_dir: Path, database: Path, *, download: Callable[[str, Path], None] = _download) -> None:
    """Put the data of this commit where `maps build` reads it. Existing data is never replaced."""
    static = maps_dir / "static"
    existing = [path for path in (database, *_folders(static)) if path.exists()]
    if existing:
        raise ValueError("This checkout already has map data: " + ", ".join(map(str, existing)))
    record = json.loads((maps_dir / RECORD_NAME).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as folder:
        for name in ARCHIVES:
            path = Path(folder) / name
            download(f"{RELEASES_URL}/{record[name]['release']}/{name}", path)
            if sha256(path) != record[name]["sha256"]:
                raise ValueError(f"{name} is not the archive that {RECORD_NAME} names")
            with tarfile.open(path) as archive:
                archive.extractall(static, filter="data")
    database.parent.mkdir(parents=True, exist_ok=True)
    # The static folder is published, so the database must not stay there.
    (static / DATABASE_NAME).replace(database)


def _folders(static: Path) -> Iterable[Path]:
    return (static / folder for folders in ARCHIVES.values() for folder in folders)


def assert_recorded(maps_dir: Path, database: Path) -> None:
    """Fail unless the record names the data that is here, which GitHub would otherwise not build."""
    record_path = maps_dir / RECORD_NAME
    record = json.loads(record_path.read_text(encoding="utf-8"))
    for name in ARCHIVES:
        if record.get(name, {}).get("contents") != _contents(_files(maps_dir, database, name)):
            raise ValueError(
                f"{RECORD_NAME} names other data than this checkout has. Run `erenshor maps release-data`."
            )
