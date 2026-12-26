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

    from erenshor.cli.context import CLIContext

__all__ = ["app"]

app = typer.Typer(help="Capture the pictures of guide and class pages from their recipes in wiki/pictures/")

ARTICLE_CAPTURES_DIRECTORY = "article-captures"
_RECIPES = typer.Argument(help="Recipe names, such as player-guide; every recipe by default")


def _capture_dir(cli_ctx: CLIContext) -> Path:
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    return variant_config.resolved_images_output(cli_ctx.repo_root) / ARTICLE_CAPTURES_DIRECTORY


@app.command("capture")
@require_preconditions(capture_copy)
def capture(
    ctx: typer.Context,
    recipes: Annotated[list[str] | None, _RECIPES] = None,
) -> None:
    """Perform recipes in the capture copy of the game and keep their pictures for review.

    Needs the game that 'erenshor capture launch' starts. Each recipe creates
    its own new character. Checks what each picture shows against its recipe
    and stops at the first difference. Writes the pictures to
    images/article-captures/staging/<recipe>/ of the variant and replaces that
    recipe's earlier pictures there once all its new ones pass. With the root
    --dry-run option, lists the pictures and writes nothing.

    Examples:
        erenshor --dry-run images articles capture
        erenshor images articles capture player-guide
    """
    from erenshor.application.capture.article_pictures import (
        PictureError,
        RecipeError,
        capture_recipe,
        load_recipes,
    )
    from erenshor.application.capture.isolated_game import ready
    from erenshor.application.mods.local_workflow import get_game_installation

    console = Console()
    cli_ctx: CLIContext = ctx.obj
    try:
        known = {recipe.name: recipe for recipe in load_recipes(cli_ctx.repo_root / "wiki" / "pictures")}
    except RecipeError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error
    if unknown := sorted(set(recipes or ()) - set(known)):
        console.print(f"[red]No recipe is called {', '.join(unknown)}. Known: {', '.join(known)}[/red]")
        raise typer.Exit(1)
    chosen = [known[name] for name in recipes or known]
    for recipe in chosen:
        console.print(f"[bold]{recipe.name}[/bold]: {', '.join(picture.file for picture in recipe.pictures)}")
    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: nothing was captured or written.[/yellow]")
        return

    build = ready(get_game_installation(cli_ctx), cli_ctx.variant).build
    staging = _capture_dir(cli_ctx) / "staging"
    for recipe in chosen:
        attempt = staging / f"{recipe.name}.new"
        if attempt.exists():
            shutil.rmtree(attempt)
        try:
            records = capture_recipe(recipe, attempt, lambda file: console.print(f"  {file}"))
        except (PictureError, OSError, TimeoutError) as error:
            console.print(f"[red]{error}[/red]\nThe pictures so far are in {attempt}")
            raise typer.Exit(1) from error
        result = {"recipe": recipe.name, "recipe_sha256": recipe.sha256, "game_build": build, "pictures": records}
        (attempt / "captures.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        done = staging / recipe.name
        if done.exists():
            shutil.rmtree(done)
        attempt.rename(done)
        console.print(f"[green]✓[/green] {len(records)} pictures in {done}")
