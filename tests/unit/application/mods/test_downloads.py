"""Behavior of the released mod files that the website serves."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from erenshor.application.mods.catalog import public_mods
from erenshor.application.mods.downloads import FILES_PATH, METADATA_PATH, ensure_downloads, update_downloads


class _GitHub:
    """Serve releases as the public API does, together with their files."""

    def __init__(self) -> None:
        self.releases: list[dict[str, Any]] = []
        self.files: dict[str, bytes] = {}
        self.requested: list[str] = []

    def release(self, tag: str, published: str, *names: str, draft: bool = False) -> None:
        assets = []
        for name in names:
            url = f"https://example.invalid/{tag}/{name}"
            self.files[url] = f"{tag} {name}".encode()
            assets.append({"name": name, "browser_download_url": url})
        self.releases.append({"tag_name": tag, "draft": draft, "published_at": published, "assets": assets})

    def fetch(self, url: str) -> bytes:
        self.requested.append(url)
        if url in self.files:
            return self.files[url]
        page = int(url.rpartition("page=")[2])
        return json.dumps(self.releases[(page - 1) * 100 : page * 100]).encode()


def _publish_all(github: _GitHub) -> None:
    for mod in public_mods():
        for version, day in (("2027.104.0", "2027-01-04"), ("2026.1201.0", "2026-12-01")):
            zip_name = f"{mod.package_name}-{version}-BepInEx.zip"
            github.release(f"{mod.mod_id}-v{version}", f"{day}T10:00:00Z", zip_name, mod.dll_name)


def test_update_records_and_stores_the_newest_published_release(tmp_path: Path) -> None:
    github = _GitHub()
    github.release("sprint-v2027.105.0", "2027-01-05T10:00:00Z", draft=True)
    for number in range(100):
        github.release(f"other-v{number}", "2027-01-06T10:00:00Z")
    _publish_all(github)
    stale = tmp_path / FILES_PATH / "Sprint-2026.1201.0-BepInEx.zip"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old")

    update_downloads(tmp_path, fetch=github.fetch)

    recorded = json.loads((tmp_path / METADATA_PATH).read_text())
    assert set(recorded) == {mod.mod_id for mod in public_mods()}
    content = b"sprint-v2027.104.0 Sprint.dll"
    assert recorded["sprint"]["version"] == "2027.104.0"
    assert recorded["sprint"]["released"] == "2027-01-04"
    assert recorded["sprint"]["bepinex"]["file"] == "Sprint-2027.104.0-BepInEx.zip"
    assert recorded["sprint"]["lunaris"] == {
        "file": "Sprint.dll",
        "sha256": hashlib.sha256(content).hexdigest(),
        "url": "https://example.invalid/sprint-v2027.104.0/Sprint.dll",
    }
    assert (tmp_path / FILES_PATH / "Sprint.dll").read_bytes() == content
    assert not stale.exists()


def test_update_fails_when_a_mod_has_no_published_release(tmp_path: Path) -> None:
    github = _GitHub()
    github.release("sprint-v2027.105.0", "2027-01-05T10:00:00Z", "Sprint.dll", draft=True)

    with pytest.raises(ValueError, match="no published GitHub release"):
        update_downloads(tmp_path, fetch=github.fetch)

    assert not (tmp_path / METADATA_PATH).exists()


def test_ensure_downloads_only_absent_and_changed_files(tmp_path: Path) -> None:
    github = _GitHub()
    _publish_all(github)
    update_downloads(tmp_path, fetch=github.fetch)
    files = tmp_path / FILES_PATH
    expected = {path.name: path.read_bytes() for path in files.iterdir()}
    (files / "Sprint.dll").unlink()
    (files / "AdventureGuide.dll").write_bytes(b"changed")
    github.requested.clear()

    ensure_downloads(tmp_path, fetch=github.fetch)

    assert {path.name: path.read_bytes() for path in files.iterdir()} == expected
    assert sorted(url.rpartition("/")[2] for url in github.requested) == ["AdventureGuide.dll", "Sprint.dll"]


def test_ensure_needs_no_recorded_release(tmp_path: Path) -> None:
    ensure_downloads(tmp_path, fetch=lambda url: pytest.fail(f"requested {url}"))

    assert not (tmp_path / FILES_PATH).exists()
