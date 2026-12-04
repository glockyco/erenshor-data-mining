"""The item facts that every product shows: what a player can act on and what they must meet."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from erenshor.domain.constants.levels import PLAYER_LEVEL_CAP

if TYPE_CHECKING:
    from collections.abc import Iterable

    from erenshor.domain.value_objects.item_provenance import ProvenanceCondition

# Conditions that describe how a mechanism works rather than what a player must meet.
_OWNERSHIP_HISTORY = frozenset({"item_not_owned", "item_held", "key_held"})


def _reaches_level_cap(condition: ProvenanceCondition) -> bool:
    """A player level window that ends at the level cap, which no player passes."""
    maximum = condition.maximum
    return (
        condition.predicate == "actor_level"
        and condition.actor == "player"
        and maximum is not None
        and (maximum > PLAYER_LEVEL_CAP or (maximum == PLAYER_LEVEL_CAP and condition.maximum_inclusive))
    )


def _every_level(condition: ProvenanceCondition) -> bool:
    """A player level window from level 1 to the level cap, which every player meets."""
    minimum = condition.minimum
    from_first_level = minimum is None or minimum < 1 or (minimum == 1 and condition.minimum_inclusive)
    return (
        condition.predicate == "actor_level"
        and condition.actor == "player"
        and from_first_level
        and (condition.maximum is None or _reaches_level_cap(condition))
    )


def condition_omission_reason(condition: ProvenanceCondition) -> str | None:
    """Name why players don't see a condition, or return None when they do."""
    reasons = (
        ("mechanism_parameter", condition.phase == "mechanic_parameter"),
        ("formula_operand", condition.predicate == "formula_operand"),
        ("source_replenishment", condition.predicate == "source_replenishment"),
        ("account_state_outcome", condition.predicate == "account_state" and condition.phase == "operation_outcome"),
        (
            "ownership_history",
            condition.phase == "source_initialization" and condition.predicate in _OWNERSHIP_HISTORY,
        ),
        ("every_player_level", _every_level(condition)),
    )
    return next((reason for reason, applies in reasons if applies), None)


@dataclass(frozen=True, slots=True)
class PublicCondition:
    """One atom of a condition a player meets: all gates hold, and one alternative of each gate holds."""

    gate_index: int
    alternative_index: int
    atom_index: int
    gate_key: str
    predicate: str
    reference_stable_key: str | None = None
    reference_slot: str | None = None
    actor: str | None = None
    value: str | None = None
    minimum: float | None = None
    maximum: float | None = None
    minimum_inclusive: bool = True
    maximum_inclusive: bool = True
    phase: str = "availability"


def public_conditions(conditions: tuple[ProvenanceCondition, ...]) -> tuple[PublicCondition, ...]:
    """Keep the gates a player meets.

    A gate with an alternative that holds only hidden atoms is left out, because one of its
    alternatives needs nothing a player meets. A gate that another gate implies is left out too,
    such as a character's activation that its spawn point repeats. A player level window that
    ends at the level cap keeps only its lower bound, because no player passes the cap.
    """
    gates: dict[tuple[str, str, str], dict[int, list[ProvenanceCondition]]] = {}
    for condition in conditions:
        groups = gates.setdefault((condition.scope, condition.gate_key, condition.phase), {})
        groups.setdefault(condition.group_index, []).append(condition)
    result: list[PublicCondition] = []
    gate_index = 0
    for groups in gates.values():
        alternatives: list[list[ProvenanceCondition]] = []
        for _, atoms in sorted(groups.items()):
            visible = sorted(
                (atom for atom in atoms if condition_omission_reason(atom) is None), key=lambda atom: atom.atom_index
            )
            if not visible:
                alternatives = []
                break
            alternatives.append(visible)
        if not alternatives:
            continue
        for alternative_index, atoms in enumerate(alternatives):
            for atom_index, atom in enumerate(atoms):
                result.append(
                    PublicCondition(
                        gate_index,
                        alternative_index,
                        atom_index,
                        atom.gate_key,
                        atom.predicate,
                        atom.reference_stable_key,
                        atom.reference_slot,
                        atom.actor,
                        atom.value,
                        atom.minimum,
                        None if _reaches_level_cap(atom) else atom.maximum,
                        atom.minimum_inclusive,
                        atom.maximum_inclusive,
                        atom.phase,
                    )
                )
        gate_index += 1
    return drop_implied_gates(tuple(result))


_Gate = tuple[frozenset[tuple[object, ...]], ...]


def _gates(conditions: tuple[PublicCondition, ...]) -> dict[int, _Gate]:
    alternatives: dict[int, dict[int, set[tuple[object, ...]]]] = {}
    for atom in conditions:
        identity = (
            atom.predicate,
            atom.reference_stable_key,
            atom.reference_slot,
            atom.actor,
            atom.value,
            atom.minimum,
            atom.maximum,
            atom.minimum_inclusive,
            atom.maximum_inclusive,
            atom.phase,
        )
        alternatives.setdefault(atom.gate_index, {}).setdefault(atom.alternative_index, set()).add(identity)
    return {
        index: tuple(frozenset(atoms) for _, atoms in sorted(groups.items()))
        for index, groups in sorted(alternatives.items())
    }


def _implies(stronger: _Gate, weaker: _Gate) -> bool:
    """Whether every alternative of one gate contains some alternative of the other."""
    return all(any(alternative <= option for alternative in weaker) for option in stronger)


