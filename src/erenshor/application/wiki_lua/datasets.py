"""How a generated wiki dataset is declared, encoded, checked and split into data modules.

A dataset is an index module and its parts. The index maps each key to its part, and a part holds the
records of its keys under ``byKey`` beside the tables its records share. `schema.py` holds the declarations.
Each field declares its meaning, which the index's opening comment and the data guide show.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from erenshor.application.wiki_lua.lua_writer import module_text

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Iterator, Mapping

# One line of plain text, which a renderer shows as it is.
TEXT = "text"
# Text that the game itself shows, with its line breaks and Unity rich-text tags, which renderers convert.
GAME_TEXT = "game text"
NUMBER = "number"
BOOLEAN = "boolean"
# A stable key that the link catalog or the names of its part name.
KEY = "stable key"
# The stable key of an entity or of a game mechanism, such as mechanic:auction_house or water:<scene>.
# A renderer names an entity through the link catalog and words a mechanism itself.
IDENTITY = "identity"
_NAMED = frozenset({KEY})

_WIKI_MARKUP = re.compile(r"\[\[|\]\]|\{\{|\}\}")
_HTML = re.compile(r"[<>]")
_LINE_BREAK = re.compile(r"[\r\n]")
DATA_ROOT = "Module:Erenshor/Data/"


class DatasetError(ValueError):
    """Raised when a declaration or a record breaks the declared format."""


@dataclass(frozen=True, slots=True)
class Field:
    """One field of a record.

    `lists` is how deeply the value nests in lists: 1 for a list of values, 2 for a list of lists. A field
    with a `default` is left out when it holds that value, and a field without a value is always left out.
    """

    name: str
    type: str | Record
    meaning: str = ""
    lists: int = 0
    default: object = None


@dataclass(frozen=True, slots=True)
class Record:
    name: str
    fields: tuple[Field, ...]

    def encode(self, values: Mapping[str, object]) -> dict[str, object]:
        """Return the published record, and fail on a field the declaration lacks."""
        declared = {field.name: field for field in self.fields}
        unknown = sorted(set(values) - set(declared))
        if unknown:
            raise DatasetError(f"{self.name}: undeclared fields {unknown}")
        record: dict[str, object] = {}
        for field in self.fields:
            value = values.get(field.name)
            if value is None or (type(value) is type(field.default) and value == field.default):
                continue
            encoded = _encode(self.name, field, value, field.lists)
            if encoded != []:
                record[field.name] = encoded
        return record

    def keys(self, record: Mapping[str, object], types: frozenset[str] = frozenset({KEY, IDENTITY})) -> Iterator[str]:
        """Yield every stable key and identity that an encoded record refers to, or only those of `types`."""
        for field in self.fields:
            if field.name in record:
                yield from _keys(field, record[field.name], field.lists, types)


def _encode(owner: str, field: Field, value: object, lists: int) -> object:
    if lists:
        if not isinstance(value, (list, tuple)):
            raise DatasetError(f"{owner}.{field.name}: expected a list")
        return [_encode(owner, field, item, lists - 1) for item in value]
    if isinstance(field.type, Record):
        if not isinstance(value, dict):
            raise DatasetError(f"{owner}.{field.name}: expected a record")
        return field.type.encode(value)
    expected: tuple[type, ...] = {
        TEXT: (str,),
        GAME_TEXT: (str,),
        KEY: (str,),
        IDENTITY: (str,),
        NUMBER: (int, float),
        BOOLEAN: (bool,),
    }[field.type]
    if not isinstance(value, expected) or (field.type == NUMBER and isinstance(value, bool)):
        raise DatasetError(f"{owner}.{field.name}: expected {field.type}, not {value!r}")
    if isinstance(value, str):
        problem = _text_problem(field.type, value)
        if problem:
            raise DatasetError(f"{owner}.{field.name}: holds {problem}: {value!r}")
    return value


def _text_problem(kind: str, value: str) -> str | None:
    if _WIKI_MARKUP.search(value):
        return "wiki markup"
    if kind == GAME_TEXT:
        return None
    if _LINE_BREAK.search(value):
        return "a line break"
    if _HTML.search(value):
        return "markup"
    return None


def _keys(field: Field, value: object, lists: int, types: frozenset[str]) -> Iterator[str]:
    if lists:
        for item in value if isinstance(value, list) else ():
            yield from _keys(field, item, lists - 1, types)
    elif isinstance(field.type, Record):
        if isinstance(value, dict):
            yield from field.type.keys(value, types)
    elif field.type in types and isinstance(value, str):
        yield value


@dataclass(frozen=True, slots=True)
class Shared:
    """A table of a part that its records share. `key` says what the table's keys are."""

    name: str
    key: str
    type: str | Record
    meaning: str = ""
    lists: int = 0


