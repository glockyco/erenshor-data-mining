"""Behavioral tests for loader-targeted mod CLI infrastructure."""

from __future__ import annotations

import subprocess
import zipfile
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.error import URLError

import pytest
import typer

from erenshor.application.mods import local_workflow
from erenshor.application.mods.artifacts import REQUIRED_DLLS, ArtifactIssue
from erenshor.application.mods.catalog import iter_mods, lookup_mod, public_mods
from erenshor.application.process_session import ProcessIdentity
from erenshor.cli.commands import mod as mod_command
from erenshor.cli.context import CLIContext
from erenshor.infrastructure.steam.installation import GameInstallation, GameInstallationError


def _installed(monkeypatch: pytest.MonkeyPatch, game: Path, bottle: str = "Steam") -> None:
    """Resolve every variant to ``game`` as if the Steam client installed it there."""
    monkeypatch.setattr(
        local_workflow,
        "find_game_installation",
        lambda _variant, _app_id: GameInstallation(game, game.parent.parent / "appmanifest.acf", bottle),
    )


def _write_references(repo_root: Path) -> None:
    references = repo_root / local_workflow.REFERENCES_DIR
    for folder, names in {"game": REQUIRED_DLLS, **local_workflow.LOADER_REFERENCES}.items():
        (references / folder).mkdir(parents=True)
        for name in names:
            (references / folder / name).write_bytes(b"reference")


def _mod(mod_id: str):
    return lookup_mod(mod_id)


def _ctx(
    tmp_path: Path,
    *,
    variant: str = "main",
    game_paths: dict[str, Path] | None = None,
    mods_config: Any | None = None,
) -> SimpleNamespace:
    """Build the smallest CLI context needed by mod command helpers."""
    paths = game_paths or {variant: tmp_path / variant}
    app_ids = {"main": "2382520", "playtest": "3090030", "demo": "2522260"}
    variants = {
        name: SimpleNamespace(
            app_id=app_ids.get(name, "0"),
            resolved_unity_project=lambda _root, path=path: path / "unity",
            resolved_database=lambda _root, path=path: path / "clean.sqlite",
            resolved_database_raw=lambda _root, path=path: path / "raw.sqlite",
            resolved_logs=lambda _root, path=path: path / "logs",
            resolved_backups=lambda _root, path=path: path / "backups",
            resolved_editor_scripts=lambda _root, path=path: path / "editor",
            resolved_wiki=lambda _root, path=path: path / "wiki",
            maps=SimpleNamespace(
                resolved_source_dir=lambda _root, path=path: path / "maps",
                resolved_build_dir=lambda _root, path=path: path / "maps/build",
            ),
        )
        for name, path in paths.items()
    }
    if mods_config is None:
        mods_config = SimpleNamespace(
            lunaris_lib_dir=None,
            lunaris_libs_url="https://invalid.invalid/LunarisLibs.zip",
        )
    config = SimpleNamespace(
        variants=variants,
        global_=SimpleNamespace(mods=mods_config),
    )
    cli_ctx = CLIContext(config=config, variant=variant, repo_root=tmp_path, dry_run=False)
    return SimpleNamespace(obj=cli_ctx)


@pytest.fixture(autouse=True)
def _disable_workstation_crossover_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unit tests must never resolve or modify the developer's real game install."""

    def not_installed(variant: str, app_id: str) -> GameInstallation:
        raise GameInstallationError(f"Variant {variant!r} (Steam app {app_id}) is not installed")

    monkeypatch.setattr(local_workflow, "find_game_installation", not_installed)


def test_registry_inventory_declares_all_loader_targets_and_public_surface() -> None:
    definitions = tuple(iter_mods())
    assert tuple(definition.mod_id for definition in definitions) == (
        "interactive-map-companion",
        "justice-for-f7",
        "sprint",
        "map-tile-capture",
        "adventure-guide",
    )
    assert {definition.mod_id for definition in public_mods()} == {
        "adventure-guide",
        "interactive-map-companion",
        "justice-for-f7",
        "sprint",
    }
    assert all(definition.loaders == ("bepinex", "lunaris") for definition in definitions)
    assert {definition.mod_id: definition.default_loader for definition in definitions} == {
        "adventure-guide": "lunaris",
        "interactive-map-companion": "bepinex",
        "justice-for-f7": "lunaris",
        "map-tile-capture": "bepinex",
        "sprint": "lunaris",
    }


