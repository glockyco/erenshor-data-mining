"""Compare published local character lists, exported spawns and category indexes. Read only."""

import argparse
import html
import re
import sqlite3

import httpx
from preview_hubs import ROOT, api_response, call

from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository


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
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    path = ROOT / "variants/main/erenshor-main.sqlite"
    with DatabaseConnection(path, read_only=True) as db:
        rows = CharacterRepository(db).get_zone_roster_spawns()
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    names = dict(conn.execute("select stable_key,wiki_page_name from characters"))
    conn.close()
    failed = False
    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=60) as client:
        for page, cat, tiers in [("NPCs", "Characters", {"npc"}), ("Enemies", "Enemies", {"enemy", "boss", "elite"})]:
            target = page + "/Directory" if args.draft else page
            markup = call(client, "parse", page=target, prop="text")["text"]
            entries = [html.unescape(t) for t in re.findall(r'<strong><a [^>]+title="([^"]+)"', markup)]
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
            if args.draft:
                source = call(client, "parse", page=page, prop="wikitext")["wikitext"]
                source = re.sub(r"<!--.*?-->", "", source, flags=re.S)
                pattern = r"\|-\s*\|\[\[([^\]|]+)" if page == "NPCs" else r"File:[^\n]*?\|\s*\[\[([^\]|]+)"
                legacy = set(re.findall(pattern, source))
                print("Legacy", len(legacy), sorted(legacy - actual))
    if failed:
        raise SystemExit("Review roster drift")


if __name__ == "__main__":
    main()
