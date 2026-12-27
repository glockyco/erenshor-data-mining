"""Capture commands for map tile screenshotting pipeline.

This module provides commands for capturing map tiles from the game:
- Running the full capture pipeline (game + tiling)
- Re-tiling from existing master PNGs
- Showing capture status per zone/variant
- Estimating tile counts for budget planning
"""

from __future__ import annotations

import subprocess
import sys
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, cast

import typer
from rich.console import Console
from rich.table import Table

from erenshor.cli.preconditions import require_preconditions
from erenshor.cli.preconditions.checks.capture import (
    capture_config,
    capture_copy,
    capture_ports_free,
    captured_masters,
)
from erenshor.cli.preconditions.checks.inputs import game_installation, program_available
from erenshor.cli.preconditions.checks.mod import mod_references

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from ..context import CLIContext

app = typer.Typer(
    name="capture",
    help="Set up and run the capture copy of the game, and capture map tiles",
    no_args_is_help=True,
)

console = Console()


@app.command()
@require_preconditions(game_installation, program_available("dotnet"), mod_references, capture_ports_free)
def setup(ctx: typer.Context) -> None:
    """Create or refresh the separate copy of the game that captures run in.

    Clones the installed game into the CrossOver bottle "Erenshor Capture" with only
    HotRepl and a fresh build of the capture mod. The bottle has no Steam, no other
    mods and no saves of yours. Run this again after a game update or a change to the
    mod. It replaces the previous copy only when the new one is complete.
    """
    from erenshor.application.capture import isolated_game
    from erenshor.application.mods import local_workflow

    cli_ctx: CLIContext = ctx.obj
    installation = local_workflow.get_game_installation(cli_ctx)
    if cli_ctx.dry_run:
        console.print(f"Would clone {installation.path} into the bottle {isolated_game.BOTTLE!r}.")
        return
    built = local_workflow.build_mods(cli_ctx, "map-tile-capture", loader="bepinex")
    if built.failed or built.artifact_issues:
        console.print("[red]The capture mod did not build, so the copy is unchanged.[/red]")
        raise typer.Exit(1)
    dll = local_workflow.mod_output_dir(cli_ctx, "map-tile-capture", "bepinex") / "MapTileCapture.dll"
    try:
        game = isolated_game.set_up(installation, cli_ctx.variant, dll)
    except (OSError, ValueError) as error:
        console.print(f"[red]Error: {error}[/red]")
        raise typer.Exit(1) from error
    console.print(f"[green]Capture copy of build {game.build} is ready:[/green] {game.path}")


@app.command()
def teardown(ctx: typer.Context) -> None:
    """Delete the capture bottle with its copy of the game and its disposable saves."""
    from erenshor.application.capture import isolated_game

    cli_ctx: CLIContext = ctx.obj
    if cli_ctx.dry_run:
        console.print(f"Would delete the bottle {isolated_game.BOTTLE!r}.")
        return
    try:
        removed = isolated_game.remove()
    except (OSError, ValueError) as error:
        console.print(f"[red]Error: {error}[/red]")
        raise typer.Exit(1) from error
    console.print("Deleted the capture bottle." if removed else "There is no capture bottle.")


@app.command()
@require_preconditions(capture_copy, capture_ports_free)
def launch(
    ctx: typer.Context,
    keep_saves: bool = typer.Option(False, "--keep-saves", help="Keep the characters of the last capture session"),
) -> None:
    """Start the capture copy in a fixed-size window and wait until it exits.

    Each session starts without any saves, as on a new computer, unless you pass
    --keep-saves. Stop it with 'erenshor capture stop' or Ctrl-C.
    """
    import shutil

    from erenshor.application.capture import isolated_game
    from erenshor.application.mods import local_workflow
    from erenshor.application.process_session import ProcessSession

    cli_ctx: CLIContext = ctx.obj
    game = isolated_game.ready(local_workflow.get_game_installation(cli_ctx), cli_ctx.variant)
    if cli_ctx.dry_run:
        console.print(" ".join(isolated_game.launch_command(game)), markup=False)
        return
    if not keep_saves and game.saves.exists():
        shutil.rmtree(game.saves)
    session = ProcessSession(cli_ctx.repo_root / ".agent/state/game-session.json")
    try:
        try:
            code = session.run(list(isolated_game.launch_command(game)), cwd=game.path)
        finally:
            isolated_game.end_background_processes()
    except (OSError, RuntimeError) as error:
        console.print(f"[red]Error: {error}[/red]")
        raise typer.Exit(1) from error
    if code != 0:
        raise typer.Exit(code)


