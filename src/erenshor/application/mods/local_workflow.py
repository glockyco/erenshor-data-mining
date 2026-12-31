"""Application workflows for local companion-mod development.

The workflow owns deterministic target selection, loader planning, filesystem
operations, and process-independent build/deploy decisions.  The CLI supplies
presentation and the process runner at its boundary.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import shutil
import subprocess
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from erenshor.application.mods.artifacts import (
    REQUIRED_DLLS,
    format_artifact_issues,
    verify_built_mod_artifacts,
)
from erenshor.application.mods.catalog import LoaderName, artifact_specs, iter_mods, lookup_mod
from erenshor.application.process_session import ProcessSession, recover_recorded_session
from erenshor.infrastructure.steam.installation import GameInstallation, find_game_installation, read_manifest_fields

if TYPE_CHECKING:
    from erenshor.cli.context import CLIContext

BuildLoader = Literal["default", "bepinex", "lunaris", "all"]
DeployLoader = Literal["default", "bepinex", "lunaris"]
ProcessRunner = Callable[..., Any]

REFERENCES_DIR = Path("src/mods/references")
LOADER_REFERENCES: dict[LoaderName, tuple[str, ...]] = {
    "bepinex": ("0Harmony.dll",),
    "lunaris": (
        "Lunaris.dll",
        "0Harmony.dll",
        "ImGui.NET.dll",
        "Newtonsoft.Json.dll",
        "System.Numerics.Vectors.dll",
    ),
}

CROSSOVER_START = Path("/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/cxstart")
LOADER_PROXY_CANDIDATES: dict[LoaderName, tuple[str, ...]] = {
    "bepinex": (
        "winhttp.bepinex.dll",
        "winhttp.bepinex-backup.dll",
        "winhttp.dll.bepinex-backup",
    ),
    "lunaris": ("winhttp.lunaris.dll",),
}


@dataclass(frozen=True, slots=True)
class BuildPlan:
    mod_id: str
    loader: LoaderName
    cwd: Path
    command: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BuildResult:
    targets: tuple[tuple[str, LoaderName], ...]
    failed: tuple[str, ...] = ()
    artifact_issues: tuple[Any, ...] = ()


@dataclass(frozen=True, slots=True)
class DeployFile:
    source: Path
    target: Path


@dataclass(frozen=True, slots=True)
class DeploySelection:
    game_path: Path
    targets: tuple[tuple[str, LoaderName], ...]
    target_loader: LoaderName
    scripts: bool


@dataclass(frozen=True, slots=True)
class DeployPlan:
    game_path: Path
    targets: tuple[tuple[str, LoaderName], ...]
    target_loader: LoaderName
    files: tuple[tuple[str, tuple[DeployFile, ...]], ...]
    conflicts: tuple[tuple[str, tuple[Path, ...]], ...]
    scripts: bool

    def files_for(self, mod_id: str) -> tuple[DeployFile, ...]:
        return dict(self.files)[mod_id]

    def conflicts_for(self, mod_id: str) -> tuple[Path, ...]:
        return dict(self.conflicts)[mod_id]


@dataclass(frozen=True, slots=True)
class DeployResult:
    copied: tuple[DeployFile, ...]
    removed_conflicts: tuple[Path, ...]
    loader_changed: bool


@dataclass(frozen=True, slots=True)
class SetupResult:
    game_path: Path
    references: Path
    build_id: str


@dataclass(frozen=True, slots=True)
class LaunchPlan:
    command: tuple[str, ...]
    game_path: Path
    crossover_bottle: str


def get_game_installation(cli_ctx: CLIContext) -> GameInstallation:
    """Return the selected variant's Steam client installation.

    Raises:
        GameInstallationError: If the installation cannot be resolved.
    """
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    return find_game_installation(cli_ctx.variant, variant_config.app_id)


def get_game_path(cli_ctx: CLIContext) -> Path:
    """Return the selected variant's game directory."""
    return get_game_installation(cli_ctx).path


def managed_dir(game_path: Path) -> Path:
    return game_path / "Erenshor_Data" / "Managed"


def bepinex_plugins_dir(game_path: Path) -> Path:
    return game_path / "BepInEx" / "plugins"


