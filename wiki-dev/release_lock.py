"""Check a freshly rebuilt private review against the recorded editorial and media decisions."""

import argparse
import hashlib
import json
from pathlib import Path

from release_review import PROTECTED

LICENSE_PAGES = ("MediaWiki:Licenses", "Template:License", "Template:License/Game", "Template:License/template")


def digest(value):
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def decisions(inventory, review, sources):
    """Only store signatures in the checkout. The original contributions stay in the private review."""
    edits = {}
    for title, row in review["changes"].items():
        public = inventory[title]["public"] or {}
        if title in PROTECTED or row["base"] != public.get("revid") or (row["before"] is None) != (not public):
            raise ValueError(f"Check contributor revision for {title}")
        edits[title] = digest([row["base"], row["before"], row["proposed"]])

    retained = {}
    additions = {}
    for title, row in review["media"].items():
        if row["action"] in {"retain", "compare"} and row["public"] and row["target"]:
            retained[title] = [row["target"], row["public"], row["local"]]
        elif row["action"] == "check source and credit" and not row["public"]:
            info = sources.get(title, {})
            if not (
                info.get("file")
                and info["file"] == row["local"]
                and info.get("sources")
                and info.get("attribution")
                and info["attribution"] in info["proposed_file_page"]
            ):
                raise ValueError(f"Check source and attribution for {title}")
            additions[title] = digest([info["file"], info["sources"], info["proposed_file_page"]])
        else:
            raise ValueError(f"Unresolved file decision for {title}")
    if additions.keys() != sources.keys():
        raise ValueError("Unexpected file additions")
    return {
        "text": edits,
        "new_files": additions,
        "keep_hosted": digest(retained),
        "license_revisions": {title: inventory[title]["public"]["revid"] for title in LICENSE_PAGES},
    }


def check(expected, actual):
    if expected.keys() != actual.keys():
        raise ValueError("Different release sections")
    changes = []
    for group, old in expected.items():
        new = actual[group]
        if isinstance(old, dict):
            changes.extend(f"{group} / {k}" for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k))
        elif old != new:
            changes.append(group)
    if changes:
        raise ValueError("Review changed. Recheck " + ", ".join(changes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inventory", "review", "sources"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    lock = Path(__file__).parent / "hubs/release-lock.json"
    current = decisions(*(json.loads(path.read_text()) for path in (args.inventory, args.review, args.sources)))
    check(json.loads(lock.read_text()), current)
    print("Reviewed text, retained media, new file credits and license revisions match.")


if __name__ == "__main__":
    main()
