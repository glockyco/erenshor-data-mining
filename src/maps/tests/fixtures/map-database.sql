PRAGMA foreign_keys = ON;

-- Minimum clean-database surface read by RepositoryBase and the prerender loaders.
CREATE TABLE zones (
    stable_key TEXT PRIMARY KEY,
    scene_name TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    is_map_visible INTEGER NOT NULL,
    north_bearing REAL NOT NULL
);

CREATE TABLE classes (
    class_name TEXT PRIMARY KEY,
    display_name TEXT
);

CREATE TABLE quests (
    stable_key TEXT PRIMARY KEY,
    display_name TEXT,
    wiki_page_name TEXT
);

CREATE TABLE character_dialogs (
    character_stable_key TEXT, dialog_index INTEGER,
    give_item_stable_key TEXT, required_quest_stable_key TEXT,
    complete_quest_stable_key TEXT
);
CREATE TABLE quest_variants (quest_stable_key TEXT, item_on_complete_stable_key TEXT);
CREATE TABLE crafting_rewards (recipe_item_stable_key TEXT, reward_item_stable_key TEXT);
CREATE TABLE item_drops (source_item_stable_key TEXT, dropped_item_stable_key TEXT, drop_probability REAL);
CREATE TABLE spell_created_items (source_item_stable_key TEXT, created_item_stable_key TEXT);
CREATE TABLE item_conversions (input_item_stable_key TEXT, output_item_stable_key TEXT, zone_stable_key TEXT);
CREATE TABLE class_starting_items (class_name TEXT, item_stable_key TEXT);

CREATE TABLE items (
    stable_key TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    wiki_page_name TEXT,
    image_hash TEXT,
    item_value INTEGER NOT NULL,
    is_map_visible INTEGER NOT NULL
);

CREATE TABLE auction_house_items (
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    route TEXT NOT NULL,
    min_sim_level INTEGER,
    max_sim_level INTEGER,
    min_player_level INTEGER,
    max_player_level INTEGER,
    PRIMARY KEY (item_stable_key, route)
);

CREATE TABLE auction_house_brokers (
    character_stable_key TEXT PRIMARY KEY REFERENCES characters(stable_key)
);

CREATE TABLE characters (
    stable_key TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    npc_name TEXT NOT NULL,
    wiki_page_name TEXT,
    image_hash TEXT,
    level INTEGER NOT NULL,
    level_scales_with_player INTEGER NOT NULL DEFAULT 0,
    is_vendor INTEGER NOT NULL,
    has_dialog INTEGER NOT NULL,
    invulnerable INTEGER NOT NULL,
    can_be_damaged INTEGER NOT NULL DEFAULT 0 CHECK (can_be_damaged IN (0, 1)),
    encounter_tier TEXT NOT NULL,
    is_friendly INTEGER NOT NULL
);

CREATE TABLE spells (
    pet_to_summon_stable_key TEXT REFERENCES characters(stable_key)
);

CREATE TABLE character_deduplications (
    group_key TEXT NOT NULL,
    member_stable_key TEXT NOT NULL REFERENCES characters(stable_key),
    is_map_visible INTEGER NOT NULL,
    PRIMARY KEY (group_key, member_stable_key)
);

CREATE TABLE map_character_spawns (
    character_stable_key TEXT NOT NULL REFERENCES characters(stable_key),
    spawn_point_stable_key TEXT NOT NULL,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    spawn_delay_4 REAL,
    is_enabled INTEGER NOT NULL,
    night_spawn INTEGER NOT NULL,
    random_wander_range REAL,
    loop_patrol INTEGER NOT NULL,
    spawn_chance REAL,
    source_script TEXT,
    event_x REAL,
    event_y REAL,
    event_z REAL,
    furniture_item_stable_key TEXT REFERENCES items(stable_key),
    requires_alive_spawn_point_stable_key TEXT
);

CREATE TABLE spawn_point_patrol_points (
    spawn_point_stable_key TEXT NOT NULL,
    sequence_index INTEGER NOT NULL,
    x REAL NOT NULL,
    z REAL NOT NULL,
    PRIMARY KEY (spawn_point_stable_key, sequence_index)
);

CREATE TABLE achievement_triggers (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    achievement_name TEXT NOT NULL
);

CREATE TABLE doors (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    key_item_stable_key TEXT REFERENCES items(stable_key)
);

CREATE TABLE forges (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL
);

CREATE TABLE item_bags (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    respawns INTEGER NOT NULL,
    respawn_timer REAL NOT NULL
);

CREATE TABLE mining_nodes (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    respawn_time REAL NOT NULL
);

CREATE TABLE mining_node_items (
    mining_node_stable_key TEXT NOT NULL REFERENCES mining_nodes(stable_key),
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    drop_chance REAL NOT NULL,
    PRIMARY KEY (mining_node_stable_key, item_stable_key)
);

CREATE TABLE secret_passages (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    type TEXT NOT NULL,
    is_excluded INTEGER NOT NULL
);

CREATE TABLE teleports (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    teleport_item_stable_key TEXT NOT NULL REFERENCES items(stable_key)
);

CREATE TABLE treasure_locations (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL
);

