"""Static and built verification for companion-mod distribution artifacts.

The verifier deliberately owns no process execution and does not import the CLI.  It
is usable by both the static ``test mods`` preflight and the post-build gate.
"""

from __future__ import annotations

import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from erenshor.application.mods.changelog import latest_release, without_unreleased

# The game assemblies that mods compile against. ``mod setup`` makes the names-only copies.
REQUIRED_DLLS = (
    "Assembly-CSharp.dll",
    "UnityEngine.dll",
    "UnityEngine.CoreModule.dll",
    "UnityEngine.InputLegacyModule.dll",
    "UnityEngine.IMGUIModule.dll",
    "UnityEngine.UIModule.dll",
    "UnityEngine.UI.dll",
    "UnityEngine.TextRenderingModule.dll",
    "UnityEngine.AIModule.dll",
    "UnityEngine.PhysicsModule.dll",
    "UnityEngine.AnimationModule.dll",
    "UnityEngine.AudioModule.dll",
    "UnityEngine.ImageConversionModule.dll",
    "UnityEngine.ScreenCaptureModule.dll",
    "UnityEngine.ParticleSystemModule.dll",
    "UnityEngine.TerrainModule.dll",
    "Unity.TextMeshPro.dll",
    "Unity.Postprocessing.Runtime.dll",
    "com.rlabrecque.steamworks.net.dll",
)
_FORBIDDEN_DLLS = frozenset(name.casefold() for name in (*REQUIRED_DLLS, "BepInEx.dll", "Lunaris.dll", "0Harmony.dll"))
# Refasmer marks every names-only assembly with this attribute. Its methods have no code, so it must never ship.
_NAMES_ONLY_MARKER = b"ReferenceAssemblyAttribute"


def is_forbidden_runtime_dll(name: str) -> bool:
    """Return whether a DLL is a game/loader runtime that must not ship."""
    return name.casefold() in _FORBIDDEN_DLLS


_THUNDERSTORE_DEPENDENCIES = {"BepInEx-BepInExPack": "5.4.2304"}


@dataclass(frozen=True)
class ModArtifactSpec:
    """Catalog information needed to verify one mod's artifacts."""

    mod_id: str
    directory: Path
    display_name: str
    dll_name: str
    loaders: tuple[str, ...]
    public: bool
    thunderstore_id: str | None
    thunderstore_files: tuple[str, ...] = ()


@dataclass(frozen=True)
class ArtifactIssue:
    """One deterministic artifact verification finding."""

    mod_id: str
    check: str
    detail: str


def _issue(spec: ModArtifactSpec, check: str, detail: str) -> ArtifactIssue:
    return ArtifactIssue(spec.mod_id, check, detail)


def _repo_path(repo_root: Path, raw: Path) -> Path:
    """Resolve a catalog path without following an owned symlink first."""
    return raw if raw.is_absolute() else repo_root / raw


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=True))
    except (FileNotFoundError, OSError, ValueError):
        return False
    return True


def _symlink_component(path: Path, root: Path) -> Path | None:
    """Return the first symlink component below root, if one exists."""
    try:
        relative = path.relative_to(root)
    except ValueError:
        return path if path.is_symlink() else None
    current = root
    for component in relative.parts:
        current /= component
        try:
            if current.is_symlink():
                return current
        except OSError:
            return current
    return None


def _resolve_owned(raw: str, *, base: Path, repo_root: Path) -> Path:
    """Resolve an embedded source, rejecting escapes and every symlink component."""
    parts = raw.removeprefix("./").split("/")
    if "\\" in raw or ":" in raw or any(part in {"", "."} for part in parts):
        raise ValueError("must be a normalized relative POSIX path")
    candidate = base / PurePosixPath(*parts)
    if not _is_within(candidate, repo_root):
        raise ValueError("must remain inside the repository")
    link = _symlink_component(candidate, repo_root)
    if link is not None:
        raise ValueError(f"must not use symlink {link}")
    return candidate


def _regular_file(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"{label} is not a regular file: {path}")


