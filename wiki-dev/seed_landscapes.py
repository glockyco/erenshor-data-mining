"""Seed reviewed overview or landmark photographs into wiki-dev."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from seed_reader_maps import upload

PILOT = {
    "Hidden": ["The valley", "Winding river", "Autumn canopy"],
    "Glowmere": ["Pirate harbor", "The docks", "Ghost ship"],
    "PlaneOfFernalla": ["The great willow", "River crossing", "Rocky path"],
    "Bonepits": ["Skeleton guards", "Apparition", "Hidden courtyard"],
    "Azure": ["Over the rooftops", "Evening harbor", "The outer wall"],
    "Stowaway": ["Arrival by sea", "Lighthouse at dusk", "The pier"],
}


BOSSES = {
    "Bonepits": [
        "Approach to A Skeleton Captain",
        "Approach to An Apparition of Sivakaya",
        "Approach to Zashlyn Bloodbane",
    ],
}

RETAKES = (
    "captain",
    "apparition",
    "harbor",
    "settlement-and-shore",
    "wings-and-event",
)

# The pictures of "Where to go next" and "Keys and locked doors". Six views need the player at a
# second place in a zone, because lights only burn near the player.
GUIDES = ("zone-guides", "zone-guides-second-visit")

LANDMARKS = {
    "Azure": ["Dig site", "Captain Kilkay", "Market stall", "Lighthouse walk"],
    "Stowaway": ["Village", "Coastal ruins", "Plaxitheris", "Vevillo Polter"],
}


# Index and caption within the verified camera batch. Preserve original ordering.
FIELD = {
    "Tutorial": [(0, "Approach to Ghost of Wyland Sercher")],
    "Hidden": [
        (0, "Approach to Gort"),
        (1, "Approach to Priel Lieutenant Bovo"),
        (2, "Approach to Priel Lieutenant Lance"),
    ],
    "Glowmere": [(1, "Approach to Ghostly Oracle"), (2, "Approach to Martin the Shipwright")],
}


def manifest_photos(directory: Path, temp: Path, batches: tuple[str, ...]) -> dict[str, Path]:
    """Each lighting setup needs its own player landing, even in the same scene."""
    sources = {}
    for batch in batches:
        manifest = Path(__file__).parent / "hubs" / f"{batch}-capture.json"
        root = directory / batch
        for plan in json.loads(manifest.read_text())["zones"]:
            scene = plan["scene"]
            actual = json.loads((root / scene / "plan.json").read_text())
            if any(actual[k] != plan[k] for k in ("scene", "landing", "sun", "views")):
                raise ValueError(f"Capture differs from {manifest.name} for {scene}")
            labels = [view["label"] for view in plan["views"]]
            files = photographs(root, temp, {scene: labels})
            if len(files) != len(labels) or sources.keys() & files.keys():
                raise ValueError(f"Duplicate retake filenames in {batch}")
            sources.update(files)
    return sources


def retakes(directory: Path, temp: Path) -> dict[str, Path]:
    sources = manifest_photos(directory, temp, RETAKES)
    selected = encounter_photos(directory / "encounters", temp)
    if sources.keys() & selected.keys():
        raise ValueError("Duplicate encounter filename")
    return sources | selected


def encounter_photos(
    directory: Path, temp: Path, manifest: Path = Path(__file__).parent / "hubs/encounter-takes.json"
) -> dict[str, Path]:
    """Reproduce only reviewed frames, even in batches containing unused shots."""
    batches = json.loads(manifest.read_text())
    sources = {}
    for name, spec in batches.items():
        scene = spec["scene"]
        batch = spec.get("directory", name)
        folder = directory / batch / scene
        plan = json.loads((folder / "plan.json").read_text())
        results = [json.loads(line) for line in (folder / "result.jsonl").read_text().splitlines()]
        if any(plan[k] != spec[k] for k in ("scene", "landing", "sun")):
            raise ValueError(f"Unexpected scene settings for {batch}")
        selection = []
        for take in spec["takes"]:
            i, view = take["index"], take["view"]
            if type(i) is not int or not 0 <= i < min(len(plan["views"]), len(results)):
                raise ValueError(f"Missing encounter frame in {batch}/{i}")
            if plan["views"][i] != view or results[i]["sha256"] != take["sha256"]:
                raise ValueError(f"Unreviewed encounter frame in {batch}/{i}")
            if results[i]["result"].get("fillLight", 0) != view.get("fillLight", 0):
                raise ValueError(f"Lighting mismatch in {batch}/{i}")
            selection.append((i, view["label"]))
        files = selected_photos(directory / batch, temp, {scene: selection})
        if len(files) != len(selection) or sources.keys() & files.keys():
            raise ValueError(f"Repeated encounter in {batch}")
        sources.update(files)
    return sources


def seed(directory: Path, port: int, photos: dict[str, list[str]] | None = PILOT) -> None:
    with TemporaryDirectory() as temp:
        upload(port, photographs(directory, Path(temp), photos))


def photographs(directory: Path, temp: Path, photos: dict[str, list[str]] | None) -> dict[str, Path]:
    batches = FIELD if photos is None else {k: list(enumerate(v)) for k, v in photos.items()}
    return selected_photos(directory, temp, batches)


def selected_photos(directory: Path, temp: Path, batches: dict[str, list[tuple[int, str]]]) -> dict[str, Path]:
    sources = {}
    for scene, selection in batches.items():
        folder = directory / scene
        plan = json.loads((folder / "plan.json").read_text())
        results = [json.loads(line) for line in (folder / "result.jsonl").read_text().splitlines()]
        if plan["scene"] != scene or not results or results[-1]["type"] != "views_complete" or results[-1]["cancelled"]:
            raise ValueError(f"Unexpected photograph batch for {scene}")
        for i, label in selection:
            if plan["views"][i]["label"] != label or results[i]["type"] != "view_saved":
                raise ValueError(f"Unexpected photograph at {scene}/{i}")
            original = folder / f"{i:02}.png"
            if hashlib.sha256(original.read_bytes()).hexdigest() != results[i]["sha256"]:
                raise ValueError(f"Changed original {original}")
            name = f"Erenshor {scene} - {label}.jpg"
            path = temp / name
            gamma = plan["views"][i].get("brighten", 1)
            with Image.open(original) as image:
                photo = image.convert("RGB")
            if crop := plan["views"][i].get("crop"):
                photo = photo.crop(crop)
            if gamma != 1:
                photo = photo.point([round(255 * (value / 255) ** gamma) for value in range(256)] * 3)
            photo.save(path, quality=94, subsampling=0)
            sources[name] = path
    return sources


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", default=8088, type=int)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--profiles", action="store_true", help="Review-approved character environments")
    group.add_argument("--retakes", action="store_true", help="Use the local-lighting retakes")
    group.add_argument("--guides", action="store_true", help="Use the views of the two zone guides")
    group.add_argument("--bosses", action="store_true", help="Use the Bonepits encounter batch")
    group.add_argument("--field", action="store_true", help="Use the Tomb, Hills and Grotto batch")
    group.add_argument("--landmarks", action="store_true", help="Use the eight zone article views")
    args = parser.parse_args()
    photos = LANDMARKS if args.landmarks else PILOT
    if args.bosses:
        photos = BOSSES
    if args.profiles:
        with TemporaryDirectory() as temp:
            upload(
                args.port,
                encounter_photos(args.directory, Path(temp), Path(__file__).parent / "hubs/profile-takes.json"),
            )
    elif args.guides:
        with TemporaryDirectory() as temp:
            upload(args.port, manifest_photos(args.directory, Path(temp), GUIDES))
    elif args.retakes:
        with TemporaryDirectory() as temp:
            upload(args.port, retakes(args.directory, Path(temp)))
    else:
        seed(args.directory, args.port, None if args.field else photos)