CREATE TABLE treasure_hunting (
    zone_name TEXT PRIMARY KEY NOT NULL,
    min_reading_level INTEGER
);

CREATE TABLE treasure_chest_possible_spawns (
    chest_character_stable_key TEXT NOT NULL REFERENCES characters(stable_key),
    treasure_location_stable_key TEXT NOT NULL REFERENCES treasure_locations(stable_key),
    level_min INTEGER NOT NULL,
    level_max INTEGER NOT NULL,
    player_level_min INTEGER NOT NULL,
    player_level_max INTEGER NOT NULL,
    PRIMARY KEY (chest_character_stable_key, treasure_location_stable_key)
);

CREATE TABLE character_chained_spawns (
    parent_stable_key TEXT NOT NULL,
    child_stable_key TEXT NOT NULL,
    source_script TEXT NOT NULL,
    PRIMARY KEY (parent_stable_key, child_stable_key, source_script)
);

CREATE TABLE treasure_guardian_scaling (
    guardian_character_stable_key TEXT NOT NULL REFERENCES characters(stable_key),
    player_level INTEGER NOT NULL,
    level_min INTEGER NOT NULL,
    level_max INTEGER NOT NULL,
    PRIMARY KEY (guardian_character_stable_key, player_level)
);

CREATE TABLE waters (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    width REAL NOT NULL,
    depth REAL NOT NULL
);

CREATE TABLE water_fishables (
    water_stable_key TEXT NOT NULL REFERENCES waters(stable_key),
    type TEXT NOT NULL,
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    drop_chance REAL NOT NULL,
    PRIMARY KEY (water_stable_key, type, item_stable_key)
);

CREATE TABLE wishing_wells (
    stable_key TEXT PRIMARY KEY,
    scene TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL
);

CREATE TABLE zone_lines (
    stable_key TEXT PRIMARY KEY,
    scene TEXT,
    x REAL,
    y REAL,
    z REAL,
    object_is_active INTEGER NOT NULL DEFAULT 1,
    component_is_enabled INTEGER NOT NULL DEFAULT 1,
    collider_is_trigger INTEGER NOT NULL DEFAULT 1,
    has_enabled_trigger INTEGER NOT NULL DEFAULT 1,
    is_enabled INTEGER NOT NULL,
    is_usable INTEGER NOT NULL DEFAULT 1 CHECK (is_usable IN (0, 1)),
    unusable_reason TEXT,
    landing_position_x REAL,
    landing_position_y REAL,
    landing_position_z REAL,
    destination_zone_stable_key TEXT REFERENCES zones(stable_key)
);

CREATE VIEW zone_lines_with_zoning_capability AS
    SELECT * FROM zone_lines
    WHERE component_is_enabled = 1 AND collider_is_trigger = 1 AND has_enabled_trigger = 1;

-- The real view also drops lines that a gate shuts for good. The fixture has no gates.
CREATE VIEW zone_line_connections AS
    SELECT * FROM zone_lines WHERE is_usable = 1;

CREATE TABLE zone_line_destination_contexts (
    zone_line_stable_key TEXT PRIMARY KEY NOT NULL REFERENCES zone_lines(stable_key),
    kind TEXT NOT NULL CHECK (kind = 'stored_return'),
    destination_state_key TEXT NOT NULL,
    landing_state_key TEXT NOT NULL,
    source_key TEXT NOT NULL
);

CREATE TABLE zone_atlas_entries (
    zone_name TEXT PRIMARY KEY,
    level_range_low INTEGER,
    level_range_high INTEGER
);

CREATE TABLE loot_drops (
    character_stable_key TEXT NOT NULL REFERENCES characters(stable_key),
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    drop_probability REAL NOT NULL,
    -- Component capability is independent of placement and initial immunity.
    source_component_is_enabled INTEGER NOT NULL CHECK (source_component_is_enabled IN (0, 1)),
    is_common_world_item INTEGER DEFAULT 0,
    is_common INTEGER DEFAULT 0,
    is_uncommon INTEGER DEFAULT 0,
    is_rare INTEGER DEFAULT 0,
    is_legendary INTEGER DEFAULT 0,
    is_ultra_rare INTEGER DEFAULT 0,
    is_guaranteed INTEGER DEFAULT 0,
    is_actual INTEGER DEFAULT 1,
    PRIMARY KEY (character_stable_key, item_stable_key)
);

CREATE TABLE special_world_drops (
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    pool TEXT NOT NULL,
    drop_probability REAL NOT NULL,
    min_level_exclusive INTEGER NOT NULL,
    PRIMARY KEY (item_stable_key, pool)
);

-- Views of the clean database, as plain tables: the copies whose facts a
-- dedup group shows, and what the vendors among them sell.
CREATE TABLE character_fact_sources (
    group_key TEXT NOT NULL,
    member_stable_key TEXT NOT NULL REFERENCES characters(stable_key)
);

CREATE TABLE vendor_offers (
    vendor_stable_key TEXT NOT NULL,
    copy_stable_key TEXT NOT NULL REFERENCES characters(stable_key),
    item_stable_key TEXT NOT NULL REFERENCES items(stable_key),
    quest_stable_key TEXT
);

