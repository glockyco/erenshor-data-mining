"""Serve the newest released mod files from the maps website."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple
from urllib.request import Request, urlopen

from erenshor.application.mods.catalog import ModDefinition, public_mods
from erenshor.application.mods.package import bepinex_file

RELEASES_URL = "https://api.github.com/repos/glockyco/erenshor-data-mining/releases"
METADATA_PATH = Path("src/lib/data/mod-downloads.json")
FILES_PATH = Path("static/mods")
_PAGE_SIZE = 100

Fetch = Callable[[str], bytes]


class _File(NamedTuple):
    file: str
    sha256: str
    url: str


def fetch(url: str) -> bytes:
    """Read one public URL."""
    with urlopen(Request(url, headers={"User-Agent": "erenshor-cli"}), timeout=60) as response:
        content: bytes = response.read()
    return content


def update_downloads(maps_dir: Path, *, fetch: Fetch = fetch) -> dict[str, Any]:
    """Record and download the newest published release of every public mod."""
    releases = _published_releases(fetch)
    downloads: dict[str, Any] = {}
    contents: dict[str, bytes] = {}
    for mod in public_mods():
        prefix = f"{mod.mod_id}-v"
        matching = [release for release in releases if release["tag_name"].startswith(prefix)]
        if not matching:
            raise ValueError(f"{mod.display_name} has no published GitHub release")
        release = max(matching, key=lambda release: release["published_at"])
        version = release["tag_name"].removeprefix(prefix)
        entry: dict[str, Any] = {"version": version, "released": release["published_at"][:10]}
        for loader, name in (("bepinex", bepinex_file(mod, version)), ("lunaris", mod.dll_name)):
            url = _asset_url(release, mod, name)
            contents[name] = fetch(url)
            entry[loader] = _File(name, hashlib.sha256(contents[name]).hexdigest(), url)._asdict()
        downloads[mod.mod_id] = entry
    _replace_files(maps_dir / FILES_PATH, contents)
    metadata = maps_dir / METADATA_PATH
    metadata.parent.mkdir(parents=True, exist_ok=True)
    metadata.write_text(json.dumps(downloads, indent=4) + "\n", encoding="utf-8")
    return downloads


def ensure_downloads(maps_dir: Path, *, fetch: Fetch = fetch) -> None:
    """Provide exactly the recorded files, downloading each one that is absent or different."""
    metadata = maps_dir / METADATA_PATH
    if not metadata.is_file():
        return
    downloads = json.loads(metadata.read_text(encoding="utf-8"))
    contents: dict[str, bytes] = {}
    for entry in downloads.values():
        for loader in ("bepinex", "lunaris"):
            expected = _File(**entry[loader])
            path = maps_dir / FILES_PATH / expected.file
            content = path.read_bytes() if path.is_file() else b""
            if hashlib.sha256(content).hexdigest() != expected.sha256:
                if not expected.url:
                    raise ValueError(f"{metadata} has no URL for {expected.file}. Run 'erenshor mod downloads'.")
                content = fetch(expected.url)
                actual = hashlib.sha256(content).hexdigest()
                if actual != expected.sha256:
                    raise ValueError(f"{expected.url} has SHA-256 {actual}, but {metadata} records {expected.sha256}")
            contents[expected.file] = content
    _replace_files(maps_dir / FILES_PATH, contents)


def _published_releases(fetch: Fetch) -> list[dict[str, Any]]:
    releases: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = json.loads(fetch(f"{RELEASES_URL}?per_page={_PAGE_SIZE}&page={page}"))
        releases.extend(release for release in batch if not release["draft"])
        if len(batch) < _PAGE_SIZE:
            return releases
        page += 1


def _asset_url(release: dict[str, Any], mod: ModDefinition, name: str) -> str:
    for asset in release["assets"]:
        if asset["name"] == name:
            url: str = asset["browser_download_url"]
            return url
    raise ValueError(f"The release {release['tag_name']} of {mod.display_name} has no file {name}")


def _replace_files(directory: Path, contents: dict[str, bytes]) -> None:
    """Write ``contents`` and remove everything else, because the site publishes the whole directory."""
    directory.mkdir(parents=True, exist_ok=True)
    for path in directory.iterdir():
        if path.name not in contents:
            path.unlink()
    for name, content in contents.items():
        (directory / name).write_bytes(content)
