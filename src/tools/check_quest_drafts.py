#!/usr/bin/env python3
"""Check drafted quest articles against the live wiki without writing to it.

Each draft is `variants/main/wiki/quest-drafts/<page title>.wiki`. The script checks the text
rules of the `quest-articles` skill, that every linked page exists, and that the live modules
and data render the draft: no error message or module warning, such as a stable key that the
link catalog does not know, every step card, no red link. It prints one line per draft and one
per problem, and exits with 1 when it found a problem.

Usage:
    uv run python src/tools/check_quest_drafts.py "Kio's Papers" ...
"""

from __future__ import annotations

import argparse
import html as html_module
import re
from pathlib import Path

from erenshor.infrastructure.wiki.rate_limit import JsonObject, MediaWikiRequestor

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "variants/main/wiki/quest-drafts"
API = "https://erenshor.wiki.gg/api.php"
# Editors' Template:Keyword prints a keyword in the game's colour and brackets.
KEYWORD = re.compile(r"\{\{Keyword\|[^}|]+\}\}")
STABLE_KEY_PARAMETER = re.compile(r"^\|(?:subject|source|sources|stablekey)=.*$", re.MULTILINE)
# The number templates take stable keys, which are the game's names and not prose.
DATA_VALUE = re.compile(r"\{\{(?:Coords|Spawn chance|Respawn time|Drop chance)\|[^}]*\}\}")
FORBIDDEN = {
    r"\{\|": "table",
    r"\[\[Category:": "category inside the article",
    r";": "semicolon",
    r"[\u2013\u2014\u2026\u2192\u2018\u2019\u201c\u201d]": "typographic character",
    r"\b(simply|just|be sure to|defeat|receive|carry|holds?)\b": "word the skill rules out",
    r"<span style=": "styled span instead of {{Keyword}}",
    r"\|\s*(summary|image)\d": "chain parameter by position",
    r"\d\s?%|\bX -?\d+, Z -?\d+|\bone (catch )?in \d+": "typed number instead of a data template",
}
# Patterns of module errors. They word a missing value as "Missing quest data: ...", so a title
# such as A Missing Person is no error.
RENDER_ERRORS = ("Script error", "Lua error", r"Missing [a-z]", "needs a source", "needs keywords")
# Editors keep their categories at the top or the bottom of a page and may open it with
# a spoiler notice. The infobox adds Quests by itself.
LEADING_PARTS = re.compile(r"\A(?:(?:\[\[Category:[^\]]+\]\]|\{\{spoiler\}\})\n)+", re.IGNORECASE)
TRAILING_CATEGORIES = re.compile(r"(?:\n\[\[Category:[^\]]+\]\])+\s*\Z")
# A page title can add a kind to the quest name, such as "Wishlan's Hope (Quest)".
TITLE_KIND = re.compile(r" \(Quest\)\Z")


def text_problems(title: str, text: str) -> list[str]:
    """The problems that the draft's text shows without rendering it."""
    problems: list[str] = []
    if f"'''{TITLE_KIND.sub('', title)}'''" not in text:
        problems.append("the lead does not bold the title")
    text = TRAILING_CATEGORIES.sub("", LEADING_PARTS.sub("", text))
    # A disambiguation page lists the quests that share a name in the game and holds no quest.
    if "__DISAMBIG__" not in text:
        if not text.startswith("{{Quest data"):
            problems.append("does not start with Quest data")
        problems.extend(
            f"missing {part}" for part in ("{{Quest journal", "==Walkthrough==", "{{Quest step") if part not in text
        )
    numbers = [int(number) for number in re.findall(r"^\|title=(\d+)\.", text, re.MULTILINE)]
    if numbers != list(range(1, len(numbers) + 1)):
        problems.append(f"step numbers {numbers}")
    # Stable keys are the game's names, such as character:1 - memory of defeat, not prose.
    prose = DATA_VALUE.sub("[value]", STABLE_KEY_PARAMETER.sub("", KEYWORD.sub("[keyword]", text)))
    # Page titles are names, such as Rockshade Hold, so the word rules skip links.
    prose = re.sub(r"\[\[[^\]]*\]\]", "[link]", prose)
    for pattern, label in FORBIDDEN.items():
        if found := re.search(pattern, prose, re.IGNORECASE):
            problems.append(f"{label}: {found.group(0)!r}")
    return problems