def lunaris_plugins_dir(game_path: Path) -> Path:
    return game_path / "plugins"


def bepinex_scripts_dir(game_path: Path) -> Path:
    return game_path / "BepInEx" / "scripts"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def loader_proxy_sources(game_path: Path) -> dict[LoaderName, Path]:
    sources: dict[LoaderName, Path] = {}
    for loader, names in LOADER_PROXY_CANDIDATES.items():
        candidates = [game_path / name for name in names if (game_path / name).exists()]
        for candidate in candidates:
            if not candidate.is_file() or candidate.is_symlink():
                raise ValueError(f"{loader} loader proxy is not a regular file: {candidate}")
        digests = {file_sha256(candidate) for candidate in candidates}
        if len(digests) > 1:
            joined = ", ".join(str(path) for path in candidates)
            raise ValueError(f"conflicting {loader} loader proxies: {joined}")
        if candidates:
            sources[loader] = candidates[0]
    return sources


def detect_active_loader(game_path: Path, sources: dict[LoaderName, Path]) -> LoaderName | Literal["unknown"] | None:
    active_proxy = game_path / "winhttp.dll"
    if not active_proxy.exists():
        return None
    if not active_proxy.is_file() or active_proxy.is_symlink():
        raise ValueError(f"active loader proxy is not a regular file: {active_proxy}")
    active_digest = file_sha256(active_proxy)
    matches = [loader for loader, source in sources.items() if file_sha256(source) == active_digest]
    if len(matches) == 1:
        return matches[0]
    return "unknown"


def validate_loader_activation(game_path: Path, loader: LoaderName) -> tuple[dict[LoaderName, Path], LoaderName | None]:
    sources = loader_proxy_sources(game_path)
    source = sources.get(loader)
    if source is None:
        expected = ", ".join(LOADER_PROXY_CANDIDATES[loader])
        raise ValueError(f"{loader} loader proxy not found in {game_path}; expected one of: {expected}")
    active = detect_active_loader(game_path, sources)
    if active == "unknown":
        raise ValueError(
            f"refusing to replace unrecognized {game_path / 'winhttp.dll'}; "
            "restore it with the BepInEx or Lunaris installer first"
        )
    return sources, active


def activate_loader(game_path: Path, loader: LoaderName) -> bool:
    sources, active = validate_loader_activation(game_path, loader)
    source = sources[loader]
    if active == loader:
        return False
    descriptor, temporary_name = tempfile.mkstemp(prefix=".erenshor-winhttp-", suffix=".tmp", dir=game_path)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        shutil.copy2(source, temporary)
        temporary.replace(game_path / "winhttp.dll")
    finally:
        with contextlib.suppress(FileNotFoundError):
            temporary.unlink()
    if detect_active_loader(game_path, sources) != loader:
        raise RuntimeError(f"failed to activate {loader} loader")
    return True


def loader_status(
    game_path: Path,
) -> tuple[LoaderName | Literal["unknown"] | None, tuple[tuple[LoaderName, Path | None], ...]]:
    sources = loader_proxy_sources(game_path)
    loaders: tuple[LoaderName, ...] = ("bepinex", "lunaris")
    return detect_active_loader(game_path, sources), tuple((loader, sources.get(loader)) for loader in loaders)


def mod_dir(cli_ctx: CLIContext, mod_id: str) -> Path:
    try:
        definition = lookup_mod(mod_id)
    except KeyError as exc:
        raise ValueError(f"Unknown mod: {mod_id}") from exc
    return cli_ctx.repo_root / definition.directory


def mod_output_dir(cli_ctx: CLIContext, mod_id: str, loader: LoaderName, *, configuration: str = "Debug") -> Path:
    definition = lookup_mod(mod_id)
    if loader not in definition.loaders:
        raise ValueError(f"{mod_id} does not support the {loader} loader")
    return mod_dir(cli_ctx, mod_id) / "bin" / configuration / "netstandard2.1" / loader


