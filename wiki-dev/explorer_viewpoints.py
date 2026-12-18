"""Report candidate entrance positions for a local Explorer landscape shoot."""

import json
import sqlite3
from pathlib import Path


def viewpoints(db: sqlite3.Connection) -> list[dict[str, object]]:
    """Retain tied entrances for review instead of guessing which way players arrive."""
    zones = db.execute("""
        SELECT stable_key, scene_name, display_name FROM zones
        WHERE wiki_page_name IS NOT NULL ORDER BY scene_name
    """)
    report = []
    for key, scene, name in zones:
        arrivals = db.execute(
            """
            SELECT landing_position_x, landing_position_y, landing_position_z, count(*) AS arrivals
            FROM zone_line_connections
            WHERE is_usable=1 AND destination_zone_stable_key=?
              AND landing_position_x IS NOT NULL AND landing_position_y IS NOT NULL
              AND landing_position_z IS NOT NULL
            GROUP BY 1,2,3 ORDER BY arrivals DESC,1,2,3
        """,
            (key,),
        ).fetchall()
        candidates = [{"position": [x, y, z], "incoming_lines": n} for x, y, z, n in arrivals if n == arrivals[0][3]]
        report.append(
            {
                "scene": scene,
                "zone": name,
                "entrances": candidates,
                "status": "missing" if not candidates else "tie" if len(candidates) > 1 else "candidate",
            }
        )
    return report


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "variants/main/erenshor-main.sqlite"
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        print(json.dumps(viewpoints(db), indent=2, ensure_ascii=False))