-- Read by the shared site footer through `getDataProvenance`, so the (app)
-- layout load fails and every page 500s during prerender without it.
CREATE TABLE code_facts_meta (
    assembly_sha256 TEXT,
    extracted_at TEXT,
    game_build_id TEXT,
    game_build_published_at TEXT
);

-- The world map builds every registered zone, so every MAPS key needs a bearing.
INSERT INTO zones (stable_key, scene_name, display_name, is_map_visible, north_bearing) VALUES
    ('zone:abyssal', 'Abyssal', 'Abyssal Lake', 1, 0),
    ('zone:azure', 'Azure', 'Port Azure', 1, 0),
    ('zone:azynthi', 'Azynthi', 'Azynthi Garden Rift', 1, 0),
    ('zone:azynthi-clear', 'AzynthiClear', 'Azynthi Garden', 1, 0),
    ('zone:blight', 'Blight', 'The Blight', 1, 0),
    ('zone:blooming-sepulcher', 'BloomingSepulcher', 'Blooming Sepulcher', 1, 0),
    ('zone:bonepits', 'Bonepits', 'The Bonepits', 1, 0),
    ('zone:brake', 'Brake', 'Faerie Brake', 1, 0),
    ('zone:braxonia', 'Braxonia', 'Fallen Braxonia', 1, 0),
    ('zone:braxonian', 'Braxonian', 'Braxonian Desert', 1, 0),
    ('zone:detention', 'Detention', 'Prison', 1, 0),
    ('zone:dusken-portal', 'DuskenPortal', 'Mysterious Portal', 1, 0),
    ('zone:duskenlight', 'Duskenlight', 'The Duskenlight Coast', 1, 0),
    ('zone:elderstone', 'Elderstone', 'The Elderstone Mines', 1, 0),
    ('zone:fernalla-field', 'FernallaField', 'Fernalla Revival Plains', 1, 0),
    ('zone:fernalla-portal', 'FernallaPortal', 'Mysterious Portal', 1, 0),
    ('zone:glowmere', 'Glowmere', 'Glowmere Grotto', 1, 0),
    ('zone:hidden', 'Hidden', 'Hidden Hills', 1, 0),
    ('zone:jaws', 'Jaws', 'Jaws of Sivakaya', 1, 0),
    ('zone:krakengard', 'Krakengard', 'Old Krakengard', 1, 0),
    ('zone:loomingwood', 'Loomingwood', 'Loomingwood Forest', 1, 0),
    ('zone:malaroth', 'Malaroth', 'Malaroth Nesting Grounds', 1, 0),
    ('zone:plane-of-brax', 'PlaneOfBrax', 'Brax Plane of Elements', 1, 0),
    ('zone:plane-of-fernalla', 'PlaneOfFernalla', 'Plane of the Willow', 1, 0),
    ('zone:plane-of-soluna', 'PlaneOfSoluna', 'Soluna Celestial Plane', 1, 0),
    ('zone:plane-of-vitheo', 'PlaneOfVitheo', 'Vitheo Plane of Valor', 1, 0),
    ('zone:priel-plateau', 'PrielPlateau', 'Prielian Cascade', 1, 0),
    ('zone:reliquary', 'Reliquary', 'Reliquary Hall', 1, 0),
    ('zone:ripper', 'Ripper', 'Ripper Keep', 1, 0),
    ('zone:ripper-portal', 'RipperPortal', 'Mysterious Portal', 1, 0),
    ('zone:rockshade', 'Rockshade', 'Rockshade Hold', 1, 0),
    ('zone:rottenfoot', 'Rottenfoot', 'Rottenfoot', 1, 0),
    ('zone:salted-strand', 'SaltedStrand', 'Blacksalt Strand', 1, 0),
    ('zone:shivering-step', 'ShiveringStep', 'Shivering Step', 1, 0),
    ('zone:shivering-tomb', 'ShiveringTomb', 'Shivering Tomb', 1, 0),
    ('zone:shivering-tomb-2', 'ShiveringTomb2', 'Shivering Tomb', 1, 0),
    ('zone:silkengrass', 'Silkengrass', 'Silkengrass Meadowlands', 1, 0),
    ('zone:soluna', 'Soluna', 'Soluna Landing', 1, 0),
    ('zone:stowaway', 'Stowaway', 'Stowaway Step', 1, 0),
    ('zone:stowaway-portal', 'StowawayPortal', 'Secluded Sanctuary', 1, 0),
    ('zone:summer-event', 'SummerEvent', 'Bellwain Island', 1, 0),
    ('zone:tutorial', 'Tutorial', 'Island Tomb', 1, 0),
    ('zone:undercity', 'Undercity', 'Lost Cellar', 1, 0),
    ('zone:underspine', 'Underspine', 'Underspine Hollow', 1, 0),
    ('zone:vitheo', 'Vitheo', 'Vitheo Watch', 1, 0),
    ('zone:vitheos-end', 'VitheosEnd', 'Vitheo Rest', 1, 0),
    ('zone:willowwatch', 'Willowwatch', 'Willowwatch Ridge', 1, 0),
    ('zone:windwashed', 'Windwashed', 'Windwashed Pass', 1, 0);