def resolve_targets(mod: str | None, loader: str, *, allow_all: bool) -> list[tuple[str, LoaderName]]:
    valid_loaders = {"default", "bepinex", "lunaris"}
    if allow_all:
        valid_loaders.add("all")
    if loader not in valid_loaders:
        raise ValueError(f"Unsupported loader target {loader!r}; choose {', '.join(sorted(valid_loaders))}")
    mod_ids = [mod] if mod else [definition.mod_id for definition in iter_mods()]
    if mod:
        try:
            lookup_mod(mod)
        except KeyError as exc:
            raise ValueError(f"Unknown mod: {mod}") from exc
    targets: list[tuple[str, LoaderName]] = []
    for mod_id in mod_ids:
        definition = lookup_mod(mod_id)
        if loader == "all":
            selected = list(definition.loaders)
        elif loader == "default":
            selected = [definition.default_loader]
        else:
            selected = [cast("LoaderName", loader)]
        for selected_loader in selected:
            if selected_loader not in definition.loaders:
                raise ValueError(f"{mod_id} does not support the {selected_loader} loader")
            targets.append((mod_id, selected_loader))
    return targets


def resolve_build_targets(mod: str | None, loader: str) -> list[tuple[str, LoaderName]]:
    return resolve_targets(mod, loader, allow_all=True)


def resolve_deploy_targets(mod: str | None, loader: str) -> list[tuple[str, LoaderName]]:
    return resolve_targets(mod, loader, allow_all=False)


def find_lunaris_dll(game_path: Path, lunaris_lib_dir: Path | None) -> Path | None:
    env_path = os.environ.get("ERENSHOR_LUNARIS_DLL")
    if env_path and Path(env_path).is_file():
        return Path(env_path)
    candidates = [game_path / "Lunaris.dll"]
    if lunaris_lib_dir is not None:
        candidates.append(lunaris_lib_dir / "Lunaris.dll")
    return next((c for c in candidates if c.is_file()), None)


def configured_lunaris_lib_dir(configured_dir: Path | None) -> Path | None:
    env_dir = os.environ.get("ERENSHOR_LUNARIS_LIB_DIR")
    return Path(env_dir) if env_dir else configured_dir


def ensure_lunaris_libs_cached(repo_root: Path, libs_url: str) -> Path:
    cache_dir = repo_root / ".erenshor" / "cache" / "lunaris-libs"
    if cache_dir.is_dir() and any(cache_dir.glob("*.dll")):
        return cache_dir
    req = Request(libs_url, headers={"User-Agent": "erenshor-cli"})
    try:
        with urlopen(req, timeout=60) as resp:
            zip_data = resp.read()
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(
            f"Failed to download Lunaris libraries: {exc}. "
            "Set [global.mods] lunaris_lib_dir or ERENSHOR_LUNARIS_LIB_DIR instead."
        ) from exc
    cache_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache_dir.parent) as tmp:
        staging = Path(tmp) / "lunaris-libs"
        staging.mkdir()
        with zipfile.ZipFile(io.BytesIO(zip_data)) as archive:
            for entry in archive.namelist():
                if entry.endswith(".dll"):
                    (staging / Path(entry).name).write_bytes(archive.read(entry))
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
        staging.replace(cache_dir)
    return cache_dir


def _reference_sources(cli_ctx: CLIContext, game_path: Path) -> dict[Path, Path]:
    """Map every reference path below ``REFERENCES_DIR`` to the real assembly it is made from."""
    mods_cfg = cli_ctx.config.global_.mods
    configured = mods_cfg.resolved_lunaris_lib_dir(cli_ctx.repo_root) if mods_cfg.lunaris_lib_dir else None
    lunaris_lib_dir = configured_lunaris_lib_dir(configured) or ensure_lunaris_libs_cached(
        cli_ctx.repo_root, mods_cfg.lunaris_libs_url
    )
    sources = {Path("game") / name: managed_dir(game_path) / name for name in REQUIRED_DLLS}
    sources |= {Path("bepinex") / name: game_path / "BepInEx/core" / name for name in LOADER_REFERENCES["bepinex"]}
    sources |= {Path("lunaris") / name: lunaris_lib_dir / name for name in LOADER_REFERENCES["lunaris"]}
    sources[Path("lunaris/Lunaris.dll")] = find_lunaris_dll(game_path, lunaris_lib_dir) or game_path / "Lunaris.dll"
    missing = [str(source) for source in sources.values() if not source.is_file()]
    if missing:
        raise ValueError(f"Missing DLLs: {', '.join(missing)}")
    return sources


