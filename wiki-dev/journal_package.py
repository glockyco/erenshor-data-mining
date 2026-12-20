"""Prepare a private Journal review directory. Never log in or publish."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from journal_candidate import ORDER, build


def package(baseline, candidate, audit, images, dest):
    if candidate != build(baseline["pages"]) or tuple(candidate["changes"]) != ORDER:
        raise ValueError("Recheck the candidate and publishing order against both wikis")
    if set(audit) != set(candidate["media_review"]):
        raise ValueError("Incomplete media audit")
    if any(record.get("check") == "Missing response" for record in audit.values()):
        raise ValueError("Incomplete public image responses")
    for folder in ("before", "after", "media"):
        (dest / folder).mkdir()
    for i, (title, row) in enumerate(candidate["changes"].items(), 1):
        name = f"{i:02}-{title.replace(':', '-').replace('/', '-')}.txt"
        for side in ("before", "after"):
            if row[side] is not None:
                (dest / side / name).write_bytes(row[side].encode())
    for title, row in candidate["media_review"].items():
        record = audit[title]
        if (record["local"], record["public"]) != (row["local"]["file"], row["public"]["file"]):
            raise ValueError(f"Stale audit for {title}")
        if record["public"]:
            continue
        name = title.removeprefix("File:").replace(" ", "_")
        if (
            Path(name).name != name
            or row["public"]["revision"]
            or not record.get("origin")
            or not record.get("proposed_description")
        ):
            raise ValueError(f"Review media source for {title}")
        data = (images / name).read_bytes()
        if hashlib.sha1(data).hexdigest() != record["local"] or record["sha1"] != record["local"]:
            raise ValueError(f"Different image for {title}")
        (dest / "media" / name).write_bytes(data)
        (dest / "media" / (name + ".txt")).write_text(record["proposed_description"] + "\n")
    for name, value in (("candidate", candidate), ("baseline", baseline), ("media-review", audit)):
        (dest / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2))
    with (dest / "SHA256SUMS").open("x") as out:
        for path in sorted(dest.rglob("*")):
            if path.is_file() and path.name != "SHA256SUMS":
                print(hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(dest), sep="  ", file=out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("baseline", "candidate", "audit", "images", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new directory")
    with TemporaryDirectory(dir=args.output.parent) as temp:
        dest = Path(temp) / "review"
        dest.mkdir()
        package(
            *(json.loads(path.read_text()) for path in (args.baseline, args.candidate, args.audit)), args.images, dest
        )
        dest.rename(args.output)


if __name__ == "__main__":
    main()