INSERT INTO classes (class_name) VALUES ('Nightblade'), ('Paladin');
INSERT INTO quests (stable_key) VALUES ('quest:vendor-unlock'), ('quest:fixture-secondary');

INSERT INTO items (
    stable_key, display_name, wiki_page_name, image_hash, item_value, is_map_visible
) VALUES
    ('item:fixture key', 'Fixture Key', 'Fixture Key', 'fixture_key', 10, 1),
    ('item:fixture ore', 'Fixture Ore', 'Fixture Ore', 'fixture_ore', 20, 1),
    ('item:fixture fish', 'Fixture Fish', 'Fixture Fish', 'fixture_fish', 5, 1),
    ('item:fixture bag', 'Fixture Bag Item', 'Fixture Bag Item', 'fixture_bag', 15, 1),
    ('item:fixture drop', 'Fixture Drop', 'Fixture Drop', 'fixture_drop', 30, 1),
    ('item:furniture - enchanted smithy', 'Enchanted Smithy', 'Enchanted Smithy', 'enchanted_smithy', 250, 1),
    ('item:furniture - wood training', 'Wood Training Set', 'Wood Training Set', 'wood_training', 300, 1),
    ('item:fixture relic', 'Fixture Relic', 'Fixture Relic', 'fixture_relic', 40, 1);

-- A loot table larger than any cap a query might reintroduce. These carry no
-- wiki page, so they stay out of item search and the searchable-item counts
-- while still exercising the drop list.
INSERT INTO items (
    stable_key, display_name, wiki_page_name, image_hash, item_value, is_map_visible
) VALUES
    ('item:hoard 01', 'Hoard Item 01', NULL, NULL, 1, 0),
    ('item:hoard 02', 'Hoard Item 02', NULL, NULL, 1, 0),
    ('item:hoard 03', 'Hoard Item 03', NULL, NULL, 1, 0),
    ('item:hoard 04', 'Hoard Item 04', NULL, NULL, 1, 0),
    ('item:hoard 05', 'Hoard Item 05', NULL, NULL, 1, 0),
    ('item:hoard 06', 'Hoard Item 06', NULL, NULL, 1, 0),
    ('item:hoard 07', 'Hoard Item 07', NULL, NULL, 1, 0),
    ('item:hoard 08', 'Hoard Item 08', NULL, NULL, 1, 0),
    ('item:hoard 09', 'Hoard Item 09', NULL, NULL, 1, 0),
    ('item:hoard 10', 'Hoard Item 10', NULL, NULL, 1, 0),
    ('item:hoard 11', 'Hoard Item 11', NULL, NULL, 1, 0),
    ('item:hoard 12', 'Hoard Item 12', NULL, NULL, 1, 0);

INSERT INTO characters (
    stable_key, display_name, npc_name, wiki_page_name, level, is_vendor, has_dialog,
    invulnerable, is_friendly, encounter_tier
) VALUES
    ('character:breena carpenter', 'Breena Carpenter', 'Breena Carpenter', 'Breena Carpenter', 5, 1, 1, 0, 1, 'npc'),
    ('character:fixture enemy', 'Fixture Enemy', 'Fixture Enemy', 'Fixture Enemy', 7, 0, 0, 0, 0, 'boss'),
    ('character:runtime enemy', 'Runtime Enemy', 'Runtime Enemy ', 'Runtime Enemy', 12, 0, 0, 0, 0, 'elite'),
    -- Shares a display name with 'character:fixture enemy' but drops something
    -- else and lives in another scene. 39 map-visible names in the real data are
    -- worn by more than one character, and 22 of those disagree on loot, so
    -- resolving a live NPC by name alone has to cope with this.
    ('character:fixture enemy twin', 'Fixture Enemy', 'Fixture Enemy', 'Fixture Enemy', 7, 0, 0, 0, 0, 'boss'),
    ('character:fixture chest', 'Fixture Chest', 'Fixture Chest', 'Fixture Chest', 18, 0, 0, 0, 0, 'chest'),
    -- A furnishing of a Reliquary room, which stands only while the room holds its set.
    ('character:fixture dummy', 'Fixture Dummy', 'Fixture Dummy', 'Fixture Dummy', 1, 0, 0, 0, 0, 'npc'),
    -- An unplaced backup copy of the fixture enemy, which players never meet.
    ('character:fixture enemy backup', 'Fixture Enemy', 'Fixture Enemy', 'Fixture Enemy', 7, 0, 0, 0, 0, 'boss'),
    -- A guard whose unplaced prefab sorts before its placed copy, so the prefab
    -- represents the group while only the placed copy's facts count.
    ('character:fixture guard', 'Fixture Guard', 'Fixture Guard', 'Fixture Guard', 9, 0, 0, 0, 1, 'npc'),
    ('character:fixture guard placed', 'Fixture Guard', 'Fixture Guard', 'Fixture Guard', 9, 0, 0, 0, 1, 'npc');

-- Two identities sharing a render should display one portrait in their name popup.
UPDATE characters SET image_hash = 'fixture_enemy'
WHERE stable_key IN ('character:fixture enemy', 'character:fixture enemy twin');