def test_build_target_resolution_is_deterministic_for_default_and_all() -> None:
    assert local_workflow.resolve_build_targets(None, "default") == [
        ("interactive-map-companion", "bepinex"),
        ("justice-for-f7", "lunaris"),
        ("sprint", "lunaris"),
        ("map-tile-capture", "bepinex"),
        ("adventure-guide", "lunaris"),
    ]
    targets = local_workflow.resolve_build_targets("sprint", "all")
    assert targets == [("sprint", "bepinex"), ("sprint", "lunaris")]
    assert local_workflow.resolve_deploy_targets("adventure-guide", "default") == [("adventure-guide", "lunaris")]


def test_target_resolution_rejects_invalid_and_unsupported_loader(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError, match="Unsupported loader target"):
        local_workflow.resolve_build_targets("sprint", "invalid")
    with pytest.raises(ValueError, match="all"):
        local_workflow.resolve_deploy_targets("sprint", "all")

    changed = tuple(
        replace(definition, loaders=("lunaris",)) if definition.mod_id == "sprint" else definition
        for definition in iter_mods()
    )
    changed_by_id = {definition.mod_id: definition for definition in changed}
    monkeypatch.setattr(local_workflow, "lookup_mod", changed_by_id.__getitem__)
    monkeypatch.setattr(local_workflow, "iter_mods", lambda: iter(changed))
    with pytest.raises(ValueError, match="does not support"):
        local_workflow.resolve_build_targets("sprint", "bepinex")
    assert local_workflow.resolve_build_targets("sprint", "all") == [("sprint", "lunaris")]


def test_catalog_definitions_are_immutable() -> None:
    with pytest.raises(FrozenInstanceError):
        _mod("sprint").loaders = ("lunaris",)


def test_output_paths_are_isolated_by_loader(tmp_path: Path) -> None:
    ctx = _ctx(tmp_path).obj
    bepinex = local_workflow.mod_output_dir(ctx, "sprint", "bepinex")
    lunaris = local_workflow.mod_output_dir(ctx, "sprint", "lunaris")
    assert bepinex == tmp_path / "src/mods/Sprint/bin/Debug/netstandard2.1/bepinex"
    assert lunaris == tmp_path / "src/mods/Sprint/bin/Debug/netstandard2.1/lunaris"
    assert bepinex != lunaris


def test_dotnet_build_receives_loader_property(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path).obj
    (tmp_path / _mod("sprint").directory).mkdir(parents=True)
    _write_references(tmp_path)
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(local_workflow, "check_dotnet_available", lambda: True)
    monkeypatch.setattr(local_workflow, "verify_built_mod_artifacts", lambda *_args: ())
    monkeypatch.setattr(mod_command.subprocess, "run", fake_run)
    local_workflow.build_mods(ctx, "sprint", loader="lunaris", runner=mod_command.subprocess.run)

    assert calls[0][0] == [
        "dotnet",
        "build",
        "--configuration",
        "Debug",
        "-p:ModLoader=lunaris",
    ]


def test_built_verifier_receives_exact_resolved_targets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path).obj
    targets = [("sprint", "lunaris"), ("justice-for-f7", "bepinex")]
    for mod_id, _loader in targets:
        (tmp_path / _mod(mod_id).directory).mkdir(parents=True)
    _write_references(tmp_path)

    forwarded: list[tuple[str, str]] = []
    monkeypatch.setattr(local_workflow, "resolve_build_targets", lambda *_args: targets)
    monkeypatch.setattr(local_workflow, "check_dotnet_available", lambda: True)
    monkeypatch.setattr(
        mod_command.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 0),
    )
    monkeypatch.setattr(
        local_workflow,
        "verify_built_mod_artifacts",
        lambda _root, _specs, received, _configuration: forwarded.extend(received) or (),
    )

    local_workflow.build_mods(ctx, loader="all", runner=mod_command.subprocess.run)

    assert forwarded == targets


