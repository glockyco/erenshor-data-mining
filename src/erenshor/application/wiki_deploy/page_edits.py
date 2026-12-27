"""Plan reviewed one-time text edits of live pages.

A one-time edit changes text that people own, for example a wrong sentence
that generation cannot reach. Each edit names the exact live text it replaces,
so a page that changed since the review fails instead of being overwritten.
A reviewed new page names its whole text instead and fails if the page exists.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, cast

from erenshor.application.wiki_deploy.articles import parse_problems
from erenshor.application.wiki_deploy.guarded_edits import GuardedPageEdit
from erenshor.application.wiki_deploy.manifest import is_interface_title

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence
    from pathlib import Path

    from erenshor.application.wiki_deploy.manifest import ContentModel
    from erenshor.infrastructure.wiki import MediaWikiPageSnapshot, MediaWikiParse


class PageEditError(ValueError):
    """A reviewed edit cannot be planned against the live page."""


# A heading line, such as "== Usage ==". Comments and preformatted blocks hold no headings.
_HEADING = re.compile(r"^(=+)[ \t]*(.+?)[ \t]*\1[ \t]*$", re.MULTILINE)
_NOT_HEADINGS = re.compile(r"<!--.*?-->|<(pre|nowiki|syntaxhighlight)\b.*?</\1>", re.DOTALL | re.IGNORECASE)


def structure_problems(title: str, text: str) -> tuple[str, ...]:
    """Return the headings of an article that break the page layout rule, or nothing.

    The page title is the only level 1 heading, so sections start at ``==``, and no
    section heading repeats the page title.
    """
    problems: list[str] = []
    for match in _HEADING.finditer(_NOT_HEADINGS.sub("", text)):
        level, heading = len(match.group(1)), match.group(2)
        if level == 1:
            problems.append(f"level 1 heading: {heading}")
        elif heading.casefold() == title.casefold():
            problems.append(f"heading repeats the page title: {heading}")
    return tuple(problems)


def _check_structure(title: str, text: str) -> None:
    problems = structure_problems(title, text)
    if problems:
        raise PageEditError(f"{title} breaks the page layout rule: {'; '.join(problems)}")


@dataclass(frozen=True, slots=True)
class TextReplacement:
    old: str
    new: str


@dataclass(frozen=True, slots=True)
class PageEditRequest:
    title: str
    summary: str
    replacements: tuple[TextReplacement, ...]
    create: str | None = None


class PageEditClient(Protocol):
    def get_page_snapshots(self, titles: Sequence[str]) -> Mapping[str, MediaWikiPageSnapshot]: ...

    def parse_wikitext(self, title: str, text: str) -> MediaWikiParse: ...


def load_page_edit_requests(path: Path) -> tuple[PageEditRequest, ...]:
    """Read the reviewed edits of a TOML file.

    Each ``[[pages]]`` entry has a ``title``, an edit ``summary``, and either
    one or more ``[[pages.replace]]`` entries with the exact ``old`` text and
    its ``new`` text, or the ``create`` text of a page that does not exist yet.
    """
    return parse_page_edit_requests(path.read_bytes(), source=str(path))


def parse_page_edit_requests(content: bytes, *, source: str) -> tuple[PageEditRequest, ...]:
    """Parse captured TOML bytes without rereading their source."""
    data = tomllib.loads(content.decode("utf-8"))
    pages = data.get("pages")
    if not isinstance(pages, list) or not pages:
        raise PageEditError(f"{source} lists no [[pages]]")
    requests: list[PageEditRequest] = []
    for page in pages:
        title = page.get("title")
        summary = page.get("summary")
        if not isinstance(title, str) or not title.strip():
            raise PageEditError(f"{source}: a page has no title")
        if not isinstance(summary, str) or not summary.strip():
            raise PageEditError(f"{source}: {title} has no summary")
        create = page.get("create")
        if create is not None:
            if not isinstance(create, str) or not create.strip():
                raise PageEditError(f"{source}: {title} has an empty create text")
            if page.get("replace"):
                raise PageEditError(f"{source}: {title} both creates and replaces text")
            requests.append(PageEditRequest(title, summary, (), create))
            continue
        replacements: list[TextReplacement] = []
        for replacement in page.get("replace") or []:
            old, new = replacement.get("old"), replacement.get("new")
            if not isinstance(old, str) or not old or not isinstance(new, str) or old == new:
                raise PageEditError(f"{source}: {title} has a replacement without a changed text")
            replacements.append(TextReplacement(old, new))
        if not replacements:
            raise PageEditError(f"{source}: {title} has no [[pages.replace]] and no create text")
        requests.append(PageEditRequest(title, summary, tuple(replacements)))
    titles = [request.title for request in requests]
    if len(set(titles)) != len(titles):
        raise PageEditError(f"{source} lists a page twice")
    return tuple(requests)


def plan_page_edits(requests: Sequence[PageEditRequest], client: PageEditClient) -> tuple[GuardedPageEdit, ...]:
    """Apply each replacement to the live text, which must hold each old text exactly once.

    A page to create must not exist. Its creation is guarded from the time of this snapshot.
    """
    if interface := [request.title for request in requests if is_interface_title(request.title)]:
        raise PageEditError(f"Only an interface administrator edits {', '.join(interface)}")
    snapshots = client.get_page_snapshots([request.title for request in requests])
    edits: list[GuardedPageEdit] = []
    for request in requests:
        snapshot = snapshots.get(request.title)
        if snapshot is None:
            raise PageEditError(f"{request.title} has no snapshot")
        if request.create is not None:
            if snapshot.revision is not None:
                raise PageEditError(f"{request.title} already exists")
            _check_structure(request.title, request.create)
            edits.append(
                GuardedPageEdit(
                    request.title,
                    request.summary,
                    request.create,
                    "",
                    None,
                    start_timestamp=snapshot.start_timestamp,
                )
            )
            continue
        if snapshot.source_text is None or snapshot.revision is None:
            raise PageEditError(f"{request.title} does not exist")
        if snapshot.content_model not in ("wikitext", "Scribunto", "sanitized-css"):
            raise PageEditError(f"{request.title} has an unsupported or missing content model")
        text = snapshot.source_text
        for replacement in request.replacements:
            count = text.count(replacement.old)
            if count != 1:
                raise PageEditError(f"{request.title} holds the text {count} times, not once: {replacement.old[:80]!r}")
            text = text.replace(replacement.old, replacement.new, 1)
        if snapshot.content_model == "wikitext":
            _check_structure(request.title, text)
        edits.append(
            GuardedPageEdit(
                request.title,
                request.summary,
                text,
                snapshot.source_text,
                snapshot.revision,
                content_model=cast("ContentModel", snapshot.content_model),
            )
        )
    return tuple(edits)


def unrecorded_creations(requests: Sequence[PageEditRequest], authored: Collection[str]) -> tuple[str, ...]:
    """Return the pages to create that content-lifecycle.json does not record as authored.

    The retired page audit treats an unrecorded page that WoWBot created as generated
    content that generation no longer writes, and stops every later deploy.
    """
    return tuple(request.title for request in requests if request.create is not None and request.title not in authored)


def render_problems(edit: GuardedPageEdit, client: PageEditClient) -> tuple[str, ...]:
    """Return what the new text would break on the page that the live text does not."""
    live_categories = (
        frozenset(category.title for category in client.parse_wikitext(edit.title, edit.original).categories)
        if edit.revision is not None
        else frozenset()
    )
    return parse_problems(client.parse_wikitext(edit.title, edit.content), live_categories)