@dataclass(frozen=True, slots=True)
class Dataset:
    """A dataset under ``Module:Erenshor/Data/<title>``. `key` says what its records are keyed by.

    A declaration without a description, or with a field or shared table without a meaning, fails here,
    so every published field is explained where editors read the data.
    """

    title: str
    version: int
    key: str
    description: str
    record: Record
    shared: tuple[Shared, ...] = ()

    def __post_init__(self) -> None:
        if not self.description.strip():
            raise DatasetError(f"{self.title}: the dataset has no description")
        for path, field in fields_of(self.record):
            if not field.meaning.strip():
                raise DatasetError(f"{self.title}: field {path} has no meaning")
        for shared in self.shared:
            if not shared.meaning.strip():
                raise DatasetError(f"{self.title}: shared table {shared.name} has no meaning")
            if isinstance(shared.type, Record):
                for path, field in fields_of(shared.type):
                    if not field.meaning.strip():
                        raise DatasetError(f"{self.title}: field {shared.name}.{path} has no meaning")

    @property
    def module(self) -> str:
        return DATA_ROOT + self.title

    def encode(self, key: str, values: Mapping[str, object]) -> dict[str, object]:
        """Return the published record of `key`, and name the dataset and the key when it breaks the format."""
        try:
            return self.record.encode(values)
        except DatasetError as error:
            raise DatasetError(f"{self.title}: {key}: {error}") from error


def fields_of(record: Record, prefix: str = "") -> Iterator[tuple[str, Field]]:
    """Yield each field of a record and of its nested records with its dotted path."""
    for field in record.fields:
        yield prefix + field.name, field
        if isinstance(field.type, Record):
            yield from fields_of(field.type, prefix + field.name + ".")


def type_name(field: Field | Shared) -> str:
    kind = field.type.name if isinstance(field.type, Record) else field.type
    for _ in range(field.lists):
        kind = "list of " + kind
    return kind


def key_hash(stable_key: str) -> str:
    return hashlib.sha256(stable_key.encode("utf-8")).hexdigest()


def split_parts[T](
    records: Mapping[str, T],
    render: Callable[[dict[str, T]], str],
    budget: int,
    *,
    dataset: str,
) -> tuple[dict[str, str], dict[str, str]]:
    """Return part texts by hash prefix and the part of each key.

    A part holds the keys whose SHA-256 starts with its prefix. A part that renders larger than the budget
    splits by one more hex digit, so a prefix keeps its keys when unrelated keys are added elsewhere.
    """
    if budget <= 0:
        raise ValueError(f"{dataset} part budget must be positive")
    parts: dict[str, str] = {}
    routes: dict[str, str] = {}
    pending: list[tuple[str, dict[str, T]]] = [("", dict(records))]
    while pending:
        prefix, rows = pending.pop()
        if prefix:
            text = render(rows)
            if len(text.encode("utf-8")) <= budget:
                parts[prefix] = text
                routes.update(dict.fromkeys(rows, prefix))
                continue
            if len(rows) == 1 or len(prefix) == 64:
                raise ValueError(f"{dataset} record cannot fit its {budget}-byte part budget: {sorted(rows)[0]}")
        children: dict[str, dict[str, T]] = {}
        for key in sorted(rows):
            children.setdefault(key_hash(key)[: len(prefix) + 1], {})[key] = rows[key]
        pending.extend(sorted(children.items(), reverse=True))
    return dict(sorted(parts.items())), dict(sorted(routes.items()))