def setup_mods(cli_ctx: CLIContext, *, runner: ProcessRunner = subprocess.run) -> SetupResult:
    """Make the names-only assemblies that every mod compiles against.

    They hold the names of public classes and members without any code, so they can be
    committed and CI can build the mods without the game.
    """
    installation = get_game_installation(cli_ctx)
    build_id = read_manifest_fields(installation.manifest, {"buildid"}).get("buildid")
    if not build_id:
        raise ValueError(f"Steam app manifest has no buildid: {installation.manifest}")
    sources = _reference_sources(cli_ctx, installation.path)

    def run(*command: str) -> None:
        if runner(["dotnet", *command], cwd=cli_ctx.repo_root, check=False).returncode != 0:
            raise RuntimeError(f"dotnet {command[0]} {command[1]} failed")

    run("tool", "restore")
    references = cli_ctx.repo_root / REFERENCES_DIR
    references.parent.mkdir(parents=True, exist_ok=True)
    # The old set stays until the new one is complete.
    with tempfile.TemporaryDirectory(dir=references.parent) as tmp:
        staging = Path(tmp) / references.name
        for relative, source in sources.items():
            output = staging / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            run("refasmer", "--public", "--omit-non-api-members", "true", "--output", str(output), str(source))
        (staging / "game-build.txt").write_text(f"variant: {cli_ctx.variant}\nsteam build: {build_id}\n")
        if references.exists():
            shutil.rmtree(references)
        staging.replace(references)
    return SetupResult(installation.path, references, build_id)


def check_dotnet_available() -> bool:
    return shutil.which("dotnet") is not None


def plan_builds(
    cli_ctx: CLIContext,
    mod: str | None = None,
    version: str | None = None,
    *,
    loader: BuildLoader = "default",
    configuration: str = "Debug",
    packaged: bool = False,
) -> tuple[BuildPlan, ...]:
    """Plan one build per target. ``packaged`` keeps the libraries of public BepInEx mods as separate files."""
    references = cli_ctx.repo_root / REFERENCES_DIR
    plans: list[BuildPlan] = []
    for mod_id, target_loader in resolve_build_targets(mod, loader):
        source_dir = mod_dir(cli_ctx, mod_id)
        if not source_dir.exists():
            raise ValueError(f"Mod directory not found: {source_dir}")
        required = [references / "game" / name for name in REQUIRED_DLLS]
        required += [references / target_loader / name for name in LOADER_REFERENCES[target_loader]]
        missing = [str(path) for path in required if not path.is_file()]
        if missing:
            raise ValueError(f"Missing references, run 'erenshor mod setup': {', '.join(missing)}")
        command = ["dotnet", "build", "--configuration", configuration, f"-p:ModLoader={target_loader}"]
        if version:
            command.append(f"-p:ModVersion={version}")
        # Thunderstore packages ship each library as its own unmodified DLL. Its reviewers rejected
        # a plugin with its libraries merged in, because merged code cannot be inspected.
        if packaged and target_loader == "bepinex" and lookup_mod(mod_id).public:
            command.append("-p:SkipILRepack=true")
        plans.append(BuildPlan(mod_id, target_loader, source_dir, tuple(command)))
    return tuple(plans)


def build_mods(
    cli_ctx: CLIContext,
    mod: str | None = None,
    version: str | None = None,
    *,
    loader: BuildLoader = "default",
    configuration: str = "Debug",
    packaged: bool = False,
    runner: ProcessRunner = subprocess.run,
) -> BuildResult:
    if not check_dotnet_available():
        raise RuntimeError("dotnet CLI not found in PATH")
    plans = plan_builds(cli_ctx, mod, version, loader=loader, configuration=configuration, packaged=packaged)
    targets = tuple((plan.mod_id, plan.loader) for plan in plans)
    failed: list[str] = []
    for plan in plans:
        result = runner(list(plan.command), cwd=plan.cwd, check=False)
        if result.returncode != 0:
            failed.append(f"{plan.mod_id} ({plan.loader})")
    if failed:
        return BuildResult(targets, tuple(failed))
    issues = verify_built_mod_artifacts(cli_ctx.repo_root, artifact_specs(), targets, configuration)
    return BuildResult(targets, artifact_issues=issues)


