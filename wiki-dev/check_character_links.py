"""Check the candidate map resolver against wiki-dev's actual catalog without writing pages."""

import html
import json
import re
import sqlite3
from collections import Counter
from urllib.parse import parse_qs, urlsplit

import httpx
from preview_hubs import ROOT, WIKI, call

from erenshor.application.wiki.generators.pages.zones import load_map_keys
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository

PROBE = """
function p.inspectMaps()
    local results = {}
    assert(p.map({args={zone="A & B"}}) == "[https://erenshor.compendiums.org/map?sel=zone%3AA+%26+B Map]")
    assert(p.map({args={stablekey="character:absent"}}) == "")
    for key, record in pairs(mw.loadData("Module:Erenshor/Data/Links").byKey) do
        if record.kind == "character" or record.kind == "item" then
            local link = p.map({args={stablekey=key}})
            local url = p.mapUrl(key)
            assert(link == (url and ("[" .. url .. " View on the interactive map]") or ""), key)
        end
        if record.kind == "character" then
            results[key] = p.mapUrl(key) or ""
        end
    end
    return "<pre>" .. mw.text.nowiki(mw.text.jsonEncode(results)) .. "</pre>"
end
return p
"""


def main():
    path = ROOT / "variants/main/erenshor-main.sqlite"
    scenes = load_map_keys(ROOT / "src/maps/src/lib/data/zone-positions.json")
    with DatabaseConnection(path, read_only=True) as db:
        expected = CharacterRepository(db).get_map_selections(scenes)
    module = (WIKI / "modules/Erenshor/Link.lua").read_text().rstrip()
    assert module.endswith("return p")
    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=60) as client:
        body = call(
            client,
            "parse",
            title="Character preview",
            text="{{#invoke:Erenshor/Link|inspectMaps}}",
            prop="text",
            templatesandboxtitle="Module:Erenshor/Link",
            templatesandboxtext=module.removesuffix("return p") + PROBE,
            templatesandboxcontentmodel="Scribunto",
        )["text"]
    match = re.search(r"<pre[^>]*>(.*?)</pre>", body, re.S)
    if not match:
        raise RuntimeError(body[:600])
    urls = json.loads(html.unescape(match[1]))
    actual = {}
    for key, url in urls.items():
        if not url:
            continue
        parts = urlsplit(url)
        assert parts.netloc == "erenshor.compendiums.org" and parts.path == "/map" and parts.scheme == "https", url
        (selection,) = parse_qs(parts.query)["sel"]
        actual[key] = selection
    print(len(urls), "character records,", len(urls) - len(actual), "without map links")
    print(Counter(v.partition(":")[0] for v in actual.values()))
    diff = set(actual.items()) ^ set(expected.items())
    if diff:
        raise SystemExit(f"{len(diff)} map differences: {sorted(diff)[:10]}")
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
        for table in (
            "quest_character_roles",
            "character_dialogs",
            "vendor_offers",
            "character_faction_modifiers",
            "character_attack_spells",
            "character_attack_skills",
            "character_summons",
            "character_ae_events",
        ):
            print(table, conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
        print(
            "Conditional offers",
            conn.execute("SELECT COUNT(*) FROM vendor_offers WHERE offer_kind='quest_unlock'").fetchone()[0],
        )


if __name__ == "__main__":
    main()
