"""Purge the articles that use these modules, then list the articles with script errors.

Run it after publishing modules or generated data:
    uv run python wiki-dev/check_script_errors.py Module:Erenshor/Data/Places Module:Erenshor/Requirement
"""

import json
import subprocess
import sys
import time

API = "https://erenshor.wiki.gg/api.php"
USER_AGENT = "erenshor-data-mining (WoWMuch)"


def call(*, post: bool = False, **parameters: str) -> dict:
    """Ask the wiki, slowly enough for wiki.gg."""
    command = ["curl", "-s", "-A", USER_AGENT, API, *([] if post else ["-G"])]
    for name, value in {"format": "json", "formatversion": "2", **parameters}.items():
        command += ["--data-urlencode", f"{name}={value}"]
    time.sleep(2.7)
    return json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)


def main() -> int:
    pages: set[str] = set()
    for module in sys.argv[1:]:
        found = call(action="query", list="embeddedin", eititle=module, einamespace="0", eilimit="500")
        pages |= {page["title"] for page in found["query"]["embeddedin"]}
    titles = sorted(pages)
    for start in range(0, len(titles), 25):
        call(post=True, action="purge", titles="|".join(titles[start : start + 25]), forcelinkupdate="1")
    print(f"{len(titles)} articles purged")
    time.sleep(20)
    members = call(action="query", list="categorymembers", cmtitle="Category:Pages with script errors", cmlimit="100")[
        "query"
    ]["categorymembers"]
    broken = [page["title"] for page in members if page["ns"] == 0]
    print("Script errors:", ", ".join(broken) or "none")
    return bool(broken)


if __name__ == "__main__":
    sys.exit(main())