def test_built_artifact_failure_exits_before_completion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    ctx = _ctx(tmp_path).obj
    (tmp_path / _mod("sprint").directory).mkdir(parents=True)
    _write_references(tmp_path)
    monkeypatch.setattr(local_workflow, "check_dotnet_available", lambda: True)
    monkeypatch.setattr(
        mod_command.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 0),
    )
    monkeypatch.setattr(
        local_workflow,
        "verify_built_mod_artifacts",
        lambda *_args: (ArtifactIssue("sprint", "built-output-dll", "missing"),),
    )

    result = local_workflow.build_mods(ctx, "sprint", loader="lunaris", runner=mod_command.subprocess.run)

    assert result.artifact_issues == (ArtifactIssue("sprint", "built-output-dll", "missing"),)


def test_failed_build_does_not_run_built_verifier(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path).obj
    (tmp_path / _mod("sprint").directory).mkdir(parents=True)
    _write_references(tmp_path)
    verification_calls: list[object] = []
    monkeypatch.setattr(local_workflow, "check_dotnet_available", lambda: True)
    monkeypatch.setattr(
        mod_command.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 1),
    )
    monkeypatch.setattr(
        local_workflow,
        "verify_built_mod_artifacts",
        lambda *_args: verification_calls.append(True) or (),
    )

    result = local_workflow.build_mods(ctx, "sprint", loader="lunaris", runner=mod_command.subprocess.run)

    assert result.failed == ("sprint (lunaris)",)
    assert verification_calls == []


def test_deploy_target_routing_and_scripts_guard(tmp_path: Path) -> None:
    assert local_workflow.deploy_target_dir("bepinex", tmp_path, scripts=False) == (
        tmp_path / "BepInEx/plugins",
        "BepInEx/plugins",
        False,
    )
    assert local_workflow.deploy_target_dir("bepinex", tmp_path, scripts=True) == (
        tmp_path / "BepInEx/scripts",
        "BepInEx/scripts (hot reload)",
        True,
    )
    assert local_workflow.deploy_target_dir("lunaris", tmp_path, scripts=False) == (
        tmp_path / "plugins",
        "Lunaris plugins",
        False,
    )
    with pytest.raises(ValueError, match="BepInEx"):
        local_workflow.deploy_target_dir("lunaris", tmp_path, scripts=True)


def test_mod_command_prints_the_ambiguity_instead_of_absence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def ambiguous(_variant: str, _app_id: str) -> GameInstallation:
        raise GameInstallationError("Steam app 2382520 is installed in several CrossOver bottles")

    monkeypatch.setattr(local_workflow, "find_game_installation", ambiguous)

    with pytest.raises(typer.Exit):
        mod_command.status(_ctx(tmp_path))

    output = capsys.readouterr().out
    assert "several CrossOver bottles" in output
    assert "not found" not in output


def _write_loader_proxies(game: Path, *, active: str = "lunaris") -> None:
    game.mkdir(parents=True, exist_ok=True)
    (game / "winhttp.bepinex-backup.dll").write_bytes(b"bepinex-proxy")
    (game / "winhttp.lunaris.dll").write_bytes(b"lunaris-proxy")
    (game / "winhttp.dll").write_bytes(f"{active}-proxy".encode())


def test_loader_activation_switches_in_place_and_is_idempotent(tmp_path: Path) -> None:
    game = tmp_path / "game"
    _write_loader_proxies(game)

    sources = local_workflow.loader_proxy_sources(game)
    assert local_workflow.detect_active_loader(game, sources) == "lunaris"
    assert local_workflow.activate_loader(game, "bepinex") is True
    assert (game / "winhttp.dll").read_bytes() == b"bepinex-proxy"
    assert (game / "winhttp.lunaris.dll").read_bytes() == b"lunaris-proxy"
    assert local_workflow.activate_loader(game, "bepinex") is False
    assert local_workflow.activate_loader(game, "lunaris") is True
    assert (game / "winhttp.dll").read_bytes() == b"lunaris-proxy"


