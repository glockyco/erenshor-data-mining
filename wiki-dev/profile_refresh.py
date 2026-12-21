"""Rehearse character stat updates without saving changes. Never write to MediaWiki."""

import argparse
import hashlib
import json
from pathlib import Path

import httpx
import mwparserfromhell
from character_profiles import DATABASE, REVIEW

from erenshor.application.wiki.generators.sections.character import CharacterSectionGenerator
from erenshor.domain.enriched_data.character import EnrichedCharacterData
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository
from erenshor.infrastructure.database.repositories.spawn_points import SpawnPointRepository

# Deliberately exclude anything with prose, level, placement or cross-section dependencies.
FIELDS = frozenset(
    [
        "health",
        "mana",
        "ac",
        "strength",
        "endurance",
        "dexterity",
        "agility",
        "intelligence",
        "wisdom",
        "charisma",
        "magic",
        "poison",
        "elemental",
        "void",
    ]
)


def parse(text: str, name: str):
    code = mwparserfromhell.parse(text)
    found = [t for t in code.filter_templates() if t.name.matches(name)]
    container = code
    if name == "Character profile":
        wrappers = [
            tag
            for tag in code.filter_tags(recursive=False)
            if tag.tag == "div" and tag.has("class") and tag.get("class").value == "cp-profile"
        ]
        if len(wrappers) != 1:
            raise ValueError("Missing or duplicate profile wrapper")
        container = wrappers[0].contents
    if len(found) != 1 or found[0] not in container.filter_templates(recursive=False):
        raise ValueError(f"Expected one top-level {name}")
    template = found[0]
    keys = [str(p.name).strip() for p in template.params]
    if len(keys) != len(set(keys)) or not template.has("stablekey", ignore_empty=True):
        raise ValueError("Missing identity or duplicate parameter")
    return code, template


def identity(template) -> str:
    return str(template.get("stablekey").value).strip()


def merge(previous: str, current: str, generated: str) -> str:
    """Three-way merge only previously present scalar facts, preserving article formatting."""
    _, base = parse(previous, "Character")
    code, target = parse(current, "Character profile")
    _, source = parse(generated, "Character")
    if len({identity(t) for t in (base, target, source)}) != 1:
        raise ValueError("Different character")
    for field in sorted(FIELDS):
        old, user, new = (str(t.get(field).value).strip() if t.has(field) else "" for t in (base, target, source))
        if new in {old, user}:
            continue
        if not old or not new or user != old:
            raise ValueError(f"Review {identity(base)} field {field}")
        param = target.get(field)
        param.value = str(param.value).replace(user, new, 1)
    return str(code)


def rehearse(snapshot: Path) -> None:
    changes = json.loads(snapshot.read_text())["changes"]
    with DatabaseConnection(DATABASE, read_only=True) as db:
        entities = {c.stable_key: c for c in CharacterRepository(db).get_characters_for_wiki_generation()}
        spawns = SpawnPointRepository(db)
        generator = CharacterSectionGenerator()
        for title, info in REVIEW.items():
            entry = changes[title]
            original = entry["before"]
            if hashlib.sha256(original.encode()).hexdigest() != info["source"]:
                raise ValueError(f"Unreviewed source for {title}")
            key = identity(parse(original, "Character")[1])
            data = EnrichedCharacterData(entities[key], spawns.get_spawn_info_for_character(key), [])
            generated = generator.generate_template(data, title)
            baseline = entry["after"]
            current = baseline + "\n== Notes ==\nA contributor's [[link]] and {{ItemLink|stablekey=item:test}}."
            result = merge(original, current, generated)
            if result != current:
                raise ValueError(f"Review stat drift in {title}")
            print(f"PASS {title}")


def generated_profiles(database, keys):
    with DatabaseConnection(database, read_only=True) as db:
        entities = {c.stable_key: c for c in CharacterRepository(db).get_characters_for_wiki_generation()}
        spawns = SpawnPointRepository(db)
        generator = CharacterSectionGenerator()
        return {
            title: generator.generate_template(
                EnrichedCharacterData(entities[key], spawns.get_spawn_info_for_character(key), []), title
            )
            for title, key in keys.items()
        }


def compare_builds(previous: Path, database: Path, pages: dict[str, str]) -> list[str]:
    """Use independent exports as generator baselines. Only the current page owns prose."""
    keys = {title: identity(parse(text, "Character profile")[1]) for title, text in pages.items()}
    for title, key in keys.items():
        if REVIEW[title]["article_key"] != key:
            raise ValueError(f"Check identity of {title}")
    before = generated_profiles(previous, keys)
    after = generated_profiles(database, keys)
    changed = []
    for title, current in pages.items():
        old, new = before[title], after[title]
        candidate = merge(old, current, new)
        if candidate != current:
            changed.append(title)
            if merge(new, candidate, old) != current:
                raise ValueError(f"Reversal changed independent edits on {title}")
        if merge(old, candidate, new) != candidate:
            raise ValueError(f"Repeated merge changed {title}")
    return changed


def check_saved(previous):
    from refresh_export import revisions

    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=60) as client:
        saved = revisions(client, sorted(REVIEW))
        if saved.keys() != REVIEW.keys():
            raise ValueError("Check missing or normalized character titles")
        changed = compare_builds(previous, DATABASE, {title: text for title, (_, text) in saved.items()})
        if saved != revisions(client, sorted(REVIEW)):
            raise ValueError("Profile revisions changed during rehearsal")
        print(f"Checked {len(saved)} profiles. Review scalar changes in {changed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("snapshot", type=Path, nargs="?")
    source.add_argument("--previous-db", type=Path, help="Compare two generated builds against saved wiki-dev profiles")
    args = parser.parse_args()
    if args.previous_db:
        check_saved(args.previous_db)
    else:
        rehearse(args.snapshot)
