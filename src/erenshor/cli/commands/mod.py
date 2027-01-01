"""Mod commands for companion mod development.

This module provides commands for companion mods:
- Making the names-only references that the mods compile against
- Building mods with dotnet
- Deploying to a loader's plugins folder
- Packaging a release and fetching released files for the website
- Launching the game
"""

from __future__ import annotations

import subprocess
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import typer
from rich.console import Console
from rich.panel import Panel

from erenshor.application.mods import downloads as mod_downloads
from erenshor.application.mods import local_workflow
from erenshor.application.mods import package as mod_package
from erenshor.application.mods.artifacts import format_artifact_issues
from erenshor.application.mods.catalog import LoaderName, lookup_mod
from erenshor.application.process_session import read_process_identity
from erenshor.cli.preconditions import require_preconditions
from erenshor.cli.preconditions.checks.capture import capture_copy
from erenshor.cli.preconditions.checks.inputs import game_installation, program_available, required_path
from erenshor.cli.preconditions.checks.mod import (
    dev_tools_configured,
    launch_installation,
    mod_references,
    mod_setup_source,
)
from erenshor.infrastructure.steam.installation import GameInstallationError

if TYPE_CHECKING:
    from ..context import CLIContext


BuildLoader = Literal["default", "bepinex", "lunaris", "all"]
DeployLoader = Literal["default", "bepinex", "lunaris"]

app = typer.Typer(
    name="mod",
    help="Build and deploy companion mods",
    no_args_is_help=True,
)

console = Console()


def _require_game_path(cli_ctx: CLIContext) -> Path:
    """Return the selected variant's game installation or exit with the reason."""
    try:
        return local_workflow.get_game_path(cli_ctx)
    except GameInstallationError as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc


