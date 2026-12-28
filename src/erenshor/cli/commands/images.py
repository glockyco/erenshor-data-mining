"""Wiki picture commands: model captures of characters and items, and the publication of the picture catalog."""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from rich.console import Console
from rich.table import Table

from erenshor.application.processor.pictures import CAPTURES_DIRECTORY, ITEM_CAPTURES_DIRECTORY
from erenshor.application.services.item_model_manifest import (
    build_item_manifest,
    load_item_sources,
    load_model_parts,
)
from erenshor.application.services.model_image_manifest import (
    CALIBRATED_CAMERA_PRESET,
    CAMERA_PRESET,
    build_manifest,
    load_character_sources,
    load_game_build,
    load_scene_landings,
)
from erenshor.cli.commands.article_pictures import app as articles_app
from erenshor.cli.commands.article_pictures import article_capture_dir
from erenshor.cli.mediawiki import FILE_RIGHTS, administrator_client, create_readonly_mediawiki_client
from erenshor.cli.preconditions import require_preconditions
from erenshor.cli.preconditions.checks.database import database_exists, database_valid
from erenshor.cli.preconditions.checks.inputs import required_path, wiki_credentials
from erenshor.domain.value_objects.capture_approval import APPROVAL_FILE, Approval
from erenshor.infrastructure.content_lifecycle import load_content_lifecycle

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any

    from erenshor.application.services.image_publication_run import RunRecord
    from erenshor.cli.context import CLIContext
    from erenshor.cli.preconditions.base import PreconditionResult
    from erenshor.infrastructure.wiki.client import MediaWikiClient

__all__ = ["app"]

app = typer.Typer(help="Capture character and item models and publish the game's pictures to the wiki")
items_app = typer.Typer(help="Capture item models: the same workflow as for characters, in images/item-captures/")
app.add_typer(items_app, name="items")
app.add_typer(articles_app, name="articles")


def _images_dir(cli_ctx: CLIContext) -> Path:
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    return variant_config.resolved_unity_project(cli_ctx.repo_root).parent / "images"


def _model_capture_dir(cli_ctx: CLIContext) -> Path:
    """The untracked directory of the character capture manifest and its captures."""
    return _images_dir(cli_ctx) / CAPTURES_DIRECTORY


def _item_capture_dir(cli_ctx: CLIContext) -> Path:
    """The untracked directory of the item capture manifest and its captures."""
    return _images_dir(cli_ctx) / ITEM_CAPTURES_DIRECTORY


@items_app.command("manifest")
@require_preconditions(database_exists, database_valid)
def item_manifest(ctx: typer.Context) -> None:
    """List every item model with the game object to capture for it.

    Lists one render for each item subject whose part, mask, or furnishing the
    export holds, and one for each body where the male and the female body
    draw a worn item's parts differently. Items without a model, and
    blueprints, get none. Writes images/item-captures/manifest.json of the
    variant. With the root --dry-run option, writes nothing.

    Examples:
        erenshor --dry-run images items manifest
        erenshor images items manifest
    """
    console = Console()
    cli_ctx: CLIContext = ctx.obj
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    database = variant_config.resolved_database(cli_ctx.repo_root)
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as clean:
        items = load_item_sources(clean)
        parts = load_model_parts(clean)
        game_build = load_game_build(clean)
    try:
        result = build_item_manifest(items, parts, game_build)
    except ValueError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error

    kinds: dict[str, int] = {}
    for entry in result.entries:
        kinds[entry.kind] = kinds.get(entry.kind, 0) + 1
    per_body = sum(1 for entry in result.entries if entry.title.endswith(("(male).png", "(female).png")))
    console.print(
        f"[bold]{len(result.entries)} renders[/bold], game build {result.game_build}: "
        + ", ".join(f"{count} {kind}" for kind, count in sorted(kinds.items()))
        + f"; {per_body} of them for one body"
    )
    if result.unsourced:
        console.print(f"[bold]{len(result.unsourced)} items whose model the export lacks:[/bold]")
        for item in result.unsourced:
            console.print(f"  {item.subject}: {item.part} ({', '.join(item.pages)})")

    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: the manifest was not written.[/yellow]")
        return
    output = _item_capture_dir(cli_ctx) / "manifest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    console.print(f"[green]✓[/green] {len(result.entries)} captures in {output}")


