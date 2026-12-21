import sqlite3
import tempfile
import unittest
from pathlib import Path

from check_build import verify


class BuildTest(unittest.TestCase):
    def test_partial_refresh(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = root / "manifest"
            manifest.write_text('"StateFlags" "4"\n"buildid" "42"')
            (root / "unity").mkdir()
            (root / "unity/build.json").write_text('{"build_id":"42"}')
            lua = root / "wiki/lua/Erenshor/Data/Build.lua"
            lua.parent.mkdir(parents=True)
            with sqlite3.connect(root / "erenshor-main.sqlite") as db:
                db.execute("CREATE TABLE code_facts_meta AS SELECT 42 AS game_build_id")
            lua.write_text('return {["gameBuildId"] = "41"}')
            with self.assertRaisesRegex(ValueError, "Build mismatch"):
                verify("42", manifest, root)
            lua.write_text('return {["gameBuildId"] = "42"}')
            self.assertEqual(verify("42", manifest, root)["Lua"], "42")
            with self.assertRaisesRegex(ValueError, "Build mismatch"):
                verify("43", manifest, root)
            manifest.write_text('"StateFlags" "4"\n"buildid" "42"\n"TargetBuildID" "43"')
            with self.assertRaisesRegex(ValueError, "update pending"):
                verify("42", manifest, root)
