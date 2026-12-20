"""Plan, check, reconcile or run one named batch of the reviewed wiki release."""

import argparse
from contextlib import ExitStack
from pathlib import Path

import release_runner as runner
from mirror_live import LIVE_API
from release_access import check as check_actions
from release_bundle import BATCHES, manifest, signature

from erenshor.infrastructure.config import load_config
from erenshor.infrastructure.wiki.client import MediaWikiClient
from erenshor.infrastructure.wiki.rate_limit import MediaWikiRequestPolicy


def endpoint(port):
    if port is None:
        return LIVE_API
    if not 1024 <= port <= 65535 or port == 8088:
        raise ValueError("Use a disposable rehearsal port")
    return f"http://localhost:{port}/api.php"


def session(stack, api, role):
    if api == LIVE_API:
        config = load_config().global_.mediawiki
        if config.api_url != api:
            raise ValueError("Different production origin")
        username = getattr(config, role + "_username")
        password = getattr(config, role + "_password")
    else:
        username, password = "WikiSysop", "DevWikiPassword-2026"
    if not username or not password:
        raise ValueError(f"No session configured for {role}")
    client = stack.enter_context(
        MediaWikiClient(
            api_url=api,
            bot_username=username,
            bot_password=password,
            timeout=600,
            request_policy=MediaWikiRequestPolicy(
                max_retries=0, read_retries=5, min_request_interval=0.8 if api == LIVE_API else 0
            ),
        )
    )
    client.login()
    general = client._request({"action": "query", "meta": "siteinfo", "assertuser": client.edit_account})["query"][
        "general"
    ]
    if not general["base"].startswith(api.removesuffix("api.php")):
        raise ValueError("Unexpected wiki origin")
    return client


def account(row, undo):
    if row["role"] == "browser" or (undo and row["base"] is None):
        return "administrator"
    return row["role"]


def reconcile(args, rows, state, connect):
    pending = state["pending"]
    if not pending or pending["title"] != args.title:
        raise ValueError("Specify the exact pending title")
    t = args.title
    row = rows[t]
    undo = pending["undo"]
    client = connect(account(row, undo))
    if args.mode == "acknowledge":
        if not args.revision and not (undo and row["base"] is None):
            raise ValueError("Supply the saved revision id")
        runner.record(client, args.journal, state, t, row, undo=undo, receipt=args.revision)
    else:
        page, file_hash = runner.inspect(client, {t: row})[t]
        runner.verify_page(t, row, page, file_hash, undo)
        if runner.rev(page) != runner.current(state, t):
            raise ValueError("The previous revision is no longer current")
        state["pending"] = None
        runner.save(args.journal, state)


def require_approval(args, rows):
    if args.port is None and args.approved_manifest != signature(rows):
        raise ValueError("Hosted execution requires the explicitly approved manifest signature")


def refresh(client, rows, state):
    # Refresh the touched pages first and let MediaWiki schedule link-table
    # updates on dependent articles. Do not force thousands of synchronous parses.
    opts = {"assertion": "user", "assert_user": client.edit_account}
    changed = {t for t in state["written"] if not rows[t]["file"] and runner.current(state, t)}
    dependents = set()
    for template in ("Character", "Zone", "Zone Navbox", "Item", "Quest", "Quest data/Infobox", "Zone overview"):
        dependents.update(client.get_embeddedin_pages("Template:" + template, **opts))
    for titles, force in ((changed, True), (dependents - changed, False)):
        for start in range(0, len(titles), 40):
            batch = sorted(titles)[start : start + 40]
            cleared = client.purge_pages(batch, force_link_update=force, **opts)
            if set(cleared) != set(batch):
                raise ValueError(f"Unconfirmed purge for {sorted(set(batch) - set(cleared))}")
    print("Refreshed", len(changed | dependents), "pages")


def preflight(todo, rows, state, connect, undo):
    groups = {}
    for t in todo:
        role = account(rows[t], undo)
        if rows[t]["role"] != "browser":
            groups.setdefault((role, undo and rows[t]["base"] is None), {})[t] = runner.current(state, t)
    for (role, deleting), targets in groups.items():
        client = connect(role)
        result = check_actions(client, client.edit_account, targets, deleting)
        failures = {t: row["blocked"] for t, row in result.items() if row["blocked"]}
        if failures:
            raise ValueError(f"Batch permissions or revisions changed: {failures}")


def apply_batch(args, rows, state, connect):
    undo = args.mode == "rollback"
    todo = runner.next_batch(rows, state, undo)
    if not todo or rows[todo[0]]["batch"] != args.batch:
        raise ValueError("Out of order or already complete")
    require_approval(args, rows)
    preflight(todo, rows, state, connect, undo)
    for title in todo:
        row = rows[title]
        client = connect(account(row, undo))
        runner.step(client, args.folder, args.journal, state, title, row=row, undo=undo, hosted=args.port is None)


def run(args, rows, api, connect):
    client = connect("bot")
    if args.mode == "plan":
        runner.plan(client, rows, args.journal, api == LIVE_API)
        print("Read-only baseline verified", len(rows), signature(rows))
        return
    state = runner.checked_state(args.journal, rows, api)
    if args.mode in ("acknowledge", "cancel-pending"):
        reconcile(args, rows, state, connect)
    if state["pending"]:
        raise ValueError(f"Check saved revision first: {state['pending']}")
    runner.verify_all(client, rows, state)
    if args.mode == "refresh":
        require_approval(args, rows)
        refresh(client, rows, state)
    if args.mode in ("apply", "rollback"):
        apply_batch(args, rows, state, connect)
        runner.verify_all(client, rows, state)
    print("Verified", len(rows), "targets. Applied", len(state["written"]), "restored", len(state["restored"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("plan", "check", "refresh", "apply", "rollback", "acknowledge", "cancel-pending")
    )
    parser.add_argument("folder", type=Path)
    parser.add_argument("journal", type=Path)
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--port", type=int)
    destination.add_argument("--hosted", action="store_true")
    parser.add_argument("--batch", choices=BATCHES)
    parser.add_argument("--approved-manifest")
    parser.add_argument("--title")
    parser.add_argument("--revision", type=int)
    args = parser.parse_args()
    api = endpoint(args.port)
    rows = manifest(args.folder)
    with runner.exclusive(args.journal), ExitStack() as stack:
        clients = {}

        def connect(role):
            if role not in clients:
                clients[role] = session(stack, api, role)
            return clients[role]

        run(args, rows, api, connect)


if __name__ == "__main__":
    main()
