"""Maps commands for interactive map website.

This module provides commands for building and deploying the interactive maps:
- Building the maps website from game data
- Deploying maps to hosting platform
- Validating map data and assets
"""

from __future__ import annotations

import os
import shutil
import signal
import sqlite3
import subprocess
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer
from loguru import logger
from rich.console import Console
from rich.panel import Panel

from erenshor.application.maps import build_info, github_deploy, publication, published_data
from erenshor.application.maps.catalog_images import build_character_portraits, build_item_icons
from erenshor.application.mods.downloads import ensure_downloads
from erenshor.cli.preconditions import require_preconditions
from erenshor.cli.preconditions.checks.database import database_exists, database_has_items, database_valid
from erenshor.cli.preconditions.checks.inputs import program_available, required_path
from erenshor.cli.preconditions.checks.maps import (
    build_exists,
    build_matches_inputs,
    cloudflare_auth_configured,
    no_static_database_files,
)

if TYPE_CHECKING:
    from ..context import CLIContext

app = typer.Typer(
    name="maps",
    help="Build and deploy the interactive maps website",
    no_args_is_help=True,
)

console = Console()

CHECK_COMMANDS: tuple[tuple[str, ...], ...] = (
    ("pnpm", "run", "lint"),
    ("pnpm", "run", "check"),
    ("pnpm", "run", "test"),
)
BROWSER_SMOKE_COMMAND = ("pnpm", "run", "test:e2e")
# The site build, its prebuild scripts, and the dev server read the clean
# database from this variable. Nothing links the database into the source tree.
MAPS_DATABASE_PATH_ENV = "ERENSHOR_MAPS_DATABASE_PATH"

# The two hostnames are two Cloudflare services deployed from one build. The
# canonical service owns erenshor.compendiums.org, the legacy service keeps
# erenshor-maps.wowmuch1.workers.dev for shipped companion overlays.
DEPLOY_CONFIGS: dict[str, str] = {
    "site": "wrangler.jsonc",
    "legacy": "wrangler.legacy.jsonc",
}
# Order matters. Only a config that declares a route moves a Custom Domain, so
# the canonical deploy is the single point where hostname ownership changes.
# Deploying it first means a failure leaves the previous owner untouched.
DEPLOY_ORDER: tuple[str, ...] = ("site", "legacy")


class DeployTarget(StrEnum):
    """Which Worker service(s) `maps deploy` should publish."""

    ALL = "all"
    SITE = "site"
    LEGACY = "legacy"


def _deploy_command(target: str, *, dry_run: bool) -> list[str]:
    """Build the wrangler invocation for one service."""
    command = ["pnpm", "exec", "wrangler", "deploy", "--config", DEPLOY_CONFIGS[target]]
    if dry_run:
        command.append("--dry-run")
    return command


def _run(cmd: list[str], cwd: Path, *, env: dict[str, str] | None = None) -> None:
    """Run a command step, streaming output and failing with the child exit code."""
    if shutil.which(cmd[0]) is None:
        console.print(f"[red]Error: {cmd[0]} not found on PATH. The Nix development shell provides it.[/red]")
        raise typer.Exit(1)
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")
    result = subprocess.run(cmd, cwd=cwd, env=env, check=False)
    if result.returncode != 0:
        console.print(f"[red]Step failed ({' '.join(cmd[:2])}…): exit {result.returncode}[/red]")
        raise typer.Exit(result.returncode)


def _get_database_path(cli_ctx: CLIContext) -> Path:
    """Get the variant database path."""
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    return variant_config.resolved_database(cli_ctx.repo_root)


def _build_catalog_images(cli_ctx: CLIContext, maps_dir: Path, db_path: Path) -> None:
    """Build item icons and character portraits from the variant's image catalog."""
    images_dir = cli_ctx.config.variants[cli_ctx.variant].resolved_images_output(cli_ctx.repo_root)
    try:
        result = build_item_icons(db_path, images_dir, maps_dir / "static" / "items")
        portraits = build_character_portraits(db_path, images_dir, maps_dir / "static" / "characters")
    except FileNotFoundError as error:
        console.print(f"[red]Error: {error}. Rebuild the database with `erenshor extract build`.[/red]")
        raise typer.Exit(1) from error
    logger.info(f"Item icons: {result.written} built, {result.kept} kept, {result.removed} removed")
    logger.info(f"Character portraits: {portraits.written} built, {portraits.kept} kept, {portraits.removed} removed")


