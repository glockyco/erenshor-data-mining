"""Apply a pinned text review to a separate private mirror and verify reversal."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from preview_hubs import DEFINITION, call, execute_snapshot
from release_review import PROTECTED


def order(title):
    if title in {"Erenshor Wiki", "MediaWiki:Sidebar"}:
        return 6
    if title == DEFINITION:
        return 4
    for rank, prefix in enumerate(("Module:Erenshor/Data/", "Module:", "Template:", "MediaWiki:")):
        if title.startswith(prefix):
            return rank
    return 5


def snapshot(changes, revisions):
    if set(changes) != set(revisions) or PROTECTED.intersection(changes):
        raise ValueError("Unexpected release scope")
    result = {}
    for title in sorted(changes, key=lambda t: (order(t), t)):
        row = changes[title]
        revision = revisions[title]
        text = revision.get("slots", {}).get("main", {}).get("content")
        if text != row["before"] or (text is None) != (row["base"] is None):
            raise ValueError(f"Different public baseline for {title}")
        result[title] = {"before": text, "after": row["proposed"], "base": revision.get("revid")}
    return result


def read(client, changes):
    revisions = {}
    for start in range(0, len(changes), 25):
        pages = call(
            client,
            "query",
            titles="|".join(list(changes)[start : start + 25]),
            prop="revisions",
            rvprop="ids|content",
            rvslots="main",
        )["pages"]
        for page in pages:
            revisions[page["title"]] = {} if page.get("missing") else page["revisions"][0]
    if set(revisions) != set(changes):
        raise ValueError("Incomplete stage inventory")
    return revisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "apply", "rollback"))
    parser.add_argument("port", type=int)
    parser.add_argument("review", type=Path)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or args.port == 8088:
        parser.error("Use a separate loopback stage")
    origin = f"http://localhost:{args.port}"
    changes = json.loads(args.review.read_text())["changes"]
    with httpx.Client(base_url=origin, trust_env=False, timeout=600) as client:
        base = urlsplit(call(client, "query", meta="siteinfo")["general"]["base"])
        if f"{base.scheme}://{base.netloc}" != origin:
            raise ValueError("Unexpected stage origin")
        if args.mode == "plan":
            plan = snapshot(changes, read(client, changes))
            with args.snapshot.open("x") as stream:
                json.dump({"origin": origin, "changes": plan}, stream, ensure_ascii=False, indent=2)
            return
        state = json.loads(args.snapshot.read_text())
        plan = state["changes"]
        if list(plan) != sorted(changes, key=lambda t: (order(t), t)) or PROTECTED.intersection(changes):
            raise ValueError("Unexpected rehearsal order or scope")
        for t, v in plan.items():
            if (v["before"], v["after"]) != (changes[t]["before"], changes[t]["proposed"]):
                raise ValueError(f"Review changed for {t}")
        execute_snapshot(client, args.snapshot, args.mode, read(client, plan), validate_areas=True)
        side = "after" if args.mode == "apply" else "before"
        for title, rev in read(client, plan).items():
            if rev.get("slots", {}).get("main", {}).get("content") != plan[title][side]:
                raise ValueError(f"Unexpected {side} text for {title}")
        print(f"Verified {len(plan)} titles after {args.mode}")


if __name__ == "__main__":
    main()
