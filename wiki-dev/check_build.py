"""Check the main export against the installed game and a fresh public Steam branch ID."""

import argparse
import json
import re
import sqlite3
from pathlib import Path

from erenshor.infrastructure.steam.installation import find_game_installation, read_manifest_fields

MAIN = Path(__file__).resolve().parents[1] / "variants/main"


def verify(expected, manifest, root):
    steam = read_manifest_fields(manifest, {"StateFlags", "buildid", "TargetBuildID"})
    if steam.get("StateFlags") != "4" or steam.get("TargetBuildID") not in (None, "0", steam.get("buildid")):
        raise ValueError(f"Steam installation incomplete or update pending: {steam}")
    with sqlite3.connect((root / "erenshor-main.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        [(build,)] = db.execute("SELECT game_build_id FROM code_facts_meta")
    lua = (root / "wiki/lua/Erenshor/Data/Build.lua").read_text()
    [module] = re.findall(r'\["gameBuildId"\]\s*=\s*"(\d+)"', lua)
    sources = {
        "public": expected,
        "installed": steam["buildid"],
        "Unity": json.loads((root / "unity/build.json").read_text())["build_id"],
        "database": str(build),
        "Lua": module,
    }
    if set(sources.values()) != {expected}:
        raise ValueError(f"Build mismatch: {sources}")
    return sources


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_build", help="Current build ID of the public branch for Steam app 2382520")
    args = parser.parse_args()
    print(verify(args.public_build, find_game_installation("main", "2382520").manifest, MAIN))
