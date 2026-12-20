"""Run one release batch at a time with revision guards and a durable write journal."""

import fcntl
import json
import os
from contextlib import contextmanager

from release_bundle import BATCHES, load, signature, verified

from erenshor.infrastructure.wiki.client import MediaWikiUploadWarningError


@contextmanager
def exclusive(path):
    with path.with_suffix(".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def save(path, state):
    temp = path.with_suffix(".tmp")
    with temp.open("w") as stream:
        json.dump(state, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def rev(page):
    return page.revision.revision_id if page.revision else None


def verify_page(title, row, page, file_hash, after):
    expected = row["proposed" if after else "before"]
    if page.source_text != expected or (rev(page) is None) != (expected is None):
        raise ValueError(f"Different content at {title}")
    if file_hash != (row["file"] if after else None):
        raise ValueError(f"Different binary at {title}")


def inspect(client, rows):
    pages = client.get_page_snapshots(list(rows), assertion="user", assert_user=client.edit_account)
    files = [t for t, row in rows.items() if row["file"]]
    uploads = client.get_file_uploads(files) if files else {}
    if pages.keys() != rows.keys():
        raise ValueError("Incomplete page inventory")
    return {t: (p, uploads[t].sha1 if t in uploads else None) for t, p in pages.items()}


def plan(client, rows, path, hosted):
    if path.exists():
        raise ValueError("Use a new journal")
    bases = {}
    for t, (page, file_hash) in inspect(client, rows).items():
        verify_page(t, rows[t], page, file_hash, False)
        if hosted and rev(page) != rows[t]["base"]:
            raise ValueError(f"Different hosted revision at {t}")
        bases[t] = rev(page)
    save(
        path,
        {
            "signature": signature(rows),
            "api": client.api_url,
            "base": bases,
            "written": {},
            "restored": {},
            "pending": None,
            "reversing": False,
        },
    )


def current(state, title):
    return state["restored"].get(title, state["written"].get(title, state["base"][title]))


def verify_all(client, rows, state):
    for t, (page, file_hash) in inspect(client, rows).items():
        verify_page(t, rows[t], page, file_hash, t in state["written"] and t not in state["restored"])
        if rev(page) != current(state, t):
            raise ValueError(f"Revision changed at {t}")


def remaining(rows, state, undo):
    if not undo and state["reversing"]:
        raise ValueError("Cannot resume forward after rollback")
    if undo:
        return [t for t in reversed(rows) if t in state["written"] and t not in state["restored"]]
    return [t for t in rows if t not in state["written"]]


def upload(client, folder, t, row, summary, *, hosted):
    path = folder / "media" / row["file"]
    if verified(path, row["file"]) != row["sha256"]:
        raise ValueError(f"Media drift for {t}")
    try:
        result = client.upload_file(str(path), t[5:], summary, text=row["proposed"])
    except MediaWikiUploadWarningError as exc:
        # Rehearsals use a disposable mirror with the previous rehearsal in deleted history.
        if (
            hosted
            or not exc.filekey
            or not exc.warnings
            or not set(exc.warnings) <= {"was-deleted", "duplicate-archive"}
        ):
            raise
        page, file_hash = inspect(client, {t: row})[t]
        verify_page(t, row, page, file_hash, False)
        result = client.confirm_upload(exc.filekey, t[5:], summary, text=row["proposed"])
    if result.get("result") != "Success":
        raise RuntimeError(f"No upload receipt for {t}")


def write(client, folder, title, row, page, *, undo, hosted):
    text = row["before" if undo else "proposed"]
    summary = ("Restore previous version" if undo else "Update Erenshor wiki") + " (" + row["batch"] + ")"
    if text is None:
        client.delete_page(title, summary)
        return None
    if row["file"]:
        upload(client, folder, title, row, summary, hosted=hosted)
        return None
    opts = {
        "summary": summary,
        "assertion": "user",
        "assert_user": client.edit_account,
        "bot": hosted and row["role"] == "bot",
        "minor": False,
    }
    if title.startswith("Template:") and title.endswith(".css"):
        opts["content_model"] = "sanitized-css"
    if page.revision:
        return client.safe_edit_page(title, text, page.revision, **opts)
    return client.safe_create_page(title, text, page.start_timestamp, **opts)


def record(client, path, state, title, row, *, undo, receipt=None):
    page, file_hash = inspect(client, {title: row})[title]
    verify_page(title, row, page, file_hash, not undo)
    if receipt is not None and rev(page) != receipt:
        raise ValueError(f"Different write receipt at {title}")
    if page.revision and (
        page.revision.parent_revision_id != (current(state, title) or 0) or page.revision.user != client.edit_account
    ):
        raise ValueError(f"Check parent and author for {title}")
    state["restored" if undo else "written"][title] = rev(page)
    state["pending"] = None
    save(path, state)


def guard_removal(client, title, row, page):
    # Deleting by title removes the entire history, including later binary uploads
    # that need not have created a new file-description revision.
    if not page.revision or page.revision.parent_revision_id != 0:
        raise ValueError(f"Unexpected revision history at {title}")
    if row["file"]:
        versions = client.get_file_versions(title, limit=2)
        if len(versions) != 1 or versions[0].sha1 != row["file"] or versions[0].user != page.revision.user:
            raise ValueError(f"Unexpected file history at {title}")


def step(client, folder, path, state, title, *, row, undo, hosted):
    page, file_hash = inspect(client, {title: row})[title]
    verify_page(title, row, page, file_hash, undo)
    if rev(page) != current(state, title):
        raise ValueError(f"Concurrent revision at {title}")
    if undo and row["base"] is None:
        guard_removal(client, title, row, page)
    state["pending"] = {"title": title, "undo": undo}
    state["reversing"] = undo
    save(path, state)
    if hosted and row["role"] == "browser":
        raise RuntimeError(f"Browser checkpoint for {title}. Check the diff, then reconcile the saved revision.")
    receipt = write(client, folder, title, row, page, undo=undo, hosted=hosted)
    record(client, path, state, title, row, undo=undo, receipt=receipt)
    print("restored" if undo else "verified", title, flush=True)


def checked_state(path, rows, api):
    state = load(path)
    if state["api"] != api or state["signature"] != signature(rows) or state["base"].keys() != rows.keys():
        raise ValueError("Wrong journal, origin or bundle")
    return state


def next_batch(rows, state, undo):
    todo = remaining(rows, state, undo)
    if not todo:
        return []
    name = rows[todo[0]]["batch"]
    if name not in BATCHES:
        raise ValueError(name)
    return [t for t in todo if rows[t]["batch"] == name]