def _read_toml(path: Path, label: str) -> dict[str, object]:
    _regular_file(path, label)
    try:
        with path.open("rb") as stream:
            value = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"invalid {label}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"invalid {label}: top-level value must be a table")
    return value


def _table(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a table")
    return value


def _string(table: dict[str, object], key: str, label: str) -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label}.{key} must be a non-empty string")
    return value


def _tag_name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _parse_project(project: Path, repo_root: Path) -> tuple[str | None, tuple[tuple[str, Path, bool], ...]]:
    try:
        root = ET.parse(project).getroot()
    except (ET.ParseError, OSError) as exc:
        raise ValueError(f"invalid project XML: {exc}") from exc

    assembly_name: str | None = None
    root_namespace: str | None = None
    resources: list[tuple[str, Path, bool]] = []
    for element in root.iter():
        name = _tag_name(element)
        if name == "AssemblyName" and element.text and assembly_name is None:
            assembly_name = element.text.strip()
        elif name == "RootNamespace" and element.text and root_namespace is None:
            root_namespace = element.text.strip()
        elif name == "EmbeddedResource":
            include = element.attrib.get("Include")
            if not include:
                raise ValueError("EmbeddedResource must have an Include")
            try:
                source = _resolve_owned(
                    include,
                    base=project.parent,
                    repo_root=repo_root,
                )
                source_valid = True
            except ValueError:
                source = project.parent / Path(include)
                source_valid = False
            logical_name = element.attrib.get("LogicalName")
            if not logical_name:
                for child in element:
                    if _tag_name(child) == "LogicalName" and child.text:
                        logical_name = child.text.strip()
                        break
            if not logical_name:
                # SDK default logical names use the root namespace and the
                # relative include path with directory separators as dots.
                include_path = Path(include)
                relative_name = ".".join(include_path.parts)
                logical_name = ".".join(part for part in (root_namespace, relative_name) if part)
            resources.append((logical_name, source, source_valid))
    return assembly_name, tuple(resources)


def _load_project(
    spec: ModArtifactSpec, directory: Path, repo_root: Path
) -> tuple[Path | None, str | None, tuple[tuple[str, Path, bool], ...], ArtifactIssue | None]:
    expected_project = directory / f"{directory.name}.csproj"
    if expected_project.is_symlink() or not expected_project.is_file():
        return None, None, (), _issue(spec, "catalog-project", f"missing project: {expected_project}")
    try:
        assembly_name, resources = _parse_project(expected_project, repo_root)
    except ValueError as exc:
        return expected_project, None, (), _issue(spec, "catalog-project", str(exc))
    return expected_project, assembly_name, resources, None


def _manifest_identity(spec: ModArtifactSpec, thunderstore: dict[str, object]) -> None:
    package = _table(thunderstore.get("package"), "package")
    if not spec.thunderstore_id or spec.thunderstore_id.count("/") != 1:
        raise ValueError("catalog Thunderstore identity must be namespace/name")
    expected_namespace, expected_name = spec.thunderstore_id.split("/", 1)
    namespace = _string(package, "namespace", "package")
    name = _string(package, "name", "package")
    if namespace != expected_namespace or name != expected_name:
        raise ValueError(f"expected package identity {expected_namespace}/{expected_name}, got {namespace}/{name}")


def _manifest_dependencies(thunderstore: dict[str, object]) -> None:
    package = _table(thunderstore.get("package"), "package")
    dependencies = package.get("dependencies")
    if not isinstance(dependencies, dict) or any(
        dependencies.get(name) != version for name, version in _THUNDERSTORE_DEPENDENCIES.items()
    ):
        raise ValueError("package.dependencies must include BepInEx-BepInExPack = 5.4.2304")


