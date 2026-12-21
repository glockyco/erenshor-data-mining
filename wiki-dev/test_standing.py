"""Local build acceptance for the faction pages."""

import sqlite3
import unittest
from pathlib import Path

import standing


class StandingTest(unittest.TestCase):
    def test_existing_prose_and_repeat_run(self):
        old = "Back to [[Factions]]\n{{Faction\n}}\n== Founding ==\nA story."
        new = standing.article(old)
        self.assertIn(old.split("\n", 1)[1], new)
        self.assertEqual(standing.article(new), new)
        with self.assertRaises(ValueError):
            standing.article(old + "\n== Standing ==")

    def test_new_article_preserves_local_work(self):
        title = "Aquilimar Guild"
        source = standing.article(None, title)
        self.assertIn("{{Faction standing}}", source)
        self.assertEqual(standing.article(source, title), source)
        with self.assertRaises(ValueError):
            standing.article("Contributor text", title)

    def test_quest_trade_and_shared_identity(self):
        path = Path(__file__).resolve().parents[1] / "variants/main/erenshor-main.sqlite"
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
            data = standing.changes(db)
        self.assertEqual(set(data), standing.ARTICLES)
        guild = data["Aquilimar Guild"]
        self.assertEqual(guild["start"], -200)
        self.assertEqual(
            {s: r["amount"] for r in guild["rows"] if r["kind"] == "Quests" for s in r["sources"]},
            {"A Hidden Cause": 400, "A Key to Vitheo's Rest": 1},
        )
        a, b = "Fernalla's Children", "The Children of Sivakaya"
        for here, there, amount in [(a, b, 1), (b, a, -1)]:
            rows = [r for r in data[here]["rows"] if "A Skeleton Eye for Alyssia Fearnon" in r["sources"]]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["amount"], amount)
            self.assertIn({"page": there, "amount": -amount, "linked": True}, rows[0]["other"])
        self.assertFalse(any("Kilkay's Questline" in r["sources"] for r in data["The Azure Guard"]["rows"]))
        for page in data.values():
            sources = [(r["kind"], s) for r in page["rows"] for s in r["sources"]]
            self.assertEqual(len(set(sources)), len(sources))


if __name__ == "__main__":
    unittest.main()
