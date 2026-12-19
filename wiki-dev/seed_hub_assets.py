"""Verify all reviewed reader assets together. Only --apply uploads missing files."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from landmark_maps import terrain_files
from seed_landscapes import BOSSES, LANDMARKS, PILOT, photographs, retakes
from seed_reader_maps import map_files, upload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pilot", "landmarks", "field", "bosses", "retakes"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        sources = map_files()
        for batch in (
            {"Consider - Timothy Allorn.png": Path(__file__).parent / "hubs/Consider - Timothy Allorn.png"},
            terrain_files(folder),
            photographs(args.pilot, folder, PILOT),
            photographs(args.landmarks, folder, LANDMARKS),
            photographs(args.field, folder, None),
            photographs(args.bosses, folder, BOSSES),
            retakes(args.retakes, folder),
        ):
            if sources.keys() & batch.keys():
                raise ValueError(f"Duplicate filenames: {sources.keys() & batch.keys()}")
            sources.update(batch)
        upload(args.port, sources, check_only=not args.apply)


if __name__ == "__main__":
    main()
