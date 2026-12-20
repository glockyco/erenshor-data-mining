"""Carry receipts into a reviewed CSS correction without issuing a hosted edit."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from deploy_release import LIVE_API, session
from release_bundle import manifest, signature
from release_runner import checked_state, exclusive, save, verify_all


def amend(old, new, state, titles):
    if state["pending"] or state["reversing"] or state["restored"]:
        raise ValueError("Reconcile pending operations or complete reversal first")
    if list(old) != list(new) or list(state["written"]) != list(old)[: len(state["written"])]:
        raise ValueError("Release sequence changed")
    changed = {t for t in old if old[t] != new[t]}
    if not changed or changed != set(titles):
        raise ValueError("Review the exact list of modified stylesheets")
    for title in changed:
        if title in state["written"] or not title.startswith("Template:") or not title.endswith("/styles.css"):
            raise ValueError(f"Only unpublished template styles may change: {title}")
        if {**old[title], "proposed": new[title]["proposed"]} != new[title]:
            raise ValueError(f"Only the proposed CSS may change: {title}")
    return {**state, "previous_signature": state["signature"], "signature": signature(new)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("previous", "previous_lock", "journal", "candidate", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--style", action="append", required=True)
    args = parser.parse_args()
    if args.journal.with_suffix(".lock").resolve() == args.output.with_suffix(".lock").resolve():
        parser.error("Choose a separate output journal")
    with exclusive(args.journal), exclusive(args.output), ExitStack() as stack:
        if args.output.exists():
            raise ValueError("Choose a new journal")
        old = manifest(args.previous, lock=args.previous_lock)
        new = manifest(args.candidate)
        state = checked_state(args.journal, old, LIVE_API)
        updated = amend(old, new, state, args.style)
        verify_all(session(stack, LIVE_API, "bot"), new, updated)
        save(args.output, updated)
        print("Verified", len(new), "targets and carried", len(state["written"]), "receipts", updated["signature"])


if __name__ == "__main__":
    main()
