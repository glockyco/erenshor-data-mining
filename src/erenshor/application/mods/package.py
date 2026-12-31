"""Build the files of one mod release: a BepInEx package, a Lunaris DLL and the release notes."""

from __future__ import annotations

import json
import subprocess
import tomllib
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from erenshor.application.mods import local_workflow
from erenshor.application.mods.artifacts import format_artifact_issues, is_forbidden_runtime_dll
from erenshor.application.mods.catalog import ModDefinition, lookup_mod
from erenshor.application.mods.changelog import latest_release

if TYPE_CHECKING:
    from erenshor.cli.context import CLIContext


@dataclass(frozen=True, slots=True)
class Release:
    """One released version of a public mod."""

    mod: ModDefinition
    version: str
    notes: str

    @property
    def bepinex_file(self) -> str:
        return bepinex_file(self.mod, self.version)


def bepinex_file(mod: ModDefinition, version: str) -> str:
    """Name of the BepInEx package in a GitHub release."""
    return f"{mod.package_name}-{version}-BepInEx.zip"


def plan_release(repo_root: Path, tag: str) -> Release:
    """Check that ``tag`` names a public mod and the first version in its changelog."""
    mod_id, separator, version = tag.rpartition("-v")
    if not separator:
        raise ValueError(f"{tag!r} is not a release tag such as adventure-guide-v2027.104.0")
    try:
        mod = lookup_mod(mod_id)
    except KeyError as exc:
        raise ValueError(f"Unknown mod: {mod_id}") from exc
    if not mod.public:
        raise ValueError(f"{mod_id} is an internal mod without public releases")
    changelog = repo_root / mod.directory / "CHANGELOG.md"
    latest, notes = latest_release(changelog.read_text(encoding="utf-8"))
    if latest != version:
        raise ValueError(f"The tag is {tag}, but {changelog} starts with {latest}")
    return Release(mod, version, notes)


def thunderstore_manifest(package: Mapping[str, Any], version: str) -> str:
    """Render manifest.json from the ``[package]`` table of thunderstore.toml."""
    manifest = {
        "namespace": package["namespace"],
        "name": package["name"],
        "description": package["description"],
        "version_number": version,
        "dependencies": [f"{name}-{required}" for name, required in package["dependencies"].items()],
        "website_url": package["websiteUrl"],
        "FullName": f"{package['namespace']}-{package['name']}",
    }
    return json.dumps(manifest, indent=2, ensure_ascii=False)


def file_time(version: str) -> tuple[int, int, int, int, int, int]:
    """The date in a version such as 2026.1231.1, with its last number as minutes of that day.

    BepInEx keeps what it read from a plugin until the time of its file changes, so every
    version needs its own time.
    """
    year, day, number = map(int, version.split("."))
    return year, day // 100, day % 100, number // 60, number % 60, 0


def write_package(path: Path, files: Mapping[str, bytes], version: str) -> None:
    """Write a ZIP whose bytes depend only on ``files`` and ``version``."""
    forbidden = [name for name in files if is_forbidden_runtime_dll(Path(name).name)]
    if forbidden:
        raise ValueError(f"Game and loader DLLs must not ship: {', '.join(forbidden)}")
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            info = zipfile.ZipInfo(name, date_time=file_time(version))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)


def _release_notes(release: Release) -> str:
    name = release.mod.package_name
    return f"""{release.notes}

BepInEx: unpack `{release.bepinex_file}` and copy its folder `plugins/{name}` into `BepInEx/plugins` in the game folder.
Lunaris: put `{name}.dll` into the folder `plugins` next to `Erenshor.exe` and turn the mod on in the Lunaris window.
"""


def package_release(
    cli_ctx: CLIContext,
    tag: str,
    output: Path,
    *,
    runner: local_workflow.ProcessRunner = subprocess.run,
) -> tuple[Path, ...]:
    """Build both loader versions of a release and write its files to ``output``."""
    release = plan_release(cli_ctx.repo_root, tag)
    mod = release.mod
    result = local_workflow.build_mods(
        cli_ctx, mod.mod_id, release.version, loader="all", configuration="Release", packaged=True, runner=runner
    )
    if result.failed:
        raise RuntimeError(f"Build failed for: {', '.join(result.failed)}")
    if result.artifact_issues:
        raise ValueError(f"Built files are not releasable:\n{format_artifact_issues(result.artifact_issues)}")

    source = cli_ctx.repo_root / mod.directory
    built = {
        loader: local_workflow.mod_output_dir(cli_ctx, mod.mod_id, loader, configuration="Release")
        for loader in mod.loaders
    }
    package = tomllib.loads((source / "thunderstore.toml").read_text(encoding="utf-8"))["package"]
    # The MIT License of the bundled libraries asks for its text in every copy.
    licenses = source / "thunderstore/THIRD-PARTY-LICENSES.txt"
    files = {
        "manifest.json": thunderstore_manifest(package, release.version).encode(),
        "icon.png": (source / "thunderstore/icon.png").read_bytes(),
        "README.md": (source / "thunderstore/README.md").read_bytes(),
        "CHANGELOG.md": (source / "CHANGELOG.md").read_bytes(),
        **({licenses.name: licenses.read_bytes()} if licenses.is_file() else {}),
        **{
            f"plugins/{mod.package_name}/{name}": (built["bepinex"] / name).read_bytes()
            for name in mod.thunderstore_files
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    package_path = output / release.bepinex_file
    write_package(package_path, files, release.version)
    # Lunaris loads every DLL in its folder, so a file name with a version would load the mod twice after an update.
    lunaris_path = output / mod.dll_name
    lunaris_path.write_bytes((built["lunaris"] / mod.dll_name).read_bytes())
    notes_path = output / "notes.md"
    notes_path.write_text(_release_notes(release), encoding="utf-8")
    title_path = output / "title.txt"
    title_path.write_text(f"{mod.display_name} {release.version}\n", encoding="utf-8")
    return package_path, lunaris_path, notes_path, title_path
