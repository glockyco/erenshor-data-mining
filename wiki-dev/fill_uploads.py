"""Fetch only missing originals and import verified uploads without overwriting."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fill_missing import missing
from mirror_audit import LOCAL, uploads
from mirror_live import CONTAINER, LIVE_API, USER_AGENT, _json_get


def digest(path):
    return hashlib.sha1(path.read_bytes(), usedforsecurity=False).hexdigest()


def fetch(client, cache, info):
    name = info["name"]
    url = info["url"]
    if Path(name).name != name or not name or not url.startswith("https://erenshor.wiki.gg/images/"):
        raise ValueError(f"Unexpected image source for {name}")
    path = cache / name
    if path.is_file() and digest(path) == info["sha1"]:
        return path
    for candidate in (urlsplit(url)._replace(query="").geturl(), url + "&format=original", url):
        try:
            response = client.get(candidate)
            response.raise_for_status()
        except httpx.HTTPError:
            continue
        if hashlib.sha1(response.content, usedforsecurity=False).hexdigest() == info["sha1"]:
            path.write_bytes(response.content)
            return path
    raise ValueError(f"Original unavailable or changed for {name}")


def unsupported(todo):
    site = _json_get(LOCAL, {"action": "query", "meta": "siteinfo", "siprop": "fileextensions", "formatversion": "2"})
    allowed = {row["ext"].casefold() for row in site["query"]["fileextensions"]}
    return sorted(title for title, info in todo.items() if Path(info["name"]).suffix[1:].casefold() not in allowed)


def run(report, cache):
    cache.mkdir(parents=True, exist_ok=True)
    public = uploads(LIVE_API)
    todo = {t: public[t] for t, v in report.items() if v["status"] == "missing" and v["public"]["file"]}
    blocked = unsupported(todo)
    for title in blocked:
        del todo[title]
    for title, info in todo.items():
        if info["sha1"] != report[title]["public"]["file"]:
            raise ValueError(f"Changed upload: {title}")
    with httpx.Client(timeout=60, headers={"User-Agent": USER_AGENT}) as client, ThreadPoolExecutor(4) as pool:
        paths = dict(zip(todo, pool.map(lambda i: fetch(client, cache, i), todo.values()), strict=True))
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        for i in range(0, len(paths), 40):
            for title in missing(list(paths)[i : i + 40]):
                p = paths[title]
                if digest(p) != todo[title]["sha1"]:
                    raise ValueError(title)
                (Path(tmp) / p.name).hardlink_to(p)
        if any(Path(tmp).iterdir()):
            folder = "/tmp/reader-images-" + uuid4().hex
            subprocess.run(["docker", "cp", tmp, f"{CONTAINER}:{folder}"], check=True)
            try:
                subprocess.run(
                    [
                        "docker",
                        "exec",
                        CONTAINER,
                        "php",
                        "maintenance/run.php",
                        "importImages",
                        "--comment=Original from https://erenshor.wiki.gg (see source file history for credits)",
                        folder,
                    ],
                    check=True,
                )
            finally:
                subprocess.run(["docker", "exec", CONTAINER, "rm", "-r", folder], check=True)
    local = uploads(LOCAL)
    failures = [t for t, i in todo.items() if local.get(t, {}).get("sha1") != i["sha1"]]
    if failures:
        raise SystemExit(f"Review skipped or conflicting files: {failures}")
    print(f"Verified {len(todo)} originals")
    if blocked:
        raise SystemExit(f"Skipped by local file extension policy: {blocked}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    run(json.loads(args.audit.read_text()), args.cache)
