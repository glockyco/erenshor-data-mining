"""Commands for the pictures of guide and class pages, which recipes in wiki/pictures/ describe."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING, Annotated

import typer
from rich.console import Console

from erenshor.cli.preconditions import require_preconditions
from erenshor.cli.preconditions.checks.capture import capture_copy

if TYPE_CHECKING:
    from pathlib import Path

    from erenshor.application.capture.article_pictures import Recipe
    from erenshor.application.services.article_picture_records import PictureRecord
    from erenshor.cli.context import CLIContext

__all__ = ["app", "article_capture_dir"]

app = typer.Typer(help="Capture the pictures of guide and class pages from their recipes in wiki/pictures/")

ARTICLE_CAPTURES_DIRECTORY = "article-captures"
_RECIPES = typer.Argument(help="Recipe names, such as player-guide; every recipe by default")


def article_capture_dir(cli_ctx: CLIContext) -> Path:
    """The untracked directory of captured and approved article pictures."""
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    return variant_config.resolved_images_output(cli_ctx.repo_root) / ARTICLE_CAPTURES_DIRECTORY


def _recipes(cli_ctx: CLIContext, console: Console) -> dict[str, Recipe]:
    from erenshor.application.capture.article_pictures import RecipeError, load_recipes

    try:
        return {recipe.name: recipe for recipe in load_recipes(_recipe_dir(cli_ctx))}
    except RecipeError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error


def _recipe_dir(cli_ctx: CLIContext) -> Path:
    return cli_ctx.repo_root / "wiki" / "pictures"


def _build(cli_ctx: CLIContext) -> str:
    from erenshor.application.capture.isolated_game import ready
    from erenshor.application.mods.local_workflow import get_game_installation

    return ready(get_game_installation(cli_ctx), cli_ctx.variant).build


def _staged(cli_ctx: CLIContext, console: Console) -> dict[str, PictureRecord]:
    """The captures that wait for review. A capture that its recipe has outdated does not."""
    from erenshor.application.services.article_picture_records import (
        RECORD_FILE,
        load_records,
        staged_pictures,
        waiting_for_review,
    )

    captures: dict[str, PictureRecord] = {}
    for recipe in _recipes(cli_ctx, console).values():
        try:
            captures |= staged_pictures(recipe, article_capture_dir(cli_ctx) / "staging")
        except (OSError, ValueError) as error:
            console.print(f"[yellow]{error}[/yellow]")
    return waiting_for_review(captures, load_records(_recipe_dir(cli_ctx) / RECORD_FILE))


def _require_staged(cli_ctx: CLIContext, console: Console) -> dict[str, PictureRecord]:
    staged = _staged(cli_ctx, console)
    if not staged:
        console.print("[red]No capture waits for review. Run 'erenshor images articles capture' first.[/red]")
        raise typer.Exit(1)
    return staged


@app.command("status")
@require_preconditions(capture_copy)
def status(ctx: typer.Context) -> None:
    """List what each article picture needs: a capture, a recapture, a review or nothing.

    Compares each recipe in wiki/pictures/ with the record in
    wiki/pictures/captures.json and with the game build of the capture copy.
    Reads local files only.

    Examples:
        erenshor images articles status
    """
    from erenshor.application.services.article_picture_records import RECORD_FILE, load_records, statuses

    console = Console()
    cli_ctx: CLIContext = ctx.obj
    recipes = _recipes(cli_ctx, console)
    result = statuses(
        recipes.values(),
        load_records(_recipe_dir(cli_ctx) / RECORD_FILE),
        _build(cli_ctx),
        article_capture_dir(cli_ctx) / "approved",
    )
    result |= dict.fromkeys(_staged(cli_ctx, console), "captured")
    for recipe in recipes.values():
        console.print(f"[bold]{recipe.name}[/bold]")
        for picture in recipe.pictures:
            console.print(f"  {result[picture.file]:15} {picture.file}")


@app.command("review")
def review(ctx: typer.Context) -> None:
    """Draw each capture that waits for review beside the picture that the wiki shows now.

    Writes the sheets to images/article-captures/staging/review/ of the
    variant. Reads the wiki only.

    Examples:
        erenshor images articles review
    """
    from contextlib import closing

    from erenshor.application.capture.article_pictures import write_review
    from erenshor.cli.mediawiki import create_readonly_mediawiki_client

    console = Console()
    cli_ctx: CLIContext = ctx.obj
    staged = _require_staged(cli_ctx, console)
    staging = article_capture_dir(cli_ctx) / "staging"
    with closing(create_readonly_mediawiki_client(cli_ctx)) as reader:
        files = {file.title: file for file in reader.list_files()}
        live = {
            name: reader.download(files[title].url) if (title := f"File:{name}") in files else None for name in staged
        }
    sheets = write_review(
        {name: (staging / record.recipe / name, live[name]) for name, record in staged.items()}, staging / "review"
    )
    console.print(f"[green]✓[/green] {len(staged)} pictures in {len(sheets)} sheets in {staging / 'review'}")


@app.command("approve")
def approve(
    ctx: typer.Context,
    files: Annotated[list[str] | None, typer.Argument(help="Wiki file names, such as 'Guide Kio.png'")] = None,
    every: Annotated[bool, typer.Option("--all", help="Approve every capture that waits for review")] = False,
) -> None:
    """Record reviewed captures as approved, so that 'erenshor images publish' uploads them.

    Copies the pictures to images/article-captures/approved/ of the variant
    and records their steps, game build and SHA-256 in
    wiki/pictures/captures.json. With the root --dry-run option, lists the
    pictures and writes nothing.

    Examples:
        erenshor images articles approve --all
        erenshor images articles approve "Guide Kio.png"
    """
    from erenshor.application.services import article_picture_records

    console = Console()
    cli_ctx: CLIContext = ctx.obj
    if every == bool(files):
        console.print("[red]Name pictures as arguments, or approve all of them with --all.[/red]")
        raise typer.Exit(1)
    staged = _require_staged(cli_ctx, console)
    selected = list(files or staged)
    if cli_ctx.dry_run:
        console.print(f"[yellow]Dry run: would approve {', '.join(selected)}.[/yellow]")
        return
    capture_dir = article_capture_dir(cli_ctx)
    record = _recipe_dir(cli_ctx) / article_picture_records.RECORD_FILE
    try:
        article_picture_records.approve(staged, selected, capture_dir / "staging", capture_dir / "approved", record)
    except ValueError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error
    console.print(f"[green]✓[/green] {len(selected)} pictures recorded in {record}")


@app.command("capture")
@require_preconditions(capture_copy)
def capture(
    ctx: typer.Context,
    recipes: Annotated[list[str] | None, _RECIPES] = None,
) -> None:
    """Perform recipes in the capture copy of the game and keep their pictures for review.

    Starts a fresh game with a new character for each recipe and closes it
    afterwards. 'erenshor capture setup' must have prepared the copy. Checks what each picture shows against its recipe
    and stops at the first difference. Writes the pictures to
    images/article-captures/staging/<recipe>/ of the variant and replaces that
    recipe's earlier pictures there once all its new ones pass. With the root
    --dry-run option, lists the pictures and writes nothing.

    Examples:
        erenshor --dry-run images articles capture
        erenshor images articles capture player-guide
    """
    from erenshor.application.capture.article_pictures import PictureError, capture_recipe, copy_textures
    from erenshor.application.capture.isolated_game import CaptureGameError, busy_ports
    from erenshor.application.capture.zone_views import capture_views
    from erenshor.cli.commands.capture import running_game

    console = Console()
    cli_ctx: CLIContext = ctx.obj
    known = _recipes(cli_ctx, console)
    if unknown := sorted(set(recipes or ()) - set(known)):
        console.print(f"[red]No recipe is called {', '.join(unknown)}. Known: {', '.join(known)}[/red]")
        raise typer.Exit(1)
    chosen = [known[name] for name in recipes or known]
    for recipe in chosen:
        console.print(f"[bold]{recipe.name}[/bold]: {', '.join(picture.file for picture in recipe.pictures)}")
    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: nothing was captured or written.[/yellow]")
        return

    build = _build(cli_ctx)
    staging = article_capture_dir(cli_ctx) / "staging"
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    for recipe in chosen:
        attempt = staging / f"{recipe.name}.new"
        # An interrupted capture of views goes on where it stopped.
        if attempt.exists() and not recipe.views:
            shutil.rmtree(attempt)
        try:
            if recipe.textures:
                textures = (
                    variant_config.resolved_unity_project(cli_ctx.repo_root)
                    / "ExportedProject"
                    / "Assets"
                    / "Texture2D"
                )
                records = copy_textures(recipe, textures, attempt)
            elif recipe.views:
                digests = capture_views(
                    recipe.views, attempt, lambda: running_game(cli_ctx), lambda scene: console.print(f"  {scene}")
                )
                records = [
                    {"file": p.file, "sha256": digests[p.file], "steps_sha256": p.steps_sha256} for p in recipe.pictures
                ]
            else:
                if busy_ports():
                    raise CaptureGameError("Another game runs with the capture ports. Close it first.")
                with running_game(cli_ctx):
                    records = capture_recipe(recipe, attempt, lambda file: console.print(f"  {file}"))
        except (PictureError, CaptureGameError, OSError, RuntimeError, ValueError) as error:
            console.print(f"[red]{error}[/red]\nThe pictures so far are in {attempt}")
            raise typer.Exit(1) from error
        result = {"recipe": recipe.name, "game_build": build, "pictures": records}
        (attempt / "captures.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        done = staging / recipe.name
        if done.exists():
            shutil.rmtree(done)
        attempt.rename(done)
        console.print(f"[green]✓[/green] {len(records)} pictures in {done}")
