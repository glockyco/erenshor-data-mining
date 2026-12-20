"""Audit the candidate against local capture manifests and saved public responses. No uploads."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from seed_landscapes import PILOT, photographs, retakes
from seed_reader_maps import map_files


def digest(path):
    return hashlib.sha1(path.read_bytes(), usedforsecurity=False).hexdigest()


def inspect(path):
    with Image.open(path) as image:
        image.load()
        return {"sha1": digest(path), "size": list(image.size), "format": image.format}


def audit(bundle, sources, responses):
    output = {}
    for title, record in bundle["media_review"].items():
        name = title.removeprefix("File:")
        public = record["public"]["file"]
        entry = {"public": public, "local": record["local"]["file"]}
        output[title] = entry
        if not public:
            origin, path = sources[name]
            entry.update(inspect(path))
            if entry["sha1"] != entry["local"]:
                raise ValueError(f"Unverified local source for {title}")
            if origin.startswith("Erenshor game texture"):
                description = "In-game map from Erenshor. Source texture " + origin.split(" / ")[-1] + "."
            elif origin.startswith("Interactive map gallery"):
                description = (
                    "Overhead view captured in Erenshor for the interactive map. Source image "
                    + origin.split(" / ")[-1]
                    + "."
                )
            else:
                description = "In-game screenshot captured in Erenshor for the zone guides."
            entry.update(
                origin=origin, decision="New file with verified project source", proposed_description=description
            )
        elif public == entry["local"]:
            entry.update(decision="Retain public file and description")
        else:
            entry.update(decision="Retain public file and description")
            path = responses / name.replace(" ", "_")
            if not path.exists():
                entry.update(check="Missing response")
                continue
            entry.update(inspect(path))
            entry.update(
                check="Matches public hash" if entry["sha1"] == public else "Served bytes differ from public hash"
            )
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["candidate", "pilot", "field", "retakes", "responses", "output"]:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        dest = Path(temp)
        sources = {
            name: (
                ("Erenshor game texture" if name.endswith(" map.png") else "Interactive map gallery")
                + " / "
                + path.name,
                path,
            )
            for name, path in map_files().items()
        }
        for label, photos in [
            ("Pilot", photographs(args.pilot, dest, PILOT)),
            ("Field", photographs(args.field, dest, None)),
            ("Retake", retakes(args.retakes, dest)),
        ]:
            for name, path in photos.items():
                if name in sources:
                    raise ValueError(f"Ambiguous source for {name}")
                sources[name] = (f"Erenshor in-game capture / {label} / {name}", path)
        report = audit(json.loads(args.candidate.read_text()), sources, args.responses)
    with args.output.open("x") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
