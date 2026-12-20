"""Rehearse a private candidate on a disposable, seeded local MediaWiki."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from journal_baseline import revisions
from journal_candidate import ORDER
from preview_hubs import call, run


def check_state(candidate, snapshot):
    changes = json.loads(snapshot.read_text())["changes"]
    if tuple(changes) != ORDER:
        raise ValueError("Unexpected rehearsal plan. Check the stage baseline and release order.")
    for title, row in changes.items():
        expected = candidate["changes"][title]
        if any(row[key] != expected[key] for key in ("before", "after")):
            raise ValueError(f"Different content for {title}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "apply", "rollback"))
    parser.add_argument("port", type=int)
    parser.add_argument("package", type=Path)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or args.port == 8088:
        parser.error("Choose a separate loopback wiki")
    candidate = json.loads((args.package / "candidate.json").read_text())
    if tuple(candidate["changes"]) != ORDER:
        raise ValueError("Unexpected release scope")
    pilot = {}
    for i, title in enumerate(ORDER, 1):
        [path] = (args.package / "after").glob(f"{i:02}-*.txt")
        if hashlib.sha256(path.read_bytes()).hexdigest() != candidate["changes"][title]["sha256"]:
            raise ValueError(f"Different content for {title}")
        pilot[title] = path
    origin = f"http://localhost:{args.port}"
    with httpx.Client(base_url=origin, trust_env=False, timeout=120) as client:
        base = urlsplit(call(client, "query", meta="siteinfo")["general"]["base"])
        if f"{base.scheme}://{base.netloc}" != origin:
            raise ValueError("Unexpected wiki origin")
        if args.mode != "plan":
            check_state(candidate, args.snapshot)
        if args.mode != "rollback":
            pinned = candidate["retained"]
            actual = revisions(origin + "/api.php", set(pinned))
            for title, row in pinned.items():
                if row["text"] != actual[title]["text"]:
                    raise ValueError(f"Stale dependency: {title}")
        run(client, args.snapshot, args.mode, pilot=pilot)
        check_state(candidate, args.snapshot)
        side = "after" if args.mode == "apply" else "before"
        for title, row in candidate["changes"].items():
            [page] = call(client, "query", titles=title, prop="revisions", rvprop="content", rvslots="main")["pages"]
            body = None if "missing" in page else page["revisions"][0]["slots"]["main"]["content"]
            if body != row[side]:
                raise ValueError(f"Check {title} on stage")


if __name__ == "__main__":
    main()