INSERT INTO character_deduplications (group_key, member_stable_key, is_map_visible) VALUES
    ('character-group:breena', 'character:breena carpenter', 1),
    ('character-group:fixture-enemy', 'character:fixture enemy', 1),
    ('character-group:runtime-enemy', 'character:runtime enemy', 1),
    ('character-group:fixture-enemy-twin', 'character:fixture enemy twin', 1),
    ('character-group:fixture-chest', 'character:fixture chest', 1),
    ('character-group:fixture-dummy', 'character:fixture dummy', 1),
    ('character-group:fixture-enemy', 'character:fixture enemy backup', 0),
    ('character-group:fixture-guard', 'character:fixture guard', 1),
    ('character-group:fixture-guard', 'character:fixture guard placed', 1);

INSERT INTO map_character_spawns (
    character_stable_key, spawn_point_stable_key, scene, x, y, z, spawn_delay_4,
    is_enabled, night_spawn, random_wander_range, loop_patrol, spawn_chance,
    source_script, event_x, event_y, event_z, furniture_item_stable_key
) VALUES
    ('character:breena carpenter', 'spawn:stowaway-breena', 'Stowaway', 200, 0, 300, 30, 1, 0, 0, 0, 100, NULL, NULL, NULL, NULL, NULL),
    ('character:fixture enemy', 'spawn:stowaway-enemy', 'Stowaway', 220, 0, 320, 45, 1, 0, 5, 0, 100, NULL, NULL, NULL, NULL, NULL),
    ('character:fixture enemy twin', 'spawn:portal-enemy', 'StowawayPortal', 40, 0, 60, 45, 1, 0, 5, 0, 100, NULL, NULL, NULL, NULL, NULL),
    ('character:fixture chest', 'spawn:stowaway-chest', 'Stowaway', 225, 0, 325, 45, 1, 0, 0, 0, 100, NULL, NULL, NULL, NULL, NULL),
    ('character:fixture dummy', 'spawn:stowaway-dummy', 'Stowaway', 210, 0, 310, NULL, 0, 0, 0, 0, 100, NULL, NULL, NULL, NULL, 'item:furniture - wood training');

INSERT INTO achievement_triggers (stable_key, scene, x, y, z, achievement_name) VALUES
    ('achievement:stowaway-fixture', 'Stowaway', 240, 0, 340, 'Fixture Achievement');
INSERT INTO doors (stable_key, scene, x, y, z, key_item_stable_key) VALUES
    ('door:stowaway-fixture', 'Stowaway', 250, 0, 350, 'item:fixture key');
INSERT INTO forges (stable_key, scene, x, y, z) VALUES
    ('forge:stowaway-fixture', 'Stowaway', 260, 0, 360);
INSERT INTO item_bags (stable_key, scene, x, y, z, item_stable_key, respawns, respawn_timer) VALUES
    ('bag:stowaway-fixture', 'Stowaway', 270, 0, 370, 'item:fixture bag', 1, 60);
INSERT INTO mining_nodes (stable_key, scene, x, y, z, respawn_time) VALUES
    ('mining:stowaway-fixture', 'Stowaway', 280, 0, 380, 90);
INSERT INTO mining_node_items (mining_node_stable_key, item_stable_key, drop_chance) VALUES
    ('mining:stowaway-fixture', 'item:fixture ore', 75);
INSERT INTO secret_passages (stable_key, scene, x, y, z, type, is_excluded) VALUES
    ('passage:stowaway-fixture', 'Stowaway', 290, 0, 390, 'HiddenDoor', 0);
INSERT INTO teleports (stable_key, scene, x, y, z, teleport_item_stable_key) VALUES
    ('teleport:stowaway-fixture', 'Stowaway', 300, 0, 400, 'item:fixture key');
INSERT INTO treasure_locations (stable_key, scene, x, y, z) VALUES
    ('treasure:stowaway-fixture', 'Stowaway', 310, 0, 410);
INSERT INTO waters (stable_key, scene, x, y, z, width, depth) VALUES
    ('water:stowaway-fixture', 'Stowaway', 320, 0, 420, 20, 20);
INSERT INTO water_fishables (water_stable_key, type, item_stable_key, drop_chance) VALUES
    ('water:stowaway-fixture', 'DayFishable', 'item:fixture fish', 60);
INSERT INTO wishing_wells (stable_key, scene, x, y, z) VALUES
    ('well:stowaway-fixture', 'Stowaway', 330, 0, 430);
INSERT INTO zone_lines (
    stable_key, scene, x, y, z, is_enabled, landing_position_x, landing_position_y,
    landing_position_z, destination_zone_stable_key
) VALUES
    ('zone-line:stowaway-fixture', 'Stowaway', 340, 0, 440, 1, 0, 0, 0, 'zone:stowaway-portal');
INSERT INTO zone_atlas_entries (zone_name, level_range_low, level_range_high) VALUES
    ('StowawayPortal', 5, 8);

INSERT INTO loot_drops (character_stable_key, item_stable_key, drop_probability, source_component_is_enabled) VALUES
    ('character:fixture enemy', 'item:fixture drop', 25, 1);

