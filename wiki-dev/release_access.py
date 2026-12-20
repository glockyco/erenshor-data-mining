"""Check hosted title actions and base revisions without requesting an edit token."""

import argparse
import json
from pathlib import Path

from mirror_live import LIVE_API

from erenshor.infrastructure.config import load_config
from erenshor.infrastructure.wiki.client import MediaWikiClient


def targets(review):
    groups = {"bot": {}, "interface": {}, "administrator": {}}
    for title, change in review["changes"].items():
        role = "interface" if title.startswith("MediaWiki:") else "bot"
        groups[role][title] = change["base"]
    for title, record in review["media"].items():
        if record["action"] == "check source and credit":
            groups["bot"][title] = None
    groups["administrator"] = {
        t: None for role in ("bot", "interface") for t, rev in groups[role].items() if rev is None
    }
    return groups


def inspect_page(page, base, rollback):
    if page.get("invalid") or bool(page.get("missing")) != (base is None) or (page.get("lastrevid") or None) != base:
        return ["revision changed"]
    required = ["edit"]
    if base is None:
        required.append("create")
    if page["ns"] == 6:
        required.append("upload")
    if rollback:
        required = ["delete"]
    return [action for action in required if page["actions"].get(action) is not True]


def cascade_holds(results, rights):
    if "protect" in rights:
        return []
    return [
        title
        for title, record in results.items()
        if "edit" in record["blocked"]
        and any(rule["type"] == "edit" and (rule.get("cascade") or rule.get("source")) for rule in record["protection"])
    ]


def check(client, user, titles, rollback):
    names = sorted(titles)
    results = {}
    for i in range(0, len(names), 40):
        result = client._request(
            {
                "action": "query",
                "prop": "info",
                "intestactions": "delete" if rollback else "edit|create|upload",
                "intestactionsdetail": "boolean",
                "inprop": "protection",
                "titles": "|".join(names[i : i + 40]),
                "assertuser": user,
                "formatversion": "2",
            }
        )
        if "warnings" in result or "continue" in result:
            raise ValueError("Check incomplete action response")
        for page in result["query"]["pages"]:
            title = page["title"]
            results[title] = {"blocked": inspect_page(page, titles[title], rollback), "protection": page["protection"]}
    if results.keys() != titles.keys():
        raise ValueError("Review title normalization")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    config = load_config().global_.mediawiki
    if config.api_url != LIVE_API:
        raise ValueError("Expected the public Erenshor wiki")
    results = {}
    groups = targets(json.loads(args.review.read_text()))
    for role, group in groups.items():
        username = getattr(config, role + "_username")
        password = getattr(config, role + "_password")
        if not username or not password:
            raise ValueError(f"No {role} session configured")
        client = MediaWikiClient(api_url=LIVE_API, bot_username=username, bot_password=password)
        try:
            client.login()
            user = username.partition("@")[0]
            results[role] = check(client, user, group, role == "administrator")
            # A sysop account can have narrower bot-password grants than its browser session.
            if role == "administrator":
                failed = {t: groups["bot"][t] for t, v in results["bot"].items() if "edit" in v["blocked"]}
                if failed:
                    results["administrator_edit_check"] = check(client, user, failed, False)
                    rights = client.get_current_user_rights(assertion="user", assert_user=user)
                    for title in cascade_holds(results["administrator_edit_check"], rights):
                        print(f"{title} has cascading protection and the administrator API session lacks protect")
        finally:
            client.close()
    with args.output.open("x") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    blocked = [t for role in groups for t, v in results[role].items() if v["blocked"]]
    if blocked:
        raise SystemExit("Check access or revisions for " + ", ".join(blocked))


if __name__ == "__main__":
    main()
