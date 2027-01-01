"""Behavior of the files that a mod release consists of."""

from __future__ import annotations

import json
import subprocess
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from erenshor.application.mods import local_workflow
from erenshor.application.mods.artifacts import REQUIRED_DLLS
from erenshor.application.mods.catalog import lookup_mod
from erenshor.application.mods.package import file_time, package_release, plan_release, write_package

_TAG = "interactive-map-companion-v2027.104.0"


def _repo(tmp_path: Path) -> SimpleNamespace:
    root = tmp_path / "repo"
    references = root / local_workflow.REFERENCES_DIR
    for folder, names in {"game": REQUIRED_DLLS, **local_workflow.LOADER_REFERENCES}.items():
        (references / folder).mkdir(parents=True)
        for name in names:
            (references / folder / name).write_bytes(b"reference")
    mod = root / "src/mods/InteractiveMapCompanion"
    (mod / "thunderstore").mkdir(parents=True)
    (mod / "thunderstore/icon.png").write_bytes(b"icon")
    (mod / "thunderstore/README.md").write_text("# Read me\n")
    (mod / "thunderstore/THIRD-PARTY-LICENSES.txt").write_text("MIT\n")
    (mod / "CHANGELOG.md").write_text("# Changelog\n\n## 2027.104.0\n\n- New.\n\n## 2026.101.0\n\n- Old.\n")
    (mod / "thunderstore.toml").write_text(
        """[package]
namespace = "WoW_Much"
name = "InteractiveMapCompanion"
versionNumber = "0.0.0"
description = "Live \u2014 map."
websiteUrl = ""

[package.dependencies]
BepInEx-BepInExPack = "5.4.2304"
"""
    )
    return SimpleNamespace(repo_root=root)


def _compiler(args: list[str], *, cwd: Path, check: bool) -> subprocess.CompletedProcess[str]:
    """Write the DLLs that dotnet would, each holding the loader it was built for."""
    options = dict(arg.removeprefix("-p:").split("=") for arg in args if arg.startswith("-p:"))
    loader = options["ModLoader"]
    output = cwd / "bin" / args[args.index("--configuration") + 1] / "netstandard2.1" / loader
    output.mkdir(parents=True, exist_ok=True)
    files = ["InteractiveMapCompanion.dll"]
    if options.get("SkipILRepack") == "true":
        files += ["Fleck.dll", "BouncyCastle.Cryptography.dll", "Newtonsoft.Json.dll"]
    for name in files:
        (output / name).write_text(f"{loader} {options['ModVersion']} {name}")
    return subprocess.CompletedProcess(args, 0)


@pytest.fixture(autouse=True)
def _dotnet_available(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(local_workflow, "check_dotnet_available", lambda: True)


def test_release_holds_both_builds_and_the_notes_of_its_version(tmp_path: Path) -> None:
    output = tmp_path / "dist"

    package_release(_repo(tmp_path), _TAG, output, runner=_compiler)

    package = output / "InteractiveMapCompanion-2027.104.0-BepInEx.zip"
    assert {path.name for path in output.iterdir()} == {
        package.name,
        "InteractiveMapCompanion.dll",
        "notes.md",
        "title.txt",
    }
    plugins = "plugins/InteractiveMapCompanion"
    with zipfile.ZipFile(package) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(contents.pop("manifest.json"))
    changelog = contents.pop("CHANGELOG.md").decode()
    assert contents == {
        "icon.png": b"icon",
        "README.md": b"# Read me\n",
        "THIRD-PARTY-LICENSES.txt": b"MIT\n",
        **{
            f"{plugins}/{name}": f"bepinex 2027.104.0 {name}".encode()
            for name in lookup_mod("interactive-map-companion").thunderstore_files
        },
    }
    assert "- New." in changelog and "- Old." in changelog
    assert manifest == {
        "namespace": "WoW_Much",
        "name": "InteractiveMapCompanion",
        "description": "Live \u2014 map.",
        "version_number": "2027.104.0",
        "dependencies": ["BepInEx-BepInExPack-5.4.2304"],
        "website_url": "",
        "FullName": "WoW_Much-InteractiveMapCompanion",
    }
    lunaris = (output / "InteractiveMapCompanion.dll").read_text()
    assert lunaris == "lunaris 2027.104.0 InteractiveMapCompanion.dll"
    notes = (output / "notes.md").read_text()
    assert notes.startswith("- New.\n") and "Old" not in notes
    assert (output / "title.txt").read_text() == "Interactive Map Companion 2027.104.0\n"


def test_same_files_give_the_same_package_bytes(tmp_path: Path) -> None:
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    files = {"README.md": b"text" * 100, "plugins/Sprint/Sprint.dll": b"dll"}

    write_package(first, files, "2026.1231.1")
    write_package(second, files, "2026.1231.1")

    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert {info.date_time for info in archive.infolist()} == {(2026, 12, 31, 0, 1, 0)}


def test_every_version_gives_its_files_another_time() -> None:
    # BepInEx reads a plugin again only when the time of its file changed.
    versions = ["2026.1231.0", "2026.1231.1", "2027.104.0", "2027.104.61"]

    assert [file_time(version) for version in versions] == [
        (2026, 12, 31, 0, 0, 0),
        (2026, 12, 31, 0, 1, 0),
        (2027, 1, 4, 0, 0, 0),
        (2027, 1, 4, 1, 1, 0),
    ]


@pytest.mark.parametrize("name", ["Assembly-CSharp.dll", "bepinex.dll", "Lunaris.dll", "0Harmony.dll"])
def test_package_rejects_game_and_loader_dlls(tmp_path: Path, name: str) -> None:
    package = tmp_path / "package.zip"

    with pytest.raises(ValueError, match=name):
        write_package(package, {f"plugins/Sprint/{name}": b"runtime"}, "2027.104.0")

    assert not package.exists()


@pytest.mark.parametrize(
    ("tag", "message"),
    [
        ("interactive-map-companion-v2026.101.0", "starts with 2027.104.0"),
        ("map-tile-capture-v2027.104.0", "internal mod"),
        ("unknown-v2027.104.0", "Unknown mod"),
        ("2027.104.0", "not a release tag"),
    ],
)
def test_release_needs_a_public_mod_and_its_newest_version(tmp_path: Path, tag: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        plan_release(_repo(tmp_path).repo_root, tag)
