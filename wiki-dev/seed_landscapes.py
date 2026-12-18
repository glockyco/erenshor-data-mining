"""Seed only the six named pilot photographs from a reviewed local batch."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from seed_reader_maps import upload

PHOTOS = {
    "Azure": ["Over the rooftops", "Evening harbor", "The outer wall"],
    "Stowaway": ["Arrival by sea", "Lighthouse at dusk", "The pier"],
}


def seed(directory: Path, port: int) -> None:
    with TemporaryDirectory() as temp:
        sources = {}
        for scene, labels in PHOTOS.items():
            folder = directory / scene
            plan = json.loads((folder / "plan.json").read_text())
            results = [json.loads(line) for line in (folder / "result.jsonl").read_text().splitlines()]
            if plan["scene"] != scene or [v.get("label") for v in plan["views"]] != labels:
                raise ValueError(f"Unexpected pilot batch for {scene}")
            for i, label in enumerate(labels):
                original = folder / f"{i:02}.png"
                if hashlib.sha256(original.read_bytes()).hexdigest() != results[i]["sha256"]:
                    raise ValueError(f"Changed original {original}")
                name = f"Erenshor {scene} - {label}.jpg"
                path = Path(temp) / name
                with Image.open(original) as image:
                    image.convert("RGB").save(path, quality=94, subsampling=0)
                sources[name] = path
        upload(port, sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", default=8088, type=int)
    args = parser.parse_args()
    seed(args.directory, args.port)
