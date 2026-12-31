"""The Prerequisites dataset: what each quest and locked area requires and opens."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from erenshor.application.wiki_lua.datasets import dataset_modules
from erenshor.application.wiki_lua.schema import PREREQUISITES

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path

    from erenshor.domain.value_objects.progression import ProgressionNode, ProgressionPrerequisite


# The relations that `Module:Erenshor/Requirement` has a wording for. A relation outside this list
# fails generation, so that a page never meets a reason it cannot word.
REASON_RELATIONS = frozenset(
    {
        "required item",
        "held",
        "key",
        "planning slot",
        "read",
        "barrier",
        "turn in to",
        "talk to",
        "defeat",
        "hear",
        "enter",
        "zone line",
        "standing",
        "quest done",
        "quest active",
        "after",
        "event",
        "started",
    }
)


class PrerequisiteRepository(Protocol):
    """The derived prerequisites of the progression graph and the names of its nodes."""

    def get_nodes(self) -> tuple[ProgressionNode, ...]: ...

    def requires(self, key: str) -> tuple[ProgressionPrerequisite, ...]: ...

    def opens(self, key: str) -> tuple[ProgressionPrerequisite, ...]: ...

    def chain(self, key: str) -> tuple[str, ...]: ...

    def chain_fork(self, key: str) -> tuple[str, ...]: ...


def prerequisite_modules(
    repository: PrerequisiteRepository, known_keys: Collection[str], *, part_budget: int
) -> dict[str, str]:
    """Return the index and the parts of the dataset by module path.

    Entries are in playthrough order, and a part names the keys that have no page.
    """
    nodes = {node.stable_key: node for node in repository.get_nodes()}

    def order(entry: ProgressionPrerequisite) -> tuple[int, str, str]:
        node = nodes[entry.stable_key]
        return (node.tier or 0, node.name, node.stable_key)

    def encoded(entry: ProgressionPrerequisite) -> dict[str, object]:
        unworded = sorted({link.relation for link in entry.links} - REASON_RELATIONS)
        if unworded:
            raise ValueError(f"Prerequisites: no wording for the relations {unworded} of {entry.stable_key}")
        return {
            "key": entry.stable_key,
            "reasons": [{"relation": link.relation, "key": link.via_stable_key} for link in entry.links],
        }

    records: dict[str, dict[str, object]] = {}
    for key in sorted(nodes):
        requires, opens = repository.requires(key), repository.opens(key)
        unreachable = nodes[key].kind in {"quest", "zone"} and nodes[key].tier is None
        if not requires and not opens and not unreachable:
            continue
        choices: dict[int, list[ProgressionPrerequisite]] = {}
        for entry in requires:
            if entry.alternative:
                choices.setdefault(entry.alternative, []).append(entry)
        records[key] = PREREQUISITES.encode(
            key,
            {
                "requires": [encoded(entry) for entry in sorted(requires, key=order) if not entry.alternative],
                "oneOf": [
                    [encoded(entry) for entry in sorted(choices[number], key=order)] for number in sorted(choices)
                ],
                "opens": [encoded(entry) | {"choice": bool(entry.alternative)} for entry in sorted(opens, key=order)],
                "chain": list(repository.chain(key)),
                "chainFork": list(repository.chain_fork(key)),
                "unreachable": unreachable,
            },
        )

    def part(rows: dict[str, dict[str, object]]) -> dict[str, object]:
        named = sorted({key for row in rows.values() for key in PREREQUISITES.record.keys(row)} - set(known_keys))
        return {"names": {key: nodes[key].name for key in named}}

    return dataset_modules(PREREQUISITES, records, part_budget, known_keys=known_keys, part=part)


def write_prerequisites_modules(
    repository: PrerequisiteRepository, known_keys: Collection[str], output_root: Path, *, part_budget: int
) -> list[Path]:
    """Write the dataset to the generation staging tree."""
    paths: list[Path] = []
    for relative, content in prerequisite_modules(repository, known_keys, part_budget=part_budget).items():
        path = output_root / "Erenshor" / "Data" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        paths.append(path)
    return paths
