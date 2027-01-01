"""Build and upload the maps site on GitHub, and check the live site from here."""

from __future__ import annotations

import json
import re
import subprocess
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from threading import local
from urllib.parse import quote, urlsplit

from . import publication

HASHES_NAME = "hashes.json"
_MISSING = "/an-address-without-a-page"
# Cloudflare adds its visitor counter and its bot check to the end of each page.
_ADDED = re.compile(
    rb'<script type="module" src="https://static\.cloudflareinsights\.com/[^>]*></script>\n'
    rb"|<script>(?:(?!</script>).)*cdn-cgi/challenge-platform.*?</script>",
    re.DOTALL,
)
# Cloudflare reads these and serves none of them.
_NOT_SERVED = {"_headers", "_redirects"}


def pack(maps_dir: Path, build_dir: Path, output: Path) -> None:
    """Pack the build, both Worker configurations and their finished scripts for the upload job.

    That job has the Cloudflare token, so it gets finished scripts and needs none of our packages.
    """
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, tarfile.open(output / "site.tar", "w") as archive:
        archive.add(build_dir, "build")
        for target, config in publication.CONFIGS.items():
            bundle = publication.freeze_worker(maps_dir, target, Path(folder) / target)
            archive.add(bundle, f"src/{bundle.name}")
            text = (maps_dir / config).read_text(encoding="utf-8")
            source = f'"main": "./src/{bundle.stem}.ts"'
            if text.count(source) != 1:
                raise ValueError(f"{config} does not name {source}")
            finished = Path(folder) / config
            finished.write_text(text.replace(source, f'"main": "./src/{bundle.name}"'), encoding="utf-8")
            archive.add(finished, config)
    hashes = {
        name: entry["sha256"]
        for name, entry in publication.manifest(build_dir).items()
        if name not in _NOT_SERVED and not name.startswith(".")
    }
    (output / HASHES_NAME).write_text(json.dumps(hashes), encoding="utf-8")


def _read(command: list[str], cwd: Path) -> str:
    return subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def releasable_commit(repo_root: Path) -> str:
    """The newest commit of main on GitHub, which has to be checked out without changes."""
    if changes := _read(["git", "status", "--porcelain"], repo_root):
        raise ValueError(f"Commit or set aside these changes first:\n{changes}")
    _read(["git", "fetch", "--quiet", "origin", "main"], repo_root)
    commit = _read(["git", "rev-parse", "HEAD"], repo_root)
    if commit != _read(["git", "rev-parse", "origin/main"], repo_root):
        raise ValueError("This is not the newest commit of main on GitHub. Push it first.")
    return commit


def run_workflow(repo_root: Path, commit: str) -> tuple[str, dict[str, str]]:
    """Start the deploy workflow and wait. Returns its address and the checksums of the uploaded files."""
    started = _read(["gh", "workflow", "run", "deploy-maps.yml", "--ref", "main", "-f", f"commit={commit}"], repo_root)
    match = re.search(r"https://\S+/actions/runs/(\d+)", started)
    if match is None:
        raise ValueError(f"GitHub did not start the deployment: {started}")
    print(f"GitHub builds and uploads the site: {match[0]}", flush=True)
    watch = ["gh", "run", "watch", match[1], "--exit-status", "--compact", "--interval", "15"]
    if subprocess.run(watch, cwd=repo_root, check=False).returncode != 0:
        raise ValueError(f"The deployment failed: {match[0]}")
    with tempfile.TemporaryDirectory() as folder:
        _read(["gh", "run", "download", match[1], "--name", "hashes", "--dir", folder], repo_root)
        hashes: dict[str, str] = json.loads((Path(folder) / HASHES_NAME).read_text(encoding="utf-8"))
    return match[0], hashes


# A site has thousands of files, so each thread keeps its connection.
_connections = local()


def _get(origin: str, address: str) -> tuple[int, bytes]:
    connections: dict[str, HTTPSConnection] = _connections.__dict__.setdefault("open", {})
    host = urlsplit(origin).netloc
    connection = connections.pop(host, None) or HTTPSConnection(host, timeout=60)
    connection.request("GET", address, headers={"User-Agent": "erenshor-cli", "Cache-Control": "no-cache"})
    response = connection.getresponse()
    body = response.read()
    connections[host] = connection
    return response.status, body


def address_of(file: str) -> str:
    """Where Cloudflare serves a file of the build."""
    if file == "404.html":
        return _MISSING
    return "/" + quote(re.sub(r"(^|/)index\.html$", r"\1", file).removesuffix(".html"))


def _problem(origin: str, file: str, expected: str) -> str:
    address = address_of(file)
    try:
        status, body = _get(origin, address)
    except (HTTPException, OSError) as error:
        return f"{address} can't be read: {error}"
    if status != (404 if address == _MISSING else 200):
        return f"{address} answers {status}"
    if file.endswith(".html"):
        body = _ADDED.sub(b"", body)
    return "" if sha256(body).hexdigest() == expected else f"{address} differs from the build"


def check_live(origin: str, hashes: dict[str, str], *, attempts: int = 24, pause: float = 5) -> list[str]:
    """Compare the files of a live site with their checksums. A new version takes a moment to reach every location."""
    wrong = list(hashes)
    problems: list[str] = []
    for attempt in range(attempts):
        if attempt:
            time.sleep(pause)
        with ThreadPoolExecutor(16) as pool:
            found = list(pool.map(lambda file: _problem(origin, file, hashes[file]), wrong))
        problems = [problem for problem in found if problem]
        wrong = [file for file, problem in zip(wrong, found, strict=True) if problem]
        if not wrong:
            break
    return problems
