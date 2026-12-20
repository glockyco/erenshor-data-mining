"""Check rendered articles on the hosted wiki against a private deployment journal."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from check_hub_dependencies import audit_readers, compare_readers
from check_release_consumers import consumers, issues
from deploy_release import LIVE_API, session
from release_bundle import load, manifest
from release_runner import checked_state, exclusive


def hosted_reader(client, receipts):
    def read(action, **params):
        if action not in {"query", "parse"}:
            raise ValueError("Only query and parse are supported")
        data = client._request({**params, "action": action, "formatversion": "2", "assertuser": client.edit_account})
        if "continue" in data:
            raise ValueError("Incomplete hosted response")
        result = data[action]
        if action == "parse":
            title = params["page"]
            if title in receipts and result["revid"] != receipts[title]:
                raise ValueError(f"Different live revision for {title}")
        return result

    return read


def check_legacy(read, review):
    pages = consumers(review)
    if not pages:
        raise ValueError("Missing earlier article scope")
    failures = {}
    for title in pages:
        parsed = read("parse", page=title, prop="text|limitreportdata|revid")
        if errors := issues(parsed):
            failures[title] = errors
    if failures:
        raise ValueError(f"Review earlier consumers: {failures}")
    print(f"Verified {len(pages)} earlier articles")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if bool(args.compare) != bool(args.report):
        parser.error("Pass both --compare and --report for the final reader check")
    rows = manifest(args.folder)
    with exclusive(args.journal), ExitStack() as stack:
        state = checked_state(args.journal, rows, LIVE_API)
        if state["reversing"] or state["pending"]:
            raise ValueError("Reconcile pending operations or complete recovery first")
        required = {t for t, row in rows.items() if args.report or row["batch"] == "components"}
        if not required <= state["written"].keys():
            raise ValueError("Finish the relevant deployment batches first")
        read = hosted_reader(session(stack, LIVE_API, "bot"), state["written"])
        if args.compare:
            expected = load(args.compare)
            audit_readers(read, list(expected["pages"]), args.report)
            compare_readers(expected, load(args.report))
        else:
            check_legacy(read, load(args.folder / "review.json"))


if __name__ == "__main__":
    main()