def render_problems(text: str, html: str, *, live: bool = True) -> list[str]:
    """The problems that the draft shows when a wiki renders it.

    The local wiki holds only the pages that a preview loads, so its links to other articles are red.
    """
    problems: list[str] = []
    plain = re.sub(r"<[^>]+>", " ", re.sub(r"<style.*?</style>", "", html, flags=re.DOTALL))
    for needle in RENDER_ERRORS:
        problems.extend(
            f"render says {found.group(0).strip()!r}" for found in re.finditer(needle + r"[^.<]{0,80}", plain)
        )
    if live and (red := sorted(set(re.findall(r'class="new" title="([^"]+)"', html)))):
        problems.append(f"red links {red}")
    # The chain shows the way to a quest, so a quest that nothing leads to renders an empty section.
    if "{{Quest chain" in text and 'class="erenshor-quest-chain"' not in html:
        problems.append("Quest chain section without a chain")
    wanted, steps = text.count("{{Quest step"), html.count('class="erenshor-quest-step-title"')
    if steps != wanted:
        problems.append(f"{steps} of {wanted} step cards")
    problems.extend(_unshown_keywords(html))
    return problems


def _unshown_keywords(html: str) -> list[str]:
    """Keywords that a step tells the player to say but its dialogue foldout does not show."""
    problems: list[str] = []
    cards = re.split(r'<div class="erenshor-quest-step(?: erenshor-quest-step-optional)?">', html)[1:]
    for card in cards:
        title = re.search(r'class="erenshor-quest-step-title">(.*?)</div>', card, re.DOTALL)
        text, _, foldout = card.partition("erenshor-quest-foldout")
        said = set(re.findall(r"color:\s*#16ec00;?\">\[([^\]<]+)\]", html_module.unescape(text), re.IGNORECASE))
        # The game matches keywords in any case, and either side may escape an apostrophe.
        shown = html_module.unescape(foldout).lower()
        missing = sorted(word for word in said if f"[{word.lower()}]" not in shown)
        if missing:
            name = re.sub(r"<[^>]+>", "", title.group(1)).strip() if title else "a step"
            problems.append(f"{name!r} tells the player to say {missing} but its dialogue does not show it")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("titles", nargs="+", help="Page titles of the drafts")
    parser.add_argument(
        "--render-api",
        default=API,
        help="API that renders the drafts, such as the local wiki's http://localhost:8088/api.php once its "
        "preview holds templates or data that are not live yet. Links are still checked on the live wiki.",
    )
    arguments = parser.parse_args()
    titles: list[str] = arguments.titles
    texts = {title: (DRAFTS / f"{title}.wiki").read_text(encoding="utf-8") for title in titles}
    problems = {title: text_problems(title, text) for title, text in texts.items()}

    # The shared requestor keeps the bot etiquette and waits out the wiki's rate limits.
    requestor = MediaWikiRequestor(api_url=API, user_agent="erenshor-data-mining quest draft check")
    live = arguments.render_api == API
    renderer = (
        requestor
        if live
        else MediaWikiRequestor(api_url=arguments.render_api, user_agent="erenshor-data-mining quest draft check")
    )
    try:

        def call(**params: str) -> JsonObject:
            return requestor.post({"format": "json"}, data=params)

        targets: dict[str, list[str]] = {}
        for title, text in texts.items():
            for target in {found.strip() for found in re.findall(r"\[\[([^\]|#]+)", text)}:
                targets.setdefault(target, []).append(title)
        names = sorted(targets)
        for start in range(0, len(names), 40):
            pages = call(action="query", titles="|".join(names[start : start + 40]), redirects="1")["query"]["pages"]
            for page in pages:
                if page.get("missing"):
                    for title in targets.get(page["title"], ()):
                        problems[title].append(f"link to missing page [[{page['title']}]]")
        for title, text in texts.items():
            parsed = renderer.post(
                {"format": "json"},
                data={
                    "action": "parse",
                    "text": text,
                    "title": title,
                    "prop": "text|parsewarnings|categories",
                    "contentmodel": "wikitext",
                },
            )["parse"]
            problems[title].extend(render_problems(text, parsed["text"], live=live))
            problems[title].extend(f"warning {warning!r}" for warning in parsed.get("parsewarnings", ()))
            # The modules file every link and data problem under a "Pages with ..." maintenance category.
            problems[title].extend(
                f"maintenance category {category['category'].replace('_', ' ')!r}"
                for category in parsed.get("categories", ())
                if category["category"].startswith("Pages_with_")
            )
    finally:
        requestor.close()
        if renderer is not requestor:
            renderer.close()

    for title in titles:
        print(f"{title}: {'ok' if not problems[title] else ''}")
        for problem in problems[title]:
            print(f"  {problem}")
    if any(problems.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