-- Twelve drops in total for one character, so a reinstated `LIMIT 10` fails
-- instead of quietly hiding the tail. Two share a probability to pin the
-- name tiebreaker that keeps rendering order stable.
INSERT INTO loot_drops (character_stable_key, item_stable_key, drop_probability, source_component_is_enabled) VALUES
    ('character:fixture enemy', 'item:hoard 01', 90, 1),
    ('character:fixture enemy', 'item:hoard 02', 80, 1),
    ('character:fixture enemy', 'item:hoard 03', 70, 1),
    ('character:fixture enemy', 'item:hoard 04', 60, 1),
    ('character:fixture enemy', 'item:hoard 05', 50, 1),
    ('character:fixture enemy', 'item:hoard 06', 40, 1),
    ('character:fixture enemy', 'item:hoard 07', 30, 1),
    ('character:fixture enemy', 'item:hoard 08', 20, 1),
    ('character:fixture enemy', 'item:hoard 09', 15, 1),
    ('character:fixture enemy', 'item:hoard 10', 10, 1),
    ('character:fixture enemy', 'item:hoard 11', 25, 1);

-- The twin overlaps on one item at a different chance and adds one of its own,
-- which is what forces a combined view to show a range instead of a number.
-- Both are map-invisible so this cannot disturb the item-source fixtures.
INSERT INTO loot_drops (character_stable_key, item_stable_key, drop_probability, source_component_is_enabled) VALUES
    ('character:fixture enemy twin', 'item:hoard 01', 45, 1),
    ('character:fixture enemy twin', 'item:hoard 12', 12, 1);
-- The backup copy drops the fixture key, which no copy in the game does. The
-- guard's placed copy drops ore, and its unplaced prefab a key.
INSERT INTO loot_drops (character_stable_key, item_stable_key, drop_probability, source_component_is_enabled) VALUES
    ('character:fixture enemy backup', 'item:fixture key', 50, 1),
    ('character:fixture guard', 'item:fixture key', 50, 1),
    ('character:fixture guard placed', 'item:fixture ore', 10, 1);
-- Breena sells one item always and one after a quest.
INSERT INTO vendor_offers (vendor_stable_key, copy_stable_key, item_stable_key, quest_stable_key) VALUES
    ('character-group:breena', 'character:breena carpenter', 'item:fixture key', NULL),
    ('character-group:breena', 'character:breena carpenter', 'item:furniture - enchanted smithy', 'quest:vendor-unlock');

-- A relic whose only source is a special world drop, which has no map location.
INSERT INTO special_world_drops (item_stable_key, pool, drop_probability, min_level_exclusive) VALUES
    ('item:fixture relic', 'CrystallizedBalance', 0.05, 30);

-- Existing searchable items exercise swap-only and combined sources without
-- changing the searchable catalog. Backups and zero chances cannot widen ranges.
INSERT INTO loot_drops (
    character_stable_key, item_stable_key, drop_probability,
    is_common_world_item, is_actual, is_rare, source_component_is_enabled
) VALUES
    ('character:fixture enemy', 'item:fixture relic', 0.92, 1, 0, 0, 1),
    ('character:fixture enemy twin', 'item:fixture relic', 8.12, 1, 0, 0, 1),
    ('character:runtime enemy', 'item:fixture relic', 0, 1, 0, 0, 1),
    ('character:fixture enemy backup', 'item:fixture relic', 99, 1, 0, 0, 1),
    ('character:fixture guard', 'item:fixture relic', 0.01, 1, 0, 0, 1),
    ('character:fixture enemy twin', 'item:fixture drop', 1.04, 1, 0, 0, 1),
    ('character:runtime enemy', 'item:fixture drop', 1.049, 1, 0, 0, 1);
-- A combined own-table/replacement row remains a named drop, but does not
-- contribute its larger chance to the replacement-only range.
UPDATE loot_drops SET is_common_world_item = 1, is_actual = 0, is_rare = 1
WHERE character_stable_key = 'character:fixture enemy' AND item_stable_key = 'item:fixture drop';

-- Nullable exported flags still classify swaps and legacy own-table rows.
UPDATE loot_drops SET is_common = NULL, is_uncommon = NULL, is_rare = NULL,
    is_legendary = NULL, is_ultra_rare = NULL, is_guaranteed = NULL, is_actual = NULL
WHERE character_stable_key = 'character:fixture enemy' AND item_stable_key = 'item:fixture relic';
UPDATE loot_drops SET is_common_world_item = NULL, is_common = NULL, is_actual = NULL
WHERE character_stable_key = 'character:fixture guard placed' AND item_stable_key = 'item:fixture ore';

-- A build id and publish time distinct from any real one, so a fixture render
-- can never be mistaken for a render of the live data.
INSERT INTO code_facts_meta (assembly_sha256, extracted_at, game_build_id, game_build_published_at) VALUES
    ('fixture-sha', '2020-01-02T03:04:05+00:00', '10000001', '2020-01-01T00:00:00+00:00');