def test_loader_activation_refuses_unknown_active_proxy(tmp_path: Path) -> None:
    game = tmp_path / "game"
    _write_loader_proxies(game)
    active = game / "winhttp.dll"
    active.write_bytes(b"unrelated-winhttp-proxy")

    with pytest.raises(ValueError, match="unrecognized"):
        local_workflow.activate_loader(game, "bepinex")

    assert active.read_bytes() == b"unrelated-winhttp-proxy"


def test_loader_activation_rejects_conflicting_saved_proxies(tmp_path: Path) -> None:
    game = tmp_path / "game"
    _write_loader_proxies(game)
    (game / "winhttp.dll.bepinex-backup").write_bytes(b"different-bepinex-proxy")

    with pytest.raises(ValueError, match="conflicting bepinex"):
        local_workflow.activate_loader(game, "bepinex")


def test_deploy_routes_explicit_loader_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path).obj
    game = tmp_path / "game"
    _write_loader_proxies(game)
    output = local_workflow.mod_output_dir(ctx, "sprint", "bepinex")
    output.mkdir(parents=True)
    (output / "Sprint.dll").write_bytes(b"bepinex")
    _write_references(tmp_path)
    calls: list[str] = []
    monkeypatch.setattr(local_workflow, "get_game_path", lambda _ctx: game)
    monkeypatch.setattr(
        local_workflow,
        "build_mods",
        lambda _ctx, mod=None, **kwargs: (
            calls.append(kwargs["loader"]) or local_workflow.BuildResult(((mod or "sprint", kwargs["loader"]),))
        ),
    )

    mod_command.deploy(ctx=SimpleNamespace(obj=ctx), mod="sprint", loader="bepinex", scripts=False)

    assert calls == ["bepinex"]
    assert (game / "BepInEx/plugins/Sprint/Sprint.dll").read_bytes() == b"bepinex"
    assert (game / "winhttp.dll").read_bytes() == b"bepinex-proxy"


def test_bepinex_deploy_uses_thunderstore_runtime_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path).obj
    game = tmp_path / "game"
    _write_loader_proxies(game)
    stale = game / "BepInEx/plugins/AdventureGuide.dll"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"stale-plugin")
    mod_dir = tmp_path / _mod("adventure-guide").directory
    output = mod_dir / "bin/Debug/netstandard2.1/bepinex"
    output.mkdir(parents=True)
    for name in _mod("adventure-guide").thunderstore_files:
        (output / name).write_bytes(name.encode())
    _write_references(tmp_path)
    monkeypatch.setattr(local_workflow, "get_game_path", lambda _ctx: game)
    monkeypatch.setattr(
        local_workflow,
        "build_mods",
        lambda *_args, **_kwargs: local_workflow.BuildResult((("adventure-guide", "bepinex"),)),
    )

    mod_command.deploy(
        ctx=SimpleNamespace(obj=ctx),
        mod="adventure-guide",
        loader="bepinex",
        scripts=False,
    )

    deployed = game / "BepInEx/plugins/AdventureGuide"
    assert {path.name: path.read_bytes() for path in deployed.iterdir()} == {
        name: name.encode() for name in _mod("adventure-guide").thunderstore_files
    }
    assert not stale.exists()
    assert (game / "winhttp.dll").read_bytes() == b"bepinex-proxy"


def test_deploy_rejects_mixed_default_loaders_before_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path)
    monkeypatch.setattr(
        local_workflow,
        "build_mods",
        lambda *_args, **_kwargs: pytest.fail("mixed deploy must not build"),
    )

    with pytest.raises(typer.Exit):
        mod_command.deploy(ctx, mod=None, loader="default", scripts=False)


