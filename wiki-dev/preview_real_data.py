"""Show pages in the warm local wiki with a variant's generated data instead of the fixtures.

`load` writes every generated data module and each given wikitext file as the page its file
name names, and copies the templates and pictures those pages lack from the live wiki, such as
editors' `Template:Keyword`. `restore` puts the pages back as they were, deletes the copied
templates and pictures and the data modules that the fixtures do not hold, and imports the
fixtures again.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from import_pages import api_url, build_manifest, csrf_token, delete_page, discover_pages, login

DATA_PREFIX = "Module:Erenshor/Data/"
STATE_RELATIVE_PATH = Path("wiki-dev/runtime/preview_real_data.json")
LIVE_URL = "https://erenshor.wiki.gg"
LIVE_ATTEMPTS = 4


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

    def missing_pictures(self, title: str) -> set[str]:
        """The files that the page uses and the local wiki lacks."""
        used = ["File:" + name for name in self.call(action="parse", page=title, prop="images")["parse"]["images"]]
        missing: set[str] = set()
        for start in range(0, len(used), 50):
            pages = self.call(action="query", titles="|".join(used[start : start + 50]))["query"]["pages"]
            missing.update(page["title"].removeprefix("File:") for page in pages if page.get("missing"))
        return missing

    def missing_templates(self, title: str) -> set[str]:
        """The templates that the page uses and the local wiki lacks."""
        used = self.call(action="parse", page=title, prop="templates")["parse"]["templates"]
        return {template["title"] for template in used if not template.get("exists")}

    def upload(self, name: str, content: bytes) -> None:
        response = self.client.post(
            self.endpoint,
            data={"action": "upload", "filename": name, "ignorewarnings": "1", "token": self.token, "format": "json"},
            files={"file": (name, content)},
        )
        response.raise_for_status()
        if response.json().get("upload", {}).get("result") != "Success":
            raise RuntimeError(f"Upload failed for {name}: {response.json()}")


@dataclass
class State:
    """What a preview replaced or added, so that restore can undo it."""

    path: Path
    pages: dict[str, str | None]
    pictures: list[str]

    @classmethod
    def read(cls, path: Path) -> State:
        stored = json.loads(path.read_text()) if path.exists() else {}
        return cls(path, stored.get("pages", {}), stored.get("pictures", []))

    def write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"pages": self.pages, "pictures": self.pictures}, indent=2, sort_keys=True))


def _live_picture(client: httpx.Client, name: str) -> bytes | None:
    """The picture of this name on the live wiki, or None when it has none."""
    url = f"{LIVE_URL}/wiki/Special:FilePath/{urllib.parse.quote(name)}"
    for _ in range(LIVE_ATTEMPTS):
        response = client.get(url, headers={"User-Agent": "erenshor-data-mining preview"}, follow_redirects=True)
        if response.status_code == httpx.codes.NOT_FOUND:
            return None
        if response.status_code != httpx.codes.TOO_MANY_REQUESTS:
            response.raise_for_status()
            return response.content
        time.sleep(float(response.headers.get("Retry-After", "5")))
    raise RuntimeError(f"The live wiki keeps refusing the picture {name}")


def _live_text(client: httpx.Client, title: str) -> str | None:
    """The wikitext of this page on the live wiki, or None when it has none."""
    url = f"{LIVE_URL}/index.php"
    for _ in range(LIVE_ATTEMPTS):
        response = client.get(
            url,
            params={"title": title, "action": "raw"},
            headers={"User-Agent": "erenshor-data-mining preview"},
            follow_redirects=True,
        )
        if response.status_code == httpx.codes.NOT_FOUND:
            return None
        if response.status_code != httpx.codes.TOO_MANY_REQUESTS:
            response.raise_for_status()
            return response.text
        time.sleep(float(response.headers.get("Retry-After", "5")))
    raise RuntimeError(f"The live wiki keeps refusing the page {title}")


def load(wiki: LocalWiki, root: Path, variant: str, drafts: list[Path]) -> None:
    lua = root / "variants" / variant / "wiki" / "lua" / "Erenshor" / "Data"
    modules = sorted(lua.rglob("*.lua"))
    if not modules:
        raise SystemExit(f"No generated data modules in {lua}. Run 'erenshor wiki generate-lua' first.")
    for path in modules:
        title = DATA_PREFIX + path.relative_to(lua).with_suffix("").as_posix()
        wiki.write(title, path.read_text(encoding="utf-8"), "Scribunto")
    state = State.read(root / STATE_RELATIVE_PATH)
    for path in drafts:
        title = path.stem
        # The first preview of a page records what it replaces, so that restore brings it back.
        if title not in state.pages:
            state.pages[title] = wiki.text(title)
            state.write()
        wiki.write(title, path.read_text(encoding="utf-8"), "wikitext")
    # Editors' templates live only on the live wiki. A copy is deleted again on restore.
    for template in sorted(set().union(*(wiki.missing_templates(path.stem) for path in drafts))):
        text = _live_text(wiki.client, template)
        if text is None:
            print(f"The live wiki has no page {template}.")
            continue
        if template not in state.pages:
            state.pages[template] = None
            state.write()
        wiki.write(template, text, "wikitext")
    missing = sorted(set().union(*(wiki.missing_pictures(path.stem) for path in drafts)))
    for name in missing:
        content = _live_picture(wiki.client, name)
        if content is None:
            print(f"The live wiki has no picture {name}.")
            continue
        wiki.upload(name, content)
        state.pictures.append(name)
        state.write()
    for path in drafts:
        wiki.call(action="purge", titles=path.stem, token=wiki.token)
    print(f"Wrote {len(modules)} data modules, {len(drafts)} pages and {len(state.pictures)} pictures.")


def restore(wiki: LocalWiki, root: Path) -> None:
    managed = set(build_manifest(root, discover_pages(root)))
    state = State.read(root / STATE_RELATIVE_PATH)
    for title, previous in state.pages.items():
        if title in managed:
            continue
        if previous is None:
            wiki.delete(title)
        else:
            wiki.write(title, previous, "wikitext")
    for name in state.pictures:
        wiki.delete("File:" + name)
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
    state.path.unlink(missing_ok=True)
    subprocess.run([sys.executable, str(root / "wiki-dev" / "import_pages.py"), "--root", str(root)], check=True)
    print(
        f"Restored {len(state.pages)} pages, deleted {len(state.pictures)} pictures and {deleted} data modules "
        "that the fixtures do not hold."
    )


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
