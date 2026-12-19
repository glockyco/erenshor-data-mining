"""Fill absent local pages from a reviewed mirror audit. Never replace local drafts."""

import argparse
import json
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from mirror_audit import LOCAL
from mirror_live import CONTAINER, LIVE_API, _get, _json_get, repo_managed_titles
from preview_hubs import FILES, PASSAGES, REDIRECTS, ROOT


def missing(names):
    params = {"action": "query", "formatversion": "2", "titles": "|".join(names)}
    pages = _json_get(LOCAL, params)["query"]["pages"]
    return {p["title"] for p in pages if p.get("missing")}


def import_missing(report):
    protected = repo_managed_titles(ROOT) | FILES.keys() | PASSAGES.keys() | REDIRECTS.keys()
    titles = sorted(
        t
        for t, row in report.items()
        if row["status"] == "missing" and t not in protected and not row["public"]["file"]
    )
    for start in range(0, len(titles), 40):
        names = titles[start : start + 40]

        todo = missing(names)
        if not todo:
            continue
        xml = _get(
            LIVE_API,
            {"action": "query", "titles": "|".join(sorted(todo)), "export": "1", "exportnowrap": "1", "format": "json"},
        )
        time.sleep(0.25)
        pages = ET.fromstring(xml).findall("{*}page")
        revisions = {p.findtext("{*}title"): int(p.findtext("{*}revision/{*}id")) for p in pages}
        if (
            revisions != {t: report[t]["public"]["revid"] for t in todo}
            or len(pages) != len(todo)
            or todo != missing(names)
        ):
            raise ValueError(f"Recheck revisions for batch at {start}")
        with tempfile.TemporaryFile() as f:
            f.write(xml)
            f.seek(0)
            subprocess.run(
                [
                    "docker",
                    "exec",
                    "-i",
                    CONTAINER,
                    "php",
                    "maintenance/run.php",
                    "importDump",
                    "--username-prefix=live",
                ],
                stdin=f,
                check=True,
            )
        if missing(names):
            raise RuntimeError(f"Import incomplete at {start}")
        print(start, len(todo), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    import_missing(json.loads(args.audit.read_text()))