@app.command()
@require_preconditions(program_available("dotnet"), mod_setup_source)
def setup(ctx: typer.Context) -> None:
    """Make the committed names-only references from the selected installation.

    Run this after a game update and commit src/mods/references.
    """
    cli_ctx: CLIContext = ctx.obj
    console.print()
    console.print(Panel.fit("[bold cyan]Mod Setup[/bold cyan]", border_style="cyan"))
    console.print()
    try:
        result = local_workflow.setup_mods(cli_ctx, runner=subprocess.run)
    except (OSError, RuntimeError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print(f"[dim]Source: {result.game_path}[/dim]")
    console.print(f"[dim]Steam build: {result.build_id}[/dim]")
    console.print(f"[green]References written to {result.references}[/green]")
    console.print()


@app.command(name="dev-setup")
@require_preconditions(dev_tools_configured)
def dev_setup(ctx: typer.Context) -> None:
    """Install development tools for mod hot reload and config editing.

    Downloads and installs:
    - ScriptEngine: press F6 in game to reload mods from BepInEx/scripts/
    - ConfigurationManager: press F1 in game to edit mod config values

    Also creates the BepInEx/scripts/ directory for hot reload.

    Safe to run multiple times (idempotent). Requires BepInEx installed.
    """
    cli_ctx: CLIContext = ctx.obj

    console.print()
    console.print(Panel.fit("[bold cyan]Mod Dev Setup[/bold cyan]", border_style="cyan"))
    console.print()

    game_path = local_workflow.get_game_path(cli_ctx)

    plugins_dir = local_workflow.bepinex_plugins_dir(game_path)
    plugins_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir = local_workflow.bepinex_scripts_dir(game_path)
    scripts_dir.mkdir(parents=True, exist_ok=True)

    import tempfile

    dev_tools = cli_ctx.config.global_.bepinex_dev_tools
    assert dev_tools is not None

    tools = [
        ("ScriptEngine", dev_tools.script_engine_url, "ScriptEngine.dll"),
        ("ConfigurationManager", dev_tools.config_manager_url, "ConfigurationManager.dll"),
    ]

    for name, url, check_dll in tools:
        # Check if already installed
        if (plugins_dir / check_dll).exists():
            console.print(f"  [dim]\u2713 {name} already installed[/dim]")
            continue

        console.print(f"  Downloading {name}...")
        try:
            req = Request(url, headers={"User-Agent": "erenshor-cli"})
            with urlopen(req, timeout=30) as resp:
                zip_data = resp.read()
        except (HTTPError, URLError, TimeoutError) as e:
            console.print(f"  [red]Failed to download {name}: {e}. Dev setup is incomplete.[/red]")
            raise typer.Exit(1) from e

        # Extract DLL(s) from zip into plugins/
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / f"{name}.zip"
            zip_path.write_bytes(zip_data)
            with zipfile.ZipFile(zip_path) as zf:
                for entry in zf.namelist():
                    if entry.endswith(".dll"):
                        dll_filename = Path(entry).name
                        target = plugins_dir / dll_filename
                        target.write_bytes(zf.read(entry))
                        console.print(f"  [green]\u2713[/green] {dll_filename}")
        if not (plugins_dir / check_dll).exists():
            console.print(f"  [red]{name} archive did not contain {check_dll}. Dev setup is incomplete.[/red]")
            raise typer.Exit(1)

    console.print()
    console.print("[green]Dev setup complete![/green]")
    console.print()
    console.print("[bold]Development workflow:[/bold]")
    console.print("  1. [cyan]erenshor mod build --mod <id>[/cyan]")
    console.print("  2. [cyan]erenshor mod deploy --mod <id> --scripts[/cyan]")
    console.print("  3. Press [bold]F6[/bold] in game to hot reload")
    console.print("  4. Press [bold]F1[/bold] in game to edit config values")
    console.print()


@app.command()
@require_preconditions(program_available("dotnet"), mod_references)
def build(
    ctx: typer.Context,
    mod: str | None = typer.Option(None, "--mod", help="Build specific mod (or all if not specified)"),
    loader: Annotated[
        BuildLoader,
        typer.Option("--loader", help="Build target: default, bepinex, lunaris, or all"),
    ] = "default",
) -> None:
    """Build companion mods for one loader target or all loader targets."""
    cli_ctx: CLIContext = ctx.obj
    console.print()
    console.print(Panel.fit("[bold cyan]Mod Build[/bold cyan]", border_style="cyan"))
    console.print()
    try:
        result = local_workflow.build_mods(cli_ctx, mod, loader=loader, runner=subprocess.run)
    except (OSError, RuntimeError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    if result.failed:
        console.print(f"[red]Build failed for: {', '.join(result.failed)}[/red]")
        raise typer.Exit(1)
    if result.artifact_issues:
        console.print("[red]Artifact verification failed:[/red]")
        for diagnostic in format_artifact_issues(result.artifact_issues).splitlines():
            console.print(f"  ✗ {diagnostic}", style="red", markup=False)
        raise typer.Exit(1)
    console.print("[green]Build complete![/green]")
    console.print()


@app.command()
def status(ctx: typer.Context) -> None:
    """Show native loader availability and the active loader for one variant."""
    cli_ctx: CLIContext = ctx.obj
    game_path = _require_game_path(cli_ctx)
    console.print()
    console.print(Panel.fit("[bold cyan]Mod Loader Status[/bold cyan]", border_style="cyan"))
    console.print(f"[dim]Variant: {cli_ctx.variant}[/dim]")
    console.print(f"[dim]Install: {game_path}[/dim]")
    console.print()
    try:
        active, loaders = local_workflow.loader_status(game_path)
        active_label = active or "none"
        style = "green" if active in {"bepinex", "lunaris"} else "yellow"
        console.print(f"Active loader: [{style}]{active_label}[/{style}]")
        for loader_name, source in loaders:
            availability = f"available ({source.name})" if source is not None else "not installed"
            console.print(f"  {loader_name}: {availability}")
    except (OSError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print()


@app.command()
@require_preconditions(game_installation)
def activate(
    ctx: typer.Context,
    loader: Annotated[LoaderName, typer.Option("--loader", help="Native loader to activate")],
) -> None:
    """Activate BepInEx or Lunaris for the selected game variant."""
    cli_ctx: CLIContext = ctx.obj
    game_path = local_workflow.get_game_path(cli_ctx)
    console.print()
    console.print(Panel.fit("[bold cyan]Activate Mod Loader[/bold cyan]", border_style="cyan"))
    console.print(f"[dim]Variant: {cli_ctx.variant}[/dim]")
    console.print(f"[dim]Install: {game_path}[/dim]")
    console.print()
    try:
        changed = local_workflow.activate_loader(game_path, loader)
        if changed:
            console.print(f"[green]Activated {loader}.[/green] Restart the game before testing.")
        else:
            console.print(f"[dim]{loader} is already active.[/dim]")
        active, loaders = local_workflow.loader_status(game_path)
        active_label = active or "none"
        style = "green" if active in {"bepinex", "lunaris"} else "yellow"
        console.print(f"Active loader: [{style}]{active_label}[/{style}]")
        for loader_name, source in loaders:
            availability = f"available ({source.name})" if source is not None else "not installed"
            console.print(f"  {loader_name}: {availability}")
    except (OSError, ValueError, RuntimeError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print()


@app.command()
@require_preconditions(game_installation, program_available("dotnet"), mod_references)
def deploy(
    ctx: typer.Context,
    mod: str | None = typer.Option(None, "--mod", help="Deploy specific mod (or all if not specified)"),
    loader: Annotated[
        DeployLoader,
        typer.Option("--loader", help="Deploy target: default, bepinex, or lunaris"),
    ] = "default",
    scripts: bool = typer.Option(False, "--scripts", help="Deploy to BepInEx/scripts/ for hot reload (BepInEx only)"),
) -> None:
    """Build and deploy mods to an explicit loader directory."""
    cli_ctx: CLIContext = ctx.obj
    game_path = local_workflow.get_game_path(cli_ctx)
    console.print()
    console.print(Panel.fit("[bold cyan]Mod Deploy[/bold cyan]", border_style="cyan"))
    console.print(f"[dim]Variant: {cli_ctx.variant}[/dim]")
    console.print()
    try:
        selection = local_workflow.plan_deploy(mod, loader, game_path, scripts=scripts)
    except (OSError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print("[bold]Building mods...[/bold]")
    try:
        build_result = local_workflow.build_mods(
            cli_ctx, mod, loader=loader, packaged=not scripts, runner=subprocess.run
        )
    except (OSError, RuntimeError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    if build_result.failed:
        console.print(f"[red]Build failed for: {', '.join(build_result.failed)}[/red]")
        raise typer.Exit(1)
    if build_result.artifact_issues:
        console.print("[red]Artifact verification failed:[/red]")
        for diagnostic in format_artifact_issues(build_result.artifact_issues).splitlines():
            console.print(f"  ✗ {diagnostic}", style="red", markup=False)
        raise typer.Exit(1)
    try:
        plan = local_workflow.prepare_deploy(cli_ctx, selection)
    except (OSError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print()
    console.print("[bold]Deploying...[/bold]")
    console.print(f"[dim]Install: {game_path}[/dim]")
    console.print()
    try:
        for mod_id, selected_loader in plan.targets:
            definition = lookup_mod(mod_id)
            _target_dir, deploy_label, _copy_pdb = local_workflow.deploy_target_dir(
                selected_loader, game_path, scripts=scripts
            )
            console.print(f"[bold]{definition.display_name} ({selected_loader}) → {deploy_label}[/bold]")
        result = local_workflow.deploy_mods(plan)
    except (OSError, ValueError, RuntimeError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    for file in result.copied:
        size_kb = file.source.stat().st_size / 1024
        console.print(f"  [green]✓[/green] {file.target.relative_to(game_path)} ({size_kb:.1f} KB)")
    for path in result.removed_conflicts:
        console.print(f"  [dim]removed stale {path.name} from {path.parent}[/dim]")
    action = "Activated" if result.loader_changed else "Already active"
    console.print()
    console.print(f"[green]{action}: {plan.target_loader}[/green]")
    console.print("[green]Deploy complete![/green]")
    console.print("[dim]Restart the game before testing a newly selected loader.[/dim]")
    console.print()


@app.command()
@require_preconditions(program_available("dotnet"))
def package(
    ctx: typer.Context,
    tag: Annotated[str, typer.Argument(help="Release tag, such as adventure-guide-v2027.104.0")],
    output: Annotated[Path, typer.Option("--output", help="Directory for the release files")],
) -> None:
    """Build the BepInEx package, Lunaris DLL and notes of one release."""
    cli_ctx: CLIContext = ctx.obj
    try:
        paths = mod_package.package_release(cli_ctx, tag, output, runner=subprocess.run)
    except (OSError, RuntimeError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    for path in paths:
        console.print(f"[green]✓[/green] {path} ({path.stat().st_size / 1024:.1f} KB)")


@app.command()
@require_preconditions(required_path("maps_source_dir", kind="directory"))
def downloads(ctx: typer.Context) -> None:
    """Record and download the newest released mod files for the website."""
    cli_ctx: CLIContext = ctx.obj
    maps_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    try:
        recorded = mod_downloads.update_downloads(maps_dir)
    except (OSError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    for mod_id, entry in recorded.items():
        console.print(f"[green]✓[/green] {mod_id} {entry['version']} ({entry['released']})")


@app.command()
@require_preconditions(capture_copy, required_path("maps_source_dir", kind="directory"))
def pictures(
    ctx: typer.Context,
    mod: Annotated[str, typer.Option("--mod", help="Mod with a pictures.toml, such as adventure-guide")],
) -> None:
    """Take the pictures of a mod's pages in the capture copy of the game.

    Performs src/mods/<mod>/pictures.toml with the release that the website
    offers, then removes the mod from the copy. Writes the finished files to
    images/mod-pictures/<mod>/ of the variant. Copy them to the pages after a
    review. With the root --dry-run option, lists the files and writes nothing.

    Examples:
        erenshor mod pictures --mod adventure-guide
    """
    import json
    import shutil

    from erenshor.application.capture.article_pictures import PictureError, capture_recipe
    from erenshor.application.capture.isolated_game import busy_ports, mod_installed, ready
    from erenshor.application.capture.mod_pictures import load_mod_recipe, write_outputs
    from erenshor.cli.commands.capture import running_game

    cli_ctx: CLIContext = ctx.obj
    variant = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant.maps.resolved_source_dir(cli_ctx.repo_root)
    try:
        definition = lookup_mod(mod)
        recipe = load_mod_recipe(cli_ctx.repo_root / definition.directory / "pictures.toml")
        if cli_ctx.dry_run:
            console.print(f"[yellow]Dry run: would make {', '.join(o['file'] for o in recipe.outputs)}.[/yellow]")
            return
        if busy_ports():
            raise RuntimeError("Another game runs with the capture ports. Close it first.")
        mod_downloads.ensure_downloads(maps_dir)
        released = json.loads((maps_dir / mod_downloads.METADATA_PATH).read_text(encoding="utf-8"))[definition.mod_id]
        package = maps_dir / mod_downloads.FILES_PATH / released["bepinex"]["file"]
        game = ready(local_workflow.get_game_installation(cli_ctx), cli_ctx.variant)
        output = variant.resolved_images_output(cli_ctx.repo_root) / "mod-pictures" / definition.mod_id
        shutil.rmtree(output, ignore_errors=True)
        with mod_installed(game, package, recipe.config), running_game(cli_ctx):
            capture_recipe(recipe.recipe, output / "pictures", lambda file: console.print(f"  {file}"))
        written = write_outputs(recipe, output / "pictures", output)
    except (PictureError, OSError, RuntimeError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print(f"[green]✓[/green] {definition.display_name} {released['version']}: {len(written)} files in {output}")


@app.command()
@require_preconditions(launch_installation)
def launch(
    ctx: typer.Context,
    recover: Annotated[
        bool,
        typer.Option(
            "--recover",
            help="Inspect the recorded session identity and stop only an exact match.",
        ),
    ] = False,
    inspect_pid: Annotated[
        int | None,
        typer.Option(
            "--inspect-pid",
            min=1,
            help="Report one explicit process identity without signaling it.",
        ),
    ] = None,
) -> None:
    """Launch the selected game, recover its session, or inspect one PID.

    With a native loader active, the game starts without an audio driver, so it stays silent.
    """
    cli_ctx: CLIContext = ctx.obj
    if recover and inspect_pid is not None:
        console.print("[red]Error: --recover and --inspect-pid are mutually exclusive.[/red]")
        raise typer.Exit(2)
    if inspect_pid is not None:
        identity = read_process_identity(inspect_pid)
        if identity is None:
            console.print(f"No live process was found for PID {inspect_pid}.")
        else:
            console.print(f"PID: {identity.pid}")
            console.print(f"Process group: {identity.process_group}")
            console.print(f"Started: {identity.started_at}")
            console.print(f"Command: {identity.command}")
            console.print("No signal was sent. This process has no repository ownership record.")
        return
    if recover:
        try:
            stopped = local_workflow.recover_game_session(cli_ctx)
        except (OSError, RuntimeError, ValueError) as exc:
            console.print(f"[red]Error: {exc}[/red]")
            raise typer.Exit(1) from exc
        if stopped:
            console.print("[green]Stopped the recorded game session.[/green]")
        else:
            console.print("No live recorded game session was found.")
        return

    console.print()
    console.print(Panel.fit("[bold cyan]Launch Game[/bold cyan]", border_style="cyan"))
    console.print()
    try:
        plan = local_workflow.plan_launch(cli_ctx)
        console.print(f"[dim]Launching in CrossOver bottle: {plan.crossover_bottle}[/dim]")
        console.print(f"[dim]Target: {plan.command[-1]}[/dim]")
        console.print()
        local_workflow.launch_game(cli_ctx)
    except (OSError, RuntimeError, ValueError) as exc:
        console.print(f"[red]Error: {exc}[/red]")
        raise typer.Exit(1) from exc
