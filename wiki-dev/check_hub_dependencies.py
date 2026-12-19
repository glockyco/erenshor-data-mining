"""Audit the local reader mirror without changing pages or importing files."""

from __future__ import annotations

import argparse
import html
import re

import httpx
import standing
from preview_hubs import DEFINITION, FILES, PASSAGES, call, registration

ROUTE = (
    "Hidden Hills",
    "The Bonepits",
    "Clearing the Bonepits",
    "An Apparition of Sivakaya",
    "Ritual Stone",
    "William Cardigo",
    "Sivakrux",
    "A Key to Vitheo's Rest",
    "Vitheo's Rest",
)


def audit(client: httpx.Client, titles: list[str]) -> None:
    failures = set()
    images: dict[str, set[str]] = {}
    optional: dict[str, set[str]] = {}
    modules = set()
    for title in titles:
        data = call(client, "parse", page=title, prop="templates|images|limitreportdata|text|links|wikitext")
        for template in data["templates"]:
            modules.add(template["title"])
            if not template["exists"]:
                failures.add(f"Missing dependency {template['title']} on {title}")
        # MediaWiki records #ifexist probes as dependencies. Accept only the
        # optional screenshot field when the infobox actually rendered a fallback.
        if 'class="pi-image-thumbnail"' in data["text"]:
            for name in re.findall(r"^\|screenshot=([^|\n{}]+)$", data["wikitext"], re.M):
                optional.setdefault("File:" + name.strip().replace("_", " "), set()).add(title)
        # On-demand images are deliberately absent from the parser's file list.
        for image in re.findall(r'data-image="([^"]+)"', data["text"]):
            images.setdefault("File:" + html.unescape(image).replace("_", " "), set()).add(title)
        for image in data["images"]:
            images.setdefault("File:" + image.replace("_", " "), set()).add(title)
        if 'class="error' in data["text"] or 'class="erenshor-missing-data' in data["text"]:
            failures.add(f"Check parser or data errors on {title}")
        missing = [link["title"] for link in data["links"] if link["ns"] == 0 and not link["exists"]]
        if missing:
            print(f"Review links on {title} ({len(missing)}):", ", ".join(sorted(missing)[:5]))
        for metric in data["limitreportdata"]:
            if metric["name"] in {"scribunto-limitreport-memusage", "limitreport-postexpandincludesize"}:
                fraction = float(metric["0"]) / float(metric["1"])
                print(f"{title} {metric['name']} {fraction:.1%}")
                if fraction >= 0.8:
                    failures.add(f"Review parser headroom on {title}: {metric['name']}")
    required = sorted(set(images) | {name for name in FILES if name.startswith("MediaWiki:")})
    for i in range(0, len(required), 50):
        batch = required[i : i + 50]
        result = call(client, "query", titles="|".join(batch), redirects=1, prop="imageinfo", iiprop="size")
        for page in result["pages"]:
            if page.get("missing") or (page["ns"] == 6 and not page.get("imageinfo")):
                name = page["title"]
                if name in optional and images.get(name) == optional[name]:
                    print(f"Using infobox fallback for {name}")
                else:
                    failures.add(f"Missing {name}")
    definitions = call(client, "query", titles=DEFINITION, prop="revisions", rvprop="content", rvslots="main")
    current = definitions["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    if current.strip() != registration(current).strip():
        failures.add("Reader gadget registration differs from the preview manifest")
    print(f"Checked {len(titles)} pages, {len(modules)} transclusions, {len(images)} images")
    if failures:
        raise SystemExit("\n".join(sorted(failures)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("titles", nargs="*")
    args = parser.parse_args()
    defaults = sorted(standing.ARTICLES) + [
        name for name in FILES if not name.startswith(("Template:", "MediaWiki:", "Module:"))
    ]
    with httpx.Client(base_url=f"http://localhost:{args.port}", trust_env=False, timeout=60) as client:
        audit(
            client,
            args.titles
            or list(
                dict.fromkeys(
                    [*defaults, *PASSAGES, *ROUTE, "A Skeleton Captain", "Zashlyn Bloodbane", "Bard", "Braided Belt"]
                )
            ),
        )
