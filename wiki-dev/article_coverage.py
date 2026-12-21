"""Join a fresh mirror audit to game identities and verified release receipts, read only."""

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from mirror_live import LIVE_API

HUBS = Path(__file__).resolve().parent / "hubs"
DB = HUBS.parents[1] / "variants/main/erenshor-main.sqlite"
HELD = {"Fallen Braxonia", "Brax's Plane of Elements", "Ripper's Keep"}


def receipts(paths):
    result = {}
    for path in paths:
        journal = json.loads(path.read_text())
        if any(journal.get(k) for k in ("restored", "pending", "reversing")):
            raise ValueError(f"Unsettled deployment in {path}")
        written = journal["written"]
        if journal.get("api") != LIVE_API or not written or written.keys() != journal.get("base", {}).keys():
            raise ValueError(f"Expected a complete public deployment in {path}")
        for title, revision in written.items():
            if type(revision) is not int or revision <= result.get(title, 0):
                raise ValueError(f"Invalid or out-of-order receipt for {title} in {path}")
        result.update(written)
    return result


def classify(pair, expected, reviewed):
    public = pair.get("public")
    if not public:
        return "missing"
    if public["redirect"]:
        return "redirect"
    if expected is not None and public["revid"] != expected:
        return "changed"
    if reviewed and expected is not None:
        return "released"
    return "unconfirmed" if reviewed else "other"


def report(db, audit, revisions):
    (build,) = db.execute("SELECT game_build_id FROM code_facts_meta").fetchone()
    zones = dict(db.execute("SELECT scene_name,wiki_page_name FROM zones"))
    reviewed = {zones[scene] for scene in json.loads((HUBS / "reviewed-stops.json").read_text())}
    for path in ("profiles/review.json", "mathers/review.json"):
        reviewed.update(json.loads((HUBS / path).read_text()))
    drift = [
        title for title, rev in revisions.items() if (audit.get(title, {}).get("public") or {}).get("revid") != rev
    ]
    result = {"build": build, "receipt_titles": len(revisions), "revision_drift": sorted(drift), "groups": {}}
    seen = set()
    for table in ("zones", "quests", "characters", "items"):
        groups = defaultdict(list)
        for key, title in db.execute(f"SELECT stable_key,wiki_page_name FROM {table} ORDER BY stable_key"):
            groups[title].append(key)
        unassigned = groups.pop(None, [])
        rows = {}
        for title in sorted(groups):
            seen.add(title)
            pair = audit.get(title, {})
            state = classify(pair, revisions.get(title), title in reviewed)
            rows[title] = {
                "keys": groups[title],
                "coverage": state,
                "mirror": pair.get("status", "absent"),
                "hold": title in HELD or "Bellwain" in title,
                "public_revision": (pair.get("public") or {}).get("revid"),
            }
        result["groups"][table] = {
            "counts": Counter(row["coverage"] for row in rows.values()),
            "unassigned": unassigned,
            "articles": rows,
        }
    result["unmapped_reviews"] = sorted(reviewed - seen)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("journals", type=Path, nargs="+", help="Completed release journals, oldest first")
    parser.add_argument("--database", type=Path, default=DB)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        data = report(db, json.loads(args.audit.read_text()), receipts(args.journals))
    with args.output.open("x") as f:
        json.dump(data, f, indent=2)
    print(data["build"], data["receipt_titles"], "titles checked", data["revision_drift"], data["unmapped_reviews"])
    for kind, group in data["groups"].items():
        print(kind, len(group["articles"]), dict(group["counts"]), len(group["unassigned"]), "unassigned")


if __name__ == "__main__":
    main()
