"""Audit outgoing and return paths on wiki-dev. A one-way link needs editorial judgment."""

import argparse
import csv
from functools import cache
from pathlib import Path

import httpx
from character_profiles import REVIEW
from preview_hubs import call


@cache
def linked(client: httpx.Client, title: str) -> set[str]:
    # The local pagelinks table can lag behind a module or template change.
    result = call(client, "parse", page=title, prop="links", redirects=1)
    return {link["title"] for link in result["links"] if link["ns"] == 0 and "exists" in link}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=60) as client:
        for title in REVIEW:
            targets = linked(client, title)
            inbound = {target for target in targets if title in linked(client, target)}
            if not targets:
                raise ValueError(f"No article links on {title}")
            rows.extend((title, page, page in inbound) for page in sorted(targets))
            print(title, len(targets), "outgoing,", len(inbound & targets), "direct returns")
    with args.output.open("x", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["pilot", "destination", "direct_return"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