def _run_static_spec(spec: ModArtifactSpec, repo_root: Path) -> tuple[ArtifactIssue, ...]:
    issues: list[ArtifactIssue] = []
    raw_directory = _repo_path(repo_root, Path(spec.directory))
    directory = raw_directory
    if (
        not _is_within(directory, repo_root)
        or _symlink_component(directory, repo_root) is not None
        or not directory.is_dir()
    ):
        issues.append(
            _issue(spec, "catalog-directory", f"catalog directory is not a repository directory: {directory}")
        )
        # All subsequent checks are artifact-local and cannot be meaningful.
        return tuple(issues)

    project, assembly_name, resources, project_issue = _load_project(spec, directory, repo_root)
    if project_issue is not None:
        issues.append(project_issue)
    if project is not None and assembly_name is not None and assembly_name != Path(spec.dll_name).stem:
        issues.append(
            _issue(
                spec,
                "catalog-assembly-name",
                f"AssemblyName is {assembly_name!r}, expected {Path(spec.dll_name).stem!r}",
            )
        )
    if project is not None and assembly_name is None and project_issue is None:
        issues.append(_issue(spec, "catalog-assembly-name", "project does not declare AssemblyName"))

    missing_resources = [
        logical_name
        for logical_name, source, source_valid in resources
        if not source_valid or source.is_symlink() or not source.is_file() or not _is_within(source, repo_root)
    ]
    if missing_resources:
        issues.append(
            _issue(spec, "embedded-resources", f"missing or unsafe embedded sources: {', '.join(missing_resources)}")
        )
    resource_names: set[str] = set()
    duplicate_resources: list[str] = []
    for logical_name, _, _ in resources:
        if logical_name in resource_names:
            duplicate_resources.append(logical_name)
        resource_names.add(logical_name)
    if duplicate_resources:
        issues.append(
            _issue(spec, "embedded-resources", f"duplicate logical resource names: {', '.join(duplicate_resources)}")
        )
    if spec.public:
        issues.extend(_run_static_package(spec, directory))
    return tuple(issues)