@app.command()
@require_preconditions(
    database_exists,
    database_valid,
    database_has_items,
    no_static_database_files,
    program_available("pnpm"),
    required_path("maps_source_dir", kind="directory"),
    required_path("maps_source_dir", "node_modules", kind="directory"),
)
def dev(
    ctx: typer.Context,
    port: int = typer.Option(
        5173,
        "--port",
        help="Port for development server",
    ),
) -> None:
    """Start the development server on the selected variant database.

    Launches the Vite development server for the interactive maps website
    after building the catalog-backed icons and portraits. Server loads read the
    database at request time, so a rebuilt database shows after a page reload.
    Includes hot module reloading.
    """
    cli_ctx: CLIContext = ctx.obj

    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant_config.maps.resolved_source_dir(cli_ctx.repo_root)
    db_path = _get_database_path(cli_ctx)
    _build_catalog_images(cli_ctx, maps_dir, db_path)

    process: subprocess.Popen[bytes] | None = None
    previous_handlers: dict[signal.Signals, Any] = {}
    shutdown_requested = False
    try:
        console.print()
        console.print(
            Panel.fit(
                f"[bold cyan]Starting Maps Development Server[/bold cyan]\n"
                f"Variant: {cli_ctx.variant}\n"
                f"Port: {port}\n"
                f"Database: {db_path}",
                border_style="cyan",
            )
        )
        console.print()
        console.print("[dim]Press Ctrl+C to stop the server[/dim]")
        console.print()

        process = subprocess.Popen(
            ["pnpm", "exec", "vite", "dev", "--port", str(port)],
            cwd=maps_dir,
            env={**os.environ, MAPS_DATABASE_PATH_ENV: str(db_path)},
            start_new_session=True,
        )

        def request_shutdown(_signum: int, _frame: object) -> None:
            nonlocal shutdown_requested
            shutdown_requested = True
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)

        for handled_signal in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[handled_signal] = signal.signal(handled_signal, request_shutdown)
        return_code = process.wait()
        if shutdown_requested:
            console.print("\n[yellow]Shutting down...[/yellow]")
        elif return_code != 0:
            raise RuntimeError(f"Dev server exited with code {return_code}")
    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down...[/yellow]")
    except (OSError, RuntimeError) as exc:
        console.print(f"[red]Error running dev server: {exc}[/red]")
        raise typer.Exit(1) from exc
    finally:
        for handled_signal, previous_handler in previous_handlers.items():
            signal.signal(handled_signal, previous_handler)
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()


@app.command()
@require_preconditions(
    build_exists,
    build_matches_inputs,
    program_available("pnpm"),
    required_path("maps_source_dir", kind="directory"),
    required_path("maps_source_dir", "node_modules", kind="directory"),
)
def preview(
    ctx: typer.Context,
    port: int = typer.Option(
        4173,
        "--port",
        help="Port for preview server",
    ),
) -> None:
    """Preview built site.

    Serves the production build locally for testing before deployment.
    """
    cli_ctx: CLIContext = ctx.obj

    # Get paths
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant_config.maps.resolved_source_dir(cli_ctx.repo_root)
    build_dir = variant_config.maps.resolved_build_dir(cli_ctx.repo_root)

    # Show info panel
    console.print()
    console.print(
        Panel.fit(
            f"[bold cyan]Starting Maps Preview Server[/bold cyan]\n"
            f"Variant: {cli_ctx.variant}\n"
            f"Port: {port}\n"
            f"Build: {build_dir}",
            border_style="cyan",
        )
    )
    console.print()
    console.print(f"[dim]Preview URL: http://localhost:{port}[/dim]")
    console.print("[dim]Press Ctrl+C to stop the server[/dim]")
    console.print()

    # Run preview server
    try:
        result = subprocess.run(
            ["pnpm", "exec", "vite", "preview", "--port", str(port)],
            cwd=maps_dir,
            check=False,
        )

        if result.returncode != 0:
            console.print(f"[red]Preview server exited with code {result.returncode}[/red]")
            raise typer.Exit(result.returncode)

    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down...[/yellow]")
        raise typer.Exit(0) from None
    except Exception as e:
        console.print(f"[red]Error running preview server: {e}[/red]")
        raise typer.Exit(1) from e


def _run_checks(maps_dir: Path) -> None:
    """Run the deterministic frontend verification commands once."""
    for command in CHECK_COMMANDS:
        _run(list(command), maps_dir)


