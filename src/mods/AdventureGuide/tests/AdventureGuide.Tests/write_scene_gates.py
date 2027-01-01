"""Write scene-gates.txt, from which the test game learns what the scenes hold back, out of main's raw database."""

import sqlite3
import sys
from pathlib import Path

COMMAND = "uv run python src/mods/AdventureGuide/tests/AdventureGuide.Tests/write_scene_gates.py"
HEADER = f"""\
# What holds characters back in the scenes, which the guide data says only in part.
# Written by: {COMMAND}
# off|<spawn> is switched off until a script or the planning table switches it on.
# starts|<spawn>|<quest> and stops|<spawn>|<quest> hold or end a spawn point.
"""
QUERIES = (
    "SELECT DISTINCT 'off', StableKey FROM SpawnPoints WHERE IsEnabled = 0 ORDER BY 2",
    "SELECT DISTINCT 'starts', StableKey, SpawnUponQuestCompleteStableKey FROM SpawnPoints"
    " WHERE SpawnUponQuestCompleteStableKey IS NOT NULL ORDER BY 2",
    "SELECT DISTINCT 'stops', SpawnPointStableKey, QuestStableKey FROM SpawnPointStopQuests ORDER BY 2, 3",
)


def main(database: str = "variants/main/erenshor-main-raw.sqlite") -> None:
    connection = sqlite3.connect(f"{Path(database).resolve().as_uri()}?mode=ro", uri=True)
    lines = ["|".join(row) for query in QUERIES for row in connection.execute(query)]
    Path(__file__).with_name("scene-gates.txt").write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
