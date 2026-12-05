"""Build the deterministic semantic-link identity catalog for wiki Lua data."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, TypeGuard, cast

from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.domain.entities.item_kind import classify_item_kind
from erenshor.domain.value_objects.wiki_filename import picture_file_title
from erenshor.domain.value_objects.wiki_link import class_stable_key

if TYPE_CHECKING:
    from erenshor.domain.entities.character import Character
    from erenshor.domain.entities.item import Item
    from erenshor.domain.entities.quest import Quest
    from erenshor.domain.entities.skill import Skill
    from erenshor.domain.entities.spell import Spell
    from erenshor.domain.entities.stance import Stance
    from erenshor.domain.entities.zone import Zone
    from erenshor.domain.value_objects.item_public_view import PublicPlace, PublicSource

LuaData = dict[str, object]


@dataclass(frozen=True, slots=True)
class LinkCatalogEntry:
    """One immutable semantic identity record.

    These seven primitive fields are the sole payload used in the generated
    catalog and its digest.  ``None`` is meaningful for subtype, image and map_selection.

    ``map_selection`` is the value of the interactive map's ``sel`` parameter that shows the
    identity: ``marker:<spawn point>`` for a character at one spawn point, ``npc:<name>`` or
    ``enemy:<name>`` for a character at several, and ``item:<item key>`` for an item with a source
    the map marks. An identity the map does not show has none.
    """

    key: str
    kind: str
    subtype: str | None
    name: str
    page: str
    image: str | None
    map_selection: str | None = None

    def primitive(self) -> dict[str, object]:
        """Return the canonical seven-field primitive representation."""
        return {
            "key": self.key,
            "kind": self.kind,
            "subtype": self.subtype,
            "name": self.name,
            "page": self.page,
            "image": self.image,
            "mapSelection": self.map_selection,
        }


class _LinkEntity(Protocol):
    @property
    def stable_key(self) -> str: ...

    @property
    def display_name(self) -> str | None: ...

    @property
    def wiki_page_name(self) -> str | None: ...

    @property
    def image_name(self) -> str | None: ...


class ItemDataRepository(Protocol):
    def get_items_for_wiki_generation(self) -> Sequence[Item]: ...

    def get_items_for_link_catalog(self) -> Sequence[Item]: ...


class CharacterDataRepository(Protocol):
    def get_characters_for_wiki_generation(self) -> Sequence[Character]: ...

    def get_map_selections(self, map_scenes: Collection[str]) -> dict[str, str]: ...


class QuestDataRepository(Protocol):
    def get_quests_for_wiki_generation(self) -> Sequence[Quest]: ...


class ZoneDataRepository(Protocol):
    def get_all_zones(self) -> Sequence[Zone]: ...


class SpellDataRepository(Protocol):
    def get_spells_for_wiki_generation(self) -> Sequence[Spell]: ...


class SkillDataRepository(Protocol):
    def get_skills_for_wiki_generation(self) -> Sequence[Skill]: ...


class StanceDataRepository(Protocol):
    def get_all(self) -> Sequence[Stance]: ...


class FactionDataRepository(Protocol):
    def get_factions_for_wiki_generation(self) -> Sequence[_LinkEntity]: ...


class ClassDisplayNameService(Protocol):
    def get_all_internal_names(self) -> Sequence[str]: ...

    def get_display_name(self, class_name: str) -> str: ...


_SUPPORTED_KINDS = {"item", "ability", "character", "quest", "zone", "faction", "class"}
_PREFIXES = {
    "item": ("item:",),
    "ability": ("spell:", "skill:", "stance:"),
    "character": ("character:",),
    "quest": ("quest:",),
    "zone": ("zone:",),
    "faction": ("faction:",),
    "class": ("class:",),
}


def build_link_catalog_entries(
    *,
    items: Iterable[Item],
    characters: Iterable[Character],
    quests: Iterable[Quest],
    zones: Iterable[Zone],
    spells: Iterable[Spell],
    skills: Iterable[Skill],
    stances: Iterable[Stance],
    factions: Iterable[_LinkEntity],
    class_display: ClassDisplayNameService,
    map_selections: Mapping[str, str],
) -> tuple[LinkCatalogEntry, ...]:
    """Build and validate all seven semantic families.

    A record excluded from wiki article generation is represented by a null
    page and is intentionally skipped.  Every other malformed identity fails
    immediately rather than producing a partially usable catalog.
    """
    entries: list[LinkCatalogEntry] = []
    entries.extend(_entity_entries(items, "item", _item_subtype, map_selections))
    entries.extend(_entity_entries(spells, "ability", lambda _: "spell"))
    entries.extend(_entity_entries(skills, "ability", lambda _: "skill"))
    entries.extend(_entity_entries(stances, "ability", lambda _: "stance"))
    entries.extend(_entity_entries(characters, "character", _character_subtype, map_selections))
    entries.extend(_entity_entries(quests, "quest", lambda _: None))
    entries.extend(_entity_entries(zones, "zone", _zone_subtype))
    entries.extend(_entity_entries(factions, "faction", lambda _: None))

    for class_name in class_display.get_all_internal_names():
        display_name = class_display.get_display_name(class_name)
        entries.append(
            LinkCatalogEntry(
                key=class_stable_key(class_name),
                kind="class",
                subtype=None,
                name=display_name,
                page=display_name,
                image=None,
            )
        )

    _validate_entries(entries)
    return tuple(sorted(entries, key=_entry_sort_key))


def _is_nonblank_string(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value.strip())


def _entity_entries[EntityT: _LinkEntity](
    entities: Iterable[EntityT],
    kind: str,
    subtype_fn: Callable[[EntityT], str | None],
    map_selections: Mapping[str, str] | None = None,
) -> list[LinkCatalogEntry]:
    result: list[LinkCatalogEntry] = []
    for entity in entities:
        page = entity.wiki_page_name
        if page is None:
            continue
        stable_key = entity.stable_key
        name = entity.display_name
        if not _is_nonblank_string(stable_key):
            raise ValueError(f"Blank link catalog key for {stable_key!r}")
        if not _is_nonblank_string(name):
            raise ValueError(f"Blank link catalog name for {stable_key!r}")
        if not _is_nonblank_string(page):
            raise ValueError(f"Blank link catalog page for {stable_key!r}")
        subtype = subtype_fn(entity)
        result.append(
            LinkCatalogEntry(
                key=stable_key,
                kind=kind,
                subtype=subtype,
                name=name,
                page=page,
                image=_entity_picture_title(entity, kind),
                map_selection=(map_selections or {}).get(stable_key),
            )
        )
    return result


class PublicPlaceRepository(Protocol):
    def sources(self) -> Sequence[PublicSource]: ...

    def places(self, place_set_key: str | None) -> Sequence[PublicPlace]: ...


def build_map_selections(
    characters: CharacterDataRepository, public_view: PublicPlaceRepository, map_scenes: Collection[str]
) -> dict[str, str]:
    """The interactive-map selection of each character and item that the map shows.

    The map opens an item with the markers of its sources, so an item needs a source place that the
    map marks in one of its scenes.
    """
    selections = characters.get_map_selections(map_scenes)
    for source in public_view.sources():
        if source.item_stable_key in selections:
            continue
        if any(
            place.marker_stable_key and place.relation != "unlocated" and place.scene in map_scenes
            for place in public_view.places(source.place_set_key)
        ):
            selections[source.item_stable_key] = f"item:{source.item_stable_key}"
    return selections


def _entity_picture_title(entity: _LinkEntity, kind: str) -> str | None:
    """Use the same subject names and role as the picture catalog."""
    if kind == "item":
        return (
            picture_file_title("icon", entity.image_name, entity.display_name, getattr(entity, "item_name", None))
            or None
        )
    if kind == "ability":
        return picture_file_title("icon", entity.image_name) or None
    if kind == "character":
        return picture_file_title("render", entity.image_name, entity.display_name) or None
    return None


def _item_subtype(item: Item) -> str:
    return str(
        classify_item_kind(
            required_slot=item.required_slot,
            teach_spell=item.teach_spell_stable_key,
            teach_skill=item.teach_skill_stable_key,
            template_flag=item.template,
            click_effect=item.item_effect_on_click_stable_key,
            disposable=None if item.disposable is None else bool(item.disposable),
            cosmetic=item.cosmetic_effect is not None,
        )
    )


def _character_subtype(character: Character) -> str:
    return "NPC" if character.encounter_tier == "npc" else character.encounter_tier.capitalize()


def _zone_subtype(zone: Zone) -> str:
    return "Dungeon" if zone.is_dungeon else "Zone"


def _entry_sort_key(entry: LinkCatalogEntry) -> tuple[str, str, str, str]:
    return (entry.name.casefold(), entry.kind, entry.subtype or "", entry.key)


def _validate_entries(entries: Iterable[LinkCatalogEntry]) -> None:
    seen: set[str] = set()
    for entry in entries:
        if entry.kind not in _SUPPORTED_KINDS:
            raise ValueError(f"Unsupported link catalog kind: {entry.kind!r}")
        for field_name, value in (
            ("key", entry.key),
            ("name", entry.name),
            ("page", entry.page),
        ):
            if not _is_nonblank_string(value):
                raise ValueError(f"Blank link catalog {field_name} for {entry.key!r}")
        if entry.subtype is not None and not _is_nonblank_string(entry.subtype):
            raise ValueError(f"Blank link catalog subtype for {entry.key!r}")
        if entry.key in seen:
            raise ValueError(f"Duplicate link catalog key: {entry.key}")
        seen.add(entry.key)
        if not any(entry.key.startswith(prefix) for prefix in _PREFIXES[entry.kind]):
            raise ValueError(f"Link catalog key {entry.key!r} has wrong prefix for kind {entry.kind!r}")


def build_links_data(entries: Iterable[LinkCatalogEntry], copies: Mapping[str, str] | None = None) -> LuaData:
    """Build the ``Data/Links`` table from validated entries.

    ``copies`` maps each copy of a character to the copy its page shows, so a key of any copy
    resolves to that entry. A copy adds no identity, so the catalog digest covers the entries alone.
    """
    ordered = tuple(sorted(entries, key=_entry_sort_key))
    _validate_entries(ordered)
    primitives = [entry.primitive() for entry in ordered]
    payload = json.dumps(primitives, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    by_key = {
        key: entry.primitive()
        for key, entry in sorted(((entry.key, entry) for entry in ordered), key=lambda pair: pair[0])
    }
    by_page: dict[str, list[str]] = {}
    for entry in ordered:
        by_page.setdefault(entry.page, []).append(entry.key)
    by_page = {page: sorted(keys) for page, keys in sorted(by_page.items())}
    return {
        "schemaVersion": 1,
        "catalogSha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "byKey": by_key,
        "byPage": by_page,
        "copies": {
            copy: shown for copy, shown in sorted((copies or {}).items()) if copy not in by_key and shown in by_key
        },
        "entries": primitives,
    }


def write_links_module(entries: Iterable[LinkCatalogEntry], output_root: Path, *, copies: Mapping[str, str]) -> Path:
    """Write ``Data/Links.lua`` below an output root."""
    output_path = output_root / "Erenshor" / "Data" / "Links.lua"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(module_text(build_links_data(entries, copies)), encoding="utf-8")
    return output_path


def validate_page_keys_coverage(
    by_key: Mapping[str, Mapping[str, object]], by_page: Mapping[str, Sequence[str]]
) -> None:
    """Require each catalog identity exactly once under its unchanged page."""
    seen: set[str] = set()
    for page, keys in by_page.items():
        for key in keys:
            if key not in by_key:
                raise ValueError(f"Unknown page index key: {key!r}")
            if key in seen:
                raise ValueError(f"Duplicate page index key: {key!r}")
            if by_key[key]["page"] != page:
                raise ValueError(f"Page index key {key!r} mismatches page {page!r}")
            seen.add(key)
    missing = by_key.keys() - seen
    if missing:
        locations = [f"{key!r} on page {by_key[key]['page']!r}" for key in sorted(missing)]
        raise ValueError(f"Missing page index keys: {', '.join(locations)}")


def build_page_keys_data(entries: Iterable[LinkCatalogEntry]) -> dict[str, str]:
    """Encode the Links page index as one JSON array string per page."""
    links = build_links_data(entries)
    by_key = cast("Mapping[str, Mapping[str, object]]", links["byKey"])
    by_page = cast("Mapping[str, Sequence[str]]", links["byPage"])
    validate_page_keys_coverage(by_key, by_page)
    return {page: json.dumps(keys, ensure_ascii=False, separators=(",", ":")) for page, keys in by_page.items()}


def write_page_keys_module(entries: Iterable[LinkCatalogEntry], output_root: Path) -> Path:
    """Write the compact page inference index beside Data/Links."""
    output_path = output_root / "Erenshor" / "Data" / "PageKeys.lua"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "-- Module:Erenshor/Data/PageKeys\n"
        "-- Generated by `erenshor wiki generate-lua`. The bot overwrites every edit of this page.\n"
        "-- Page titles map to JSON arrays of stable keys in Data/Links byPage order.\n"
        "-- Decode only the requested page with mw.text.jsonDecode.\n"
    )
    output_path.write_text(header + module_text(build_page_keys_data(entries)), encoding="utf-8")
    return output_path
