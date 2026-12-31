"""The wiki and the map show no attacker as a friendly character."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def test_a_good_faction_does_not_make_an_attacker_friendly(main_raw_db: Path) -> None:
    with sqlite3.connect(main_raw_db) as raw:
        rows = raw.execute(
            "SELECT StableKey, MyFaction, IsFriendly, AggressiveTowards FROM Characters WHERE AggressiveTowards <> ''"
        ).fetchall()
    attackers = [
        (key, faction, friendly)
        for key, faction, friendly, targets in rows
        if {"Player", "PC"} & set(targets.split(", "))
    ]

    # The export has attackers of a good faction, so the rule is exercised.
    assert any(faction == "Villager" for _, faction, _ in attackers)
    assert [key for key, _, friendly in attackers if friendly] == []
