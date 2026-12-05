"""Persisted progression graph records shared by producers and readers."""

from __future__ import annotations

from dataclasses import dataclass

PROGRESSION_SCHEMA_VERSION = 7
# A need with one of these relations holds while its target is not done. The
# target is no prerequisite, so it adds no tier and no step to a first-way route.
UNMET_RELATIONS = frozenset({"quest not done"})


@dataclass(frozen=True)
class ProgressionNode:
    stable_key: str
    kind: str
    name: str
    is_milestone: bool
    tier: int | None
    first_way_key: str | None


@dataclass(frozen=True)
class ProgressionNeed:
    relation: str
    need_stable_key: str | None
    quantity: float | None
    slot: str | None
    keywords: str | None
    condition_key: str | None
    advisory: bool
    unconfirmed: bool
    required_level: int | None = None


@dataclass(frozen=True)
class ProgressionLink:
    """The need through which an anchor needs its prerequisite."""

    relation: str
    via_stable_key: str


@dataclass(frozen=True)
class ProgressionPrerequisite:
    """One end of a prerequisite, seen from the other end.

    Alternative 0 means that every way needs the prerequisite. Other values
    number the alternatives of which one is enough.
    """

    stable_key: str
    alternative: int
    links: tuple[ProgressionLink, ...]


@dataclass(frozen=True)
class ProgressionQuestItem:
    """An item that every way of doing a quest needs, and one use of it on the way.

    ``relation`` and ``user_stable_key`` are the need that uses the item, such as
    "casts" by the spell that the item casts, or "required item" by the quest itself.
    """

    quest_stable_key: str
    item_stable_key: str
    relation: str
    user_stable_key: str


@dataclass(frozen=True)
class ProgressionWay:
    way_key: str
    needs: tuple[ProgressionNeed, ...]
