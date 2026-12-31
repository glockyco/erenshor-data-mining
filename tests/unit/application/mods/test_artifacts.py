"""Behavior contracts for static and built companion-mod artifact verification."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from erenshor.application.mods.artifacts import (
    ArtifactIssue,
    ModArtifactSpec,
    verify_built_mod_artifacts,
    verify_static_mod_artifacts,
)
from erenshor.application.mods.changelog import latest_release

_SPEC = ModArtifactSpec(
    mod_id="test-mod",
    directory=Path("src/mods/TestMod"),
    display_name="Test Mod",
    dll_name="TestMod.dll",
    loaders=("bepinex", "lunaris"),
    public=True,
    thunderstore_id="WoW_Much/TestMod",
    thunderstore_files=("TestMod.dll",),
)


def _write_fixture(tmp_path: Path) -> tuple[Path, ModArtifactSpec]:
    root = tmp_path / "repo"
    mod = root / "src/mods/TestMod"
    (mod / "thunderstore").mkdir(parents=True)
    (mod / "resources").mkdir()
    (mod / "resources/data.json").write_text("{}", encoding="utf-8")
    (mod / "thunderstore/icon.png").write_bytes(b"icon")
    (mod / "thunderstore/README.md").write_text("# Test Mod", encoding="utf-8")
    (mod / "CHANGELOG.md").write_text("# Changelog\n\n## 2026.723.0\n\n- Entry.\n", encoding="utf-8")
    (mod / "thunderstore.toml").write_text(
        """[package]
namespace = "WoW_Much"
name = "TestMod"
[package.dependencies]
BepInEx-BepInExPack = "5.4.2304"
""",
        encoding="utf-8",
    )
    (mod / "TestMod.csproj").write_text(
        """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <AssemblyName>TestMod</AssemblyName>
    <RootNamespace>TestMod</RootNamespace>
  </PropertyGroup>
  <ItemGroup>
    <EmbeddedResource Include="resources/data.json" LogicalName="TestMod.data.json" />
  </ItemGroup>
