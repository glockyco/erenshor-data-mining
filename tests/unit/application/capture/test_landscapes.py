import sqlite3

import pytest
from PIL import Image

from erenshor.application.capture.landscapes import inspect_frame, plan_encounter, plan_zone


def test_landings_share_one_view_and_preserve_boss_approaches():
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE zones(scene_name,stable_key);
    INSERT INTO zones VALUES ('A','a');
    CREATE TABLE zone_line_connections(destination_zone_stable_key,is_usable,landing_position_x,landing_position_y,
        landing_position_z,use_sun_in_new_zone);
    INSERT INTO zone_line_connections VALUES ('a',1,5,0,3,1),('a',1,5,0,3,1),('a',1,2,0,1,1),('a',0,7,0,1,1);
    CREATE TABLE wiki_character_spawns(scene,character_stable_key,x,y,z);
    INSERT INTO wiki_character_spawns VALUES ('A','who',80,6,3);
    CREATE TABLE characters(stable_key,encounter_tier,display_name);
    INSERT INTO characters VALUES ('who','boss','Guard');
    """)
    plan = plan_zone(db, "A")
    assert plan["landing"] == [5, 0, 3]
    assert sum(v["label"] == "Arrival" for v in plan["views"]) == 6
    assert [v["approach"] for v in plan["views"] if v["label"] == "Approach to Guard"] == [18, 55]
    db.execute("INSERT INTO characters VALUES ('other','boss','Alternate')")
    db.execute("INSERT INTO wiki_character_spawns VALUES ('A','other',80,6,3),('A','who',80,7,3)")
    views = [v for v in plan_zone(db, "A")["views"] if v["approach"]]
    assert len(views) == 4
    assert {v["label"] for v in views if v["target"][1] == 6} == {"Approach to Alternate / Guard"}
    assert {v["label"] for v in views if v["target"][1] == 7} == {"Approach to Guard"}
    with pytest.raises(ValueError, match="landing"):
        plan_zone(db, "Missing")
    db.close()


def test_review_does_not_discard_dark_frames(tmp_path):
    path = tmp_path / "view.png"
    Image.new("RGB", (320, 180)).save(path)
    info = inspect_frame(path, 320, {"clearance": 1, "method": "straight"})
    assert info["flags"] == ["Near obstruction", "No walking path", "Dark", "Low contrast"]
    with pytest.raises(ValueError, match="dimensions"):
        inspect_frame(path, 640, {"clearance": 1, "method": "straight"})


def test_encounter_uses_local_lighting_and_only_eligible_positions():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE zones(scene_name,stable_key);
        INSERT INTO zones VALUES ('Pit','p');
        CREATE TABLE zone_line_connections(destination_zone_stable_key,is_usable,use_sun_in_new_zone);
        INSERT INTO zone_line_connections VALUES ('p',1,0);
        CREATE TABLE characters(stable_key,display_name);
        INSERT INTO characters VALUES ('guard','Guard');
        CREATE TABLE wiki_character_spawns(scene,character_stable_key,spawn_point_stable_key,spawn_chance,x,y,z);
        INSERT INTO wiki_character_spawns VALUES ('Pit','guard','a',100,10,20,30),('Pit','guard','b',0,40,50,60);
    """)
    landing = (22.0, 20.0, 30.0)
    plan = plan_encounter(db, "Pit", "guard", landing)
    assert plan["landing"] == list(landing) and not plan["sun"]
    assert len({tuple(v["origin"]) for v in plan["views"]}) == 16
    assert all(v["hour"] == -1 and v["target"] == [10, 21.2, 30] for v in plan["views"])
    with pytest.raises(ValueError, match="found 0"):
        plan_encounter(db, "Pit", "guard", landing, "b")
    db.execute("UPDATE wiki_character_spawns SET spawn_chance=50")
    with pytest.raises(ValueError, match="found 2"):
        plan_encounter(db, "Pit", "guard", landing)
    assert plan_encounter(db, "Pit", "guard", landing, "b")["views"][0]["target"] == [40, 51.2, 60]
    db.close()