@app.command("manifest")
@require_preconditions(database_exists, database_valid)
def manifest(ctx: typer.Context) -> None:
    """List every character model with the game object to capture for it.

    Characters that share a model share an image title and one capture. Lists
    each title of the clean database once, whether or not the wiki has a
    picture for it, with the pages of its characters, including the unused
    pages of content-lifecycle.json, and writes the manifest to
    images/model-captures/manifest.json of the variant. With the root
    --dry-run option, writes nothing.

    Examples:
        erenshor --dry-run images manifest
        erenshor images manifest
    """
    console = Console()
    cli_ctx: CLIContext = ctx.obj
    variant_config = cli_ctx.config.variants[cli_ctx.variant]

    lifecycle = load_content_lifecycle(cli_ctx.repo_root / "content-lifecycle.json")
    unused = {
        title: page.stable_key
        for title, page in lifecycle.pages.items()
        if page.state == "unused" and page.thing == "character" and page.stable_key is not None
    }
    database = variant_config.resolved_database(cli_ctx.repo_root)
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as clean:
        characters = load_character_sources(clean)
        landings = load_scene_landings(clean)
        game_build = load_game_build(clean)
    try:
        result = build_manifest(characters, unused, game_build, landings)
    except ValueError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error

    prefabs = sum(1 for entry in result.entries if entry.source.resources_path)
    scenes = {entry.source.scene for entry in result.entries if entry.source.scene}
    console.print(
        f"[bold]{len(result.entries)} models[/bold] of {len(characters)} characters, game build "
        f"{result.game_build}: {prefabs} prefabs, {len(result.entries) - prefabs} in {len(scenes)} scenes"
    )
    if result.unsourced:
        console.print(f"[bold]{len(result.unsourced)} models without a game object to capture:[/bold]")
        for model in result.unsourced:
            console.print(f"  {model.subject} ({', '.join(model.pages) or 'no page'})")

    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: the manifest was not written.[/yellow]")
        return
    output = _model_capture_dir(cli_ctx) / "manifest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    console.print(f"[green]✓[/green] {len(result.entries)} captures in {output}")


_SUBJECTS_OPTION = typer.Option("--subject", help="Capture only this subject of the manifest; repeat for more")
_APPROVE_SUBJECTS = typer.Argument(help="Captured subjects to approve")
_APPROVE_ALL = typer.Option("--all", help="Approve every capture that the review accepted")
_APPROVE_EXCLUDE = typer.Option("--exclude", help="With --all, leave this subject out; repeat for more")


class _PortraitLighting(StrEnum):
    CURRENT = "current"
    CALIBRATED = "calibrated"

    @property
    def preset(self) -> str:
        return CALIBRATED_CAMERA_PRESET if self is self.CALIBRATED else CAMERA_PRESET


_LIGHTING_OPTION = typer.Option("--lighting", help="Stage or approve one light for a side-by-side review")
_LIGHTING_CHOICES_FILE = "portrait-lighting.json"


def _portrait_staging(lighting: _PortraitLighting | None) -> str:
    return f"lighting-review/{lighting.preset}" if lighting is not None else "staging"


def _character_approval_input(context: dict[str, Any]) -> PreconditionResult:
    relative = f"{CAPTURES_DIRECTORY}/{_portrait_staging(context['lighting'])}/captures.json"
    return required_path("images_dir", relative)(context)


def _character_review_input(context: dict[str, Any]) -> PreconditionResult:
    compare = context["compare_lighting"]
    left = _character_approval_input({**context, "lighting": _PortraitLighting.CURRENT if compare else None})
    if compare and left.passed:
        return _character_approval_input({**context, "lighting": _PortraitLighting.CALIBRATED})
    return left


