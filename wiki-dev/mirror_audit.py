"""Compare current article, category and file revisions with the public wiki."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from mirror_live import LIVE_API, _json_get

LOCAL = "http://localhost:8088/api.php"


DEFAULT_NAMESPACES = (0, 14, 6)
# Project, interface, templates, help and Scribunto support the reader pages.
RELEASE_NAMESPACES = (*DEFAULT_NAMESPACES, 4, 8, 10, 12, 828)


def inventory(url, namespaces=DEFAULT_NAMESPACES):
    rows = {}
    for namespace in namespaces:
        params = {
            "action": "query",
            "formatversion": "2",
            "generator": "allpages",
            "gapnamespace": str(namespace),
            "gaplimit": "500",
            "prop": "info|revisions",
            "rvprop": "sha1|timestamp|ids|user",
        }
        while True:
            for attempt in range(4):
                try:
                    data = _json_get(url, params)
                    if "warnings" in data or "error" in data:
                        raise ValueError(
                            f"Incomplete namespace {namespace}: {data.get('warnings') or data.get('error')}"
                        )
                    pages = data.get("query", {}).get("pages", [])
                    if not pages and "batchcomplete" not in data:
                        raise ValueError(f"Invalid query response for namespace {namespace}")
                    break
                except (OSError, KeyError, ValueError):
                    if attempt == 3:
                        raise
                    time.sleep(2**attempt)
            for page in pages:
                rev = page["revisions"][0]
                rows[page["title"]] = dict(rev, file=None, redirect=bool(page.get("redirect")))
            if "continue" not in data:
                break
            params.update(data["continue"])
            if url == LIVE_API:
                time.sleep(0.25)
        print(url, namespace, len(rows), flush=True)
    # imageinfo resolves redirects. Only allimages identifies original uploads.
    for title, image in uploads(url).items():
        if title in rows:
            rows[title]["file"] = image["sha1"]
    return rows


def uploads(url):
    images = {}
    params = {"action": "query", "list": "allimages", "ailimit": "500", "aiprop": "sha1|url|size"}
    while True:
        result = _json_get(url, params)
        for image in result["query"]["allimages"]:
            images[image["title"]] = image
        if "continue" not in result:
            return images
        params.update(result["continue"])
        if url == LIVE_API:
            time.sleep(0.25)


def compare(public, local):
    result = {}
    for title in sorted(public.keys() | local.keys()):
        src, dst = public.get(title), local.get(title)
        if not src:
            status = "local-only"
        elif not dst:
            status = "missing"
        elif src["file"] != dst["file"]:
            status = "file-conflict"
        elif src.get("sha1") and src["sha1"] == dst["sha1"]:
            status = "same"
        else:
            status = "review"
        result[title] = {"status": status, "public": src, "local": dst}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--release", action="store_true", help="Include shared wiki code and project pages")
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Choose a new audit path. Already exists: {args.output}")
    namespaces = RELEASE_NAMESPACES if args.release else DEFAULT_NAMESPACES
    rows = compare(inventory(LIVE_API, namespaces), inventory(LOCAL, namespaces))
    with args.output.open("x") as f:
        json.dump(rows, f, indent=2)
    print(Counter(r["status"] for r in rows.values()))


if __name__ == "__main__":
    main()
