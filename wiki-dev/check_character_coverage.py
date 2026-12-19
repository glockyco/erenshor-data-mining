"""Compare published local character lists, exported spawns and category indexes. Read only."""

import argparse
import html
import json
import re
import sqlite3
from html.parser import HTMLParser
from pathlib import Path

import httpx
from preview_hubs import ROOT, api_response, call

from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository


class RosterLinks(HTMLParser):
    """Read the character heading in each card, excluding guides and zones."""

    def __init__(self):
        super().__init__()
        self.entries = []
        self.depth = 0
        self.heading = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "div" and (self.depth or "people-card" in attributes.get("class", "").split()):
            self.depth += 1
        if tag == "strong" and self.depth:
            self.heading = True
        if tag == "a" and self.heading:
            self.entries.append(attributes["title"])

    def handle_endtag(self, tag):
        if tag == "div" and self.depth:
            self.depth -= 1
        if tag == "strong":
            self.heading = False


def members(client, category):
    titles = set()
    extra = {}
    while True:
        response = api_response(
            client, "query", list="categorymembers", cmtitle="Category:" + category, cmnamespace=0, cmlimit=500, **extra
        )
        titles.update(p["title"] for p in response["query"]["categorymembers"])
        if "continue" not in response:
            return titles
        extra = response["continue"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Pre-migration preview plan containing both original articles")
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text())["changes"] if args.baseline else {}
    path = ROOT / "variants/main/erenshor-main.sqlite"
    with DatabaseConnection(path, read_only=True) as db:
        rows = CharacterRepository(db).get_zone_roster_spawns()
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    names = dict(conn.execute("select stable_key,wiki_page_name from characters"))
    conn.close()
    failed = False
    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=60) as client:
        redirects = call(client, "query", titles="Enemies/Directory|NPCs/Directory", redirects=1)
        if {r["from"]: r["to"] for r in redirects.get("redirects", [])} != {
            "Enemies/Directory": "Enemies",
            "NPCs/Directory": "NPCs",
        }:
            raise SystemExit("Trial directory redirects changed")
        if "Vendors" in baseline:
            services = call(client, "parse", page="Vendors", prop="text")["text"]
            old = set(re.findall(r"\|-\s*\|\[\[([^\]|]+)", baseline["Vendors"]["before"]))
            linked = {html.unescape(t) for t in re.findall(r'<a [^>]+title="([^"]+)"', services)}
            if not old or old - linked:
                raise SystemExit(f"Review legacy vendor links {sorted(old - linked)}")
            print("Legacy vendor links", len(old))
        for page, cat, tiers in [("NPCs", "Characters", {"npc"}), ("Enemies", "Enemies", {"enemy", "boss", "elite"})]:
            markup = call(client, "parse", page=page, prop="text")["text"]
            links = RosterLinks()
            links.feed(markup)
            links.close()
            entries = links.entries
            expected = {names[r["character"]] for r in rows if r["tier"] in tiers}
            actual = set(entries)
            if not expected or actual != expected or len(entries) != len(actual):
                print(
                    "Missing",
                    sorted(expected - actual),
                    "unexpected",
                    sorted(actual - expected),
                    "duplicates",
                    len(entries) - len(actual),
                )
                failed = True
            index = members(client, cat)
            print(page, len(expected), len(entries))
            print("Index only", sorted(index - actual))
            print("Roster only", sorted(actual - index))
            if actual - index:
                failed = True
            if baseline:
                source = baseline[page]["before"]
                source = re.sub(r"<!--.*?-->", "", source, flags=re.S)
                pattern = r"\|-\s*\|\[\[([^\]|]+)" if page == "NPCs" else r"File:[^\n]*?\|\s*\[\[([^\]|]+)"
                legacy = set(re.findall(pattern, source))
                print("Legacy", len(legacy), sorted(legacy - actual))
    if failed:
        raise SystemExit("Review roster drift")


if __name__ == "__main__":
    main()
