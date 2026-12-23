"""Validate the candidate Quest areas and QuestList together on a local MediaWiki."""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "wiki/templates/Quest areas.wiki"
MODULE = ROOT / "wiki/modules/Erenshor/QuestList.lua"


def render(client: httpx.Client, template: str, module: str, title: str = "Quests") -> str:
    # TemplateSandbox substitutes the candidate Lua module. Parse the transcluded
    # body as the root text so the two candidates need no temporary wiki edits.
    body = template.split("<includeonly>", 1)[1].split("</includeonly>", 1)[0]
    body = body.replace("{{{directory|}}}", "yes" if title == "Zones" else "")
    body = body.replace("{{{article|}}}", "" if title in {"Zones", "Quests"} else "links")
    response = client.post(
        "/api.php",
        data={
            "action": "parse",
            "format": "json",
            "formatversion": 2,
            "title": title,
            "text": body,
            "contentmodel": "wikitext",
            "prop": "text",
            "templatesandboxtitle": "Module:Erenshor/QuestList",
            "templatesandboxtext": module,
            "templatesandboxcontentmodel": "Scribunto",
            "templatesandboxcontentformat": "text/plain",
        },
    )
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise ValueError(data["error"])
    return str(data["parse"]["text"])


def validate(client: httpx.Client, template: str, module: str) -> set[str]:
    text = render(client, template, module)
    issues = re.findall(r'class="erenshor-missing-data">([^<]+)', text)
    if issues:
        raise ValueError("Quest Journal validation failed:\n" + "\n".join(map(html.unescape, issues)))
    keys = re.findall(r'class="jr-row" data-quest="([^"]+)"', text)
    if not keys or len(set(keys)) != len(keys) or 'class="error' in text or 'class="scribunto-error' in text:
        raise ValueError("Quest Journal must render unique quest cards without parser errors")
    return set(keys)


def exercise(client: httpx.Client) -> None:
    template, module = TEMPLATE.read_text(), MODULE.read_text()
    keys = validate(client, template, module)
    objective = "quest:clearbonepits > zone:bonepits"
    broken = template.replace(objective, "quest:removed > zone:bonepits")
    broken = broken.replace("Clearing the Bonepits\n", "Retired title\n")
    broken = broken.replace("Kio's Papers\n", "Kio's Papers\nKio's Papers\n")
    broken = broken.replace("|other;Quests.png", "|zone:missing;Quests.png")
    try:
        validate(client, broken, module)
    except ValueError as exc:
        for clue in ("quest:removed", "Retired title", "Duplicate quest home", "zone:missing", "fallback area"):
            if clue not in str(exc):
                raise AssertionError(f"Missing diagnostic {clue}: {exc}") from exc
    else:
        raise AssertionError("Invalid reference passed validation")
    journal = render(client, broken, module)
    actual = re.findall(r'class="jr-row" data-quest="([^"]+)"', journal)
    if set(actual) != keys or len(actual) != len(keys):
        raise AssertionError("Bad editorial data lost or duplicated quest records")
    for title, expected in (("Zones", 'data-scene="Bonepits"'), ("The Bonepits", "Quests#The_Bonepits")):
        text = render(client, broken, module, title)
        if expected not in text or "jr-maintenance" in text or 'class="error' in text:
            raise AssertionError(f"Invalid quest data disrupted {title}")
    print(f"PASS {len(keys)} unique quests, invalid entries isolated in all three views")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()
    with httpx.Client(base_url=f"http://localhost:{args.port}", trust_env=False, timeout=60) as client:
        exercise(client)
