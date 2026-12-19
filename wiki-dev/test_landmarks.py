"""Location resolution checks, runnable without a game database or MediaWiki."""

import sqlite3
import unittest

from check_zone_coverage import check_inhabitants, check_item_links, coverage
from landmark_maps import check_exits, location


class LandmarkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE wiki_character_spawns(scene,character_stable_key,spawn_point_stable_key,x,z,spawn_chance);
            INSERT INTO wiki_character_spawns VALUES
              ('Pit','character:c','spawn:a',1,2,100),
              ('Pit','character:c','spawn:b',3,4,0),
              ('Pit','character:d','spawn:c',5,6,NULL),
              ('Elsewhere','character:c','spawn:d',7,8,100);
        """)

    def test_audit_identifies_missing_repeated_and_retired_stops(self) -> None:
        self.assertEqual(coverage("Pit", {"a", "b"}, ["b", "a"]), [])
        self.assertEqual(
            coverage("Pit", {"a", "b"}, ["b", "b", "c"]), ["Pit: missing a", "Pit: stale c", "Pit: repeated stop"]
        )

    def test_exit_inventory_is_independent_of_crop(self) -> None:
        self.db.executescript("""
            CREATE TABLE zones(stable_key, wiki_page_name);
            INSERT INTO zones VALUES ('z','Road');
            CREATE TABLE zone_line_connections(stable_key, scene, destination_zone_stable_key, is_usable);
            INSERT INTO zone_line_connections VALUES ('a','Pit','z',1),('b','Pit','z',1),('c','Pit','z',0);
        """)
        doors = [("Road", k, "Road", "") for k in ("a", "b")]
        check_exits(self.db, "Pit", doors)
        with self.assertRaisesRegex(ValueError, "missing exits"):
            check_exits(self.db, "Pit", doors[:1])
        for extra in [doors[0], ("Road", "b", "Wrong", ""), ("Road", "c", "Road", "")]:
            with self.assertRaisesRegex(ValueError, "misdirected"):
                check_exits(self.db, "Pit", [doors[0], extra])

    def test_nested_item_links(self) -> None:
        self.db.executescript("CREATE TABLE items(wiki_page_name); INSERT INTO items VALUES ('Old Key');")
        text = "{{Zone encounter|text=[[Keeper]] drops [[Old_Key|a key]].}}"
        self.assertEqual(check_item_links(self.db, "Pit", text), ["Pit: use ItemLink for Old Key"])
        fixed = text.replace("[[Old_Key|a key]]", "{{ItemLink|Old Key|text=a key}}")
        self.assertEqual(check_item_links(self.db, "Pit", fixed), [])

    def test_residents_match_the_scene_and_portrait(self) -> None:
        self.db.executescript("""
            CREATE TABLE characters(stable_key,wiki_page_name,image_name);
            INSERT INTO characters VALUES ('character:c','Leah','Leah Body'), ('character:d','Visitor','Visitor');
        """)
        entry = "{{Zone inhabitant|Leah|image=Leah Body render.png}}"
        self.assertEqual(check_inhabitants(self.db, "Pit", entry + "{{Zone inhabitant|Visitor}}"), [])
        self.assertEqual(check_inhabitants(self.db, "Pit", entry * 2), ["Pit: repeated inhabitant Leah"])
        self.assertEqual(
            check_inhabitants(self.db, "Pit", "{{Zone inhabitant|Leah}}"), ["Pit: review Leah render.png for Leah"]
        )
        self.assertEqual(
            check_inhabitants(self.db, "Elsewhere", "{{Zone inhabitant|Visitor}}"),
            ["Elsewhere: no eligible spawn for Visitor"],
        )

    def test_excludes_zero_chance_only(self) -> None:
        self.assertEqual(location(self.db, "Pit", "character:c"), (1, 2))
        self.assertEqual(location(self.db, "Pit", "character:d"), (5, 6))

    def test_multiple_locations_need_explicit_selection(self) -> None:
        self.db.execute("UPDATE wiki_character_spawns SET spawn_chance=5 WHERE spawn_point_stable_key='spawn:b'")
        with self.assertRaises(ValueError):
            location(self.db, "Pit", "character:c")
        for spawn, expected in (("a", (1, 2)), ("b", (3, 4))):
            self.assertEqual(location(self.db, "Pit", "character:c@spawn:" + spawn), expected)

    def test_spawn_must_match_character_scene_and_chance(self) -> None:
        for spawn in ("b", "c", "d"):
            with self.assertRaises(ValueError):
                location(self.db, "Pit", "character:c@spawn:" + spawn)


if __name__ == "__main__":
    unittest.main()