def drop_implied_gates(
    conditions: tuple[PublicCondition, ...], implied_by: tuple[tuple[PublicCondition, ...], ...] = ()
) -> tuple[PublicCondition, ...]:
    """Leave out each gate that another of its gates implies, or that every one of `implied_by` implies.

    `implied_by` holds the conditions of the places a source can be used at, because a player at any
    of them already meets what all of them require.
    """
    gates = _gates(conditions)
    others = [list(_gates(place).values()) for place in implied_by]
    kept: list[int] = []
    for index, gate in gates.items():
        # Of two gates that imply each other, the first stays.
        if any(
            other != index and _implies(gates[other], gate) and (other in kept or not _implies(gate, gates[other]))
            for other in gates
        ):
            continue
        if others and all(any(_implies(place_gate, gate) for place_gate in place) for place in others):
            continue
        kept.append(index)
    renumbered = {old: new for new, old in enumerate(kept)}
    return tuple(
        replace(atom, gate_index=renumbered[atom.gate_index]) for atom in conditions if atom.gate_index in renumbered
    )


@dataclass(frozen=True, slots=True)
class PublicSource:
    """One way a player can get an item."""

    source_key: str
    item_stable_key: str
    kind: str
    source_stable_key: str | None
    source_group_key: str | None
    source_copy_stable_key: str | None
    variant_key: str | None
    mechanic: str | None
    probability_kind: str
    probability_min: float | None
    probability_max: float | None
    probability_basis: str | None
    quantity_kind: str
    quantity_min: float | None
    quantity_max: float | None
    expected_quantity: float | None
    guaranteed: bool
    place_set_key: str | None
    conditions: tuple[PublicCondition, ...] = ()


@dataclass(frozen=True, slots=True)
class PublicUse:
    """One use of an item that a player can perform."""

    use_key: str
    item_stable_key: str
    target_stable_key: str | None
    kind: str
    variant_key: str | None
    material_slot: int | None
    quantity_kind: str
    quantity_min: float | None
    quantity_max: float | None
    mechanic: str | None
    outcome_key: str | None
    place_set_key: str | None
    conditions: tuple[PublicCondition, ...] = ()


@dataclass(frozen=True, slots=True)
class PublicPlace:
    """A place of a source. The marker key is the key of the map's marker and of the guide's spawn point."""

    place_set_key: str
    place_key: str
    relation: str
    scene: str | None
    zone_stable_key: str | None
    marker_stable_key: str | None
    x: float | None
    y: float | None
    z: float | None
    player_level_min: int | None
    player_level_max: int | None
    source_copy_stable_key: str | None
    entry_zone_line_keys: tuple[str, ...] = ()
    conditions: tuple[PublicCondition, ...] = ()


@dataclass(frozen=True, slots=True)
class PublicPlaceZone:
    """The places of one set that share a zone and everything else a reader sees, with their number.

    Products that name the zone and leave the points to the map read these rows. The marker key is set
    when the row is a single place that the map marks.
    """

    place_set_key: str
    zone_index: int
    relation: str
    scene: str | None
    zone_stable_key: str | None
    player_level_min: int | None
    player_level_max: int | None
    source_copy_stable_key: str | None
    place_count: int
    marker_stable_key: str | None
    conditions: tuple[PublicCondition, ...] = ()


def place_zones(places: Iterable[PublicPlace]) -> tuple[PublicPlaceZone, ...]:
    """Count each place in exactly one row of its set.

    Places group when they share everything a reader sees. Their conditions compare without the gate
    keys, which name the game object behind each gate, and a row keeps the conditions of its first place.
    """
    # Rows of a set sort by zone, and a row without conditions comes before its conditional ones.
    groups: dict[tuple[str, str, str, str, str, int, int, int, str], list[PublicPlace]] = {}
    for place in places:
        identity = (
            place.place_set_key,
            place.zone_stable_key or "",
            place.scene or "",
            place.relation,
            place.source_copy_stable_key or "",
            -1 if place.player_level_min is None else place.player_level_min,
            -1 if place.player_level_max is None else place.player_level_max,
            len(place.conditions),
            repr(
                sorted(
                    sorted(sorted(map(repr, alternative)) for alternative in gate)
                    for gate in _gates(place.conditions).values()
                )
            ),
        )
        groups.setdefault(identity, []).append(place)
    rows: list[PublicPlaceZone] = []
    index = 0
    previous: str | None = None
    for _, members in sorted(groups.items()):
        first = members[0]
        index = index + 1 if first.place_set_key == previous else 0
        previous = first.place_set_key
        rows.append(
            PublicPlaceZone(
                first.place_set_key,
                index,
                first.relation,
                first.scene,
                first.zone_stable_key,
                first.player_level_min,
                first.player_level_max,
                first.source_copy_stable_key,
                len(members),
                first.marker_stable_key if len(members) == 1 else None,
                first.conditions,
            )
        )
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class MechanismParameter:
    """A parameter or formula of a mechanism that every fact of the mechanism shares."""

    mechanic_key: str
    parameter_index: int
    gate_key: str
    predicate: str
    value: str | None
    minimum: float | None
    maximum: float | None
    phase: str


@dataclass(frozen=True, slots=True)
class ItemStatus:
    item_stable_key: str
    disposition: str
    reason: str | None
    current_pages: tuple[str, ...] = ()
    former_pages: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Omission:
    """A fact the public view leaves out, and why."""

    owner_key: str
    reason: str
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class PublicView:
    sources: tuple[PublicSource, ...]
    uses: tuple[PublicUse, ...]
    places: tuple[PublicPlace, ...]
    parameters: tuple[MechanismParameter, ...]
    contributors: tuple[tuple[str, str], ...]
    statuses: tuple[ItemStatus, ...]
    omissions: tuple[Omission, ...]
    # How many hidden conditions of public facts each reason and predicate account for.
    condition_omissions: tuple[tuple[str, str, int], ...]
