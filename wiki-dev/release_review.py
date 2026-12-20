"""Build a private, read-only release review from the mirror and reader audits."""

import argparse
import difflib
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import character_profiles
from check_hub_dependencies import CONTRIBUTOR_FILES
from mirror_audit import LIVE_API, LOCAL, _json_get
from preview_hubs import DEFINITION, MATHERS_ORIGINALS, registration
from refresh_export import modules

PROTECTED = {
    "Bellwain Island",
    "Fallen Braxonia",
    "Brax's Plane of Elements",
    "Ripper's Keep",
    "MediaWiki:Common.css",
    "MediaWiki:Common.js",
}


def fetch(api, names, **params):
    names = sorted(names)
    for i in range(0, len(names), 25):
        result = _json_get(api, dict(action="query", formatversion="2", titles="|".join(names[i : i + 25]), **params))
        if "warnings" in result or "continue" in result:
            raise ValueError(f"Incomplete response for {names[i]}")
        yield result["query"]
        if api == LIVE_API:
            time.sleep(0.35)


def texts(rows, titles, side):
    api = LIVE_API if side == "public" else LOCAL
    result = {}
    for batch in fetch(api, titles, prop="revisions", rvprop="ids|sha1|content", rvslots="main"):
        for page in batch["pages"]:
            title = page["title"]
            base = rows[title][side]
            if base is None and page.get("missing"):
                result[title] = None
                continue
            rev = page.get("revisions", [{}])[0]
            if not base or (rev.get("revid"), rev.get("sha1")) != (base["revid"], base["sha1"]):
                raise ValueError(f"Stale {side} revision of {title}")
            result[title] = rev["slots"]["main"]["content"]
    if set(result) != set(titles):
        raise ValueError("Check title normalization")
    return result


def resolve_files(names):
    result = {}
    for batch in fetch(LIVE_API, names, prop="imageinfo", iiprop="sha1", redirects="1"):
        redirects = {v["from"]: v["to"] for v in batch.get("redirects", [])}
        images = {p["title"]: p.get("imageinfo", [{}])[0].get("sha1") for p in batch["pages"]}
        for name in names.intersection(redirects):
            seen = set()
            target = name
            while target in redirects:
                if target in seen:
                    raise ValueError(f"Circular file redirect {name}")
                seen.add(target)
                target = redirects[target]
            result[name] = (target, images[target])
        for name, sha in images.items():
            if name in names:
                result[name] = (name, sha)
    if set(result) != names:
        raise ValueError("Unresolved file titles")
    return result


def media(rows, report):
    names = set(report["images"]) - set(report["optional_missing"])
    aliases = resolve_files({n for n in names if not (rows[n]["public"] or {}).get("file")})
    output = {}
    for name in sorted(names):
        record = rows[name]
        local = (record["local"] or {}).get("file")
        target, public = aliases.get(name, (name, (record["public"] or {}).get("file")))
        if public:
            action = "compare" if local and local != public else "retain"
        elif record["public"] or not local:
            action = "investigate"
        else:
            action = "check source and credit"
        output[name] = {
            "action": action,
            "target": target,
            "public": public,
            "local": local,
            "pages": report["images"][name],
        }
    return output


def verified_export(rows, files):
    stale = []
    for title, path in files.items():
        text = path.read_text().strip()
        hashes = {hashlib.sha1(content.encode(), usedforsecurity=False).hexdigest() for content in (text, text + "\n")}
        if (rows.get(title, {}).get("local") or {}).get("sha1") not in hashes:
            stale.append(title)
    if stale:
        raise ValueError(f"Stale or missing local export: {stale}")
    return set(files)


def verified_contributors(rows, report):
    missing = CONTRIBUTOR_FILES.keys() - set(report["components"])
    if missing:
        raise ValueError(f"Refresh contributor dependencies: {sorted(missing)}")
    verified_export(rows, CONTRIBUTOR_FILES)


def review(rows, report):
    if not {DEFINITION, "Quests", "NPCs", "Zones", "Enemies", "Category:Items", "Erenshor Wiki"} <= rows.keys():
        raise ValueError("Use mirror_audit.py --release")
    verified_contributors(rows, report)
    generated = verified_export(rows, modules())
    titles = set(report["components"]) | set(report["pages"]) | generated
    for title, page in report["pages"].items():
        if page["revision"] != rows[title]["local"]["revid"]:
            raise ValueError(f"Reparse {title}")
    dependencies = {name for page in report["pages"].values() for name in page["dependencies"]}
    links = {name for page in report["pages"].values() for name in page["links"]}
    # Shared host modules can be provided by the farm. Never copy a local compatibility shim.
    titles.update(n for n in dependencies if n.startswith(("Module:Erenshor/", "Template:")) and n in rows)
    # Compatibility readers exercise shared code without replacing public articles.
    titles -= PROTECTED | {"Bard", "Braided Belt", "A Skeleton Captain", "Zashlyn Bloodbane"}
    changed = {t for t in titles if rows[t]["status"] in {"local-only", "review"}}
    before = texts(rows, changed, "public")
    after = texts(rows, changed, "local")
    changes = {}
    for title in sorted(changed):
        old = before[title]
        new = after[title]
        base = (rows[title]["public"] or {}).get("revid")
        if title == DEFINITION:
            new = character_profiles.registration(registration(old))
        if title in MATHERS_ORIGINALS and base != MATHERS_ORIGINALS[title]["public_revision"]:
            raise ValueError(f"Review contributor changes on {title}")
        if any(s in new for s in ("localhost:", "127.0.0.1:", "Gadget-reader-drafts", "[[Review/")):
            raise ValueError(f"Review local content in {title}")
        changes[title] = {
            "base": base,
            "before": old,
            "proposed": new,
            "diff": "".join(
                difflib.unified_diff(
                    (old or "").splitlines(True), new.splitlines(True), fromfile="public", tofile="proposed"
                )
            ),
        }
    return {
        "generated_modules": sorted(generated),
        "changes": changes,
        "media": media(rows, report),
        "fallbacks": report["optional_missing"],
        "check_runtime": sorted(dependencies - titles),
        "check_links": sorted(t for t in links - titles if not rows.get(t, {}).get("public")),
        "outside_review": {
            t: r["status"]
            for t, r in rows.items()
            if not t.startswith("File:") and t not in titles and r["status"] != "same"
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inventory", "dependencies", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = review(json.loads(args.inventory.read_text()), json.loads(args.dependencies.read_text()))
    with args.output.open("x") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print({k: len(v) for k, v in result.items()})
    print(Counter(v["action"] for v in result["media"].values()))


if __name__ == "__main__":
    main()
