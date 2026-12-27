"""The record of the approved article pictures, and their place in the published catalog.

``wiki/pictures/captures.json`` binds each published picture to the steps that
made it, the game build it shows and its bytes. The pictures themselves stay
outside Git, because their recipes can make them again.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING, Literal

from erenshor.application.pictures import identify

from .image_publication import Catalog, Picture

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from pathlib import Path

    from erenshor.application.capture.article_pictures import Recipe

Status = Literal["new", "recipe changed", "older build", "file missing", "captured", "approved"]

RECORD_FILE = "captures.json"
_SHOWN_FILE = re.compile(r"(?:File:|(?:^|\|)\s*image\d?\s*=\s*)([^|\]\n{}]+?\.(?:png|jpg|jpeg|gif))", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class PictureRecord:
    """One approved picture."""

    file: str
    recipe: str
    steps_sha256: str
    game_build: str
    sha256: str


def load_records(path: Path) -> dict[str, PictureRecord]:
    if not path.exists():
        return {}
    return {entry["file"]: PictureRecord(**entry) for entry in json.loads(path.read_text(encoding="utf-8"))}


def save_records(path: Path, records: Mapping[str, PictureRecord]) -> None:
    entries = [asdict(record) for _, record in sorted(records.items())]
    path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def statuses(
    recipes: Iterable[Recipe], records: Mapping[str, PictureRecord], build: str, approved_dir: Path
) -> dict[str, Status]:
    """What each recipe's picture needs. Only an approved picture of the current build needs nothing."""
    result: dict[str, Status] = {}
    for recipe in recipes:
        for picture in recipe.pictures:
            record = records.get(picture.file)
            if record is None:
                result[picture.file] = "new"
            elif record.steps_sha256 != picture.steps_sha256:
                result[picture.file] = "recipe changed"
            elif record.game_build != build:
                result[picture.file] = "older build"
            elif not (approved_dir / picture.file).is_file():
                result[picture.file] = "file missing"
            else:
                result[picture.file] = "approved"
    return result


def staged_pictures(recipe: Recipe, staging: Path) -> dict[str, PictureRecord]:
    """The captures of a recipe that wait for review.

    Raises:
        ValueError: A capture was made with other steps than the recipe has now, or changed since.
    """
    source = staging / recipe.name / RECORD_FILE
    if not source.is_file():
        return {}
    captured = json.loads(source.read_text(encoding="utf-8"))
    steps = {picture.file: picture.steps_sha256 for picture in recipe.pictures}
    result = {}
    for entry in captured["pictures"]:
        file = entry["file"]
        # A trial picture that the recipe no longer names is not up for review.
        if file not in steps:
            continue
        if steps[file] != entry["steps_sha256"]:
            raise ValueError(f"The recipe of {file} changed after its capture. Capture {recipe.name} again.")
        if hashlib.sha256((source.parent / file).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"{file} changed after its capture. Capture {recipe.name} again.")
        result[file] = PictureRecord(file, recipe.name, entry["steps_sha256"], captured["game_build"], entry["sha256"])
    return result


def waiting_for_review(
    staged: Mapping[str, PictureRecord], records: Mapping[str, PictureRecord]
) -> dict[str, PictureRecord]:
    """The captures that nobody has approved yet."""
    return {file: record for file, record in staged.items() if records.get(file) != record}


def approve(
    staged: Mapping[str, PictureRecord], files: Collection[str], staging: Path, approved_dir: Path, record_path: Path
) -> dict[str, PictureRecord]:
    """Copy the named captures to the approved pictures and record them."""
    if unknown := sorted(set(files) - set(staged)):
        raise ValueError(f"No capture waits for review: {', '.join(unknown)}")
    records = load_records(record_path)
    approved_dir.mkdir(parents=True, exist_ok=True)
    for file in files:
        shutil.copyfile(staging / staged[file].recipe / file, approved_dir / file)
        records[file] = staged[file]
    save_records(record_path, records)
    return records


def with_article_pictures(catalog: Catalog, records: Mapping[str, PictureRecord], approved_dir: Path) -> Catalog:
    """Add the approved article pictures to the pictures that a publication compares with the wiki.

    Raises:
        FileNotFoundError: An approved picture is not on this computer.
        ValueError: An approved picture changed, or its title already names a picture of the game data.
    """
    pictures, titles, entities = dict(catalog.pictures), dict(catalog.titles), dict(catalog.entities)
    for record in records.values():
        path, title = approved_dir / record.file, f"File:{record.file}"
        if not path.is_file():
            raise FileNotFoundError(f"Capture {record.file} again with recipe {record.recipe}: {path} is missing")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != record.sha256:
            raise ValueError(f"{path} changed after its approval")
        if title in titles:
            raise ValueError(f"{title} already names a picture of the game data")
        identity = identify(data)
        pictures[identity.pixel_hash] = Picture(
            image_hash=identity.pixel_hash,
            kind="article",
            width=identity.width,
            height=identity.height,
            sha1=hashlib.sha1(data, usedforsecurity=False).hexdigest(),
            source=f"wiki/pictures/{record.recipe}.toml",
            path=path,
            approved_build=record.game_build,
        )
        titles[title] = identity.pixel_hash
        entities[title] = f"article:{record.recipe}"
    return replace(catalog, pictures=pictures, titles=titles, entities=entities)


def shown_files(sources: Sequence[Path]) -> dict[str, set[str]]:
    """Every file that page sources show, with the pages that show it."""
    result: dict[str, set[str]] = {}
    for source in sources:
        for match in _SHOWN_FILE.finditer(source.read_text(encoding="utf-8")):
            result.setdefault(match[1].strip().replace("_", " "), set()).add(source.stem)
    return result