def _previous_approval(capture_dir: Path) -> Approval | None:
    path = capture_dir / APPROVAL_FILE
    return Approval.from_json(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None


def _portrait_presets(repo_root: Path, previous: Approval | None) -> dict[str, str]:
    choices = json.loads((repo_root / _LIGHTING_CHOICES_FILE).read_text(encoding="utf-8"))
    presets = {key: _PortraitLighting(choice).preset for key, choice in choices.items()}
    known = {CAMERA_PRESET, CALIBRATED_CAMERA_PRESET}
    if previous is not None:
        presets.update(
            (image.stable_key, image.preset)
            for image in previous.images
            if image.lighting_reviewed and image.preset in known
        )
    return presets


@app.command("capture")
@require_preconditions(required_path("images_dir", "model-captures/manifest.json"))
def capture(
    ctx: typer.Context,
    subjects: Annotated[list[str] | None, _SUBJECTS_OPTION] = None,
    lighting: Annotated[_PortraitLighting | None, _LIGHTING_OPTION] = None,
) -> None:
    """Capture the manifest's character models in the running game for review.

    Needs the game that 'erenshor capture launch' starts. Sends each manifest
    entry to the mod, reviews each portrait, and writes the PNGs and
    captures.json to images/model-captures/staging/ of the variant, replacing
    the previous staging set. With --subject, recaptures only those subjects and
    keeps the rest of the staging set. At the end the mod returns the player to
    where the batch started. Recaptures use the recorded lighting choice for
    that model. Use --lighting to capture either light separately for review.
    With the root --dry-run option, lists the captures and writes nothing.

    Examples:
        erenshor --dry-run images capture
        erenshor images capture --subject "Faith"
    """
    cli_ctx: CLIContext = ctx.obj
    _capture(cli_ctx, _model_capture_dir(cli_ctx), subjects or (), "erenshor images review", lighting=lighting)


@items_app.command("capture")
@require_preconditions(required_path("images_dir", "item-captures/manifest.json"))
def item_capture(
    ctx: typer.Context,
    subjects: Annotated[list[str] | None, _SUBJECTS_OPTION] = None,
) -> None:
    """Capture the manifest's item models in the running game for review.

    Needs the game that 'erenshor capture launch' starts. A weapon, worn item, or mask comes from a copy of the player's
    body, so the player's own equipment stays as it was; a furnishing comes
    from the Reliquary, which the mod loads. Writes the PNGs and captures.json
    to images/item-captures/staging/ of the variant, as 'erenshor images
    capture' does for characters. With the root --dry-run option, lists the
    captures and writes nothing.

    Examples:
        erenshor --dry-run images items capture
        erenshor images items capture --subject "Wolfhide Boots (male)"
    """
    cli_ctx: CLIContext = ctx.obj
    _capture(cli_ctx, _item_capture_dir(cli_ctx), subjects or (), "erenshor images items review")


def _capture(
    cli_ctx: CLIContext,
    capture_dir: Path,
    subjects: Sequence[str],
    review_command: str,
    *,
    lighting: _PortraitLighting | None = None,
) -> None:
    import asyncio

    import websockets

    from erenshor.application.capture.constants import WS_PORT
    from erenshor.application.capture.portraits import (
        PortraitRun,
        capture_portraits,
        portrait_requests,
        recapture_run,
    )

    console = Console()
    manifest_data = json.loads((capture_dir / "manifest.json").read_text(encoding="utf-8"))
    game_build, default = manifest_data["game_build"], manifest_data["camera_preset"]
    preset = lighting.preset if lighting is not None else default
    presets_by_key = (
        _portrait_presets(cli_ctx.repo_root, _previous_approval(capture_dir))
        if lighting is None and default == CAMERA_PRESET
        else {}
    )
    try:
        requests = portrait_requests(manifest_data, subjects)
    except ValueError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error

    by_scene: dict[str, int] = {}
    by_preset: dict[str, int] = {}
    for request in requests:
        place = request.scene or "no scene (Resources or the player)"
        by_scene[place] = by_scene.get(place, 0) + 1
        selected = presets_by_key.get(request.stable_key, preset)
        by_preset[selected] = by_preset.get(selected, 0) + 1
    console.print(
        f"[bold]{len(requests)} captures[/bold], game build {manifest_data['game_build']}, "
        + ", ".join(f"{count} {name}" for name, count in sorted(by_preset.items()))
    )
    for scene, count in by_scene.items():
        console.print(f"  {scene}: {count}")
    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: nothing was captured or written.[/yellow]")
        return

    staging = capture_dir / _portrait_staging(lighting)
    if lighting is not None:
        review_command += " --compare-lighting"
    png_dir = staging / "png"
    results_path = staging / "captures.json"
    staged = json.loads(results_path.read_text(encoding="utf-8")) if subjects and results_path.exists() else None
    if staged is not None:
        if (staged["game_build"], staged["preset"]) != (game_build, preset):
            console.print("[red]The staging set is of another build or preset; capture every file again.[/red]")
            raise typer.Exit(1)
        run = recapture_run(staged, png_dir, set(subjects))
    else:
        if staging.exists():
            shutil.rmtree(staging)
        png_dir.mkdir(parents=True)
        run = PortraitRun(game_build=game_build, preset=preset)

    printed = len(run.results)

    def record(progress: PortraitRun) -> None:
        nonlocal printed
        results_path.write_text(json.dumps(progress.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for result in progress.results[printed:]:
            console.print(
                f"  {result.status:8} {result.subject} {'; '.join(result.reasons + result.warnings)}".rstrip()
            )
        printed = len(progress.results)

    async def run_batch() -> PortraitRun:
        try:
            connection = await websockets.connect(f"ws://localhost:{WS_PORT}", max_size=None)
        except OSError as error:
            raise ConnectionError(
                f"Cannot connect to the MapTileCapture mod on port {WS_PORT}. Start it with 'erenshor capture launch'."
            ) from error
        async with connection:
            return await capture_portraits(connection, requests, png_dir, run, record, presets_by_key=presets_by_key)

    try:
        asyncio.run(run_batch())
    except ConnectionError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error

    counts = {status: sum(result.status == status for result in run.results) for status in ("accepted", "rejected")}
    failed = len(run.results) - counts["accepted"] - counts["rejected"]
    console.print(
        f"{counts['accepted']} accepted, {counts['rejected']} rejected, {failed} failed. "
        f"Draw the contact sheets with '{review_command}'."
    )
    if not run.returned:
        console.print("[yellow]The mod did not confirm that the player is back where the batch started.[/yellow]")
    if run.interrupted:
        console.print(f"[red]Interrupted at {run.interrupted}; {len(run.not_captured)} subjects not captured.[/red]")
        raise typer.Exit(1)


@app.command("review")
@require_preconditions(_character_review_input)
def review(
    ctx: typer.Context,
    compare_lighting: Annotated[
        bool, typer.Option("--compare-lighting", help="Compare the two local lighting sets without contacting the wiki")
    ] = False,
) -> None:
    """Draw the staged captures beside the pictures that their titles show on the wiki now.

    Reads the wiki's file listing and downloads each shown picture once into
    the cache of live pictures of images/publish/live/, which publishing shares.
    Writes the contact sheets to images/model-captures/staging/contact-sheets/
    of the variant, failed and rejected captures first, and counts who uploaded
    the pictures that the renders would join or replace. Reads the wiki only.

    With --compare-lighting, draw the two sets from 'images capture --lighting'
    beside one another instead.

    Examples:
        erenshor images review
    """
    cli_ctx: CLIContext = ctx.obj
    capture_dir = _model_capture_dir(cli_ctx)
    if compare_lighting:
        _review_lighting(cli_ctx, capture_dir)
    else:
        _review(cli_ctx, capture_dir)


def _review_lighting(cli_ctx: CLIContext, capture_dir: Path) -> None:
    from erenshor.application.capture.portraits import PortraitRun, write_lighting_sheets

    console = Console()
    current, calibrated = (capture_dir / _portrait_staging(lighting) for lighting in _PortraitLighting)
    left, right = (
        PortraitRun.from_json(json.loads((path / "captures.json").read_text(encoding="utf-8")))
        for path in (current, calibrated)
    )
    target = current.parent / "contact-sheets"
    if cli_ctx.dry_run:
        console.print(f"[yellow]Dry run: no lighting sheets written to {target}.[/yellow]")
        return
    try:
        if left.game_build != right.game_build:
            raise ValueError("The two lightings were captured from different builds.")
        if target.exists():
            shutil.rmtree(target)
        sheets = write_lighting_sheets(left, right, current / "png", calibrated / "png", target)
    except ValueError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error
    console.print(f"[green]✓[/green] {len(sheets)} lighting contact sheets in {target}")


@items_app.command("review")
@require_preconditions(required_path("images_dir", "item-captures/staging/captures.json"))
def item_review(ctx: typer.Context) -> None:
    """Draw the staged item captures beside the pictures that their titles show on the wiki now.

    Writes the contact sheets to images/item-captures/staging/contact-sheets/
    of the variant, as 'erenshor images review' does for characters. Reads the
    wiki only.

    Examples:
        erenshor images items review
    """
    cli_ctx: CLIContext = ctx.obj
    _review(cli_ctx, _item_capture_dir(cli_ctx))


def _review(cli_ctx: CLIContext, capture_dir: Path) -> None:
    from collections import Counter

    from erenshor.application.capture.portraits import PortraitRun, WikiPicture, write_contact_sheets
    from erenshor.application.services.image_publication import LivePictureCache, LiveWiki

    console = Console()
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    staging = capture_dir / "staging"
    run = PortraitRun.from_json(json.loads((staging / "captures.json").read_text(encoding="utf-8")))
    _, owners = _project_accounts(cli_ctx)

    with closing(create_readonly_mediawiki_client(cli_ctx)) as reader:
        file_pages = reader.list_file_pages()
        live = LiveWiki(
            {file.title: file for file in reader.list_files()},
            file_pages.redirects,
            file_pages.pages,
            file_pages.empty,
        )
        pictures = LivePictureCache(
            reader.download, variant_config.resolved_images_output(cli_ctx.repo_root) / "publish" / "live"
        )
        shown = {
            result.title: file for result in run.results if (file := live.shown(f"File:{result.title}")) is not None
        }
        unreachable: list[str] = []
        for file in shown.values():
            try:
                pictures.content(file)
            except ValueError:
                # The wiki's CDN can serve stale bytes for a title's versioned URL; the sheet shows
                # that title as unreadable instead of losing the rest of the review to it.
                unreachable.append(file.title)
        console.print(f"{len(shown)} titles show a picture on the wiki; {pictures.downloads} downloaded")
        if unreachable:
            console.print(
                f"[yellow]![/yellow] {len(unreachable)} titles did not download with the SHA-1 the wiki "
                f"lists, likely a stale CDN copy: {', '.join(unreachable[:10])}"
                + (f" and {len(unreachable) - 10} more" if len(unreachable) > 10 else "")
            )

    def wiki(title: str) -> WikiPicture | None:
        file = shown.get(title)
        if file is None:
            return None
        if file.title in unreachable:
            # Already failed in the prefetch loop while the reader was open; retrying here would hit
            # the closed client, since this closure runs after the reader's `with` block exits.
            return WikiPicture(file.user, b"")
        return WikiPicture(file.user, pictures.content(file))

    sheets_dir = staging / "contact-sheets"
    if sheets_dir.exists():
        shutil.rmtree(sheets_dir)
    sheets = write_contact_sheets(run, staging / "png", wiki, sheets_dir)

    uploaders = Counter(file.user or "uploader hidden" for file in shown.values())
    project = sum(count for user, count in uploaders.items() if user in owners)
    editors = ", ".join(f"{user} {count}" for user, count in uploaders.most_common() if user not in owners)
    console.print(
        f"Wiki pictures: {len(run.results) - len(shown)} titles have none, {project} are the project's, "
        f"{len(shown) - project} are editors' ({editors or 'none'})"
    )
    console.print(f"[green]✓[/green] {len(sheets)} contact sheets in {sheets_dir}")


@app.command("approve")
@require_preconditions(
    required_path("images_dir", "model-captures/manifest.json"),
    _character_approval_input,
)
def approve_captures(
    ctx: typer.Context,
    subjects: Annotated[list[str] | None, _APPROVE_SUBJECTS] = None,
    every_accepted: Annotated[bool, _APPROVE_ALL] = False,
    excluded: Annotated[list[str] | None, _APPROVE_EXCLUDE] = None,
    lighting: Annotated[_PortraitLighting | None, _LIGHTING_OPTION] = None,
) -> None:
    """Approve reviewed captures for upload.

    Copies each approved PNG out of the staging set to images/model-captures/approved/
    and records its subject, SHA-256, and preset in approved.json. Use
    --lighting to approve a light chosen in a side-by-side review. Only
    accepted captures can be approved. With the root --dry-run option, lists
    the approvals and writes nothing.

    Examples:
        erenshor images approve --all --exclude "Planar Flame Energy"
        erenshor images approve "Faith"
    """
    cli_ctx: CLIContext = ctx.obj
    _approve(cli_ctx, _model_capture_dir(cli_ctx), subjects or (), every_accepted, excluded or (), lighting=lighting)


@items_app.command("approve")
@require_preconditions(
    required_path("images_dir", "item-captures/manifest.json"),
    required_path("images_dir", "item-captures/staging/captures.json"),
)
def approve_item_captures(
    ctx: typer.Context,
    subjects: Annotated[list[str] | None, _APPROVE_SUBJECTS] = None,
    every_accepted: Annotated[bool, _APPROVE_ALL] = False,
    excluded: Annotated[list[str] | None, _APPROVE_EXCLUDE] = None,
) -> None:
    """Approve reviewed item captures for upload.

    Copies each approved PNG to images/item-captures/approved/ and records it
    in approved.json there, as 'erenshor images approve' does for characters.
    With the root --dry-run option, lists the approvals and writes nothing.

    Examples:
        erenshor images items approve --all
        erenshor images items approve "Molorai Bow"
    """
    cli_ctx: CLIContext = ctx.obj
    _approve(cli_ctx, _item_capture_dir(cli_ctx), subjects or (), every_accepted, excluded or ())


def _approve(
    cli_ctx: CLIContext,
    capture_dir: Path,
    subjects: Sequence[str],
    every_accepted: bool,
    excluded: Sequence[str],
    *,
    lighting: _PortraitLighting | None = None,
) -> None:
    from erenshor.application.services.model_image_approval import approve

    console = Console()
    staging = capture_dir / _portrait_staging(lighting)
    captures = json.loads((staging / "captures.json").read_text(encoding="utf-8"))
    manifest_data = json.loads((capture_dir / "manifest.json").read_text(encoding="utf-8"))
    if every_accepted == bool(subjects):
        console.print("[red]Name subjects as arguments, or approve every accepted capture with --all.[/red]")
        raise typer.Exit(1)
    selected = list(subjects)
    if every_accepted:
        skipped = set(excluded)
        selected = [
            result["subject"]
            for result in captures["results"]
            if result["status"] == "accepted" and result["subject"] not in skipped
        ]
    console.print(f"[bold]{len(selected)} captures to approve[/bold]")
    for file in selected:
        console.print(f"  {file}")
    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: nothing was approved.[/yellow]")
        return

    approval_path = capture_dir / APPROVAL_FILE
    try:
        approval = approve(
            captures,
            manifest_data,
            staging / "png",
            capture_dir / "approved",
            selected,
            previous=_previous_approval(capture_dir),
            lighting_reviewed=lighting is not None,
        )
    except ValueError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error
    approval_path.write_text(json.dumps(approval.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    console.print(f"[green]✓[/green] {len(approval.images)} approved captures in {approval_path}")


def _project_accounts(cli_ctx: CLIContext) -> tuple[str, tuple[str, ...]]:
    """The bot account, and every account whose uploads are the project's: the bot and the administrator.

    The administrator account is the user of the interface and administrator bot passwords.
    """
    wiki_config = cli_ctx.config.global_.mediawiki
    bot = wiki_config.bot_username.partition("@")[0]
    usernames = (wiki_config.bot_username, wiki_config.interface_username, wiki_config.administrator_username)
    return bot, tuple(dict.fromkeys(name.partition("@")[0] for name in usernames if name))


@app.command("publish")
@require_preconditions(database_exists, database_valid, wiki_credentials)
def publish(
    ctx: typer.Context,
    revert_stamp: Annotated[
        str | None,
        typer.Option("--revert", help="Undo the publish run with this stamp"),
    ] = None,
    titles: Annotated[
        list[str] | None,
        typer.Option("--title", help="Publish, or undo with --revert, only this file title; repeat for more"),
    ] = None,
) -> None:
    """Publish the picture catalog and the approved article pictures to the wiki, one file per picture.

    Lists the wiki's files once and gives every file title that a page names a
    verdict: create, update, unchanged, move, redirect, retire, describe, or
    conflict. Every other title of a picture redirects to its file, and a copy
    that the project uploaded is deleted. A file of the project that holds a
    picture at an old title moves to the picture's title with its history,
    and the redirects that named the old title follow it. A file whose latest
    version someone else uploaded is a conflict and stays. The bot's files that
    nothing produces and no page shows are orphans and are deleted too. Writes
    the plan and contact sheets of every changing picture to
    images/publish/<stamp>/. With the root --dry-run option, stops there.
    Otherwise uploads and edits with the bot account, moves and deletes with
    the administrator account and checks each title again first. Saves native
    page edit intent before the request. An unknown outcome stops publication.
    Revert reconciles pending edits read-only before undoing earlier writes
    and refuses recovery when endpoint, account, parent, source or model proof
    is missing. Resume an interrupted revert with the original publication
    stamp. Keep its recovery records so completed page restorations can be
    attributed without replaying them. With --title, a run writes only the
    named titles and deletes no orphans.

    Examples:
        erenshor --dry-run images publish
        erenshor images publish
        erenshor images publish --title "File:Treasure Hunting chest.png"
        erenshor images publish --revert 20261006T200000Z
        erenshor images publish --revert 20261012T170701Z --title "File:Shrine of Blessings screenshot.png"
    """
    from datetime import UTC, datetime

    from erenshor.application.services.article_picture_records import RECORD_FILE, load_records, with_article_pictures
    from erenshor.application.services.image_publication import (
        LivePictureCache,
        LiveWiki,
        load_catalog,
        plan_publication,
        write_contact_sheets,
    )
    from erenshor.application.services.image_publication_run import RunRecord, execute, revert

    console = Console()
    cli_ctx: CLIContext = ctx.obj
    variant_config = cli_ctx.config.variants[cli_ctx.variant]
    publish_dir = variant_config.resolved_images_output(cli_ctx.repo_root) / "publish"
    run_dir = publish_dir / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    bot, owners = _project_accounts(cli_ctx)

    if revert_stamp is not None:
        reverted = RunRecord.load(publish_dir / revert_stamp)
        if titles:
            unknown = set(titles) - {str(entry["title"]) for entry in reverted.entries}
            if unknown:
                console.print(f"[red]The run {revert_stamp} wrote no {', '.join(sorted(unknown))}.[/red]")
                raise typer.Exit(1)
        selected = [entry for entry in reverted.entries if not titles or entry["title"] in titles]
        done = [entry for entry in selected if entry.get("done")]
        pending = [entry for entry in reverted.entries if entry.get("pending_mutation")]
        if not done and not pending:
            console.print(f"[red]The run {revert_stamp} recorded no write or pending edit.[/red]")
            raise typer.Exit(1)
        console.print(f"{len(done)} writes to undo, {len(pending)} pending edits to reconcile in run {revert_stamp}")
        if cli_ctx.dry_run:
            console.print("[yellow]Dry run: nothing was written.[/yellow]")
            return
        record = RunRecord(run_dir)
        needed = any(entry["action"] in ("move", "retire", "orphan") for entry in done)
        with (
            closing(_bot_client(cli_ctx)) as writer,
            administrator_client(cli_ctx, console, needed=needed, rights=FILE_RIGHTS) as administrator,
        ):
            writer.login()
            revert(
                reverted,
                writer,
                administrator,
                record,
                owners,
                summary=f"Revert the picture publication of {revert_stamp}",
                titles=titles or None,
            )
        _print_record(console, record)
        return

    try:
        catalog = with_article_pictures(
            load_catalog(variant_config.resolved_database(cli_ctx.repo_root), publish_dir.parent),
            load_records(cli_ctx.repo_root / "wiki" / "pictures" / RECORD_FILE),
            article_capture_dir(cli_ctx) / "approved",
        )
    except (FileNotFoundError, ValueError) as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1) from error
    with closing(create_readonly_mediawiki_client(cli_ctx)) as reader:
        files = reader.list_files()
        file_pages = reader.list_file_pages()
        live = LiveWiki({file.title: file for file in files}, file_pages.redirects, file_pages.pages, file_pages.empty)
        pictures = LivePictureCache(reader.download, publish_dir / "live")
        plan = plan_publication(catalog, live, bot, owners, pictures, is_used=reader.is_file_used)
        if titles:
            try:
                plan = plan.only(titles)
            except ValueError as error:
                console.print(f"[red]{error}[/red]")
                raise typer.Exit(1) from error
        sheets = write_contact_sheets(plan, catalog, live, pictures, run_dir)
        pictures.save()
    (run_dir / "plan.json").write_text(json.dumps(plan.to_json(), indent=2, ensure_ascii=False) + "\n")

    counts = plan.counts()
    console.print(", ".join(f"{count} {verdict}" for verdict, count in counts.items()))
    moves = [item for item in plan.titles if item.verdict == "move"]
    if moves:
        table = Table(title="Moves: each file keeps its history, and its old title redirects to it")
        table.add_column("Old title", style="dim")
        table.add_column("New title", style="cyan")
        for item in moves:
            table.add_row(str(item.source), item.title)
        console.print(table)
    conflicts = [item for item in plan.titles if item.verdict == "conflict"]
    if conflicts:
        table = Table(title="Conflicts: the bot leaves these titles alone")
        table.add_column("Title", style="cyan")
        table.add_column("Reason", style="dim")
        for item in conflicts:
            table.add_row(item.title, item.reason)
        console.print(table)
    if plan.orphans:
        table = Table(title=f"Orphans of {bot}: the run deletes them with the redirects that name them")
        table.add_column("File", style="cyan")
        table.add_column("Uploaded", style="dim")
        table.add_column("Redirects", style="dim")
        for orphan in plan.orphans:
            table.add_row(orphan.title, orphan.timestamp[:10], ", ".join(orphan.redirects))
        console.print(table)
    if plan.unused:
        console.print(
            f"{len(plan.unused)} files of the other project accounts that nothing produces or shows stay: see plan.json"
        )
    console.print(f"Plan: {run_dir / 'plan.json'}")
    console.print(f"Contact sheets: {len(sheets)} under {run_dir}")
    if cli_ctx.dry_run:
        console.print("[yellow]Dry run: nothing was written.[/yellow]")
        return

    record = RunRecord(run_dir)
    with (
        closing(_bot_client(cli_ctx)) as writer,
        administrator_client(cli_ctx, console, needed=plan.needs_administrator, rights=FILE_RIGHTS) as administrator,
    ):
        writer.login()
        execute(plan, catalog, writer, administrator, record, summary="Publish the game's pictures")
    _print_record(console, record)


def _bot_client(cli_ctx: CLIContext, *, wiki_client: MediaWikiClient | None = None) -> MediaWikiClient:
    if wiki_client is not None:
        return wiki_client
    from erenshor.infrastructure.wiki.client import MediaWikiClient

    wiki_config = cli_ctx.config.global_.mediawiki
    return MediaWikiClient(
        api_url=wiki_config.api_url,
        bot_username=wiki_config.bot_username,
        bot_password=wiki_config.bot_password,
        batch_size=50,
    )


def _print_record(console: Console, record: RunRecord) -> None:
    from collections import Counter

    done = Counter(str(entry["action"]) for entry in record.entries if entry.get("done"))
    console.print("Written: " + (", ".join(f"{count} {action}" for action, count in sorted(done.items())) or "nothing"))
    for entry in record.entries:
        if entry.get("pending_mutation"):
            console.print(f"  [red]pending[/red] {entry['action']} {entry['title']}: outcome requires reconciliation")
        elif not entry.get("done"):
            console.print(f"  [yellow]skipped[/yellow] {entry['action']} {entry['title']}: {entry.get('reason', '')}")
    console.print(f"Record: {record.directory / 'run.json'}")


zones_app = typer.Typer(help="Scout and photograph zone landscapes in the running game.")
app.add_typer(zones_app, name="zones")


@zones_app.command("manifest")
@require_preconditions(database_exists, database_valid)
def zone_manifest(ctx: typer.Context, output: Path, scenes: list[str]) -> None:
    """Write editable camera batches for SCENES to a new OUTPUT file."""
    from erenshor.application.capture.landscapes import plan_zone

    cli_ctx: CLIContext = ctx.obj
    path = cli_ctx.config.variants[cli_ctx.variant].resolved_database(cli_ctx.repo_root)
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
        data = {"build": load_game_build(db), "zones": [plan_zone(db, scene) for scene in dict.fromkeys(scenes)]}
    if not cli_ctx.dry_run:
        with output.open("x", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    typer.echo(f"{len(data['zones'])} zones planned")


@zones_app.command("encounter")
@require_preconditions(database_exists, database_valid)
def zone_encounter(
    ctx: typer.Context,
    output: Path,
    scene: str,
    character: str,
    *,
    landing: Annotated[
        tuple[float, float, float], typer.Option(help="Verified nearby player position X Y Z for native lighting.")
    ],
    spawn: Annotated[
        str | None, typer.Option(help="Exact spawn point key for a character with multiple placements.")
    ] = None,
) -> None:
    """Plan close and contextual views of one encounter from eight directions."""
    from erenshor.application.capture.landscapes import plan_encounter

    cli_ctx: CLIContext = ctx.obj
    path = cli_ctx.config.variants[cli_ctx.variant].resolved_database(cli_ctx.repo_root)
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
        try:
            plan = plan_encounter(db, scene, character, landing, spawn)
        except ValueError as exc:
            raise typer.BadParameter(str(exc)) from exc
        data = {"build": load_game_build(db), "zones": [plan]}
    if not cli_ctx.dry_run:
        with output.open("x", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    typer.echo(f"{scene}: {len(plan['views'])} views planned")


@zones_app.command("capture")
@require_preconditions(database_exists, database_valid)
def zone_capture(ctx: typer.Context, manifest: Path, output: Path) -> None:
    """Capture a reviewed manifest into a fresh output directory."""
    from erenshor.application.capture.landscapes import capture

    cli_ctx: CLIContext = ctx.obj
    data = json.loads(manifest.read_text(encoding="utf-8"))
    path = cli_ctx.config.variants[cli_ctx.variant].resolved_database(cli_ctx.repo_root)
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
        if data["build"] != load_game_build(db):
            raise typer.BadParameter("The manifest and game export builds differ")
    for zone in data["zones"]:
        typer.echo(f"{zone['scene']} ({len(zone['views'])} views)")
        if not cli_ctx.dry_run:
            capture(zone, output)


@zones_app.command("review")
def zone_review(
    ctx: typer.Context,
    directory: Path,
    portable: bool = False,
    picks: Path | None = None,
    comparisons: Path | None = None,
) -> None:
    """Compare frames, check thumbnail crops and save a selection locally."""
    from erenshor.application.capture.landscape_review import review

    page = review(directory, originals=not portable, picks=picks, comparisons=comparisons)
    target = directory / "review.html"
    if not ctx.obj.dry_run:
        target.write_text(page, encoding="utf-8")
    typer.echo(str(target))
