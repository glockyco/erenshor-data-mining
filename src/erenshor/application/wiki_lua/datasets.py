"""How a generated wiki dataset is declared, encoded and split into data modules.

A dataset is an index module and its parts. The index maps each key to its part, and a part holds the
records of its keys under ``byKey`` beside the tables its records share. `schema.py` holds the declarations.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from erenshor.application.wiki_lua.lua_writer import module_text

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping

TEXT = "text"
NUMBER = "number"
BOOLEAN = "boolean"
KEY = "stable key"


@dataclass(frozen=True, slots=True)
class Field:
    """One field of a record.

    `lists` is how deeply the value nests in lists: 1 for a list of values, 2 for a list of lists. A field
    with a `default` is left out when it holds that value, and a field without a value is always left out.
    """

    name: str
    type: str | Record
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
            raise ValueError(f"{self.name}: undeclared fields {unknown}")
        record: dict[str, object] = {}
        for field in self.fields:
            value = values.get(field.name)
            if value is None or (type(value) is type(field.default) and value == field.default):
                continue
            encoded = _encode(self.name, field, value, field.lists)
            if encoded != []:
                record[field.name] = encoded
        return record

    def keys(self, record: Mapping[str, object]) -> Iterator[str]:
        """Yield every stable key that an encoded record refers to."""
        for field in self.fields:
            if field.name in record:
                yield from _keys(field, record[field.name], field.lists)


def _encode(owner: str, field: Field, value: object, lists: int) -> object:
    if lists:
        if not isinstance(value, (list, tuple)):
            raise ValueError(f"{owner}.{field.name}: expected a list")
        return [_encode(owner, field, item, lists - 1) for item in value]
    if isinstance(field.type, Record):
        if not isinstance(value, dict):
            raise ValueError(f"{owner}.{field.name}: expected a record")
        return field.type.encode(value)
    expected: tuple[type, ...] = {TEXT: (str,), KEY: (str,), NUMBER: (int, float), BOOLEAN: (bool,)}[field.type]
    if not isinstance(value, expected) or (field.type == NUMBER and isinstance(value, bool)):
        raise ValueError(f"{owner}.{field.name}: expected {field.type}, not {value!r}")
    return value


def _keys(field: Field, value: object, lists: int) -> Iterator[str]:
    if lists:
        for item in value if isinstance(value, list) else ():
            yield from _keys(field, item, lists - 1)
    elif isinstance(field.type, Record):
        if isinstance(value, dict):
            yield from field.type.keys(value)
    elif field.type == KEY and isinstance(value, str):
        yield value


@dataclass(frozen=True, slots=True)
class Shared:
    """A table of a part that its records share. `key` says what the table's keys are."""

    name: str
    key: str
    type: str | Record
    lists: int = 0


@dataclass(frozen=True, slots=True)
class Dataset:
    """A dataset under ``Module:Erenshor/Data/<title>``. `key` says what its records are keyed by."""

    title: str
    version: int
    key: str
    record: Record
    shared: tuple[Shared, ...] = ()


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
    part: Callable[[dict[str, dict[str, object]]], dict[str, object]] | None = None,
    index: Mapping[str, object] | None = None,
) -> dict[str, str]:
    """Return the index and the parts of a dataset by module path.

    `part` adds the shared tables of a part to its records, and `index` adds tables to the index.
    """

    def render(rows: dict[str, dict[str, object]]) -> str:
        ordered = dict(sorted(rows.items()))
        return module_text({"byKey": ordered} | (part(ordered) if part else {}))

    parts, routes = split_parts(records, render, budget, dataset=dataset.title)
    modules = {f"{dataset.title}/{prefix}.lua": text for prefix, text in parts.items()}
    modules[f"{dataset.title}.lua"] = module_text({"version": dataset.version, "byKey": routes} | dict(index or {}))
    return modules
