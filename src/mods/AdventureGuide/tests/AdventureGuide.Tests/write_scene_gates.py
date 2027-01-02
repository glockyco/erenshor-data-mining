"""Write scene-gates.txt, from which the test game learns what the guide data doesn't say.

It reads main's raw database and exported project.
"""

import re
import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path

COMMAND = "uv run python src/mods/AdventureGuide/tests/AdventureGuide.Tests/write_scene_gates.py"
HEADER = f"""\
# What holds characters back in the scenes, and real names, which the guide data says only in part.
# Written by: {COMMAND}
# off|<spawn> is switched off until a script or the planning table switches it on.
# starts|<spawn>|<quest> and stops|<spawn>|<quest> hold or end a spawn point.
# named|<key>|<name> is a character prefab whose name in the game isn't the one in its key.
"""
QUERIES = (
    "SELECT DISTINCT 'off', StableKey FROM SpawnPoints WHERE IsEnabled = 0 ORDER BY 2",
    "SELECT DISTINCT 'starts', StableKey, SpawnUponQuestCompleteStableKey FROM SpawnPoints"
    " WHERE SpawnUponQuestCompleteStableKey IS NOT NULL ORDER BY 2",
    "SELECT DISTINCT 'stops', SpawnPointStableKey, QuestStableKey FROM SpawnPointStopQuests ORDER BY 2, 3",
)


NAME = re.compile(r"^  m_Name: (.*)$", re.MULTILINE)
ROOT = re.compile(r"m_GameObject: \{fileID: (-?\d+)\}(?:(?!^---).)*?m_Father: \{fileID: 0\}", re.DOTALL | re.MULTILINE)


def real_name(prefab: Path) -> str:
    """Return the name inside the file. AssetRipper replaces some of its characters in the file's own name."""
    text = prefab.read_text(encoding="utf-8")
    if root := ROOT.search(text):
        text = text[text.index(f"--- !u!1 &{root[1]}\n") :]
    name = NAME.search(text)
    if not name:
        return prefab.stem
    return name[1][1:-1].replace("''", "'") if name[1].startswith("'") else name[1].strip()


def renamed(connection: sqlite3.Connection, project: Path) -> Iterator[str]:
    """Yield the character prefabs whose key comes from a changed file name."""
    keys = {key for (key,) in connection.execute("SELECT StableKey FROM Characters WHERE IsPrefab = 1")}
    for prefab in sorted((project / "Assets").rglob("*_*.prefab")):
        key = f"character:{prefab.stem.strip().lower()}"
        if key in keys and (name := real_name(prefab)) != prefab.stem:
            yield f"named|{key}|{name}"


def main(variant: str = "variants/main") -> None:
    database = Path(variant, "erenshor-main-raw.sqlite").resolve()
    connection = sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
    lines = ["|".join(row) for query in QUERIES for row in connection.execute(query)]
    lines += renamed(connection, Path(variant, "unity", "ExportedProject"))
    Path(__file__).with_name("scene-gates.txt").write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