def dataset_modules(
    dataset: Dataset,
    records: Mapping[str, dict[str, object]],
    budget: int,
    *,
    known_keys: Collection[str],
    catalog: Mapping[str, Mapping[str, object]] | None = None,
    part: Callable[[dict[str, dict[str, object]]], dict[str, object]] | None = None,
    index: Mapping[str, object] | None = None,
) -> dict[str, str]:
    """Return the index and the parts of a dataset by module path.

    `part` adds the shared tables of a part to its records, and `index` adds tables to the index. With a
    `catalog` of native identities, each part's `names` also holds the names of every key of its records and
    shared tables that has no page. Every stable key of a part must be in `known_keys`, the link catalog,
    or in the part's own `names`.
    """

    def render(rows: dict[str, dict[str, object]]) -> str:
        ordered = dict(sorted(rows.items()))
        tables = part(ordered) if part else {}
        if catalog is not None:
            # A part's own names, such as of progression nodes without a native identity, stay beside them.
            own = tables.get("names", {})
            tables["names"] = (dict(own) if isinstance(own, dict) else {}) | names_without_page(
                _part_keys(dataset, ordered, tables), catalog
            )
        _check_keys(dataset, ordered, tables, known_keys)
        return module_text({"byKey": ordered} | tables)

    parts, routes = split_parts(records, render, budget, dataset=dataset.title)
    modules = {f"{dataset.title}/{prefix}.lua": text for prefix, text in parts.items()}
    modules[f"{dataset.title}.lua"] = header(dataset) + module_text(
        {"version": dataset.version, "byKey": routes} | dict(index or {})
    )
    return modules


def _part_keys(
    dataset: Dataset, rows: Mapping[str, Mapping[str, object]], tables: Mapping[str, object]
) -> Iterator[str]:
    """Every stable key and identity of a part's records and of its shared tables."""
    for row in rows.values():
        yield from dataset.record.keys(row)
    for shared in dataset.shared:
        table = tables.get(shared.name, {})
        if isinstance(shared.type, Record) and isinstance(table, dict):
            for value in table.values():
                for record in _records(value, shared.lists):
                    yield from shared.type.keys(record)


def _check_keys(
    dataset: Dataset,
    rows: Mapping[str, Mapping[str, object]],
    tables: Mapping[str, object],
    known_keys: Collection[str],
) -> None:
    names = tables.get("names", {})
    named = names if isinstance(names, dict) else {}
    for owner, row in rows.items():
        for key in dataset.record.keys(row, _NAMED):
            if key not in known_keys and key not in named:
                raise DatasetError(f"{dataset.title}: {owner}: {key!r} is neither in the link catalog nor named")
    for shared in dataset.shared:
        if not isinstance(shared.type, Record):
            continue
        table = tables.get(shared.name, {})
        for entry_key, value in table.items() if isinstance(table, dict) else ():
            for record in _records(value, shared.lists):
                for key in shared.type.keys(record, _NAMED):
                    if key not in known_keys and key not in named:
                        raise DatasetError(
                            f"{dataset.title}: {shared.name} {entry_key}: {key!r} is neither in the link catalog"
                            " nor named"
                        )


def _records(value: object, lists: int) -> Iterator[Mapping[str, object]]:
    if lists:
        for item in value if isinstance(value, list) else ():
            yield from _records(item, lists - 1)
    elif isinstance(value, dict):
        yield value


def header(dataset: Dataset) -> str:
    """The comment that opens a dataset's index: what it holds and each field with its type and meaning."""
    lines = [
        f"-- {dataset.module}, format version {dataset.version}",
        "-- Generated by `erenshor wiki generate-lua`. The bot overwrites every edit of this page.",
        f"-- {dataset.description}",
        f"-- byKey maps each {dataset.key} to the part that holds its record. A record has these fields:",
        *(f"--   {path} ({type_name(field)}): {field.meaning}" for path, field in fields_of(dataset.record)),
    ]
    for shared in dataset.shared:
        lines.append(f"-- Each part also holds {shared.name}, keyed by {shared.key}: {shared.meaning}")
        if isinstance(shared.type, Record):
            lines += [f"--   {path} ({type_name(field)}): {field.meaning}" for path, field in fields_of(shared.type)]
    return "\n".join(lines) + "\n"


# The kinds of stable key that name something a page can show by name.
NAMED_KINDS = frozenset({"item", "character", "quest", "zone", "class", "faction", "spell", "skill", "stance"})


def names_without_page(keys: Iterable[str], catalog: Mapping[str, Mapping[str, object]]) -> dict[str, str]:
    """The names of the keys that have no page, which the link catalog therefore lacks.

    `catalog` holds every native identity with its name and, when it has one, its page. A key of a named
    kind that the catalog lacks, or that has no name, fails.
    """
    names: dict[str, str] = {}
    for key in sorted(set(keys)):
        if key.partition(":")[0] not in NAMED_KINDS:
            continue
        entry = catalog.get(key)
        if entry is None:
            raise DatasetError(f"unknown native identity {key!r}")
        name, page = entry.get("name"), entry.get("page")
        if not isinstance(name, str) or not name:
            raise DatasetError(f"{key}: missing name")
        if page is None:
            names[key] = name
        elif not isinstance(page, str) or not page:
            raise DatasetError(f"{key}: invalid page")
    return names
