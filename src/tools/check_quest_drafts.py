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
import re
from pathlib import Path

from erenshor.infrastructure.wiki.rate_limit import JsonObject, MediaWikiRequestor

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "variants/main/wiki/quest-drafts"
API = "https://erenshor.wiki.gg/api.php"
KEYWORD = re.compile(r'<span style="color: #15e300;">\[[^\]<]+\]</span>')
FORBIDDEN = {
    r"\{\|": "table",
    r"\[\[Category:": "explicit category",
    r";": "semicolon",
    r"[\u2013\u2014\u2026\u2192\u2018\u2019\u201c\u201d]": "typographic character",
    r"\b(simply|just|be sure to|defeat|receive|carry)\b": "word the skill rules out",
    r"color: ?#(?!15e300)": "keyword colour",
    r"\|\s*(summary|image)\d": "chain parameter by position",
}
RENDER_ERRORS = ("Script error", "Lua error", "Missing ", "needs a source", "needs keywords")


def text_problems(title: str, text: str) -> list[str]:
    """The problems that the draft's text shows without rendering it."""
    problems: list[str] = []
    if not text.startswith("{{Quest data"):
        problems.append("does not start with Quest data")
    if f"'''{title}'''" not in text:
        problems.append("the lead does not bold the title")
    problems.extend(
        f"missing {part}" for part in ("{{Quest journal", "==Walkthrough==", "{{Quest step") if part not in text
    )
    # A page of several parts numbers the steps of each part from 1, under its own heading.
    for part in re.split(r"^===[^=].*===$", text, flags=re.MULTILINE):
        numbers = [int(number) for number in re.findall(r"^\|title=(\d+)\.", part, re.MULTILINE)]
        if numbers != list(range(1, len(numbers) + 1)):
            problems.append(f"step numbers {numbers}")
    prose = KEYWORD.sub("[keyword]", text)
    for pattern, label in FORBIDDEN.items():
        if found := re.search(pattern, prose, re.IGNORECASE):
            problems.append(f"{label}: {found.group(0)!r}")
    return problems


def render_problems(text: str, html: str) -> list[str]:
    """The problems that the draft shows when the live wiki renders it."""
    problems: list[str] = []
    plain = re.sub(r"<[^>]+>", " ", re.sub(r"<style.*?</style>", "", html, flags=re.DOTALL))
    for needle in RENDER_ERRORS:
        problems.extend(
            f"render says {found.group(0).strip()!r}"
            for found in re.finditer(re.escape(needle) + r"[^.<]{0,80}", plain)
        )
    if red := sorted(set(re.findall(r'class="new" title="([^"]+)"', html))):
        problems.append(f"red links {red}")
    wanted, steps = text.count("{{Quest step"), html.count('class="erenshor-quest-step-title"')
    if steps != wanted:
        problems.append(f"{steps} of {wanted} step cards")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("titles", nargs="+", help="Page titles of the drafts")
    titles: list[str] = parser.parse_args().titles
    texts = {title: (DRAFTS / f"{title}.wiki").read_text(encoding="utf-8") for title in titles}
    problems = {title: text_problems(title, text) for title, text in texts.items()}

    # The shared requestor keeps the bot etiquette and waits out the wiki's rate limits.
    requestor = MediaWikiRequestor(api_url=API, user_agent="erenshor-data-mining quest draft check")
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
            parsed = call(action="parse", text=text, title=title, prop="text|parsewarnings", contentmodel="wikitext")[
                "parse"
            ]
            problems[title].extend(render_problems(text, parsed["text"]))
            problems[title].extend(f"warning {warning!r}" for warning in parsed.get("parsewarnings", ()))
    finally:
        requestor.close()

    for title in titles:
        print(f"{title}: {'ok' if not problems[title] else ''}")
        for problem in problems[title]:
            print(f"  {problem}")
    if any(problems.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
