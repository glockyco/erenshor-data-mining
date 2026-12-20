"""Exercise contributor changes independently of a wiki or game export."""

import unittest

from profile_refresh import merge

BASE = """<div class="cp-profile">
{{Character profile
|stablekey=character:a
|health = 100
|mana=20
|role=Vendor
}}
{{ItemLink|stablekey=item:test}}
</div>"""
NEW = "{{Character|stablekey=character:a|health=150|mana=20|role=NPC}}"
OLD = NEW.replace("150", "100")


class RefreshTest(unittest.TestCase):
    def test_round_trip(self):
        current = BASE.replace("Vendor", "Trader").replace("20", "25") + "\nPlayer notes."
        after = merge(OLD, current, NEW)
        self.assertEqual(after, current.replace("100", "150"))
        self.assertEqual(merge(OLD, after, NEW), after)
        self.assertEqual(merge(NEW, after, OLD), current)

    def test_refuse_collision(self):
        for changed in (
            BASE.replace("100", "125"),
            BASE.replace("|health = 100", ""),
            BASE.replace("100", "100|health=100"),
            BASE.replace("character:a", "character:b"),
            BASE.replace("stablekey", "renamed"),
            BASE + BASE,
            BASE.replace("cp-profile", "other"),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                merge(OLD, changed, NEW)

    def test_refuse_stale_or_missing_source(self):
        for generated in (NEW.replace("character:a", "character:b"), NEW.replace("150", ""), NEW + NEW):
            with self.subTest(generated=generated), self.assertRaises(ValueError):
                merge(OLD, BASE, generated)