-- Treasure encounters have no fixed character spawn points.
INSERT INTO characters (
    stable_key, display_name, npc_name, wiki_page_name, level, is_vendor, has_dialog,
    invulnerable, is_friendly, encounter_tier, level_scales_with_player
) VALUES
    ('character:treasurechest 0-10 1', 'Lost Treasure (1-10)', 'Lost Treasure', 'Lost Treasure (1-10)', 1, 0, 0, 0, 0, 'chest', 0),
    ('character:treasurechest 10-20 1', 'Lost Treasure (10-20)', 'Lost Treasure', 'Lost Treasure (10-20)', 10, 0, 0, 0, 0, 'chest', 0),
    ('character:treasurechest 20-30 1', 'Lost Treasure (20-30)', 'Lost Treasure', 'Lost Treasure (20-30)', 20, 0, 0, 0, 0, 'chest', 0),
    ('character:treasurechest 30-35', 'Lost Treasure (30+)', 'Lost Treasure', 'Lost Treasure (30+)', 30, 0, 0, 0, 0, 'chest', 0),
    ('character:ancient skeleton', 'Ancient Skeleton', 'Ancient Skeleton', 'Ancient Skeleton', 1, 0, 0, 0, 0, 'enemy', 1),
    ('character:ancient horror', 'Ancient Horror', 'Ancient Horror', 'Ancient Horror', 1, 0, 0, 0, 0, 'enemy', 1),
    ('character:ancient demon', 'Ancient Demon', 'Ancient Demon', 'Ancient Demon', 1, 0, 0, 0, 0, 'enemy', 1);

INSERT INTO character_deduplications (group_key, member_stable_key, is_map_visible)
SELECT 'character-group:' || stable_key, stable_key, 0 FROM characters
WHERE stable_key LIKE 'character:treasurechest%' OR stable_key LIKE 'character:ancient %';

INSERT INTO treasure_locations (stable_key, scene, x, y, z) VALUES
    ('treasure:hidden-fixture', 'Hidden', 100, 0, 100),
    ('treasure:blight-fixture', 'Blight', 100, 0, 100);
INSERT INTO treasure_hunting (zone_name, min_reading_level) VALUES
    ('Stowaway', 21), ('Hidden', 1), ('Blight', 31);

INSERT INTO treasure_chest_possible_spawns (
    chest_character_stable_key, treasure_location_stable_key, level_min, level_max,
    player_level_min, player_level_max
) VALUES
    ('character:treasurechest 0-10 1', 'treasure:hidden-fixture', 0, 10, 1, 9),
    ('character:treasurechest 10-20 1', 'treasure:hidden-fixture', 10, 20, 10, 19),
    ('character:treasurechest 20-30 1', 'treasure:hidden-fixture', 20, 30, 20, 29),
    ('character:treasurechest 30-35', 'treasure:hidden-fixture', 30, 999, 30, 35),
    ('character:treasurechest 20-30 1', 'treasure:stowaway-fixture', 20, 30, 21, 29),
    ('character:treasurechest 30-35', 'treasure:stowaway-fixture', 30, 999, 30, 35),
    ('character:treasurechest 30-35', 'treasure:blight-fixture', 30, 999, 31, 35);

INSERT INTO character_chained_spawns (parent_stable_key, child_stable_key, source_script)
SELECT chest.stable_key, guardian.stable_key, 'TreasureChestEvent'
FROM characters chest CROSS JOIN characters guardian
WHERE chest.stable_key LIKE 'character:treasurechest%' AND guardian.stable_key LIKE 'character:ancient %';

-- Real boundary samples. Level 20 must not leak into a level-21 site's range,
-- nor level 30 into a level-31 site; the level-35 maximum is inclusive.
WITH samples(player_level, level_min, level_max) AS (
    VALUES (1, 2, 4), (20, 16, 22), (21, 17, 23), (30, 26, 32), (31, 27, 33), (35, 31, 36)
)
INSERT INTO treasure_guardian_scaling (guardian_character_stable_key, player_level, level_min, level_max)
SELECT c.stable_key, samples.player_level, samples.level_min, samples.level_max
FROM characters c CROSS JOIN samples WHERE c.stable_key LIKE 'character:ancient %';

-- Every copy shows its facts except the unplaced backup and guard prefab, which
-- copies in the game replace.
INSERT INTO character_fact_sources (group_key, member_stable_key)
SELECT group_key, member_stable_key FROM character_deduplications
WHERE member_stable_key NOT IN ('character:fixture enemy backup', 'character:fixture guard');

-- Non-loot acquisition paths, including all three ways an item use yields another.
UPDATE classes SET display_name = CASE class_name WHEN 'Nightblade' THEN 'Nightblade' ELSE 'Paladin' END;
INSERT INTO classes VALUES ('Default', 'Default');
UPDATE quests SET display_name = 'Fixture Quest', wiki_page_name = 'Fixture Quest';
INSERT INTO character_dialogs VALUES
    ('character:breena carpenter', 0, 'item:fixture key', 'quest:fixture-secondary', 'quest:vendor-unlock'),
    ('character:fixture enemy backup', 0, 'item:fixture key', NULL, NULL),
    ('character:fixture guard placed', 0, 'item:fixture key', NULL, NULL);