</Project>
""",
        encoding="utf-8",
    )
    return root, _SPEC


def _output(root: Path, loader: str = "bepinex", content: bytes = b"TestMod.data.json") -> Path:
    output = root / "src/mods/TestMod/bin/Debug/netstandard2.1" / loader
    output.mkdir(parents=True)
    (output / "TestMod.dll").write_bytes(content)
    return output


def _checks(issues: tuple[ArtifactIssue, ...]) -> set[str]:
    return {issue.check for issue in issues}


def test_static_checks_need_no_build_and_built_checks_accept_both_loaders(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)

    assert verify_static_mod_artifacts(root, (spec,)) == ()
    assert not (root / "src/mods/TestMod/bin/Debug/netstandard2.1/bepinex/TestMod.dll").exists()

    _output(root, "bepinex")
    _output(root, "lunaris")
    assert verify_built_mod_artifacts(root, (spec,), (("test-mod", "bepinex"), ("test-mod", "lunaris"))) == ()


def test_static_reports_manifest_identity_mismatch(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    manifest = root / "src/mods/TestMod/thunderstore.toml"
    manifest.write_text(manifest.read_text().replace('name = "TestMod"', 'name = "Wrong"'), encoding="utf-8")

    issues = verify_static_mod_artifacts(root, (spec,))
    assert "thunderstore-identity" in _checks(issues)


def test_static_reports_missing_embedded_source(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    (root / "src/mods/TestMod/resources/data.json").unlink()

    issues = verify_static_mod_artifacts(root, (spec,))
    assert "embedded-resources" in _checks(issues)


def test_static_reports_duplicate_logical_name(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    project = root / "src/mods/TestMod/TestMod.csproj"
    project.write_text(
        project.read_text().replace(
            "</ItemGroup>",
            (
                '<EmbeddedResource Include="resources/data.json">'
                "<LogicalName>TestMod.data.json</LogicalName></EmbeddedResource>\n  </ItemGroup>"
            ),
        ),
        encoding="utf-8",
    )

    issues = verify_static_mod_artifacts(root, (spec,))
    assert "embedded-resources" in _checks(issues)


def test_built_reports_forbidden_dll_and_missing_expected_dll(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    output = _output(root)
    (output / "deps").mkdir()
    (output / "deps/UnityEngine.dll").write_bytes(b"runtime")
    (output / "TestMod.dll").unlink()

    issues = verify_built_mod_artifacts(root, (spec,), (("test-mod", "bepinex"),))
    assert "built-output-dll" in _checks(issues)
    assert "built-forbidden-dll" in _checks(issues)

    _output(root, "lunaris")
    (root / "src/mods/TestMod/bin/Debug/netstandard2.1/lunaris/Lunaris.dll").write_bytes(b"runtime")
    issues = verify_built_mod_artifacts(root, (spec,), (("test-mod", "lunaris"),))
    assert "built-forbidden-dll" in _checks(issues)


def test_built_reports_missing_logical_resource_name(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    _output(root, content=b"not an assembly resource")

    issues = verify_built_mod_artifacts(root, (spec,), (("test-mod", "bepinex"),))
    assert "built-resources" in _checks(issues)


def test_built_rejects_a_library_without_code(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    (_output(root) / "Newtonsoft.Json.dll").write_bytes(b"..ReferenceAssemblyAttribute..")

    issues = verify_built_mod_artifacts(root, (spec,), (("test-mod", "bepinex"),))
    assert _checks(issues) == {"built-names-only-dll"}


def test_static_rejects_a_symlinked_mod_directory(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    mod_path = root / "src/mods/TestMod"
    real_mod_path = root / "src/mods/RealMod"
    mod_path.rename(real_mod_path)
    mod_path.symlink_to(real_mod_path, target_is_directory=True)

    assert "catalog-directory" in _checks(verify_static_mod_artifacts(root, (spec,)))


def test_static_rejects_wrong_dependency_and_missing_package_input(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    mod = root / "src/mods/TestMod"
    manifest = mod / "thunderstore.toml"
    manifest.write_text(manifest.read_text().replace("5.4.2304", "5.4.0"), encoding="utf-8")
    (mod / "thunderstore/icon.png").unlink()

    assert _checks(verify_static_mod_artifacts(root, (spec,))) == {"thunderstore-dependencies", "package-assets"}


@pytest.mark.parametrize(
    "changelog",
    [
        "## v2026.723.0\n\n- Entry.\n",
        "## Notes\n\n## 2026.723.0\n\n- Entry.\n",
        "## 2026.1332.0\n\n- Entry.\n",
        "## 2026.723.0\n",
        "## Unreleased\n\n- Next.\n",
        "## Unreleased\n\n- Next.\n\n## Notes\n\n- Entry.\n",
    ],
)
def test_static_rejects_a_changelog_without_a_released_version_first(tmp_path: Path, changelog: str) -> None:
    root, spec = _write_fixture(tmp_path)
    (root / "src/mods/TestMod/CHANGELOG.md").write_text(changelog, encoding="utf-8")

    assert _checks(verify_static_mod_artifacts(root, (spec,))) == {"changelog"}


def test_static_accepts_entries_for_the_next_release_before_the_released_version(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    changelog = "# Changelog\n\n## Unreleased\n\n- Next.\n\n## 2026.723.0\n\n- Entry.\n"
    (root / "src/mods/TestMod/CHANGELOG.md").write_text(changelog, encoding="utf-8")

    assert _checks(verify_static_mod_artifacts(root, (spec,))) == set()
    with pytest.raises(ValueError, match="Unreleased"):
        latest_release(changelog)


def test_static_aggregates_in_spec_and_check_order(tmp_path: Path) -> None:
    root, spec = _write_fixture(tmp_path)
    broken = ModArtifactSpec(
        mod_id="broken",
        directory=Path("missing"),
        display_name="Broken",
        dll_name="Broken.dll",
        loaders=("bepinex",),
        public=False,
        thunderstore_id=None,
    )

    issues = verify_static_mod_artifacts(root, (spec, broken))
    assert issues[-1].mod_id == "broken"
    assert [issue.check for issue in issues if issue.mod_id == "broken"] == ["catalog-directory"]


@pytest.mark.parametrize("name", ["Assembly-CSharp.dll", "BepInEx.dll", "Lunaris.dll", "0Harmony.dll"])
def test_forbidden_runtime_names_are_checked_case_insensitively(tmp_path: Path, name: str) -> None:
    root, spec = _write_fixture(tmp_path)
    packaged = replace(spec, thunderstore_files=("TestMod.dll", name.upper()))

    assert _checks(verify_static_mod_artifacts(root, (packaged,))) == {"package-files"}
