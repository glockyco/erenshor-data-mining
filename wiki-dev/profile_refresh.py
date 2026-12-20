"""Rehearse character stat updates offline. Never write to MediaWiki."""

import argparse
import hashlib
import json
from pathlib import Path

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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    rehearse(parser.parse_args().snapshot)
