from erenshor.application.wiki_lua.explorer import coverage


def test_counts_identities_at_possible_levels_only() -> None:
    def spawn(name: str, mod: int = 0, **changes: object) -> dict[str, object]:
        return {
            "zone": "hill",
            "character": name,
            "tier": "enemy",
            "friendly": False,
            "damageable": True,
            "level": 1,
            "levelMod": mod,
            "group": False,
            "scales": False,
            "incidental": False,
            **changes,
        }

    baseline = coverage([spawn("wolf")])["hill"]
    assert baseline and set(baseline.values()) == {1}
    rows = [
        spawn("wolf"),
        spawn("wolf"),
        spawn("gort", tier="boss"),
        spawn("guard", friendly=True),
        spawn("object", damageable=False),
        spawn("scaling", scales=True),
        spawn("scaling"),
        spawn("rare", incidental=True),
    ]
    assert coverage(rows) == {"hill": dict.fromkeys(baseline, 2)}
    high = coverage([spawn("wolf", 20)])["hill"]
    assert set(high).isdisjoint(baseline)
    assert coverage([spawn("wolf"), spawn("wolf", 20)]) == {"hill": baseline | high}