@app.command()
@require_preconditions(
    program_available("pnpm"),
    required_path("maps_source_dir", kind="directory"),
    required_path("maps_source_dir", "node_modules", kind="directory"),
)
def check(ctx: typer.Context) -> None:
    """Run lint, Svelte diagnostics, and fixture-backed Vitest tests."""
    cli_ctx: CLIContext = ctx.obj

    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant_config.maps.resolved_source_dir(cli_ctx.repo_root)

    _run_checks(maps_dir)


@app.command()
@require_preconditions(
    database_exists,
    database_valid,
    database_has_items,
    no_static_database_files,
    program_available("pnpm"),
    program_available("node"),
    required_path("maps_source_dir", kind="directory"),
    required_path("maps_source_dir", "node_modules", kind="directory"),
)
def build(
    ctx: typer.Context,
    skip_checks: Annotated[
        bool,
        typer.Option(
            "--skip-checks",
            help="Skip checks already completed by the verification DAG.",
            hidden=True,
        ),
    ] = False,
    finished_pictures: Annotated[
        bool,
        typer.Option(
            "--finished-pictures",
            help="Use the icons and portraits that `maps install-data` put here, without the image catalog.",
        ),
    ] = False,
) -> None:
    """Build the production site from the selected variant database.

    The prebuild scripts and the Vite build read the database path from
    ERENSHOR_MAPS_DATABASE_PATH. Writes the build sidecar that deploy uses to
    reject a stale build.
    """
    cli_ctx: CLIContext = ctx.obj

    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant_config.maps.resolved_source_dir(cli_ctx.repo_root)
    build_dir = variant_config.maps.resolved_build_dir(cli_ctx.repo_root)
    db_path = _get_database_path(cli_ctx)
    site_env = {
        **os.environ,
        MAPS_DATABASE_PATH_ENV: str(db_path),
        "ERENSHOR_MAPS_BUILD_DIR": str(build_dir),
    }

    try:
        build_info.validate_tile_files(maps_dir)
    except build_info.TileInputError as error:
        console.print(f"[red]Error: {error}[/red]")
        raise typer.Exit(1) from error

    _run(["node", "scripts/generate-tiles-manifest.js"], maps_dir)
    try:
        build_info.validate_tile_inputs(maps_dir)
    except build_info.TileInputError as error:
        console.print(f"[red]Error: {error}[/red]")
        raise typer.Exit(1) from error

    # Show info panel
    console.print()
    console.print(
        Panel.fit(
            f"[bold cyan]Building Maps Site[/bold cyan]\n"
            f"Variant: {cli_ctx.variant}\n"
            f"Database: {db_path}\n"
            f"Output: {build_dir}",
            border_style="cyan",
        )
    )
    console.print()

    try:
        ensure_downloads(maps_dir)

        if not skip_checks:
            logger.info("Running maps verification")
            _run_checks(maps_dir)

        logger.info("Running maps prebuild steps")
        _run(["node", "scripts/generate-og-image.mjs"], maps_dir)
        if not finished_pictures:
            _build_catalog_images(cli_ctx, maps_dir, db_path)

        logger.info("Running Vite build")
        _run(["pnpm", "exec", "vite", "build"], maps_dir, env=site_env)
        build_info.require_files_within_limit(build_dir)
        hashes = build_info.compute_input_hashes(maps_source_dir=maps_dir, database_path=db_path)
        build_info.write_build_info(build_dir, hashes)
        console.print()
        console.print("[green]Build completed successfully![/green]")
        console.print(f"[dim]Output: {build_dir}[/dim]")
        console.print()
        console.print("Next steps:")
        console.print(f"  erenshor -V {cli_ctx.variant} maps preview  # Preview locally")
        console.print("  erenshor maps release-data, commit, push, erenshor maps deploy   # Publish")
        console.print()

    except KeyboardInterrupt:
        console.print("\n[yellow]Build interrupted[/yellow]")
        raise typer.Exit(1) from None
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[red]Error during build: {e}[/red]")
        raise typer.Exit(1) from e


def _fail(error: Exception) -> typer.Exit:
    console.print(f"[red]Error: {error}[/red]")
    return typer.Exit(1)


