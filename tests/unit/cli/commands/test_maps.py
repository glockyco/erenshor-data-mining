"""Unit tests for maps CLI command orchestration."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import typer

from erenshor.application.maps import build_info, publication
from erenshor.application.mods import downloads as mod_downloads
from erenshor.cli.commands import maps
from erenshor.cli.context import CLIContext
from erenshor.infrastructure.config.schema import Config, GlobalConfig, MapsConfig, UnityConfig, VariantConfig


@pytest.fixture(autouse=True)
def _programs_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """Commands resolve node and pnpm before running them. Tests fake the runs."""
    monkeypatch.setattr(maps.shutil, "which", lambda name: f"/usr/bin/{name}")


def test_step_with_missing_program_names_it_and_runs_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(maps.shutil, "which", lambda _name: None)
    ran: list[list[str]] = []
    monkeypatch.setattr(maps.subprocess, "run", lambda args, **_kwargs: ran.append(args))

    with pytest.raises(typer.Exit) as exit_info:
        maps._run(["node", "scripts/generate-og-image.mjs"], tmp_path)

    assert exit_info.value.exit_code == 1
    assert "node not found on PATH" in capsys.readouterr().out
    assert ran == []


def _write_project(tmp_path: Path) -> tuple[Path, Path]:
    maps_dir = tmp_path / "maps"
    (maps_dir / "src").mkdir(parents=True)
    (maps_dir / "static").mkdir()
    tiles_dir = maps_dir / "static" / "tiles" / "TestZone" / "-1" / "0"
    tiles_dir.mkdir(parents=True)
    (maps_dir / "static" / "tiles" / "tiles-manifest.json").write_text(
        '{"zoom_levels": {"0": {"tiles": ["/tiles/TestZone/-1/0/0.webp"], "count": 1}}}\n'
    )
    (tiles_dir / "0.webp").write_bytes(b"tile")
    (maps_dir / "node_modules").mkdir()
    (maps_dir / "package.json").write_text("{}\n")
    (maps_dir / "src" / "app.ts").write_text("export const ok = true;\n")
    database_path = tmp_path / "erenshor.sqlite"
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, image_hash TEXT, is_map_visible INTEGER)")
        connection.execute("INSERT INTO items (id, image_hash, is_map_visible) VALUES (1, NULL, 1)")
        connection.execute("CREATE TABLE characters (stable_key TEXT PRIMARY KEY, image_hash TEXT)")
        connection.execute("CREATE TABLE character_deduplications (member_stable_key TEXT, is_map_visible INTEGER)")
        connection.commit()
    return maps_dir, database_path


def _ctx(tmp_path: Path, maps_dir: Path, database_path: Path, *, dry_run: bool = False) -> Any:
    variant = VariantConfig(
        name="Main",
        app_id="0",
        unity_project=str(tmp_path / "unity"),
        editor_scripts=str(tmp_path / "editor"),
        database_raw=str(tmp_path / "raw.sqlite"),
        database=str(database_path),
        logs=str(tmp_path / "logs"),
        backups=str(tmp_path / "backups"),
        wiki=str(tmp_path / "wiki"),
        maps=MapsConfig(source_dir=str(maps_dir), build_dir=str(maps_dir / "build")),
    )
    cli_context = CLIContext(
        config=Config(
            global_=GlobalConfig(unity=UnityConfig(version="2021.3.45f2", path=str(tmp_path / "Unity"))),
            variants={"main": variant},
        ),
        variant="main",
        dry_run=dry_run,
        repo_root=tmp_path,
    )
    return SimpleNamespace(obj=cli_context)


def test_dev_requires_dependencies_before_starting_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    (maps_dir / "node_modules").rmdir()
    ctx = _ctx(tmp_path, maps_dir, database_path)
    monkeypatch.setattr(maps.subprocess, "Popen", lambda *_args, **_kwargs: pytest.fail("started server"))

    with pytest.raises(typer.Exit) as error:
        maps.dev(ctx)

    assert error.value.exit_code == 1
    assert "node_modules" in capsys.readouterr().out.replace("\n", "")


def test_build_runs_verify_prebuild_then_build_on_the_variant_database(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    calls: list[list[str]] = []
    database_paths: list[str | None] = []

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        database_paths.append((kwargs.get("env") or {}).get(maps.MAPS_DATABASE_PATH_ENV))
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    maps.build(ctx)

    assert calls == [
        ["node", "scripts/generate-tiles-manifest.js"],
        ["pnpm", "run", "lint"],
        ["pnpm", "run", "check"],
        ["pnpm", "run", "test"],
        ["node", "scripts/generate-og-image.mjs"],
        ["pnpm", "exec", "vite", "build"],
    ]
    # The site build reads the selected variant.
    assert database_paths[-1] == str(database_path)
    assert not list((maps_dir / "static").rglob("*.sqlite"))
    expected = build_info.compute_input_hashes(maps_source_dir=maps_dir, database_path=database_path)
    assert build_info.read_build_info(maps_dir / "build") == expected


def test_build_refuses_a_database_left_in_the_static_assets(
    tmp_path: Path, monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    stale = maps_dir / "static" / "db" / "erenshor.sqlite"
    stale.parent.mkdir()
    stale.symlink_to(database_path)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    monkeypatch.setattr(
        "erenshor.cli.commands.maps.subprocess.run", lambda *_args, **_kwargs: pytest.fail("ran a build step")
    )

    with pytest.raises(typer.Exit):
        maps.build(ctx)

    output = capsys.readouterr().out
    assert "A database file remains in the maps static assets" in output
    assert "erenshor.sqlite" in output
    assert stale.is_symlink()


def test_build_refuses_missing_tiles_before_frontend_checks(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    tile_dir = maps_dir / "static" / "tiles"
    shutil.rmtree(tile_dir)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    with pytest.raises(typer.Exit):
        maps.build(ctx)

    assert calls == []


def test_build_generates_missing_manifest_from_captured_tiles(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    manifest_path = maps_dir / "static" / "tiles" / "tiles-manifest.json"
    manifest_path.unlink()
    ctx = _ctx(tmp_path, maps_dir, database_path)
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        if args == ["node", "scripts/generate-tiles-manifest.js"]:
            manifest_path.write_text('{"zoom_levels": {"0": {"tiles": ["/tiles/TestZone/-1/0/0.webp"], "count": 1}}}\n')
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    maps.build(ctx, skip_checks=True)

    assert calls[0] == ["node", "scripts/generate-tiles-manifest.js"]
    assert manifest_path.is_file()


def test_build_stops_when_a_mod_file_differs_from_its_checksum(
    tmp_path: Path, monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    released = tmp_path / "Sprint.dll"
    released.write_bytes(b"replaced after the release")
    entry = {"file": "Sprint.dll", "sha256": "0" * 64, "url": released.as_uri()}
    metadata = maps_dir / mod_downloads.METADATA_PATH
    metadata.parent.mkdir(parents=True)
    metadata.write_text(json.dumps({"sprint": {"bepinex": entry, "lunaris": entry}}))
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    with pytest.raises(typer.Exit):
        maps.build(_ctx(tmp_path, maps_dir, database_path))

    assert "SHA-256" in capsys.readouterr().out
    assert calls == [["node", "scripts/generate-tiles-manifest.js"]]
    assert not (maps_dir / "static/mods/Sprint.dll").exists()


def test_check_runs_only_deterministic_frontend_checks(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    maps.check(ctx)

    assert calls == [list(command) for command in maps.CHECK_COMMANDS]


def test_build_can_reuse_completed_checks_without_repeating_them(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    maps.build(ctx, skip_checks=True)

    assert calls == [
        ["node", "scripts/generate-tiles-manifest.js"],
        ["node", "scripts/generate-og-image.mjs"],
        ["pnpm", "exec", "vite", "build"],
    ]


def test_preview_uses_vite_directly_for_fresh_build(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    build_dir = maps_dir / "build"
    build_dir.mkdir()
    (build_dir / "index.html").write_text("<h1>ok</h1>\n")
    hashes = build_info.compute_input_hashes(maps_source_dir=maps_dir, database_path=database_path)
    build_info.write_build_info(build_dir, hashes)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)

    maps.preview(ctx, port=4174)

    assert calls == [["pnpm", "exec", "vite", "preview", "--port", "4174"]]


def _ready_to_deploy(tmp_path: Path, monkeypatch: Any, *, dry_run: bool = False) -> tuple[Any, list[list[str]]]:
    """A fresh, stamped build plus credentials, with wrangler calls recorded."""
    maps_dir, database_path = _write_project(tmp_path)
    build_dir = maps_dir / "build"
    build_dir.mkdir()
    (build_dir / "index.html").write_text("<h1>ok</h1>\n")
    hashes = build_info.compute_input_hashes(maps_source_dir=maps_dir, database_path=database_path)
    build_info.write_build_info(build_dir, hashes)
    ctx = _ctx(tmp_path, maps_dir, database_path, dry_run=dry_run)
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=0)

    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fake_run)
    monkeypatch.setattr(
        publication,
        "destination",
        lambda context, target: {
            "target": target,
            "url": (
                context.config.variants[context.variant].maps.base_url
                if target == "canonical"
                else context.config.variants[context.variant].maps.legacy_base_url
            ),
        },
    )
    return ctx, calls


def test_deploy_refuses_blank_tile_provenance(tmp_path: Path, monkeypatch: Any) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)
    build_dir = Path(ctx.obj.config.variants["main"].maps.build_dir)
    (build_dir / build_info.BUILD_INFO_NAME).write_text('{"code": "abc", "data": "def", "tiles": ""}\n')

    with pytest.raises(typer.Exit):
        maps.deploy_direct(ctx)

    assert calls == []


def test_deploy_publishes_canonical_before_legacy(tmp_path: Path, monkeypatch: Any) -> None:
    # The canonical deploy is the one that repoints the Custom Domain, so it
    # must run first for the cutover to stay reversible.
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)

    maps.deploy_direct(ctx)

    assert calls == [
        ["pnpm", "exec", "wrangler", "deploy", "--config", "wrangler.jsonc"],
        ["pnpm", "exec", "wrangler", "deploy", "--config", "wrangler.legacy.jsonc"],
    ]


def test_deploy_site_target_leaves_the_legacy_service_untouched(tmp_path: Path, monkeypatch: Any) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)

    maps.deploy_direct(ctx, target=maps.DeployTarget.SITE)

    assert calls == [["pnpm", "exec", "wrangler", "deploy", "--config", "wrangler.jsonc"]]


def test_deploy_legacy_target_leaves_the_canonical_service_untouched(tmp_path: Path, monkeypatch: Any) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)

    maps.deploy_direct(ctx, target=maps.DeployTarget.LEGACY)

    assert calls == [["pnpm", "exec", "wrangler", "deploy", "--config", "wrangler.legacy.jsonc"]]


def test_deploy_stops_before_the_legacy_service_when_the_canonical_one_fails(tmp_path: Path, monkeypatch: Any) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)

    def failing_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args=args, returncode=1)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", failing_run)

    with pytest.raises(typer.Exit):
        maps.deploy_direct(ctx)

    assert calls == [["pnpm", "exec", "wrangler", "deploy", "--config", "wrangler.jsonc"]]


def test_deploy_names_a_resumable_command_when_only_the_legacy_service_fails(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)

    def fail_second(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        returncode = 1 if "wrangler.legacy.jsonc" in args else 0
        return subprocess.CompletedProcess(args=args, returncode=returncode)

    monkeypatch.setattr("erenshor.cli.commands.maps.subprocess.run", fail_second)

    with pytest.raises(typer.Exit):
        maps.deploy_direct(ctx)

    assert len(calls) == 2
    # The canonical service is already serving the custom domain at this point,
    # so the operator needs the resume command rather than a rerun of both.
    assert "maps deploy-direct --target legacy" in capsys.readouterr().out


def test_deploy_dry_run_reports_both_services_without_invoking_deploy(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch, dry_run=True)

    maps.deploy_direct(ctx)

    assert calls == []
    output = capsys.readouterr().out
    assert "--config wrangler.jsonc" in output
    assert "--config wrangler.legacy.jsonc" in output


class _FakeDevProcess:
    def __init__(self, outcome: int | BaseException) -> None:
        self.pid = 73
        self.outcome = outcome
        self.returncode: int | None = None

    def wait(self, timeout: float | None = None) -> int:
        if isinstance(self.outcome, BaseException) and timeout is None:
            outcome, self.outcome = self.outcome, 0
            raise outcome
        self.returncode = int(self.outcome)
        return self.returncode

    def poll(self) -> int | None:
        return self.returncode


def _run_dev_lifecycle(
    tmp_path: Path, monkeypatch: Any, outcome: int | BaseException
) -> tuple[list[tuple[int, int]], dict[str, str]]:
    maps_dir, database_path = _write_project(tmp_path)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    process = _FakeDevProcess(outcome)
    signals: list[tuple[int, int]] = []
    environment: dict[str, str] = {}

    def popen(*_args: Any, **kwargs: Any) -> _FakeDevProcess:
        environment.update(kwargs["env"])
        return process

    monkeypatch.setattr(maps.subprocess, "Popen", popen)
    monkeypatch.setattr(maps.signal, "signal", lambda *_args: maps.signal.SIG_DFL)

    def killpg(pid: int, sig: int) -> None:
        signals.append((pid, sig))
        process.returncode = -sig

    monkeypatch.setattr(maps.os, "killpg", killpg)
    try:
        maps.dev(ctx)
    except typer.Exit:
        if not isinstance(outcome, int) or outcome == 0:
            raise
    return signals, environment


def test_maps_dev_serves_the_variant_database_and_exits_cleanly(tmp_path: Path, monkeypatch: Any) -> None:
    signals, environment = _run_dev_lifecycle(tmp_path, monkeypatch, 0)
    assert environment[maps.MAPS_DATABASE_PATH_ENV] == str(tmp_path / "erenshor.sqlite")
    assert signals == []


def test_maps_dev_terminates_child_on_interruption(tmp_path: Path, monkeypatch: Any) -> None:
    signals, _environment = _run_dev_lifecycle(tmp_path, monkeypatch, KeyboardInterrupt())
    assert signals == [(73, maps.signal.SIGTERM)]


def test_maps_dev_treats_signal_shutdown_as_expected(tmp_path: Path, monkeypatch: Any) -> None:
    maps_dir, database_path = _write_project(tmp_path)
    ctx = _ctx(tmp_path, maps_dir, database_path)
    handlers: dict[maps.signal.Signals, Any] = {}

    class SignalProcess(_FakeDevProcess):
        def wait(self, timeout: float | None = None) -> int:
            if timeout is None and self.returncode is None:
                handlers[maps.signal.SIGINT](maps.signal.SIGINT, None)
            return int(self.returncode or 0)

    process = SignalProcess(0)
    monkeypatch.setattr(maps.subprocess, "Popen", lambda *_args, **_kwargs: process)

    def install_handler(sig: maps.signal.Signals, handler: Any) -> maps.signal.Handlers:
        handlers[sig] = handler
        return maps.signal.SIG_DFL

    monkeypatch.setattr(maps.signal, "signal", install_handler)
    monkeypatch.setattr(
        maps.os,
        "killpg",
        lambda _pid, sig: setattr(process, "returncode", -sig),
    )

    maps.dev(ctx)

    assert process.returncode == -maps.signal.SIGTERM


@pytest.mark.parametrize("dry_run", [False, True])
def test_deploy_uses_shared_destination_authority_before_any_upload(
    tmp_path: Path, monkeypatch: Any, dry_run: bool
) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch, dry_run=dry_run)
    targets = []

    def destination(context: Any, target: str) -> dict[str, str]:
        assert context is ctx.obj
        targets.append(target)
        if target == "legacy":
            raise ValueError("Configured host does not match the selected service")
        return {"url": "https://maps.example.test"}

    monkeypatch.setattr(publication, "destination", destination)
    with pytest.raises(typer.Exit):
        maps.deploy_direct(ctx)
    assert targets == ["canonical", "legacy"]
    assert calls == []


def test_deploy_rechecks_shared_destination_at_each_actual_target(tmp_path: Path, monkeypatch: Any) -> None:
    ctx, calls = _ready_to_deploy(tmp_path, monkeypatch)
    targets = []

    def destination(context: Any, target: str) -> dict[str, str]:
        assert context is ctx.obj
        targets.append(target)
        return {"url": target}

    monkeypatch.setattr(publication, "destination", destination)
    maps.deploy_direct(ctx)
    assert targets == ["canonical", "legacy", "canonical", "legacy"]
    assert len(calls) == 2
