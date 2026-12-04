"""Show pages in the warm local wiki with a variant's generated data instead of the fixtures.

`load` writes every generated data module and each given wikitext file as the page its file
name names. `restore` puts the pages back as they were, deletes the data modules that the
fixtures do not hold, and imports the fixtures again.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from import_pages import api_url, build_manifest, csrf_token, delete_page, discover_pages, login

DATA_PREFIX = "Module:Erenshor/Data/"
STATE_RELATIVE_PATH = Path("wiki-dev/runtime/preview_real_data.json")


@dataclass(frozen=True)
class LocalWiki:
    client: httpx.Client
    endpoint: str
    token: str

    def call(self, **data: str) -> dict[str, Any]:
        response = self.client.post(self.endpoint, data=data | {"format": "json", "formatversion": "2"})
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        if "error" in payload:
            raise RuntimeError(f"{data.get('action')} failed for {data.get('title')}: {payload['error']}")
        return payload

    def write(self, title: str, text: str, model: str) -> None:
        self.call(action="edit", title=title, text=text, contentmodel=model, summary="Preview", token=self.token)
        self.call(action="purge", titles=title, token=self.token)

    def text(self, title: str) -> str | None:
        pages = self.call(action="query", prop="revisions", rvprop="content", rvslots="main", titles=title)
        page = pages["query"]["pages"][0]
        return None if page.get("missing") else str(page["revisions"][0]["slots"]["main"]["content"])

    def delete(self, title: str) -> None:
        delete_page(self.client, self.endpoint, self.token, title)


def _read_state(path: Path) -> dict[str, str | None]:
    state: dict[str, str | None] = json.loads(path.read_text()) if path.exists() else {}
    return state


def load(wiki: LocalWiki, root: Path, variant: str, drafts: list[Path]) -> None:
    lua = root / "variants" / variant / "wiki" / "lua" / "Erenshor" / "Data"
    modules = sorted(lua.rglob("*.lua"))
    if not modules:
        raise SystemExit(f"No generated data modules in {lua}. Run 'erenshor wiki generate-lua' first.")
    for path in modules:
        title = DATA_PREFIX + path.relative_to(lua).with_suffix("").as_posix()
        wiki.write(title, path.read_text(encoding="utf-8"), "Scribunto")
    state_path = root / STATE_RELATIVE_PATH
    state = _read_state(state_path)
    for path in drafts:
        title = path.stem
        # The first preview of a page records what it replaces, so that restore brings it back.
        if title not in state:
            state[title] = wiki.text(title)
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps(state, indent=2, sort_keys=True))
        wiki.write(title, path.read_text(encoding="utf-8"), "wikitext")
    print(f"Wrote {len(modules)} data modules and {len(drafts)} pages.")


def restore(wiki: LocalWiki, root: Path) -> None:
    managed = set(build_manifest(root, discover_pages(root)))
    state_path = root / STATE_RELATIVE_PATH
    state = _read_state(state_path)
    for title, previous in state.items():
        if title in managed:
            continue
        if previous is None:
            wiki.delete(title)
        else:
            wiki.write(title, previous, "wikitext")
    deleted = 0
    query = {"list": "allpages", "apnamespace": "828", "apprefix": "Erenshor/Data/", "aplimit": "max"}
    while True:
        payload = wiki.call(action="query", **query)
        for page in payload["query"]["allpages"]:
            if page["title"] not in managed:
                wiki.delete(page["title"])
                deleted += 1
        if "continue" not in payload:
            break
        query |= payload["continue"]
    state_path.unlink(missing_ok=True)
    subprocess.run([sys.executable, str(root / "wiki-dev" / "import_pages.py"), "--root", str(root)], check=True)
    print(f"Restored {len(state)} pages and deleted {deleted} data modules that the fixtures do not hold.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8088", help="Local wiki base URL")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root")
    parser.add_argument("--username", default="WikiSysop", help="Local wiki username")
    parser.add_argument("--password", default="DevWikiPassword-2026", help="Local wiki password")
    commands = parser.add_subparsers(dest="command", required=True)
    loading = commands.add_parser("load", help="Write the generated data modules and the given pages")
    loading.add_argument("--variant", default="main", help="Variant whose generated Lua to load")
    loading.add_argument("pages", nargs="*", type=Path, help="Wikitext files, each named after its page title")
    commands.add_parser("restore", help="Bring back the fixtures and the pages as they were")
    args = parser.parse_args()

    endpoint = api_url(args.base_url)
    with httpx.Client(timeout=120.0) as client:
        login(client, endpoint, args.username, args.password)
        wiki = LocalWiki(client, endpoint, csrf_token(client, endpoint))
        if args.command == "load":
            load(wiki, args.root, args.variant, args.pages)
        else:
            restore(wiki, args.root)


if __name__ == "__main__":
    main()
