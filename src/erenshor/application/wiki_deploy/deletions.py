"""Delete reviewed pages that nothing uses, with guards and a manifest that restores them.

Retired generated pages, such as data modules that no module reads any more, are deleted with the
administrator account, because the bot account cannot delete. A deletion is planned from the live wiki,
reviewed in a dry run, and checked again directly before each page is deleted: the page must still be at
the planned revision and still have no other page that transcludes it. The manifest records each page's text
and revision before the request, so a lost response or a wrong deletion can be reconciled and restored.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal, Protocol

from erenshor.application.wiki_deploy.manifest import durable_write_text

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

DeletionState = Literal["planned", "pending", "deleted", "skipped", "restored"]


class DeletionReader(Protocol):
    def get_page_revision_ids(self, titles: Sequence[str]) -> dict[str, int | None]: ...

    def get_pages(self, titles: Sequence[str]) -> dict[str, str | None]: ...

    def get_embeddedin_pages(self, title: str, namespaces: Sequence[int] = (0,)) -> tuple[str, ...]: ...


class DeletionClient(DeletionReader, Protocol):
    def delete_page(self, title: str, reason: str) -> None: ...

    def undelete_page(self, title: str, reason: str) -> None: ...


@dataclass(frozen=True, slots=True)
class PlannedDeletion:
    """A page as the plan saw it: its revision, its text, and the pages that still transclude it."""

    title: str
    revision: int | None
    content: str | None
    users: tuple[str, ...]

    @property
    def problem(self) -> str | None:
        if self.revision is None or self.content is None:
            return "the page does not exist"
        if self.users:
            shown = ", ".join(self.users[:5]) + (" and more" if len(self.users) > 5 else "")
            return f"{len(self.users)} pages still transclude it: {shown}"
        return None


@dataclass(slots=True)
class DeletionEntry:
    title: str
    revision: int
    sha256: str
    text_file: str
    state: DeletionState = "planned"
    reason: str | None = None


@dataclass(slots=True)
class DeletionManifest:
    reason: str
    created_at: str
    entries: list[DeletionEntry] = field(default_factory=list)


def plan_deletions(titles: Sequence[str], reader: DeletionReader) -> list[PlannedDeletion]:
    """Read each page's revision, text and transclusions in every namespace."""
    if len(set(titles)) != len(titles):
        raise ValueError("Each page may be listed once")
    revisions = reader.get_page_revision_ids(titles)
    texts = reader.get_pages(titles)
    return [
        PlannedDeletion(
            title=title,
            revision=revisions.get(title),
            content=texts.get(title),
            users=_users(title, reader),
        )
        for title in titles
    ]


def _users(title: str, reader: DeletionReader) -> tuple[str, ...]:
    """The other pages that transclude a page. Its own examples and documentation go unused with it."""
    own = {title, f"{title}/doc"}
    return tuple(page for page in reader.get_embeddedin_pages(title, namespaces=()) if page not in own)


def apply_deletions(
    plan: Sequence[PlannedDeletion], client: DeletionClient, *, reason: str, run_dir: Path
) -> DeletionManifest:
    """Delete each planned page that is unchanged and unused, recording every step before it is taken."""
    if any(planned.problem for planned in plan):
        raise ValueError("A planned deletion has a problem. Review the dry run.")
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = DeletionManifest(reason=reason, created_at=datetime.now(UTC).isoformat())
    for index, planned in enumerate(plan):
        content = planned.content or ""
        text_file = f"{index:03d}.txt"
        durable_write_text(run_dir / text_file, content)
        manifest.entries.append(
            DeletionEntry(
                title=planned.title,
                revision=planned.revision or 0,
                sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                text_file=text_file,
            )
        )
    _write(run_dir, manifest)
    for entry in manifest.entries:
        live = client.get_page_revision_ids([entry.title]).get(entry.title)
        users = _users(entry.title, client)
        if live != entry.revision:
            entry.state, entry.reason = "skipped", f"revision {live} differs from the reviewed {entry.revision}"
        elif users:
            entry.state, entry.reason = "skipped", f"{len(users)} pages transclude it now"
        else:
            entry.state = "pending"
            _write(run_dir, manifest)
            client.delete_page(entry.title, reason)
            entry.state = "deleted"
        _write(run_dir, manifest)
    return manifest


def restore_deletions(manifest_path: Path, client: DeletionClient, *, reason: str) -> DeletionManifest:
    """Undelete every page that the run deleted or may have deleted, and record each restoration."""
    manifest = read_manifest(manifest_path)
    for entry in manifest.entries:
        if entry.state not in {"deleted", "pending"}:
            continue
        if client.get_page_revision_ids([entry.title]).get(entry.title) is not None:
            if entry.state == "pending":
                entry.state, entry.reason = "skipped", "the request did not delete the page"
                _write(manifest_path.parent, manifest)
                continue
            raise ValueError(f"{entry.title} exists again. Compare it with {entry.text_file} by hand.")
        client.undelete_page(entry.title, reason)
        entry.state = "restored"
        _write(manifest_path.parent, manifest)
    return manifest


def read_manifest(path: Path) -> DeletionManifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    return DeletionManifest(
        reason=data["reason"],
        created_at=data["created_at"],
        entries=[DeletionEntry(**entry) for entry in data["entries"]],
    )


def _write(run_dir: Path, manifest: DeletionManifest) -> None:
    durable_write_text(run_dir / "manifest.json", json.dumps(asdict(manifest), indent=2, ensure_ascii=False) + "\n")
