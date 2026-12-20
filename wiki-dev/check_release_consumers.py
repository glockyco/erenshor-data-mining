"""Parse older contributors' articles on an isolated mirror after deploying shared components."""

import argparse
from pathlib import Path

import httpx
from deploy_release import endpoint
from preview_hubs import call
from release_bundle import load

LIMITS = {"limitreport-postexpandincludesize", "scribunto-limitreport-memusage"}


def consumers(review):
    return sorted(
        t
        for t, status in review["outside_review"].items()
        if status in {"review", "missing"}
        and (":" not in t or t.startswith(("Chord:", "Skill Book:", "Note:")))
        and "Bellwain" not in t
    )


def issues(data):
    text = data["text"]
    result = [k for k in ('class="error', 'class="erenshor-missing-data', 'class="scribunto-error') if k in text]
    if not text.strip():
        result.append("empty")
    for metric in data["limitreportdata"]:
        if metric["name"] in LIMITS and float(metric["0"]) >= 0.8 * float(metric["1"]):
            result.append(metric["name"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    pages = consumers(load(args.folder / "review.json"))
    if not pages:
        raise ValueError("No previous consumers found")
    origin = endpoint(args.port).removesuffix("/api.php")
    failures = {}
    with httpx.Client(base_url=origin, trust_env=False, timeout=240) as c:
        if not call(c, "query", meta="siteinfo")["general"]["base"].startswith(origin + "/"):
            raise ValueError("Unexpected origin")
        for t in pages:
            data = call(c, "parse", page=t, prop="text|limitreportdata")
            if problems := issues(data):
                failures[t] = problems
    if failures:
        raise ValueError(f"Review earlier consumers: {failures}")
    print(f"Verified {len(pages)} earlier articles")


if __name__ == "__main__":
    main()
