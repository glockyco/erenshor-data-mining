"""MediaWiki clients that several command groups share."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

import typer

from erenshor.infrastructure.wiki.client import MediaWikiClient

if TYPE_CHECKING:
    from collections.abc import Iterator

    from rich.console import Console

    from erenshor.cli.context import CLIContext

# The rights that moving and deleting files needs, and that deleting and restoring pages needs.
FILE_RIGHTS = frozenset({"delete", "undelete", "movefile", "suppressredirect"})
PAGE_DELETION_RIGHTS = frozenset({"delete", "undelete"})


def create_readonly_mediawiki_client(
    cli_ctx: CLIContext, *, wiki_client: MediaWikiClient | None = None
) -> MediaWikiClient:
    """Create a client that only reads the wiki and never logs in.

    A caller that already has a client, such as a test supplying the shared
    fake, passes it through `wiki_client` instead of letting this build the
    real one.
    """
    if wiki_client is not None:
        return wiki_client
    wiki_config = cli_ctx.config.global_.mediawiki
    return MediaWikiClient(
        api_url=wiki_config.api_url,
        bot_username=wiki_config.bot_username,
        bot_password=wiki_config.bot_password,
        batch_size=50,
        user_agent="erenshor-data-mining/1.0 (WoWMuch)",
    )


@contextmanager
def administrator_client(
    cli_ctx: CLIContext,
    console: Console,
    *,
    needed: bool,
    rights: frozenset[str],
    wiki_client: MediaWikiClient | None = None,
) -> Iterator[MediaWikiClient | None]:
    """A logged-in client of the administrator account when the work needs it, after checking its rights.

    Exits before any write when the account is not configured or lacks one of `rights`. A caller-supplied
    client, such as a test's double, is yielded as-is, skipping those checks.
    """
    if wiki_client is not None:
        yield wiki_client
        return
    if not needed:
        yield None
        return
    wiki_config = cli_ctx.config.global_.mediawiki
    if not wiki_config.administrator_username.strip() or not wiki_config.administrator_password:
        console.print(
            "[red]This run needs an administrator's bot password with the "
            + ", ".join(sorted(rights))
            + " rights. Set [global.mediawiki].administrator_username and administrator_password in "
            ".erenshor/config.local.toml.[/red]"
        )
        raise typer.Exit(1)
    client = MediaWikiClient(
        api_url=wiki_config.api_url,
        bot_username=wiki_config.administrator_username,
        bot_password=wiki_config.administrator_password,
        batch_size=50,
    )
    try:
        client.login()
        missing = rights - client.get_current_user_rights(assertion="user")
        if missing:
            console.print(f"[red]The administrator account lacks the right {', '.join(sorted(missing))}.[/red]")
            raise typer.Exit(1)
        yield client
    finally:
        client.close()