def test_deploy_rejects_scripts_for_default_lunaris_before_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = _ctx(tmp_path)
    monkeypatch.setattr(
        local_workflow,
        "build_mods",
        lambda *_args, **_kwargs: pytest.fail("invalid deploy must not build"),
    )
    with pytest.raises(typer.Exit):
        mod_command.deploy(ctx, mod="sprint", loader="default", scripts=True)


def _installed_game(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Install a game with both loaders whose files hold their own names."""
    game = tmp_path / "steamapps/common/Erenshor"
    lunaris_lib = tmp_path / "lunaris-libs"
    folders = {
        local_workflow.managed_dir(game): REQUIRED_DLLS,
        game / "BepInEx/core": ("0Harmony.dll",),
        lunaris_lib: local_workflow.LOADER_REFERENCES["lunaris"],
    }
    for folder, names in folders.items():
        folder.mkdir(parents=True)
        for name in names:
            (folder / name).write_text(f"{folder.name}/{name}")
    (tmp_path / "steamapps/appmanifest.acf").write_text('"AppState"\n{\n\t"buildid"\t\t"123"\n}\n')
    _installed(monkeypatch, game)
    monkeypatch.setattr("shutil.which", lambda name: f"/bin/{name}")
    monkeypatch.delenv("ERENSHOR_LUNARIS_DLL", raising=False)
    monkeypatch.delenv("ERENSHOR_LUNARIS_LIB_DIR", raising=False)
    return _ctx(
        tmp_path,
        mods_config=SimpleNamespace(
            lunaris_lib_dir=str(lunaris_lib),
            lunaris_libs_url="https://invalid.invalid/LunarisLibs.zip",
            resolved_lunaris_lib_dir=lambda _root: lunaris_lib,
        ),
    )


def _refasmer(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
    if args[1] == "refasmer":
        source, output = Path(args[-1]), Path(args[args.index("--output") + 1])
        output.write_text(f"names of {source.read_text()}")
    return subprocess.CompletedProcess(args, 0)


def test_setup_replaces_the_references_with_names_from_the_installed_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = _installed_game(tmp_path, monkeypatch)
    monkeypatch.setattr(mod_command.subprocess, "run", _refasmer)
    references = tmp_path / "src/mods/references"
    (references / "game").mkdir(parents=True)
    (references / "game/Removed.dll").write_bytes(b"stale")

    mod_command.setup(ctx)

    assert {path.name for path in (references / "game").iterdir()} == set(REQUIRED_DLLS)
    assert (references / "game/UnityEngine.dll").read_text() == "names of Managed/UnityEngine.dll"
    assert (references / "bepinex/0Harmony.dll").read_text() == "names of core/0Harmony.dll"
    assert (references / "lunaris/0Harmony.dll").read_text() == "names of lunaris-libs/0Harmony.dll"
    assert (references / "game-build.txt").read_text() == "variant: main\nsteam build: 123\n"


def test_setup_keeps_the_old_references_when_one_assembly_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = _installed_game(tmp_path, monkeypatch)
    _write_references(tmp_path)

    def fail_on_lunaris(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 1) if args[-1].endswith("Lunaris.dll") else _refasmer(args, **kwargs)

    monkeypatch.setattr(mod_command.subprocess, "run", fail_on_lunaris)

    with pytest.raises(typer.Exit):
        mod_command.setup(ctx)

    assert (tmp_path / "src/mods/references/game/UnityEngine.dll").read_bytes() == b"reference"
    assert [path.name for path in (tmp_path / "src/mods").iterdir()] == ["references"]


def test_dev_setup_network_failure_does_not_report_completion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    game = tmp_path / "game"
    (game / "BepInEx").mkdir(parents=True)
    ctx = _ctx(tmp_path)
    ctx.obj.config.global_.bepinex_dev_tools = SimpleNamespace(
        script_engine_url="https://invalid.example/ScriptEngine.zip",
        config_manager_url="https://invalid.example/ConfigurationManager.zip",
    )
    monkeypatch.setattr(local_workflow, "get_game_path", lambda _ctx: game)
    monkeypatch.setattr(mod_command, "urlopen", lambda *_args, **_kwargs: (_ for _ in ()).throw(URLError("offline")))

    with pytest.raises(typer.Exit) as error:
        mod_command.dev_setup(ctx)

    assert error.value.exit_code == 1
    output = capsys.readouterr().out
    assert "ScriptEngine" in output and "offline" in output
    assert "Dev setup complete" not in output


def test_configured_lunaris_lib_dir_prefers_env_over_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_dir = tmp_path / "env"
    config_dir = tmp_path / "config"
    monkeypatch.setenv("ERENSHOR_LUNARIS_LIB_DIR", str(env_dir))
    assert local_workflow.configured_lunaris_lib_dir(config_dir) == env_dir
    monkeypatch.delenv("ERENSHOR_LUNARIS_LIB_DIR")
    assert local_workflow.configured_lunaris_lib_dir(config_dir) == config_dir
    assert local_workflow.configured_lunaris_lib_dir(None) is None


def test_ensure_lunaris_libs_cached_extracts_and_reuses_dlls(tmp_path: Path) -> None:
    archive = tmp_path / "LunarisLibs.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("ImGui.NET.dll", b"imgui")
        zf.writestr("README.txt", b"ignored")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    cache_dir = local_workflow.ensure_lunaris_libs_cached(repo_root, archive.as_uri())
    assert (cache_dir / "ImGui.NET.dll").read_bytes() == b"imgui"
    assert not (cache_dir / "README.txt").exists()
    (cache_dir / "ImGui.NET.dll").write_bytes(b"cached")
    assert local_workflow.ensure_lunaris_libs_cached(repo_root, "https://invalid.invalid/missing.zip") == cache_dir
    assert (cache_dir / "ImGui.NET.dll").read_bytes() == b"cached"


def test_launch_recovery_does_not_start_another_game(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _ctx(tmp_path)
    recovered: list[object] = []
    monkeypatch.setattr(
        local_workflow,
        "recover_game_session",
        lambda cli_ctx: recovered.append(cli_ctx) or True,
    )
    monkeypatch.setattr(
        local_workflow,
        "launch_game",
        lambda _cli_ctx: pytest.fail("recovery must not launch a game"),
    )

    mod_command.launch(ctx, recover=True)

    assert recovered == [ctx.obj]


def test_launch_inspects_unowned_pid_without_signaling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ctx = _ctx(tmp_path)
    identity = ProcessIdentity(41, 42, "Mon Aug 24 21:00:00 2026", "/usr/bin/example")
    monkeypatch.setattr(mod_command, "read_process_identity", lambda _pid: identity)
    monkeypatch.setattr(
        local_workflow,
        "launch_game",
        lambda _cli_ctx: pytest.fail("inspection must not launch a game"),
    )

    mod_command.launch(ctx, inspect_pid=41)

    output = capsys.readouterr().out
    assert "PID: 41" in output
    assert "Process group: 42" in output
    assert "No signal was sent" in output


@pytest.mark.parametrize("loader_active", [True, False])
def test_launch_mutes_the_game_with_and_without_a_loader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, loader_active: bool
) -> None:
    game = tmp_path / "game"
    game.mkdir()
    executable = game / "Erenshor.exe"
    executable.write_bytes(b"game")
    if loader_active:
        (game / "winhttp.dll").write_bytes(b"bepinex proxy")
        (game / "winhttp.bepinex.dll").write_bytes(b"bepinex proxy")
    crossover_start = tmp_path / "cxstart"
    crossover_start.touch()
    ctx = _ctx(tmp_path)
    _installed(monkeypatch, game)
    monkeypatch.setattr(local_workflow, "CROSSOVER_START", crossover_start)

    plan = local_workflow.plan_launch(ctx.obj)

    assert plan.command == (
        str(crossover_start),
        "--bottle",
        "Steam",
        "--dll",
        "winhttp=n,b;winecoreaudio.drv=d",
        "--wait-children",
        "--workdir",
        str(game),
        str(executable),
    )
