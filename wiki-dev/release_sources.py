"""Rebuild proposed reader media from the reviewed captures and compare their exact bytes."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from character_maps import locator_files
from landmark_maps import terrain_files
from seed_landscapes import BOSSES, LANDMARKS, PILOT, encounter_photos, photographs, retakes, selected_photos
from seed_reader_maps import map_files


def description(label, path):
    if label == "Interactive map gallery":
        return f"Overhead screenshot from the Erenshor interactive map gallery ({path.name})."
    if label == "Game textures":
        return f"In-game map from Erenshor, taken from the {path.stem} texture."
    if label in {"North-up zone terrain", "Character locator maps"}:
        return "North-up view assembled from the Erenshor interactive map terrain tiles."
    return "In-game screenshot captured in Erenshor for the wiki."


def credit(label, path):
    # The host displays source through License -> License/Game -> License/template.
    # No claim about the uploader, photographer or ownership of the game art.
    gallery = "[https://erenshor.compendiums.org/map Erenshor interactive map]"
    if label == "Interactive map gallery":
        return f"{gallery}, gallery image {path.name}"
    if label == "Game textures":
        return f"Erenshor game data, map texture {path.stem}"
    if label in {"North-up zone terrain", "Character locator maps"}:
        return f"{gallery}, terrain tiles assembled for the wiki"
    return "Erenshor, captured in game for the Erenshor Wiki"


def verify(media, sources):
    report = {}
    for title, entry in media.items():
        if entry["action"] != "check source and credit":
            continue
        expected = entry["local"]
        matches = []
        descriptions = set()
        for label, files in sources.items():
            path = files.get(title.removeprefix("File:"))
            if path and hashlib.sha1(path.read_bytes(), usedforsecurity=False).hexdigest() == expected:
                matches.append(label)
                descriptions.add((description(label, path), credit(label, path)))
        if len(descriptions) > 1:
            raise ValueError(f"Conflicting source descriptions for {title}")
        summary, attribution = next(iter(descriptions), (None, None))
        report[title] = {
            "file": expected,
            "sources": matches,
            "pages": entry["pages"],
            "proposed_description": summary,
            "attribution": attribution,
            # The host's MediaWiki:Licenses labels game content with License|Game.
            # This is draft file-page text, not permission to upload or relicense.
            "proposed_file_page": f"== Summary ==\n{summary}\n\n== Licensing ==\n"
            f"{{{{License|Game|source={attribution}}}}}"
            if summary
            else None,
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    for name in ("pilot", "landmarks", "field", "bosses", "retakes", "profiles", "guardian"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    media = json.loads(args.review.read_text())["media"]
    with TemporaryDirectory() as temp:

        def folder(name):
            path = Path(temp) / name
            path.mkdir()
            return path

        maps = map_files()
        sources = {
            "Game textures": {name: path for name, path in maps.items() if path.suffix == ".png"},
            "Interactive map gallery": {name: path for name, path in maps.items() if path.suffix == ".jpg"},
            "North-up zone terrain": terrain_files(folder("terrain")),
            "Character locator maps": locator_files(folder("locations")),
            "Zone overviews": photographs(args.pilot, folder("pilot"), PILOT),
            "Landmarks": photographs(args.landmarks, folder("landmarks"), LANDMARKS),
            "Field photographs": photographs(args.field, folder("field"), None),
            "Bonepits encounters": photographs(args.bosses, folder("bosses"), BOSSES),
            "Reviewed encounter captures": retakes(args.retakes, folder("retakes")),
            "Character photographs": encounter_photos(
                args.profiles, folder("profiles"), Path(__file__).parent / "hubs/profile-takes.json"
            ),
            "Guardian field note": selected_photos(
                args.guardian, folder("guardian"), {"VitheosEnd": [(0, "The Crypt Guardian")]}
            ),
        }
        report = verify(media, sources)
    with args.output.open("x") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    missing = [name for name, record in report.items() if not record["sources"]]
    print(f"{len(report) - len(missing)} of {len(report)} exact file matches")
    if missing:
        raise SystemExit("Unverified files: " + ", ".join(missing))


if __name__ == "__main__":
    main()
