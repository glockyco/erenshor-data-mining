"""Check authored copy without rewriting historical source snapshots."""

import json
import unittest
from pathlib import Path

HUBS = Path(__file__).parent / "hubs"


class ReaderCopyTest(unittest.TestCase):
    def test_straight_quotes(self):
        files = [*HUBS.rglob("*.wiki"), *HUBS.rglob("*.lua"), *HUBS.glob("drafts/*.json")]
        copy = {str(path.relative_to(HUBS)): path.read_text() for path in files}
        for title, passage in json.loads((HUBS / "passages.json").read_text()).items():
            copy[title] = passage["after"]
        for name, text in copy.items():
            with self.subTest(name=name):
                lines = [
                    i for i, line in enumerate(text.splitlines(), 1) if set(line) & set("\u2018\u2019\u201c\u201d")
                ]
                self.assertEqual(lines, [], "Use straight quotes and apostrophes on these lines")

    def test_quest_pages_skip_blanket_warnings(self):
        for path in [HUBS / "Quests.wiki", *(HUBS / "mathers").glob("*.wiki")]:
            with self.subTest(page=path.stem):
                self.assertNotRegex(path.read_text(), r"(?i)\{\{\s*spoiler\s*[}|]|contains spoilers")