def deploy_target_dir(loader: LoaderName, game_path: Path, *, scripts: bool) -> tuple[Path, str, bool]:
    if loader == "lunaris":
        if scripts:
            raise ValueError("--scripts is only supported for BepInEx mods")
        return lunaris_plugins_dir(game_path), "Lunaris plugins", False
    if loader != "bepinex":
        raise ValueError(f"Unsupported deploy loader: {loader}")
    if scripts:
        return bepinex_scripts_dir(game_path), "BepInEx/scripts (hot reload)", True
    return bepinex_plugins_dir(game_path), "BepInEx/plugins", False


def _require_regular_file(path: Path, label: str) -> None:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"{label} is not a regular file: {path}")


def deploy_files(
    cli_ctx: CLIContext,
    mod_id: str,
    loader: LoaderName,
    game_path: Path,
    *,
    scripts: bool,
) -> tuple[DeployFile, ...]:
    definition = lookup_mod(mod_id)
    target_dir, _, copy_pdb = deploy_target_dir(loader, game_path, scripts=scripts)
    output_dir = mod_output_dir(cli_ctx, mod_id, loader)
    if loader == "bepinex" and definition.public and not scripts:
        package_dir = target_dir / definition.package_name
        return tuple(DeployFile(output_dir / name, package_dir / name) for name in definition.thunderstore_files)
    runtime_files = [DeployFile(output_dir / definition.dll_name, target_dir / definition.dll_name)]
    if copy_pdb:
        pdb = output_dir / definition.dll_name.replace(".dll", ".pdb")
        if pdb.is_file():
            runtime_files.append(DeployFile(pdb, target_dir / pdb.name))
    return tuple(runtime_files)


def conflicting_deploy_paths(
    game_path: Path, mod_id: str, loader: LoaderName, deployed: tuple[DeployFile, ...]
) -> tuple[Path, ...]:
    if loader != "bepinex":
        return ()
    definition = lookup_mod(mod_id)
    dll_name = definition.dll_name
    pdb_name = dll_name.replace(".dll", ".pdb")
    plugins = bepinex_plugins_dir(game_path)
    candidates = {
        plugins / dll_name,
        plugins / pdb_name,
        bepinex_scripts_dir(game_path) / dll_name,
        bepinex_scripts_dir(game_path) / pdb_name,
    }
    if definition.public:
        package_dir = plugins / definition.package_name
        candidates.update({package_dir / dll_name, package_dir / pdb_name})
    targets = {file.target for file in deployed}
    return tuple(sorted(candidates - targets))


def plan_deploy(
    mod: str | None,
    loader: str,
    game_path: Path,
    *,
    scripts: bool,
) -> DeploySelection:
    targets = tuple(resolve_deploy_targets(mod, loader))
    target_loaders = {target_loader for _, target_loader in targets}
    if len(target_loaders) != 1:
        raise ValueError("default deployment spans both native loaders; choose --loader bepinex or --loader lunaris")
    target_loader = next(iter(target_loaders))
    if scripts and target_loader != "bepinex":
        raise ValueError("--scripts is only supported for BepInEx mods")
    validate_loader_activation(game_path, target_loader)
    return DeploySelection(game_path, targets, target_loader, scripts)


def prepare_deploy(cli_ctx: CLIContext, selection: DeploySelection) -> DeployPlan:
    files = tuple(
        (
            mod_id,
            deploy_files(
                cli_ctx,
                mod_id,
                selected_loader,
                selection.game_path,
                scripts=selection.scripts,
            ),
        )
        for mod_id, selected_loader in selection.targets
    )
    conflicts = tuple(
        (mod_id, conflicting_deploy_paths(selection.game_path, mod_id, selected_loader, mod_files))
        for (mod_id, selected_loader), (_name, mod_files) in zip(selection.targets, files, strict=True)
    )
    for _mod_id, mod_files in files:
        for file in mod_files:
            _require_regular_file(file.source, "mod deploy input")
    for _mod_id, paths in conflicts:
        for path in paths:
            if path.exists() and (not path.is_file() or path.is_symlink()):
                raise ValueError(f"conflicting mod deploy path is not a regular file: {path}")
    return DeployPlan(
        selection.game_path,
        selection.targets,
        selection.target_loader,
        files,
        conflicts,
        selection.scripts,
    )