@app.command()
@require_preconditions(program_available("gh"), required_path("maps_source_dir", kind="directory"))
def deploy(ctx: typer.Context) -> None:
    """Let GitHub build and upload the newest commit of main, then check the live site.

    The data comes from the releases that published-data.json names. Both
    Worker services are uploaded, the canonical one first.
    """
    cli_ctx: CLIContext = ctx.obj
    maps = cli_ctx.config.variants[cli_ctx.variant].maps
    if cli_ctx.variant != published_data.PUBLIC_VARIANT:
        raise _fail(ValueError(f"Only the variant {published_data.PUBLIC_VARIANT} is published"))
    try:
        commit = github_deploy.releasable_commit(cli_ctx.repo_root)
        database = _get_database_path(cli_ctx)
        if database.exists():
            published_data.assert_recorded(maps.resolved_source_dir(cli_ctx.repo_root), database)
        if cli_ctx.dry_run:
            console.print(f"[yellow]DRY RUN: Would deploy {commit}[/yellow]")
            return
        address, hashes = github_deploy.run_workflow(cli_ctx.repo_root, commit)
        problems = github_deploy.check_live(maps.base_url, hashes)
        # Every request to the legacy host runs its Worker, and a day has a limit of those. Its pages show enough.
        pages = {file: checksum for file, checksum in hashes.items() if file in {"index.html", "map.html"}}
        problems += github_deploy.check_live(maps.legacy_base_url, pages)
    except (ValueError, subprocess.CalledProcessError) as error:
        raise _fail(error) from error
    if problems:
        shown = "\n".join(problems[:40])
        raise _fail(
            ValueError(f"{len(problems)} files are wrong:\n{shown}\nThe summary of {address} has the way back.")
        )
    console.print(f"[green]All {len(hashes)} files of {maps.base_url} match the build.[/green]")


@app.command("release-data")
@require_preconditions(
    build_exists,
    build_matches_inputs,
    program_available("gh"),
    required_path("maps_source_dir", kind="directory"),
)
def release_data(ctx: typer.Context) -> None:
    """Upload the data of the current build as a public GitHub release."""
    cli_ctx: CLIContext = ctx.obj
    maps_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    database = _get_database_path(cli_ctx)
    with sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True) as connection:
        (build_id,) = connection.execute("SELECT game_build_id FROM code_facts_meta").fetchone()
    if cli_ctx.dry_run:
        console.print(f"[yellow]DRY RUN: Would release the map data of build {build_id}[/yellow]")
        return
    try:
        changed = published_data.release(maps_dir, database, cli_ctx.variant, str(build_id))
    except (ValueError, subprocess.CalledProcessError) as error:
        raise _fail(error) from error
    if changed:
        console.print(f"[green]Uploaded {', '.join(changed)}. Commit {maps_dir / published_data.RECORD_NAME}.[/green]")
    else:
        console.print("This data is already in a release.")


@app.command("install-data")
@require_preconditions(required_path("maps_source_dir", kind="directory"))
def install_data(ctx: typer.Context) -> None:
    """Download the data of this commit into a checkout without the game."""
    cli_ctx: CLIContext = ctx.obj
    maps_dir = cli_ctx.config.variants[cli_ctx.variant].maps.resolved_source_dir(cli_ctx.repo_root)
    if cli_ctx.variant != published_data.PUBLIC_VARIANT:
        raise _fail(ValueError(f"Only the variant {published_data.PUBLIC_VARIANT} has public data"))
    try:
        published_data.install(maps_dir, _get_database_path(cli_ctx))
    except (OSError, ValueError) as error:
        raise _fail(error) from error
    console.print("[green]Installed. Build with `erenshor maps build --finished-pictures`.[/green]")


@app.command(hidden=True)
@require_preconditions(build_exists, build_matches_inputs, program_available("pnpm"))
def pack(ctx: typer.Context, output: Path) -> None:
    """Pack the build for the deploy workflow."""
    cli_ctx: CLIContext = ctx.obj
    maps = cli_ctx.config.variants[cli_ctx.variant].maps
    github_deploy.pack(
        maps.resolved_source_dir(cli_ctx.repo_root), maps.resolved_build_dir(cli_ctx.repo_root), output.resolve()
    )


