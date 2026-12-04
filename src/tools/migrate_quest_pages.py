#!/usr/bin/env python3
"""Turn drafted quest articles into a reviewed page-edit file for `erenshor wiki apply-page-edits`.

Each draft is `variants/main/wiki/quest-drafts/<page title>.wiki`. The script reads the live text of
each title. An existing page gets one replacement of its whole live text, so the guarded edit fails if
someone edited the page after the fetch. A missing page gets a `create`. The `quest-articles` skill
describes how to research and write the drafts. A draft of a page that already has step cards must
keep every section heading of the live page, because a section that someone added there after the
draft was written would otherwise be deleted.

Usage:
    uv run python src/tools/migrate_quest_pages.py --output variants/main/wiki/quest-batch-1.toml "Kio's Papers" ...
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "variants/main/wiki/quest-drafts"
API = "https://erenshor.wiki.gg/api.php"


def live_texts(titles: list[str]) -> dict[str, str | None]:
    """Return each title's current wikitext, or None when the page does not exist. Redirects count as text."""
    result: dict[str, str | None] = {}
    with httpx.Client(timeout=60, headers={"User-Agent": "erenshor-data-mining quest migration"}) as client:
        for start in range(0, len(titles), 50):
            chunk = titles[start : start + 50]
            data = client.get(
                API,
                params={
                    "action": "query",
                    "prop": "revisions",
                    "rvprop": "content",
                    "rvslots": "main",
                    "titles": "|".join(chunk),
                    "format": "json",
                    "formatversion": 2,
                },
            ).json()["query"]
            normalized = {entry["to"]: entry["from"] for entry in data.get("normalized", [])}
            for page in data["pages"]:
                title = normalized.get(page["title"], page["title"])
                result[title] = None if page.get("missing") else page["revisions"][0]["slots"]["main"]["content"]
    missing = [title for title in titles if title not in result]
    if missing:
        raise SystemExit(f"The wiki returned no page for: {', '.join(missing)}")
    return result


def quoted(value: str) -> str:
    # JSON's basic string escapes are valid TOML basic strings. TOML forbids a literal DEL.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007F")


def _headings(text: str) -> list[str]:
    return re.findall(r"^(==+[^=\n]+==+)\s*$", text, re.MULTILINE)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("titles", nargs="+", help="Page titles with a draft in quest-drafts/")
    parser.add_argument("--output", type=Path, required=True, help="Page-edit TOML to write")
    parser.add_argument("--summary", default="Rewrite the quest page as step cards with data from the game")
    args = parser.parse_args()

    drafts = {title: (DRAFTS / f"{title}.wiki").read_text(encoding="utf-8") for title in args.titles}
    live = live_texts(args.titles)
    dropped = {
        title: headings
        for title, current in live.items()
        if current is not None and "{{Quest step" in current
        if (headings := sorted(set(_headings(current)) - set(_headings(drafts[title]))))
    }
    if dropped:
        lines = [f"  {title}: {', '.join(headings)}" for title, headings in dropped.items()]
        raise SystemExit("These drafts drop sections that the live pages have. Update the drafts:\n" + "\n".join(lines))
    out = []
    for title, draft in drafts.items():
        out += ["[[pages]]", f"title = {quoted(title)}", f"summary = {quoted(args.summary)}"]
        current = live[title]
        if current is None:
            out += [f"create = {quoted(draft)}", ""]
        else:
            out += ["", "[[pages.replace]]", f"old = {quoted(current)}", f"new = {quoted(draft)}", ""]
    args.output.write_text("\n".join(out), encoding="utf-8")
    created = [title for title in args.titles if live[title] is None]
    print(f"Wrote {len(drafts)} pages to {args.output}, {len(created)} to create: {', '.join(created) or 'none'}")


if __name__ == "__main__":
    main()