INSERT INTO quest_variants VALUES
    ('quest:vendor-unlock', 'item:fixture relic'),
    ('quest:fixture-secondary', 'item:furniture - enchanted smithy');
INSERT INTO crafting_rewards VALUES ('item:fixture key', 'item:fixture relic');
INSERT INTO item_drops VALUES ('item:fixture key', 'item:fixture relic', 25);
INSERT INTO spell_created_items VALUES ('item:fixture bag', 'item:fixture relic');
INSERT INTO item_conversions VALUES ('item:fixture ore', 'item:fixture relic', 'zone:braxonian');
INSERT INTO class_starting_items VALUES
    ('Nightblade', 'item:fixture relic'), ('Paladin', 'item:fixture relic'),
    ('Default', 'item:fixture key'), ('Nightblade', 'item:fixture fish');

-- Search sources without fixed placements, treasure sites, and a shared-page scroll.
INSERT INTO items VALUES
    ('item:fixture treasure', 'Fixture Treasure Reward', 'Fixture Reward', NULL, 10, 1),
    ('item:fixture runtime', 'Fixture Runtime Reward', 'Fixture Reward', NULL, 10, 1),
    ('item:fixture meditate', 'Spell Scroll: Meditative Trance', 'Spell Scroll: Meditative Trance', NULL, 10, 1),
    ('item:fixture meditate dru', 'Spell Scroll: Meditative Trance (2)', 'Spell Scroll: Meditative Trance', NULL, 10, 0);
INSERT INTO loot_drops (character_stable_key, item_stable_key, drop_probability, source_component_is_enabled) VALUES
    ('character:treasurechest 20-30 1', 'item:fixture treasure', 25, 1),
    ('character:treasurechest 30-35', 'item:fixture treasure', 10, 1),
    ('character:runtime enemy', 'item:fixture runtime', 50, 1);
INSERT INTO vendor_offers VALUES
    ('character-group:runtime-enemy', 'character:runtime enemy', 'item:fixture runtime', NULL),
    ('character-group:breena', 'character:breena carpenter', 'item:fixture meditate', NULL),
    ('character-group:runtime-enemy', 'character:runtime enemy', 'item:fixture meditate dru', NULL);
-- Selling both copies must not produce duplicate rows for the same vendor.
INSERT INTO vendor_offers VALUES
    ('character-group:breena', 'character:breena carpenter', 'item:fixture meditate dru', NULL);

-- Multiple eligible routes still describe one random-stock Auction House source.
INSERT INTO auction_house_items VALUES
    ('item:fixture bag', 'equipment', 1, 20, NULL, NULL),
    ('item:fixture bag', 'consumable', 10, 30, 5, 35);
-- Two placed brokers and an explicitly unlocated broker exercise both surfaces.
INSERT INTO auction_house_brokers VALUES
    ('character:breena carpenter'),
    ('character:fixture dummy'),
    ('character:runtime enemy');
UPDATE characters SET can_be_damaged = CASE WHEN invulnerable = 0 THEN 1 ELSE 0 END;
UPDATE characters SET invulnerable = 1, can_be_damaged = 0 WHERE stable_key = 'character:fixture guard';
UPDATE characters SET can_be_damaged = 1 WHERE stable_key = 'character:fixture guard placed';
INSERT INTO zone_lines (stable_key, scene, x, y, z, object_is_active, component_is_enabled,
    collider_is_trigger, has_enabled_trigger, is_enabled, is_usable, unusable_reason, landing_position_x,
    landing_position_y, landing_position_z, destination_zone_stable_key) VALUES
    ('zone-line:reliquary-return', 'Reliquary', 400, 0, 500, 0, 1, 1, 1, 0, 1, NULL, 123, 45, 678, 'zone:hidden'),
    ('zone-line:disabled-component', 'Stowaway', 400, 0, 500, 1, 0, 1, 1, 0, 0, 'component_disabled', 0, 0, 0,
        'zone:hidden'),
    ('zone-line:non-trigger', 'Stowaway', 400, 0, 500, 1, 1, 0, 1, 0, 0, 'no_trigger_collider', 0, 0, 0, 'zone:hidden'),
    ('zone-line:no-enabled-trigger', 'Stowaway', 400, 0, 500, 1, 1, 1, 0, 0, 0, 'trigger_collider_disabled', 0, 0, 0,
        'zone:hidden'),
    ('zone-line:reviewed-exclusion', 'Stowaway', 400, 0, 500, 1, 1, 1, 1, 1, 0, 'Reviewed fixture obstruction.', 0, 0,
        0, 'zone:hidden'),
    ('zone-line:unlocated-prefab', NULL, NULL, NULL, NULL, 0, 1, 1, 1, 0, 1, NULL, 0, 0, 0, 'zone:hidden');
INSERT INTO zone_line_destination_contexts VALUES
    ('zone-line:reliquary-return', 'stored_return', 'character_state:reliquary_return_zone',
    'character_state:reliquary_return_landing', 'activator:reliquary_return_controller');
INSERT INTO zone_atlas_entries VALUES ('Hidden', 90, 99);