@app.command()
def stop(ctx: typer.Context) -> None:
    """Stop the recorded game session and wait until its ports are free."""
    try:
        stopped = _stop_game(ctx.obj)
    except (OSError, RuntimeError, ValueError) as error:
        console.print(f"[red]Error: {error}[/red]")
        raise typer.Exit(1) from error
    console.print("Stopped the game." if stopped else "No recorded game session is running.")


def _stop_game(cli_ctx: CLIContext) -> bool:
    from erenshor.application.capture.isolated_game import CaptureGameError, busy_ports, end_background_processes
    from erenshor.application.mods import local_workflow

    stopped = local_workflow.recover_game_session(cli_ctx)
    if stopped and not _wait_until(lambda: not busy_ports(), 60):
        raise CaptureGameError("The game stopped, but its ports are still in use.")
    end_background_processes()
    return stopped


def _wait_until(ready: Callable[[], bool], seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while not (done := ready()) and time.monotonic() < deadline:
        time.sleep(0.5)
    return done


@contextmanager
def running_game(cli_ctx: CLIContext) -> Iterator[None]:
    """Run a fresh capture game for the block, in a second process of 'erenshor capture launch'."""
    from erenshor.application.capture.isolated_game import CAPTURE_PORT, CaptureGameError, busy_ports

    launcher = subprocess.Popen(
        [sys.executable, sys.argv[0], "--variant", cli_ctx.variant, "capture", "launch"],
        cwd=cli_ctx.repo_root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        started = _wait_until(lambda: launcher.poll() is not None or CAPTURE_PORT in busy_ports(), 90)
        if launcher.poll() is not None or not started:
            raise CaptureGameError("The game did not start. Run 'erenshor capture launch' to see why.")
        yield
    finally:
        _stop_game(cli_ctx)
        launcher.wait(timeout=30)
        # Wine refuses a new game while the last one's server is still closing.
        time.sleep(5)


@app.command()
@require_preconditions(capture_config)
def run(
    ctx: typer.Context,
    zones: list[str] | None = typer.Option(
        None,
        "--zones",
        help="Zone names to capture (default: all)",
    ),
    variant: str | None = typer.Option(
        None,
        "--variant",
        help="Capture variant: 'clear' or 'open' (default: both per config)",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Re-capture even if status is ok",
    ),
) -> None:
    """Run the full capture pipeline.

    Connects to the game via WebSocket, captures screenshots for each
    zone/variant, stitches master PNGs, and generates tile pyramids.
    Needs the game that 'erenshor capture launch' starts.
    """
    import asyncio

    from erenshor.application.capture.orchestrator import CaptureOrchestrator
    from erenshor.application.capture.state import CaptureState
    from erenshor.application.capture.zone_config import CONFIG_RELATIVE_PATH, get_zone_keys, load_zone_config

    cli_ctx: CLIContext = ctx.obj
    maps_source_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    config = load_zone_config(maps_source_dir / CONFIG_RELATIVE_PATH)
    selected = get_zone_keys(config, zones)
    state = CaptureState.load(cli_ctx.repo_root)

    console.print()
    console.print("[bold cyan]Starting capture pipeline[/bold cyan]")
    console.print(f"  Zones: {len(selected)}")
    if variant:
        console.print(f"  Variant: {variant}")
    else:
        console.print("  Variant: both (per config)")
    if force:
        console.print("  [yellow]Force mode: re-capturing all[/yellow]")
    console.print()

    variants = [variant] if variant else None
    tile_output_dir = maps_source_dir / "static" / "tiles"
    orch = CaptureOrchestrator(cli_ctx.repo_root, config, state, tile_output_dir=tile_output_dir)
    try:
        report = asyncio.run(orch.run(selected, variants=variants, force=force))
    except BaseException:
        if orch.report.captured:
            console.print(
                f"[red]Capture stopped. {len(orch.report.captured)} zone variants were captured and tiled "
                "before the error, so the tile set is partial.[/red]"
            )
        raise

    for failure in report.failures:
        console.print(f"[red]Failed: {failure.zone}/{failure.variant}: {failure.reason}[/red]")
    if not report.complete:
        console.print(
            f"[red]Capture incomplete: {len(report.failures)} of "
            f"{len(report.failures) + len(report.captured) + len(report.up_to_date)} zone variants failed. "
            "The tile set is partial.[/red]"
        )
        raise typer.Exit(1)

    console.print(
        f"[bold green]Capture pipeline complete[/bold green]: {len(report.captured)} captured, "
        f"{len(report.up_to_date)} up to date"
    )


@app.command()
@require_preconditions(capture_config, captured_masters)
def tile(
    ctx: typer.Context,
    zones: list[str] | None = typer.Option(
        None,
        "--zones",
        help="Zone names to re-tile (default: all)",
    ),
) -> None:
    """Re-tile from existing master PNGs.

    Regenerates tile pyramids without re-capturing from the game.
    Useful after adjusting crop bounds or tile settings.
    """
    from erenshor.application.capture.state import CaptureState
    from erenshor.application.capture.tile_generator import generate_tile_pyramid
    from erenshor.application.capture.zone_config import (
        CONFIG_RELATIVE_PATH,
        capture_variants,
        get_zone_keys,
        load_zone_config,
    )

    cli_ctx: CLIContext = ctx.obj
    maps_source_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    config = load_zone_config(maps_source_dir / CONFIG_RELATIVE_PATH)
    selected = get_zone_keys(config, zones)
    state = CaptureState.load(cli_ctx.repo_root)
    tiles_dir = maps_source_dir / "static" / "tiles"

    console.print()
    console.print("[bold cyan]Re-tiling from master PNGs[/bold cyan]")
    console.print(f"  Zones: {len(selected)}")
    console.print()

    total_tiles = 0
    for zone_key in selected:
        zone_cfg = config[zone_key]
        for variant in capture_variants(zone_key, zone_cfg):
            record = cast("dict[str, str]", state.get_variant_state(zone_key, variant))
            master = cli_ctx.repo_root / record["masterPath"]

            count = generate_tile_pyramid(master, zone_key, variant, zone_cfg, tiles_dir)
            total_tiles += count
            console.print(f"  [green]{zone_key}/{variant}[/green]: {count} tiles")

    console.print()
    console.print(f"[bold]Total tiles generated: {total_tiles:,}[/bold]")


@app.command()
def status(
    ctx: typer.Context,
) -> None:
    """Show capture status per zone and variant.

    Reads the capture state file and displays a table showing
    which zones have been captured, their status, and variants.
    """
    from erenshor.application.capture.state import CaptureState
    from erenshor.application.capture.zone_config import CONFIG_RELATIVE_PATH, load_zone_config

    cli_ctx: CLIContext = ctx.obj
    maps_source_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    config = load_zone_config(maps_source_dir / CONFIG_RELATIVE_PATH)
    state = CaptureState.load(cli_ctx.repo_root)

    table = Table(title="Capture Status")
    table.add_column("Zone", style="cyan")
    table.add_column("Clear", justify="center")
    table.add_column("Open", justify="center")

    for zone_key in sorted(config.keys()):
        clear_state = state.get_variant_state(zone_key, "clear")
        open_state = state.get_variant_state(zone_key, "open")

        clear_status = clear_state.get("status", "not captured") if clear_state else "not captured"
        open_status = open_state.get("status", "not captured") if open_state else "not captured"

        table.add_row(zone_key, _format_status(clear_status), _format_status(open_status))

    console.print()
    console.print(table)
    console.print()
    console.print(f"[dim]Total zones: {len(config)}[/dim]")


def _format_status(status: str) -> str:
    """Format a capture status string with Rich markup."""
    styles = {
        "ok": "[green]ok[/green]",
        "same_as_clear": "[green]same_as_clear[/green]",
        "error": "[red]error[/red]",
        "capturing": "[yellow]capturing[/yellow]",
        "not captured": "[dim]not captured[/dim]",
    }
    return styles.get(status, f"[yellow]{status}[/yellow]")


@app.command()
def budget(
    ctx: typer.Context,
) -> None:
    """Estimate tile count for all zones.

    Reads zone configuration and calculates the expected number
    of tiles per zone based on resolution and zoom settings.
    Useful for estimating storage and build time.
    """

    from erenshor.application.capture.budget import estimate_tile_count
    from erenshor.application.capture.zone_config import CONFIG_RELATIVE_PATH, load_zone_config

    cli_ctx: CLIContext = ctx.obj
    maps_source_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    config = load_zone_config(maps_source_dir / CONFIG_RELATIVE_PATH)
    estimates = estimate_tile_count(config)

    table = Table(title="Tile Budget Estimate")
    table.add_column("Zone", style="cyan")
    table.add_column("Max Zoom", justify="right")
    table.add_column("Base Tiles", justify="right")
    table.add_column("Est. Tiles", justify="right")

    total_tiles = 0
    for zone_key in sorted(config.keys()):
        est = estimates.get(zone_key)
        if not est:
            continue
        zone_cfg = config[zone_key]
        tiles = est.get("tiles", 0)
        total_tiles += tiles
        table.add_row(
            zone_key,
            str(zone_cfg.get("maxZoom", "?")),
            f"{zone_cfg['baseTilesX']}x{zone_cfg['baseTilesY']}",
            str(tiles),
        )

    console.print()
    console.print(table)
    console.print()
    console.print(f"[bold]Total estimated tiles: {total_tiles:,}[/bold]")

    # Cloudflare limit warning
    if total_tiles > 18000:
        console.print("[yellow]Warning: approaching Cloudflare 20k file limit![/yellow]")
