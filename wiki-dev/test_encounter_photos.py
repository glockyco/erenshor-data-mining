"""Check review decisions without the game, network or original photographs."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from seed_landscapes import encounter_photos, selected_photos


class EncounterPhotosTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manifest = self.root / "review.json"
        self.folder = self.root / "trip" / "Brake"
        self.folder.mkdir(parents=True)
        self.original = self.folder / "01.png"
        Image.new("RGB", (4, 3)).save(self.original)
        digest = hashlib.sha256(self.original.read_bytes()).hexdigest()
        self.take = {"index": 1, "view": {"label": "Cottage", "fillLight": 0.6}, "sha256": digest}
        self.settings = {"scene": "Brake", "landing": [1, 2, 3], "sun": True}
        plan = dict(self.settings, views=[{"label": "Unused"}, self.take["view"]])
        (self.folder / "plan.json").write_text(json.dumps(plan))
        self.result = {"type": "view_saved", "sha256": digest, "result": {"fillLight": 0.6}}

    def select(self) -> dict[str, Path]:
        self.manifest.write_text(json.dumps({"trip": dict(self.settings, takes=[self.take])}))
        log = [{"type": "view_saved"}, self.result, {"type": "views_complete", "cancelled": False}]
        (self.folder / "result.jsonl").write_text("\n".join(map(json.dumps, log)))
        return encounter_photos(self.root, self.root, self.manifest)

    def test_only_selected_take_is_needed(self) -> None:
        self.assertEqual(list(self.select()), ["Erenshor Brake - Cottage.jpg"])

    def test_a_dark_view_is_brightened_as_its_plan_says(self) -> None:
        Image.new("RGB", (4, 3), (16, 16, 16)).save(self.original)
        self.result["sha256"] = hashlib.sha256(self.original.read_bytes()).hexdigest()
        self.select_plan(brighten=0.6)
        photo = selected_photos(self.root / "trip", self.root, {"Brake": [(1, "Cottage")]})
        with Image.open(photo["Erenshor Brake - Cottage.jpg"]) as image:
            self.assertAlmostEqual(image.getpixel((1, 1))[0], 48, delta=2)

    def select_plan(self, **view: float) -> None:
        plan = dict(self.settings, views=[{"label": "Unused"}, dict(self.take["view"], **view)])
        (self.folder / "plan.json").write_text(json.dumps(plan))
        log = [{"type": "view_saved"}, self.result, {"type": "views_complete", "cancelled": False}]
        (self.folder / "result.jsonl").write_text("\n".join(map(json.dumps, log)))

    def test_missing_original(self) -> None:
        self.original.unlink()
        with self.assertRaises(FileNotFoundError):
            self.select()

    def test_replaced_frame_even_with_matching_capture_log(self) -> None:
        Image.new("RGB", (4, 3), "white").save(self.original)
        with self.assertRaisesRegex(ValueError, "Changed original"):
            self.select()
        self.result["sha256"] = hashlib.sha256(self.original.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            self.select()

    def test_lighting_and_index(self) -> None:
        self.result["result"]["fillLight"] = 1.6
        with self.assertRaisesRegex(ValueError, "Lighting mismatch"):
            self.select()
        for index in (-1, 2):
            self.take["index"] = index
            with self.assertRaisesRegex(ValueError, "Missing encounter"):
                self.select()
