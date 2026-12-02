"""Bind a tooltip parity result to the exact build and renderer inputs."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ParityPaths:
    root: Path
    database: Path
    wiki: Path

    @property
    def output(self) -> Path:
        return self.wiki / "tooltip-parity"

    @property
    def evidence(self) -> Path:
        return self.output / "game.json"

    @property
    def report(self) -> Path:
        return self.output / "report.json"

    def inputs(self) -> dict[str, str]:
        """Hash each input separately so a stale report names the changed source."""
        paths = [self.evidence, self.database, self.root / "wiki/gadgets/erenshor.css"]
        for base, pattern in (
            (self.wiki / "generated", "*.txt"),
            (self.wiki / "lua/Erenshor/Data", "*.lua"),
            (self.root / "wiki/modules", "*.lua"),
            (self.root / "wiki/templates", "*"),
            (Path(__file__).parent, "*"),
        ):
            paths.extend(
                path
                for path in base.rglob(pattern)
                if path.is_file()
                and path.suffix
                in {
                    ".txt",
                    ".lua",
                    ".wiki",
                    ".css",
                    ".py",
                    ".cs",
                }
            )
        paths.extend(
            self.root / "wiki-dev" / name
            for name in (
                "compose.yml",
                "Dockerfile",
                "bootstrap.sh",
                "LocalSettings.extra.php",
                "import_pages.py",
                "tooltip_parity.py",
                "smoke/mediawiki.py",
                "smoke/render.py",
            )
        )
        hashes = {}
        for path in sorted(set(paths)):
            with path.open("rb") as source:
                key = path.resolve().relative_to(self.root.resolve()).as_posix()
                hashes[key] = hashlib.file_digest(source, "sha256").hexdigest()
        return hashes


def read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return payload


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".partial")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    temporary.replace(path)


def expected_coverage(entries: list[dict[str, Any]], exclusions: list[dict[str, Any]]) -> dict[str, int]:
    hidden = {row["stable_key"] for row in exclusions}
    identities = {entry["stable_key"] for entry in entries} | {
        entry["stance_key"] for entry in entries if entry.get("stance_key")
    }
    wanted = Counter(key.split(":", 1)[0] for key in identities - hidden)
    wanted["item_cards"] = sum(entry["kind"] == "item" and entry["stable_key"] not in hidden for entry in entries)
    return dict(wanted)