@app.command("deploy-direct")
@require_preconditions(
    build_exists,
    build_matches_inputs,
    cloudflare_auth_configured,
    program_available("pnpm"),
    required_path("maps_source_dir", kind="directory"),
    required_path("maps_source_dir", "node_modules", kind="directory"),
)
def deploy_direct(
    ctx: typer.Context,
    target: Annotated[
        DeployTarget,
        typer.Option(
            "--target",
            help="Which Worker service to publish: the canonical site, the legacy compatibility host, or both.",
        ),
    ] = DeployTarget.ALL,
) -> None:
    """Deploy the build of this computer, for a day on which GitHub doesn't work.

    Deploys the built site to Cloudflare using wrangler. Requires valid
    Cloudflare credentials. Build must exist before deploying.

    The selected variant's canonical and legacy origins must match the
    Wrangler configurations and the account's live hostname associations.
    With the default target both services are deployed, canonical first.
    """
    cli_ctx: CLIContext = ctx.obj

    # Get paths
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant_config.maps.resolved_source_dir(cli_ctx.repo_root)
    build_dir = variant_config.maps.resolved_build_dir(cli_ctx.repo_root)

    targets = DEPLOY_ORDER if target is DeployTarget.ALL else (target.value,)
    try:
        destinations = {
            name: publication.destination(cli_ctx, "canonical" if name == "site" else "legacy") for name in targets
        }
    except Exception as error:
        console.print(f"[red]Map destination check failed: {error}[/red]")
        raise typer.Exit(1) from error

    # Show info panel
    console.print()
    console.print(
        Panel.fit(
            f"[bold cyan]Deploying to Cloudflare[/bold cyan]\n"
            f"Variant: {cli_ctx.variant}\n"
            f"Build: {build_dir}\n"
            f"Services: {', '.join(DEPLOY_CONFIGS[name] for name in targets)}",
            border_style="cyan",
        )
    )
    console.print()

    if cli_ctx.dry_run:
        console.print("[yellow]DRY RUN: Would deploy with:[/yellow]")
        for name in targets:
            console.print(f"  {' '.join(_deploy_command(name, dry_run=False))}  (in {maps_dir})")
        console.print()
        return

    # Run deployment
    for position, name in enumerate(targets):
        try:
            if publication.destination(cli_ctx, "canonical" if name == "site" else "legacy") != destinations[name]:
                raise ValueError("Map destination/account changed before deployment")
            logger.info(f"Deploying {DEPLOY_CONFIGS[name]} to Cloudflare via wrangler")
            _run(_deploy_command(name, dry_run=False), maps_dir)
        except KeyboardInterrupt:
            console.print("\n[yellow]Deployment interrupted[/yellow]")
            raise typer.Exit(1) from None
        except typer.Exit:
            # The canonical deploy is what repoints the Custom Domain, so a
            # partial run leaves production in a known state worth naming.
            if position > 0:
                console.print()
                console.print(f"[yellow]{DEPLOY_CONFIGS[targets[0]]} is already live. Resume with:[/yellow]")
                console.print(f"  erenshor -V {cli_ctx.variant} maps deploy-direct --target {name}")
                console.print()
            raise
        except Exception as e:
            console.print(f"[red]Error during deployment: {e}[/red]")
            raise typer.Exit(1) from e

    console.print()
    console.print("[green]Deployment completed successfully![/green]")
    console.print("[dim]Check deployment status at: https://dash.cloudflare.com/[/dim]")
    console.print()


@app.command()
@require_preconditions(
    program_available("node"),
    required_path("maps_source_dir", kind="directory"),
    required_path("maps_source_dir", "node_modules", kind="directory"),
)
def thumbnails(
    ctx: typer.Context,
    zones: list[str] = typer.Option(
        [],
        "--zones",
        help="Zone keys to screenshot (default: all zones)",
    ),
    url: str = typer.Option(
        "http://localhost:5174",
        "--url",
        help="Base URL of the running maps dev/preview server",
    ),
) -> None:
    """Generate zone thumbnail images for the zone-maps gallery.

    Opens each zone map in a headless browser, fits the view to the full zone,
    crops to the tile content area, and saves as a JPEG thumbnail.

    Requires a dev or preview server running at --url (default: http://localhost:5174).
    Run 'uv run erenshor maps dev' or 'uv run erenshor maps preview' first.
    """
    cli_ctx: CLIContext = ctx.obj
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    maps_dir = variant_config.maps.resolved_source_dir(cli_ctx.repo_root)

    env = os.environ.copy()
    env["MAPS_URL"] = url

    console.print(f"[bold cyan]Generating thumbnails[/bold cyan] ({url})")
    if zones:
        console.print(f"  Zones: {', '.join(zones)}")
    else:
        console.print("  Zones: all")
    console.print()

    try:
        _run(["node", "scripts/generate-thumbnails.mjs", *zones], maps_dir, env=env)
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted[/yellow]")
        raise typer.Exit(1) from None
    console.print()
    console.print("[green]Thumbnails generated.[/green]")