def deploy_mods(plan: DeployPlan) -> DeployResult:
    copied: list[DeployFile] = []
    removed: list[Path] = []
    for mod_id, _loader in plan.targets:
        for path in plan.conflicts_for(mod_id):
            if path.exists():
                path.unlink()
                removed.append(path)
        for file in plan.files_for(mod_id):
            file.target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file.source, file.target)
            copied.append(file)
    return DeployResult(tuple(copied), tuple(removed), activate_loader(plan.game_path, plan.target_loader))


def plan_launch(cli_ctx: CLIContext) -> LaunchPlan:
    installation = get_game_installation(cli_ctx)
    game_path = installation.path
    bottle = installation.bottle
    if not CROSSOVER_START.exists():
        raise ValueError(f"CrossOver launcher not found: {CROSSOVER_START}")
    executable = game_path / "Erenshor.exe"
    if not executable.exists():
        raise ValueError(f"Game executable not found: {executable}")
    # Starting through steam:// would drop the DLL overrides, so the executable starts directly
    # with or without a loader.
    return LaunchPlan(
        (
            str(CROSSOVER_START),
            "--bottle",
            bottle,
            "--dll",
            # The loader proxy must load natively. Without its audio driver the game has no
            # device to play on, whatever volume its settings or restored saves hold.
            "winhttp=n,b;winecoreaudio.drv=d",
            "--wait-children",
            "--workdir",
            str(game_path),
            str(executable),
        ),
        game_path,
        bottle,
    )


def recover_game_session(cli_ctx: CLIContext) -> bool:
    record_path = cli_ctx.repo_root / ".agent/state/game-session.json"
    if not record_path.exists():
        return False
    return recover_recorded_session(record_path)


def launch_game(
    cli_ctx: CLIContext,
    *,
    session_factory: Callable[[Path], ProcessSession] = ProcessSession,
) -> LaunchPlan:
    plan = plan_launch(cli_ctx)
    record_path = cli_ctx.repo_root / ".agent/state/game-session.json"
    return_code = session_factory(record_path).run(list(plan.command), cwd=plan.game_path)
    if return_code != 0:
        raise RuntimeError(f"game launch failed with exit code {return_code}")
    return plan


__all__ = [
    "CROSSOVER_START",
    "LOADER_PROXY_CANDIDATES",
    "LOADER_REFERENCES",
    "REFERENCES_DIR",
    "REQUIRED_DLLS",
    "BuildPlan",
    "BuildResult",
    "DeployFile",
    "DeployPlan",
    "DeployResult",
    "DeploySelection",
    "LaunchPlan",
    "SetupResult",
    "activate_loader",
    "bepinex_plugins_dir",
    "bepinex_scripts_dir",
    "build_mods",
    "check_dotnet_available",
    "configured_lunaris_lib_dir",
    "conflicting_deploy_paths",
    "deploy_files",
    "deploy_mods",
    "deploy_target_dir",
    "detect_active_loader",
    "ensure_lunaris_libs_cached",
    "file_sha256",
    "find_lunaris_dll",
    "get_game_installation",
    "get_game_path",
    "launch_game",
    "loader_proxy_sources",
    "loader_status",
    "lunaris_plugins_dir",
    "managed_dir",
    "mod_dir",
    "mod_output_dir",
    "plan_builds",
    "plan_deploy",
    "plan_launch",
    "prepare_deploy",
    "recover_game_session",
    "resolve_build_targets",
    "resolve_deploy_targets",
    "setup_mods",
    "validate_loader_activation",
]


def format_build_artifact_issues(result: BuildResult) -> str:
    return format_artifact_issues(result.artifact_issues)