def _run_static_package(spec: ModArtifactSpec, directory: Path) -> tuple[ArtifactIssue, ...]:
    issues: list[ArtifactIssue] = []
    try:
        thunderstore = _read_toml(directory / "thunderstore.toml", "Thunderstore manifest")
    except ValueError as exc:
        issues.append(_issue(spec, "thunderstore-identity", str(exc)))
    else:
        try:
            _manifest_identity(spec, thunderstore)
        except ValueError as exc:
            issues.append(_issue(spec, "thunderstore-identity", str(exc)))
        try:
            _manifest_dependencies(thunderstore)
        except ValueError as exc:
            issues.append(_issue(spec, "thunderstore-dependencies", str(exc)))

    for asset in ("thunderstore/icon.png", "thunderstore/README.md"):
        try:
            _regular_file(directory / asset, asset)
        except ValueError as exc:
            issues.append(_issue(spec, "package-assets", str(exc)))
    try:
        changelog = directory / "CHANGELOG.md"
        _regular_file(changelog, "changelog")
        latest_release(without_unreleased(changelog.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        issues.append(_issue(spec, "changelog", str(exc)))

    if spec.dll_name not in spec.thunderstore_files:
        issues.append(_issue(spec, "package-files", f"catalog does not package {spec.dll_name}"))
    forbidden = [name for name in spec.thunderstore_files if is_forbidden_runtime_dll(name)]
    if forbidden:
        issues.append(_issue(spec, "package-files", f"catalog packages forbidden DLLs: {', '.join(forbidden)}"))
    return tuple(issues)


def verify_static_mod_artifacts(repo_root: Path, specs: Sequence[ModArtifactSpec]) -> tuple[ArtifactIssue, ...]:
    """Verify catalog, package inputs and resources without a build."""
    try:
        root = Path(repo_root).resolve(strict=True)
    except (FileNotFoundError, OSError):
        root = Path(repo_root).absolute()
    issues: list[ArtifactIssue] = []
    for spec in specs:
        issues.extend(_run_static_spec(spec, root))
    return tuple(issues)


def _static_resources(spec: ModArtifactSpec, repo_root: Path) -> tuple[tuple[str, Path, bool], ...]:
    directory = _repo_path(repo_root, Path(spec.directory))
    project = directory / f"{directory.name}.csproj"
    if not project.is_file() or project.is_symlink():
        return ()
    try:
        _, resources = _parse_project(project, repo_root)
    except ValueError:
        return ()
    return resources


def _run_built_spec(
    spec: ModArtifactSpec, repo_root: Path, targets: Sequence[tuple[str, str]], configuration: str
) -> tuple[ArtifactIssue, ...]:
    issues: list[ArtifactIssue] = []
    directory = _repo_path(repo_root, Path(spec.directory))
    selected = [loader for mod_id, loader in targets if mod_id == spec.mod_id]
    for loader in selected:
        if loader not in spec.loaders:
            issues.append(_issue(spec, "built-output-dll", f"unsupported loader target {loader!r}"))
            continue
        output_dir = directory / "bin" / configuration / "netstandard2.1" / loader
        dll_path = output_dir / spec.dll_name
        output_valid = True
        try:
            if not _is_within(output_dir, repo_root):
                raise ValueError("build output is outside the repository")
            link = _symlink_component(output_dir, repo_root)
            if link is not None:
                raise ValueError(f"build output uses symlink {link}")
            _regular_file(dll_path, "expected plugin DLL")
        except ValueError as exc:
            output_valid = False
            issues.append(_issue(spec, "built-output-dll", f"{loader}: {exc}"))
        if not output_dir.is_dir() or output_dir.is_symlink():
            continue
        forbidden: list[str] = []
        names_only: list[str] = []
        try:
            for path in output_dir.rglob("*"):
                if not path.is_file():
                    continue
                if is_forbidden_runtime_dll(path.name):
                    forbidden.append(path.relative_to(output_dir).as_posix())
                elif path.suffix.casefold() == ".dll" and _NAMES_ONLY_MARKER in path.read_bytes():
                    names_only.append(path.relative_to(output_dir).as_posix())
        except OSError as exc:
            issues.append(_issue(spec, "built-forbidden-dll", f"{loader}: could not inspect output: {exc}"))
        if forbidden:
            issues.append(
                _issue(spec, "built-forbidden-dll", f"{loader}: forbidden runtime DLLs: {', '.join(sorted(forbidden))}")
            )
        if names_only:
            issues.append(
                _issue(
                    spec, "built-names-only-dll", f"{loader}: assemblies without code: {', '.join(sorted(names_only))}"
                )
            )
        resources = _static_resources(spec, repo_root)
        if resources and output_valid:
            try:
                plugin_bytes = dll_path.read_bytes()
            except OSError as exc:
                issues.append(_issue(spec, "built-resources", f"{loader}: could not read plugin DLL: {exc}"))
                continue
            missing = [name for name, _, _ in resources if name.encode("utf-8") not in plugin_bytes]
            if missing:
                issues.append(
                    _issue(spec, "built-resources", f"{loader}: missing logical resource names: {', '.join(missing)}")
                )
    return tuple(issues)


def verify_built_mod_artifacts(
    repo_root: Path,
    specs: Sequence[ModArtifactSpec],
    targets: Sequence[tuple[str, str]],
    configuration: str = "Debug",
) -> tuple[ArtifactIssue, ...]:
    """Verify successful loader outputs selected by ``targets``."""
    try:
        root = Path(repo_root).resolve(strict=True)
    except (FileNotFoundError, OSError):
        root = Path(repo_root).absolute()
    issues: list[ArtifactIssue] = []
    known = {spec.mod_id for spec in specs}
    for spec in specs:
        issues.extend(_run_built_spec(spec, root, targets, configuration))
    for mod_id, loader in targets:
        if mod_id not in known:
            issues.append(ArtifactIssue(mod_id, "built-output-dll", f"unknown mod target {mod_id!r} ({loader})"))
    return tuple(issues)


def format_artifact_issues(issues: Iterable[ArtifactIssue]) -> str:
    """Render issues for CLI diagnostics, preserving supplied order."""
    return "\n".join(f"{issue.mod_id} [{issue.check}]: {issue.detail}" for issue in issues)


__all__ = [
    "REQUIRED_DLLS",
    "ArtifactIssue",
    "ModArtifactSpec",
    "format_artifact_issues",
    "is_forbidden_runtime_dll",
    "verify_built_mod_artifacts",
    "verify_static_mod_artifacts",
]
