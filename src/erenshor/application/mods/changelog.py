"""Read released versions from a mod's CHANGELOG.md."""

from __future__ import annotations

import re

_UNRELEASED = "## Unreleased\n"
_VERSION = re.compile(r"\d{4}\.(?P<month>\d{1,2})(?P<day>\d{2})\.\d+")


def without_unreleased(text: str) -> str:
    """Leave out the section that collects entries for the next release."""
    before, found, after = text.partition(f"\n{_UNRELEASED}")
    if not found or "\n## " in before:
        return text
    return before + "\n" + "".join(f"## {part}" for part in after.split("\n## ", 1)[1:])


def latest_release(text: str) -> tuple[str, str]:
    """Return the version of the first heading and the text of its section.

    Raises:
        ValueError: If the first heading is not ``## YYYY.MDD.R`` or its section is empty.
    """
    _, heading, rest = f"\n{text}".partition("\n## ")
    version, _, body = rest.partition("\n")
    match = _VERSION.fullmatch(version)
    if not heading or match is None or not 1 <= int(match["month"]) <= 12 or not 1 <= int(match["day"]) <= 31:
        raise ValueError(f"CHANGELOG.md must start with a heading such as '## 2027.104.0', got {version!r}")
    notes = body.partition("\n## ")[0].strip()
    if not notes:
        raise ValueError(f"CHANGELOG.md has no entries for {version}")
    return version, notes
