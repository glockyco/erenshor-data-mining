"""Generate wiki-dev landmark maps from the same world bounds and tiles as the interactive map."""

import argparse
import json
import math
import sqlite3
from pathlib import Path
from string import ascii_uppercase
from tempfile import TemporaryDirectory

from floor_plan import draw

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "src/maps"
# Left, top, right, bottom in the interactive map's north-up projection.
BOUNDS = {
    "Undercity": (-463, -30, 20, 480),
    "SaltedStrand": (-700, -1020, 265, -10),
    "Brake": (20, -1430, 1540, 65),
    "ShiveringStep": (215, 8, 1180, 770),
    "VitheosEnd": (-550, 48, -92, 604),
    "PlaneOfFernalla": (-1980, -70, 95, 1810),
    "Bonepits": (-366, -482, 16, -115),
    "Azure": (-699, -487, 7, 36),
    "Stowaway": (248, 72, 948, 780),
    "Tutorial": (-230, -105, 272, 205),
    "Hidden": (-372, -215, 192, 134),
    "Glowmere": (400, -620, 1980, 743),
    "Vitheo": (8, 10, 500, 502),
    "Willowwatch": (-1145, -205, -325, 665),
    "Krakengard": (-683, -72, -225, 354),
    "Rottenfoot": (-790, -1050, 215, -50),
    "Duskenlight": (-206, -1730, 1114, -176),
    "Malaroth": (-1313, -105, -138, 914),
    "Silkengrass": (-1618, -1193, -71, 54),
    "Braxonian": (-1601, -995, -190, 226),
    "Loomingwood": (81, 80, 990, 993),
    "Rockshade": (-1049, 43, -176, 938),
    "Soluna": (64, -965, 1037, 29),
    "Blight": (-1007, -807, -223, 233),
    "BloomingSepulcher": (-1012, 13, -49, 956),
    "Underspine": (-746, -640, 34, 0),
    "Windwashed": (265, -849, 1227, 13),
    "Elderstone": (-1217, -855, 610, 660),
    "FernallaField": (6, -1470, 1450, 18),
    "ShiveringTomb2": (-17, 57, 238, 373),
    "Abyssal": (-269, 10, 286, 710),
    "Jaws": (-1760, -37, -1098, 285),
    "PrielPlateau": (-525, 56, -44, 563),
    "AzynthiClear": (-844, 218, -238, 815),
    "Azynthi": (-855, 205, -249, 772),
    "StowawayPortal": (-230, -105, 60, 160),
    "PlaneOfVitheo": (370, 90, 860, 600),
    "PlaneOfSoluna": (-685, 587, 65, 1448),
    "Ripper": (20, -720, 1010, 5),
    "Braxonia": (-735, 204, -27, 809),
    "PlaneOfBrax": (-2640, 40, 0, 900),
}
ALT = {
    "Undercity": "The beetle tunnels and the chambers of the lost castle",
    "SaltedStrand": "The coastal house, mining road and hidden church on Blacksalt Strand",
    "Brake": "Forest roads between Hidden Hills and Port Azure",
    "ShiveringStep": "Shivering Step, the island paths and the crossing to Mephallo",
    "VitheosEnd": "The Shrines, the northern halls, the tomb and the separate lighthouse passage",
    "PlaneOfFernalla": "The willow, the circular pool and six raid encounters",
    "Bonepits": "The Bonepits, between Hidden Hills and Willowwatch Ridge",
    "Azure": "Port Azure and the roads to Faerie's Brake and Blacksalt Strand",
    "Stowaway": "Stowaway's Step island",
    "Tutorial": "Island Tomb chambers and exits to the island",
    "Hidden": "Hidden Hills settlement, camps and paths",
    "Glowmere": "Glowmere Grotto shoreline and exits",
    "Vitheo": "The road, the beach and the ruins on the coast of Vitheo's Watch",
    "Willowwatch": "The village, the hills and the caves of Willowwatch Ridge",
    "Krakengard": "The halls, the basement and the tower of Old Krakengard",
    "Rottenfoot": "The lakes, hills and camps in the swamp of Rottenfoot",
    "Duskenlight": "The beach, the old school, the willow and the skull on The Duskenlight Coast",
    "Malaroth": "The beach, the valley and the canyons of Malaroth's Nesting Grounds",
    "Silkengrass": "The river, the ruined shrine and the meadows of Silkengrass",
    "Braxonian": "The oasis, the dig sites and the black spire of the Braxonian Desert",
    "Loomingwood": "The lit path through Wardhaven and the dark forest around it",
    "Rockshade": "The ruins, the volcano and the three round platforms of Rockshade Hold",
    "Soluna": "The crater, the statue and the hidden valley of Soluna's Landing",
    "Blight": "The grey plains between the rocks of the Blight",
    "BloomingSepulcher": "The caves, the Pit and the willow of the Blooming Sepulcher",
    "Underspine": "The tunnels and caves of Underspine Hollow",
    "Windwashed": "The shore, the central field and the eastern hills of Windwashed Pass",
    "Elderstone": "The tunnels, the mushroom cavern and the lake of The Elderstone Mines",
    "FernallaField": "The great willow, burned Goodsoil and the swamp road in Fernalla's Revival Plains",
    "ShiveringTomb2": "The corridors, the hall and the spider room of the Shivering Tomb",
    "Abyssal": "The camps in the north, the water in the east and the mushroom cavern in the south of Abyssal Lake",
    "Jaws": "The rooms of the Jaws of Sivakaya from the entrance in the east to the steed in the west",
    "PrielPlateau": "The three levels of Prielian Cascade, with the entrance in the east and Savannah in the southwest",
    "AzynthiClear": "The light side of Azynthi's Garden, with the dock in the southeast and the house in the middle",
    "Azynthi": "The dark side of Azynthi's Garden, with the graveyard in the north and the maze south of the house",
    "StowawayPortal": "The round platform with the portal in the north and the bosses in the south",
    "PlaneOfVitheo": "The island with the beach in the northwest, the arena in the middle and the wreck in the east",
    "PlaneOfSoluna": "The floors of the palace, with the arrival platform in the west and long bridges",
    "Ripper": "The town and the keep inside the wall, the lake in the west and the Sivakayan camp in the northeast",
    "Braxonia": "The halls of Fallen Braxonia, with the village, the library and the caves",
    "PlaneOfBrax": "The valley between ice and fire with the bridge in the middle and the walled city in the west",
}


def rotation(db: sqlite3.Connection, scene: str) -> tuple[float, float]:
    # Match transformToMapCoords in src/maps/src/lib/map/config.ts, with Z increasing up.
    (bearing,) = db.execute("SELECT north_bearing FROM zones WHERE scene_name=?", (scene,)).fetchone()
    angle = math.radians(180 - bearing)
    return math.cos(angle), math.sin(angle)


# Roles describe a stop regardless of whether it has a photograph.
# A place can also use a character as its coordinate anchor.
BOSS_STOPS = {
    "Undercity": {
        "character:lost king's guard",
        "character:spark queen",
        "character:spark royal",
        "character:torturer",
    },
    "SaltedStrand": {
        "character:acceptor",
        "character:ecclesiarch",
        "character:goliath",
        "character:soldier of sivakaya",
    },
    "Brake": {"character:bassalt valanno", "character:grizzlepaw", "character:tinkles"},
    "ShiveringStep": {
        "character:endkio",
        "character:fearantula",
        "character:ghost of plaxitheris",
        "character:nightmare",
        "character:phantasmal demon",
    },
    "VitheosEnd": {
        "character:balaste the cursed",
        "character:crypt guardian",
        "character:darkwarden ilyth",
        "character:elwio the traitor",
        "character:nazura the cursed",
        "character:oarik the cursed",
        "character:pamia the cursed 1",
        "character:remains of vitheo",
        "character:the abomination:vitheosend:286.50:0.57:175.67",
    },
    "PlaneOfFernalla": {
        "character:arbor",
        "character:fernallan high priest",
        "character:goddess fernalla",
        "character:jeris",
        "character:jinx2",
        "character:sprinkles",
    },
    "Bonepits": {"character:an apparation of sivakaya", "character:skeleton captain", "character:zashlyn bloodbane"},
    "Stowaway": {"character:plaxitheris", "character:vevillo polter"},
    "Tutorial": {
        "character:failed cremation",
        "character:ghost of wylan sercher",
        "character:mourning",
        "character:woe",
    },
    "Hidden": {"character:gort", "character:priel lieutenant", "character:priel lieutenant 1"},
    "Glowmere": {"character:bilgerat", "character:ghostly captain", "character:ghostly oracle", "character:martin"},
    "Vitheo": {"character:lost sea giant king", "character:old bracky", "character:sagan ilth"},
    "Willowwatch": {
        "character:autmis the lost",
        "character:battlefist",
        "character:blunga",
        "character:priel lieutenant 2",
        "character:sylvan giant runt",
        "character:wiggleribs",
    },
    "Krakengard": {
        "character:molorai archivist",
        "character:molorai brewmistress",
        "character:molorai captain sigrid",
        "character:molorai chef",
        "character:molorai jailer",
        "character:molorai spiritist",
        "character:overseer orlok",
    },
    "Rottenfoot": {
        "character:beady",
        "character:gherist morthario",
        "character:lurk",
        "character:plunkey",
        "character:ragewhip",
        "character:tal-nah lo",
        "character:wyrm whelp",
    },
    "Duskenlight": {"character:massia the felled", "character:overseer lasael", "character:spike"},
    "Malaroth": {
        "character:demented malaroth",
        "character:shivunax",
        "character:tiallia priel",
        "character:vizijivi",
        "character:xasxi",
    },
    "Silkengrass": {"character:morian the ascended"},
    "Braxonian": {
        "character:evadne",
        "character:overseer refliegh",
        "character:priest of brax",
        "character:priest of brax 1",
    },
    "Loomingwood": {
        "character:aviak",
        "character:boneweaver",
        "character:diva",
        "character:forest minotaur hero",
        "character:gardener",
        "character:snappy",
        "character:wardwarped alpha",
    },
    "Rockshade": {
        "character:cinder",
        "character:pyroclast",
        "character:shelled monstrosity",
        "character:stoneman colossus",
        "character:stoneman colossus 1",
        "character:volcanic giant",
    },
    "Soluna": {"#Crater", "#Valley"},
    "Blight": {
        "character:blight wyrm",
        "character:fenton the blighted",
        "character:harbinger of corruption",
        "character:parzgil",
    },
    "BloomingSepulcher": {"character:final fernalla 1", "character:frenzy", "character:maple", "character:vinx"},
    "Underspine": {
        "character:agsha of the soil",
        "character:druo the reborn",
        "character:obba of the warkind",
        "character:rosle of the spirits",
        "character:ughl of the sky",
    },
    "Windwashed": {
        "character:algaeth bilgeflow 1",
        "character:chazza priel",
        "character:granitus",
        "character:stoneman diamondine",
    },
    "Elderstone": {
        "character:a deepling orator",
        "character:fungal queen",
        "character:fungal sentinel",
        "character:gloopa",
        "character:ravager",
    },
    "FernallaField": {"character:gruhglor"},
    "ShiveringTomb2": {"character:warded phantom:shiveringtomb2:-76.96:-68.40:284.89"},
    "Abyssal": {
        "character:darkwarden awxa",
        "character:darkwarden ealdred",
        "character:fungal lord",
        "character:nipper king",
        "character:ripples",
        "character:undertow",
    },
    "Jaws": {"character:aeiros", "character:balthom", "character:sablehart", "character:siraethe"},
    "PrielPlateau": {
        "character:addison priel",
        "character:broodmother",
        "character:julianna priel 1",
        "character:lacy",
        "character:savannah priel",
    },
    "AzynthiClear": {
        "character:eldoth molorai",
        "character:molorai acquirer",
        "character:molorai curator",
        "character:molorai dockmaster",
        "character:molorai eldermistress",
        "character:molorai mason",
    },
    "Azynthi": {
        "character:curator",
        "character:exalted skeleton",
        "character:oracle miress",
        "character:oracle tretha",
        "character:vos ashlyn",
    },
    "StowawayPortal": {
        "character:azynthian keeper",
        "character:shadow of brax",
        "character:shadow of fernalla",
        "character:shadow of soluna",
        "character:shadow of vitheo",
    },
    "PlaneOfVitheo": {"character:honsus", "character:opus", "character:skald", "character:tojokom", "character:vitheo"},
    "PlaneOfSoluna": {
        "character:animation of faith",
        "character:animation of grace",
        "character:khorso",
        "character:nadir",
        "character:soluna",
        "character:zenith",
    },
    "Ripper": {"character:sivakayan spymaster", "character:soot"},
    "Braxonia": {
        "character:braxonian weapon master",
        "character:braxonian prince ardant",
        "character:braxonian prince oslind",
        "character:braxonian historian",
        "character:statue of brax",
        "character:braxonian planar guardian fire",
        "character:braxonian planar guardian ice",
    },
    "PlaneOfBrax": {
        "character:frost",
        "character:inferno",
        "character:warder of ice",
        "character:warder of flame",
        "character:chunk of amarion",
        "character:mizuki",
        "character:god brax@spawn:planeofbrax:2530.06:75.55:404.02",
    },
}

POINTS = {
    "Undercity": [
        ("Spark Royal", "character:spark royal", "#Spark_Royal", ""),
        ("Spark Queen", "character:spark queen", "#Spark_Queen", ""),
        ("Spectral Torturer", "character:torturer", "#Spectral_Torturer", ""),
        ("Spectral King's Guard", "character:lost king's guard", "#Spectral_Kings_Guard", ""),
        ("Port Azure", "zoneline:undercity:azure:55.20:160.67:42.33", "Port Azure", ""),
    ],
    "SaltedStrand": [
        ("The miners' camp", "character:tobin franklin", "#Camp", ""),
        ("Annaleigh's yard", "character:annaleigh hephan", "#Annaleigh", ""),
        ("The stone house", "character:the corpse of brice mathers", "#Stone_house", ""),
        ("Goliath", "character:goliath", "#Goliath", ""),
        ("Acceptor", "character:acceptor", "#Church", ""),
        ("Ecclesiarch", "character:ecclesiarch", "#Church", ""),
        ("Lazalith, Soldier of Sivakaya", "character:soldier of sivakaya", "#Lazalith", ""),
        ("Port Azure", "zoneline:saltedstrand:azure:45.92:25.15:586.10", "Port Azure", ""),
        ("Braxonian Desert", "zoneline:saltedstrand:braxonian:706.02:38.99:621.11", "Braxonian Desert", ""),
        ("The Elderstone Mines", "zoneline:saltedstrand:elderstone:264.63:64.31:772.45", "The Elderstone Mines", ""),
        ("Stowaway's Step", "zoneline:saltedstrand:stowaway:61.56:12.87:192.07", "Stowaway's Step", ""),
    ],
    "Brake": [
        ("Torin Much", "character:cecil threbb", "#Road", ""),
        ("Valrae Cleary", "character:valrae cleary", "#Road", "right"),
        ("Bassalt Vallano", "character:bassalt valanno", "#Bassalt_Vallano", ""),
        ("Grizzlepaw", "character:grizzlepaw", "#Grizzlepaw", ""),
        ("Tinkles", "character:tinkles", "#Tinkles", ""),
        ("Port Azure", "zoneline:brake:azure:1397.70:61.30:613.80", "Port Azure", ""),
        (
            "Fernalla's Revival Plains",
            "zoneline:brake:fernallafield:349.20:59.80:1293.00",
            "Fernalla's Revival Plains",
            "",
        ),
        ("Hidden Hills", "zoneline:brake:hidden:211.10:49.69:524.20", "Hidden Hills", ""),
        ("Vitheo's Watch", "zoneline:brake:vitheo:771.00:80.00:70.70", "Vitheo's Watch", ""),
    ],
    "ShiveringStep": [
        ("Kio's lighthouse", "character:kio the lightkeeper:shiveringstep:799.34:20.07:585.85", "#Lighthouse", ""),
        ("The docks", "character:crackles:shiveringstep:723.17:21.11:490.96", "#Docks", ""),
        ("Gatekeeper", "character:gatekeeper:shiveringstep:672.15:29.53:421.14", "#Keepers", ""),
        ("Bridgekeeper", "character:watchman:shiveringstep:508.96:68.49:659.72", "#Keepers", ""),
        ("Mephallo", "character:phantasmal demon", "#Mephallo", ""),
        ("Ghost of Plaxitheris", "character:ghost of plaxitheris", "#Ghost_of_Plaxitheris", ""),
        ("Fearantula", "character:fearantula", "#Ghost_of_Plaxitheris", ""),
        ("Nightmare", "character:nightmare", "#Nightmare", ""),
        ("Kio the Darkbringer", "character:endkio", "#Kio", "up"),
        ("Stowaway's Step", "zoneline:shiveringstep:stowaway:592.45:37.22:671.89", "Stowaway's Step", ""),
        ("Shivering Tomb", "zoneline:shiveringstep:shiveringtomb:431.94:-5.02:286.87", "Shivering Tomb", ""),
        ("Shivering Tomb", "zoneline:shiveringstep:shiveringtomb2:809.72:19.36:645.26", "Shivering Tomb", "right"),
    ],
    "VitheosEnd": [
        ("The Crypt Guardian", "character:crypt guardian", "#Entry_hall", ""),
        ("Pamia the Coward", "character:pamia the cursed 1", "#The_Shrines", ""),
        ("Oarik the Failure", "character:oarik the cursed", "#The_Shrines", ""),
        ("Balaste the Fallen", "character:balaste the cursed", "#Balaste_the_Fallen", ""),
        ("Elwio the Traitor", "character:elwio the traitor", "#Traitors_Halls", ""),
        ("Nazura the Traitor", "character:nazura the cursed", "#Traitors_Halls", ""),
        ("The Abomination", "character:the abomination:vitheosend:286.50:0.57:175.67", "#The_Abomination", ""),
        ("Apparition of Vitheo", "character:remains of vitheo", "#Vitheos_Tomb", ""),
        ("Darkwarden Ilyth", "character:darkwarden ilyth", "#Lighthouse", ""),
        ("Port Azure, lighthouse", "zoneline:vitheosend:azure:174.44:37.42:543.56", "Port Azure", ""),
        ("Port Azure, tunnels", "zoneline:vitheosend:azure:152.23:22.52:322.85", "Port Azure", "right"),
        (
            "Blooming Sepulcher",
            "zoneline:vitheosend:bloomingsepulcher:272.84:13.52:322.73",
            "Blooming Sepulcher",
            "left",
        ),
    ],
    "PlaneOfFernalla": [
        ("Arbor", "character:arbor", "#Arbor", ""),
        ("Jinx", "character:jinx2", "#Jinx", ""),
        ("Fernallan High Priest", "character:fernallan high priest", "#Fernallan_High_Priest", ""),
        ("Sprinkles", "character:sprinkles", "#Sprinkles", ""),
        ("Xjeris", "character:jeris", "#Xjeris", ""),
        ("Fernalla, Goddess of Nature", "character:goddess fernalla", "#Fernalla", ""),
    ],
    "Bonepits": [
        ("Zashlyn Bloodbane", "character:zashlyn bloodbane", "#Zashlyn", ""),
        ("A Skeleton Captain", "character:skeleton captain", "#Captain", ""),
        ("An Apparition of Sivakaya", "character:an apparation of sivakaya", "#The_statue", ""),
        ("Hidden Hills", "zoneline:bonepits:hidden:71.13:94.74:163.50", "Hidden Hills", ""),
        ("Willowwatch Ridge", "zoneline:bonepits:willowwatch:214.93:84.75:193.55", "Willowwatch Ridge", ""),
    ],
    "Azure": [
        ("Dig site", "character:foreman hauck", "#Dig_site", "left"),
        ("Bank wagon", "character:prestigio valusha 1", "#Market", "up"),
        ("Auction house", "character:thella steepleton:azure:242.54:27.97:315.61", "#Market", "up"),
        ("Arcanists", "character:cerbantias flameward combined", "#Lighthouse_walk", "left far"),
        ("Paladins", "character:leyor m'chante", "#Classes", "left far"),
        ("Windblades", "character:sven feartines", "#Classes", "up far"),
        ("Druids", "character:tiver banes", "#Classes", ""),
        ("Reavers", "character:grant haxoway", "#Slums", "right far"),
        ("Stormcallers", "character:elizabeth dewitt", "#Classes", "right"),
        ("Bards", "character:joan jetty", "#Classes", "down"),
        ("Lost Cellar", "zoneline:azure:undercity:330.90:14.90:377.38", "Lost Cellar", "up"),
        ("Vitheo's Rest", "zoneline:azure:vitheosend:34.86:13.71:315.27", "Vitheo's Rest", ""),
        ("Vitheo's Rest", "zoneline:azure:vitheosend:207.39:14.95:333.52", "Vitheo's Rest", "right"),
        ("Reliquary Hall", "zoneline:azure:reliquary:343.23:19.47:151.00", "Reliquary Hall", "up"),
        ("Bellwain Island", "zoneline:azure:summerevent:28.89:18.37:250.47", "Bellwain Island", "right"),
        ("Blacksalt Strand", "zoneline:azure:saltedstrand:439.71:24.99:11.10", "Blacksalt Strand", "left"),
        ("Faerie's Brake", "zoneline:azure:brake:70.33:18.80:642.45", "Faerie's Brake", ""),
    ],
    "Stowaway": [
        ("The docks", "character:island guard customs", "#Docks", ""),
        ("Kio's lighthouse", "character:kio the lightkeeper:stowaway:799.34:20.07:585.85", "#Lighthouse", "up"),
        ("Wickliff", "character:timothy allorn:stowaway:545.20:72.09:442.80", "#Village", ""),
        ("The ritual", "character:revan gavault:stowaway:431.79:69.90:535.47", "#Ritual", "left far"),
        ("Coastal ruins", "character:aragath swellsteer", "#Coastal_ruins", ""),
        ("Vevillo Polter", "character:vevillo polter", "#Vevillo_Polter", ""),
        ("Plaxitheris", "character:plaxitheris", "#Plaxitheris", ""),
        ("Island Tomb", "zoneline:stowaway:tutorial:809.72:19.36:645.26", "Island Tomb", ""),
        ("Island Tomb", "zoneline:stowaway:tutorial:407.55:10.20:312.47", "Island Tomb", ""),
        ("Shivering Step", "zoneline:stowaway:shiveringstep:592.39:41.07:672.77", "Shivering Step", ""),
        ("Hidden Hills", "zoneline:stowaway:hidden:424.04:10.79:820.42", "Hidden Hills", ""),
        ("Secluded Sanctuary", "zoneline:stowaway:stowawayportal:425.15:71.73:532.23", "Secluded Sanctuary", ""),
        ("Island Tomb", "zoneline:stowaway:tutorial:808.08:14.08:592.64", "Island Tomb", "left"),
    ],
    "Tutorial": [
        ("The four warlocks", "character:stalzo", "#Ritual_chamber", ""),
        ("Failed Cremation", "character:failed cremation", "#Failed_Cremation", ""),
        ("Woe", "character:woe", "#Woe", ""),
        ("Mourning", "character:mourning", "#Mourning", ""),
        ("Ghost of Wyland Sercher", "character:ghost of wylan sercher", "#Wyland", ""),
        ("Stowaway's Step", "zoneline:tutorial:stowaway:198.31:-10.96:46.08", "Stowaway's Step", ""),
        ("Stowaway's Step", "zoneline:tutorial:stowaway:-216.33:14.67:120.06", "Stowaway's Step", ""),
    ],
    "Hidden": [
        ("Settlement", "character:alyssa fearnon", "#Settlement", ""),
        ("Finkle Maplebottom", "character:tilbert trape:hidden:47.34:3.34:67.26", "#Bandits", ""),
        ("Gort", "character:gort", "#Gort", ""),
        ("Priel Lieutenant Bovo", "character:priel lieutenant", "#Bandits", ""),
        ("Priel Lieutenant Lance", "character:priel lieutenant 1", "#Bandits", ""),
        ("The Bonepits", "zoneline:hidden:bonepits:-92.50:1.72:-140.20", "The Bonepits", ""),
        ("The Duskenlight Coast", "zoneline:hidden:duskenlight:282.93:18.27:-158.88", "The Duskenlight Coast", "up"),
        ("Faerie's Brake", "zoneline:hidden:brake:-110.38:1.76:69.28", "Faerie's Brake", ""),
    ],
    "Vitheo": [
        ("Urland Garry", "character:urland garry", "#Road", ""),
        ("Saya's shop", "character:saya seawatcher", "#Road", ""),
        ("Yarren Mathers", "character:yarren mathers", "#Yarren_Mathers", ""),
        ("Old Brackey", "character:old bracky", "#Beach", ""),
        ("The Lost Sea Giant King", "character:lost sea giant king", "#Ruins", ""),
        ("Sagan Ilth", "character:sagan ilth", "#Camp", ""),
        ("Faerie's Brake", "zoneline:vitheo:brake:51.19:44.16:73.32", "Faerie's Brake", ""),
        ("Old Krakengard", "zoneline:vitheo:krakengard:247.45:38.30:49.85", "Old Krakengard", ""),
    ],
    "Willowwatch": [
        ("The village", "character:wealthen giallara", "#Village", ""),
        ("The Watcher", "character:watcher", "#Watcher", ""),
        ("William and Roan", "character:william cardigo", "#Guards", ""),
        ("Sylvan Giant Runt", "character:sylvan giant runt", "#Shrine", ""),
        ("Battlefist", "character:battlefist", "#Ogres", ""),
        ("Priel Lieutenant Laflin", "character:priel lieutenant 2", "#Guards", ""),
        ("Blunga", "character:blunga", "#Guards", ""),
        ("Wiggleribs", "character:wiggleribs", "#Guards", ""),
        ("Autmis the Lost", "character:autmis the lost", "#Watcher", ""),
        (
            "Fernalla's Revival Plains",
            "zoneline:willowwatch:fernallafield:753.20:60.96:262.70",
            "Fernalla's Revival Plains",
            "",
        ),
        ("The Bonepits", "zoneline:willowwatch:bonepits:164.25:63.99:788.52", "The Bonepits", "right"),
        ("Underspine Hollow", "zoneline:willowwatch:underspine:893.01:32.49:569.82", "Underspine Hollow", "up"),
    ],
    "Krakengard": [
        ("Cirreus Alxanth", "character:cirreus alxanth:krakengard:280.64:-9.61:91.17", "#Prison", ""),
        ("Molorai Brewmistress", "character:molorai brewmistress", "#Cellar", ""),
        ("Molorai Captain Sigrid", "character:molorai captain sigrid", "#Bunks", ""),
        ("Overseer Orlok", "character:overseer orlok", "#Tower", ""),
        ("Molorai Archivist", "character:molorai archivist", "#Bunks", ""),
        ("Molorai Spiritist", "character:molorai spiritist", "#Halls", ""),
        ("Molorai Chef", "character:molorai chef", "#Cellar", ""),
        ("Molorai Jailor", "character:molorai jailer", "#Prison", ""),
        ("Vitheo's Watch", "zoneline:krakengard:vitheo:373.24:5.32:111.05", "Vitheo's Watch", "up"),
    ],
    "Rottenfoot": [
        ("Aranuil Olaseo", "character:aranuil olaseo:rottenfoot:234.09:23.93:439.89", "#Aranuil", ""),
        ("The poachers", "character:poacher (1):rottenfoot:497.72:31.00:355.23", "#Poachers", ""),
        ("Plunkey", "character:plunkey", "#Aranuil", ""),
        ("Lurk", "character:lurk", "#Aranuil", ""),
        ("Tek-Nu Dah", "character:tal-nah lo", "#Poachers", ""),
        ("Ragewhip", "character:ragewhip", "#Trees", ""),
        ("Beady", "character:beady", "#Trees", ""),
        ("Gherist Morthario", "character:gherist morthario", "#Gherist", ""),
        ("Swamp Wyrm", "character:wyrm whelp", "#Swamp_Wyrm", ""),
        (
            "Fernalla's Revival Plains",
            "zoneline:rottenfoot:fernallafield:34.87:34.46:410.41",
            "Fernalla's Revival Plains",
            "",
        ),
        ("The Elderstone Mines", "zoneline:rottenfoot:elderstone:850.11:38.36:80.29", "The Elderstone Mines", ""),
        (
            "Silkengrass Meadowlands",
            "zoneline:rottenfoot:silkengrass:781.22:39.99:902.86",
            "Silkengrass Meadowlands",
            "",
        ),
    ],
    "Duskenlight": [
        ("Liam Kilfa", "character:liam kilfa:duskenlight:364.21:65.34:343.17", "#Liam", ""),
        ("The old school", "character:arcane headmaster", "#School", ""),
        ("The willow", "character:ivarest hillsong:duskenlight:994.05:62.78:625.34", "#Willow", ""),
        ("The Druids of Fernalla", "character:malor maya:duskenlight:1503.96:64.02:656.88", "#Druids", ""),
        ("Massia the Fallen", "character:massia the felled", "#Liam", ""),
        ("Overseer Laseal", "character:overseer lasael", "#Jaws", ""),
        ("Spike", "character:spike", "#Druids", ""),
        ("Hidden Hills", "zoneline:duskenlight:hidden:223.37:61.40:117.58", "Hidden Hills", ""),
        ("Mysterious Portal", "zoneline:duskenlight:duskenportal:478.85:70.05:404.30", "Mysterious Portal", ""),
        ("Jaws of Sivakaya", "zoneline:duskenlight:jaws:989.40:148.67:53.90", "Jaws of Sivakaya", ""),
        ("Windwashed Pass", "zoneline:duskenlight:windwashed:1640.20:67.17:775.20", "Windwashed Pass", ""),
    ],
    "FernallaField": [
        ("The great willow", "character:rebirth:fernallafield:420.92:41.09:407.70", "#Willow", ""),
        ("Shrine of Fernalla", "character:alexander farland", "#Gate", ""),
        ("Fernalla's gate", "character:verdant energy", "#Gate", ""),
        ("Goodsoil", "character:azure guard lieutenant", "#Goodsoil", ""),
        ("Survivors' camp", "character:angus hawer", "#Goodsoil", ""),
        ("Restful Valley", "character:erica spencer", "#Restful_Valley", ""),
        ("A Hermit", "character:a hermit", "#Hermit", ""),
        ("Haunted ruins", "character:spectre caster@spawn:fernallafield:211.98:43.80:964.99", "#Ruins", ""),
        ("Ritual brazier", "character:sm_prop_brazier_01 (1):fernallafield:119.30:31.99:422.96", "#Brazier", ""),
        ("Gruhglor", "character:gruhglor", "#Ruins", ""),
        ("Faerie's Brake", "zoneline:fernallafield:brake:413.30:33.30:66.30", "Faerie's Brake", ""),
        ("Willowwatch Ridge", "zoneline:fernallafield:willowwatch:252.70:47.13:72.58", "Willowwatch Ridge", ""),
        ("Underspine Hollow", "zoneline:fernallafield:underspine:50.65:10.26:261.69", "Underspine Hollow", ""),
        (
            "Blooming Sepulcher",
            "zoneline:fernallafield:bloomingsepulcher:444.96:35.25:420.18",
            "Blooming Sepulcher",
            "right",
        ),
        (
            "Mysterious Portal",
            "zoneline:fernallafield:fernallaportal:129.19:36.60:425.71",
            "Mysterious Portal",
            "right",
        ),
        ("Rottenfoot", "zoneline:fernallafield:rottenfoot:1300.90:9.62:1442.93", "Rottenfoot", ""),
    ],
    "Elderstone": [
        ("The miners", "character:serra stiles:elderstone:121.10:0.79:636.06", "#Miners", ""),
        ("A Deepling Orator", "character:a deepling orator", "#Deeplings", ""),
        ("Gloopa", "character:gloopa", "#Lake", ""),
        ("Ravager", "character:ravager", "#Ravager", ""),
        ("Slumbering Queen", "character:fungal queen", "#Queen", ""),
        ("A Fungal Sentinel", "character:fungal sentinel", "#Queen", ""),
        ("Blacksalt Strand", "zoneline:elderstone:saltedstrand:235.19:3.77:486.32", "Blacksalt Strand", ""),
        ("Rottenfoot", "zoneline:elderstone:rottenfoot:-593.77:-114.07:1204.14", "Rottenfoot", ""),
    ],
    "Windwashed": [
        ("The fishers", "character:clinton vars:windwashed:346.77:32.35:258.76", "#Fishers", ""),
        ("Braxon Verono", "character:braxon verono", "#Stonemen", ""),
        ("Algaeth Bilgeback", "character:algaeth bilgeflow 1", "#Seafiends", ""),
        ("Chazza Priel", "character:chazza priel", "#Priels", ""),
        ("Granitus", "character:granitus", "#Granitus", ""),
        ("Stoneman Diamondine", "character:stoneman diamondine", "#Stonemen", ""),
        ("The Duskenlight Coast", "zoneline:windwashed:duskenlight:399.37:72.72:43.25", "The Duskenlight Coast", ""),
        (
            "Malaroth's Nesting Grounds",
            "zoneline:windwashed:malaroth:515.43:37.30:784.28",
            "Malaroth's Nesting Grounds",
            "",
        ),
        ("Rockshade Hold", "zoneline:windwashed:rockshade:950.89:72.92:649.09", "Rockshade Hold", ""),
        (
            "Silkengrass Meadowlands",
            "zoneline:windwashed:silkengrass:1169.29:100.15:236.22",
            "Silkengrass Meadowlands",
            "",
        ),
        ("Prielian Cascade", "zoneline:windwashed:prielplateau:885.36:101.56:193.60", "Prielian Cascade", "right"),
    ],
    "Malaroth": [
        ("The pilgrims", "character:colton calavia:malaroth:460.47:25.21:271.67", "#Pilgrims", ""),
        ("Lost Soul", "character:lost soul", "#Lost_Soul", ""),
        ("Tiallia Priel", "character:tiallia priel", "#Priels", ""),
        ("Vizijivi", "character:vizijivi", "#Canyons", ""),
        ("Xasxi", "character:xasxi", "#Canyons", ""),
        ("Shivunax", "character:shivunax", "#Bowl", ""),
        ("Demented Malaroth", "character:demented malaroth", "#Bowl", ""),
        ("Loomingwood Forest", "zoneline:malaroth:loomingwood:127.84:34.40:474.53", "Loomingwood Forest", ""),
        ("Soluna's Landing", "zoneline:malaroth:soluna:749.20:106.98:68.00", "Soluna's Landing", ""),
        ("Glowmere Grotto", "zoneline:malaroth:glowmere:1146.30:32.83:147.36", "Glowmere Grotto", ""),
        ("Windwashed Pass", "zoneline:malaroth:windwashed:963.74:43.00:853.59", "Windwashed Pass", ""),
    ],
    "Silkengrass": [
        ("The last houses", "character:albixt munger:silkengrass:649.35:40.43:225.03", "#Town", ""),
        ("Jason Garlorn", "character:jason garlorn:silkengrass:275.43:32.54:470.51", "#Jason", ""),
        ("Mavik Estonia", "character:mavik eston", "#Mavik", ""),
        ("Shrine of Sivakaya", "character:edgar taether:silkengrass:1050.92:97.34:1006.71", "#Shrine", ""),
        ("Morian the Ascended", "character:morian the ascended", "#Morian", ""),
        ("Rottenfoot", "zoneline:silkengrass:rottenfoot:162.96:17.50:99.19", "Rottenfoot", ""),
        ("Braxonian Desert", "zoneline:silkengrass:braxonian:925.03:43.91:31.14", "Braxonian Desert", ""),
        ("Loomingwood Forest", "zoneline:silkengrass:loomingwood:616.73:97.50:1396.28", "Loomingwood Forest", ""),
        ("Abyssal Lake", "zoneline:silkengrass:abyssal:1240.58:39.47:388.58", "Abyssal Lake", ""),
        ("Windwashed Pass", "zoneline:silkengrass:windwashed:299.30:85.17:1220.20", "Windwashed Pass", ""),
    ],
    "Braxonian": [
        ("The dig site", "character:braxon elden:braxonian:99.99:33.79:993.06", "#Dig_site", ""),
        ("The willow", "character:aspen dechaffe:braxonian:332.20:6.94:1281.82", "#Willow", ""),
        ("Rose Crystalshade", "character:rose darkcrystal", "#Rose", ""),
        ("The game board", "character:peon", "#Board", ""),
        ("Upha, Priest of Brax", "character:priest of brax", "#Priests", ""),
        ("Apha, Priest of Brax", "character:priest of brax 1", "#Priests", ""),
        ("Overseer Refleigh", "character:overseer refliegh", "#Rose", ""),
        ("Evadne the Corrupted", "character:evadne", "#Evadne", ""),
        (
            "Silkengrass Meadowlands",
            "zoneline:braxonian:silkengrass:537.24:18.90:1451.36",
            "Silkengrass Meadowlands",
            "",
        ),
        ("Fallen Braxonia", "zoneline:braxonian:braxonia:1120.23:92.99:568.02", "Fallen Braxonia", ""),
        ("The Blight", "zoneline:braxonian:blight:680.51:45.10:76.60", "The Blight", ""),
        ("Blacksalt Strand", "zoneline:braxonian:saltedstrand:21.46:26.38:536.22", "Blacksalt Strand", ""),
    ],
    "Loomingwood": [
        ("Wardhaven", "character:torado  zortia", "#Wardhaven", ""),
        ("Boneweaver", "character:boneweaver", "#Boneweaver", ""),
        ("Diva", "character:diva", "#Gardener", ""),
        ("Thorn", "character:snappy", "#Gardener", ""),
        ("The Gardener of Loomingwood", "character:gardener", "#Gardener", ""),
        ("Aviak", "character:aviak", "#Aviak", ""),
        ("Loomingwood Minotaur Hero", "character:forest minotaur hero", "#Hero", ""),
        ("Wardwarped Alpha", "character:wardwarped alpha", "#Alpha", ""),
        (
            "Malaroth's Nesting Grounds",
            "zoneline:loomingwood:malaroth:932.98:36.25:838.13",
            "Malaroth's Nesting Grounds",
            "",
        ),
        ("Soluna's Landing", "zoneline:loomingwood:soluna:590.16:38.49:141.10", "Soluna's Landing", ""),
        (
            "Silkengrass Meadowlands",
            "zoneline:loomingwood:silkengrass:477.38:31.60:929.50",
            "Silkengrass Meadowlands",
            "",
        ),
        ("Ripper's Keep", "zoneline:loomingwood:ripper:141.44:38.50:315.65", "Ripper's Keep", ""),
    ],
    "Rockshade": [
        ("Cinder in the ruins", "character:cinder", "#Ruins", ""),
        ("Stoneman Colossus", "character:stoneman colossus", "#Ruins", "left"),
        ("Diamond Colossus", "character:stoneman colossus 1", "#Ruins", "right"),
        ("Volcanic Giant", "character:volcanic giant", "#Volcano", ""),
        ("Shelled Monstrosity", "character:shelled monstrosity", "#Volcano", ""),
        ("Pyroclast", "character:pyroclast", "#Platforms", ""),
        ("Windwashed Pass", "zoneline:rockshade:windwashed:989.49:104.15:689.74", "Windwashed Pass", ""),
    ],
    "Soluna": [
        ("The village", "character:granderson jovich:soluna:252.74:100.00:413.15", "#Village", ""),
        ("The statue and the shrine", "character:marcus:soluna:394.52:126.31:740.03", "#Statue", ""),
        ("Astra in the crater", "character:astral_ guardian of stars", "#Crater", ""),
        ("Raval behind the cliffs", "character:raval", "#Valley", ""),
        ("Loomingwood Forest", "zoneline:soluna:loomingwood:976.65:111.90:326.79", "Loomingwood Forest", ""),
        (
            "Malaroth's Nesting Grounds",
            "zoneline:soluna:malaroth:832.39:112.50:30.64",
            "Malaroth's Nesting Grounds",
            "",
        ),
        ("Glowmere Grotto", "zoneline:soluna:glowmere:244.31:73.11:76.30", "Glowmere Grotto", ""),
    ],
    "Blight": [
        ("The stonemen", "character:wishlan", "#Wishlan", ""),
        ("The Boatman", "character:boatman", "#Boatman", ""),
        ("Blight Wyrm", "character:blight wyrm", "#Wyrm", ""),
        ("Harbinger of Corruption", "character:harbinger of corruption", "#Ring", ""),
        ("Parzgil", "character:parzgil", "#Ring", ""),
        ("Fenton the Blighted", "character:fenton the blighted", "#Ring", ""),
        ("Azynthi's Garden", "zoneline:blight:azynthiclear:120.65:31.86:455.93", "Azynthi's Garden", ""),
        ("Braxonian Desert", "zoneline:blight:braxonian:783.52:41.84:690.46", "Braxonian Desert", ""),
    ],
    "BloomingSepulcher": [
        ("The first memory", "character:1 - memory of defeat", "#Memories", ""),
        ("The second memory", "character:2 - memory of the order", "#Memories", ""),
        ("The third memory", "character:3 - memory of the gift", "#Pit", ""),
        ("The portal", "character:a watchlight stalzo:bloomingsepulcher:243.72:375.26:848.65", "#Remnant", ""),
        ("Maple", "character:maple", "#Memories", ""),
        ("Frenzy", "character:frenzy", "#Memories", ""),
        ("Vinx", "character:vinx", "#Pit", ""),
        ("Fernalla", "character:final fernalla 1", "#Willow", ""),
        ("Vitheo's Rest", "zoneline:bloomingsepulcher:vitheosend:651.48:262.32:317.87", "Vitheo's Rest", ""),
        (
            "Fernalla's Revival Plains",
            "zoneline:bloomingsepulcher:fernallafield:118.64:376.04:896.07",
            "Fernalla's Revival Plains",
            "",
        ),
        ("Vitheo's Rest", "zoneline:bloomingsepulcher:vitheosend:240.74:377.79:856.04", "Vitheo's Rest", ""),
    ],
    "Underspine": [
        ("Ughl of the Skies", "character:ughl of the sky", "#Ughl", ""),
        ("Obba of the Warkind", "character:obba of the warkind", "#South", ""),
        ("Rosle of the Spirits", "character:rosle of the spirits", "#South", ""),
        ("Agsha of the Soil", "character:agsha of the soil", "#South", ""),
        ("Druo the Reborn", "character:druo the reborn", "#Druo", ""),
        (
            "Fernalla's Revival Plains",
            "zoneline:underspine:fernallafield:448.50:85.00:15.23",
            "Fernalla's Revival Plains",
            "",
        ),
        ("Willowwatch Ridge", "zoneline:underspine:willowwatch:220.52:94.35:12.47", "Willowwatch Ridge", ""),
    ],
    "Glowmere": [
        ("Ghostly Oracle", "character:ghostly oracle", "#Oracle", ""),
        ("Bilgerat's Remains", "character:bilgerat", "#Bilgerat", ""),
        ("Martin the Shipwright", "character:martin", "#Shipwright", ""),
        ("Ghostly Captain", "character:ghostly captain", "#Ghostly_Captain", ""),
        ("Soluna's Landing", "zoneline:glowmere:soluna:425.70:119.20:1325.20", "Soluna's Landing", ""),
        (
            "Malaroth's Nesting Grounds",
            "zoneline:glowmere:malaroth:1337.44:100.99:808.03",
            "Malaroth's Nesting Grounds",
            "",
        ),
    ],
    "ShiveringTomb2": [
        ("Warded Shadow", "character:warded phantom:shiveringtomb2:-76.96:-68.40:284.89", "#Shadow", ""),
        ("Shivering Step", "zoneline:shiveringtomb2:shiveringstep:-216.33:15.36:126.25", "Shivering Step", "right"),
        ("Shivering Step", "zoneline:shiveringtomb2:shiveringstep:-139.58:-63.87:108.97", "Shivering Step", "right"),
    ],
    "Abyssal": [
        ("Darkwarden Awxa", "character:darkwarden awxa", "#Awxa", ""),
        ("Darkwarden Ealdred", "character:darkwarden ealdred", "#Awxa", ""),
        ("Ripples", "character:ripples", "#Nippers", ""),
        ("Undertoes", "character:undertow", "#Nippers", ""),
        ("Nipper King", "character:nipper king", "#Nippers", ""),
        ("Abyssal Lord", "character:fungal lord", "#Abyssal_Lord", ""),
        ("Ripper's Keep", "zoneline:abyssal:ripper:70.20:90.00:23.55", "Ripper's Keep", ""),
        ("Silkengrass Meadowlands", "zoneline:abyssal:silkengrass:585.87:58.05:151.88", "Silkengrass Meadowlands", ""),
    ],
    "Jaws": [
        ("Balthom", "character:balthom", "#Balthom", ""),
        ("Aeiros", "character:aeiros", "#Balthom", ""),
        ("Vessel Siraethe", "character:siraethe", "#Siraethe", ""),
        ("Sableheart", "character:sablehart", "#Sableheart", ""),
        ("The Duskenlight Coast", "zoneline:jaws:duskenlight:1132.92:3.74:250.28", "The Duskenlight Coast", ""),
    ],
    "PrielPlateau": [
        ("Garden shed", "character:sm_prop_furnace_01:prielplateau:205.24:15.59:215.02", "#Shed", ""),
        ("Julianna Priel", "character:julianna priel 1", "#Miners", ""),
        ("Addison Priel", "character:addison priel", "#Miners", ""),
        ("Brood Mother", "character:broodmother", "#Brood_Mother", ""),
        ("Lacy", "character:lacy", "#Lacy", ""),
        ("Savannah Priel", "character:savannah priel", "#Savannah", ""),
        ("Windwashed Pass", "zoneline:prielplateau:windwashed:84.68:12.25:229.00", "Windwashed Pass", ""),
    ],
    "AzynthiClear": [
        ("A Strange Hermit", "character:a strange hermit", "#Hermit", ""),
        ("Flicker, north", "character:flickering souls@spawn:azynthiclear:545.04:67.44:278.02", "#Flickers", ""),
        ("Flicker, west", "character:flickering souls@spawn:azynthiclear:694.62:91.79:481.24", "#Flickers", ""),
        ("Flicker, house", "character:flickering souls@spawn:azynthiclear:592.94:98.01:494.36", "#Flickers", "down"),
        ("Flicker, maze", "character:flickering souls@spawn:azynthiclear:521.20:90.95:581.19", "#Flickers", ""),
        ("Molorai Dockmaster", "character:molorai dockmaster", "#Hermit", ""),
        ("Molorai Mason", "character:molorai mason", "#Eldoth", "left"),
        ("Molorai Curator", "character:molorai curator", "#Eldoth", "up"),
        ("Molorai Acquirer", "character:molorai acquirer", "#Eldoth", "up right"),
        ("Molorai Eldermistress", "character:molorai eldermistress", "#Eldoth", "right"),
        ("Eldoth Molorai", "character:eldoth molorai", "#Eldoth", "down left"),
        ("The Blight", "zoneline:azynthiclear:blight:310.70:14.60:754.01", "The Blight", ""),
    ],
    "Azynthi": [
        ("Apostalo Ostagla", "character:apostalo ostagla:azynthi:733.75:94.12:494.53", "#Tower", ""),
        ("Grounds Keeper", "character:curator", "#Maze", ""),
        ("Exalted Firebone", "character:exalted skeleton", "#Dark_house", "down"),
        ("Oracle Miress", "character:oracle miress", "#Dark_house", "left"),
        ("Oracle Tretha", "character:oracle tretha", "#Dark_house", "right"),
        ("Vos Ashlyn", "character:vos ashlyn", "#Ashlyn", ""),
    ],
    "StowawayPortal": [
        ("Shattered Sivakaya", "character:shard of sivakaya:stowawayportal:-85.91:0.88:-41.61", "#Sivakaya", ""),
        ("Shadow of Fernalla", "character:shadow of fernalla", "#Shadows", "left"),
        ("Shadow of Soluna", "character:shadow of soluna", "#Shadows", "up"),
        ("Shadow of Vitheo", "character:shadow of vitheo", "#Shadows", "up right"),
        ("Shadow of Brax", "character:shadow of brax", "#Shadows", "right"),
        ("Azynthian Keeper", "character:azynthian keeper", "#Keeper", ""),
        ("Stowaway's Step", "zoneline:stowawayportal:stowaway:-76.19:4.56:38.92", "Stowaway's Step", ""),
    ],
    "PlaneOfVitheo": [
        ("Master of Battle", "character:master of arms:planeofvitheo:463.87:25.16:417.06", "#Master", "left far"),
        ("Tojokom", "character:tojokom", "#Arena", "up"),
        ("Opus", "character:opus", "#Arena", "up right"),
        ("Honsus", "character:honsus", "#Arena", "down"),
        ("Vitheo the Tactician", "character:vitheo", "#Vitheo", "right far"),
        ("The Skald", "character:skald", "#Skald", ""),
    ],
    "PlaneOfSoluna": [
        ("Animation of Grace", "character:animation of grace", "#Grace", ""),
        ("Animation of Faith", "character:animation of faith", "#Faith", ""),
        ("Khorso", "character:khorso", "#Khorso", ""),
        ("Zenith", "character:zenith", "#Twins", ""),
        ("Nadir", "character:nadir", "#Twins", ""),
        ("Soluna", "character:soluna", "#Soluna", ""),
    ],
    "Ripper": [
        ("Leena Halsted", "character:leena halsted", "#Gate", "down"),
        ("The gate", "character:ripper gate guard", "#Gate", ""),
        ("The bank", "character:comstock retalio", "#Town", "right"),
        ("The Auction House", "character:goldie retalio", "#Town", "down"),
        ("The church", "character:ripparian priest:ripper:627.30:62.09:383.16", "#Church", "left"),
        ("The tavern", "character:halzee", "#Church", "left"),
        ("The training ground", "character:alexandra jules", "#Classes", "up right"),
        ("Phoebe's house", "character:shady merchant:1", "#Phoebe", ""),
        ("The hall of the keep", "character:jeremie galyard", "#Hall", ""),
        ("Ripper DeMerth", "character:ripper demerth", "#Ripper", ""),
        ("The willow", "character:adonnale thistlewich", "#Willow", ""),
        ("The faeries and Winkles", "character:winkles@spawn:ripper:190.65:56.05:291.02", "#Winkles", "right"),
        ("The portal ruins", "character:sm_prop_brazier_01 (1):ripper:130.15:62.11:294.67", "#Portal", "up"),
        ("Sivakayan Spymaster", "character:sivakayan spymaster", "#Camp", ""),
        ("Snoot", "character:soot", "#Snoot", ""),
        ("Loomingwood Forest", "zoneline:ripper:loomingwood:487.90:47.92:46.54", "Loomingwood Forest", ""),
        ("Abyssal Lake", "zoneline:ripper:abyssal:960.25:47.49:684.77", "Abyssal Lake", ""),
        ("Mysterious Portal", "zoneline:ripper:ripperportal:122.95:66.72:287.34", "Mysterious Portal", "left"),
    ],
    "Braxonia": [
        ("Braxonian Flame Well", "character:flamewell:braxonia:86.83:59.42:593.95", "#Flame_Well", ""),
        ("Elemental Energy", "character:elemental energy:braxonia:325.47:27.02:264.04", "#Portal", "left"),
        ("Braxonian Weapon Master", "character:braxonian weapon master", "#Weapon_Master", ""),
        ("Prince Ardant", "character:braxonian prince ardant", "#Ardant", ""),
        ("Prince Oslind", "character:braxonian prince oslind", "#Oslind", ""),
        ("Historian of Braxonia", "character:braxonian historian", "#Library", ""),
        ("Statue of Brax", "character:statue of brax", "#Statue", ""),
        ("Planar Guard (Fire)", "character:braxonian planar guardian fire", "#Portal", "down"),
        ("Planar Guard (Ice)", "character:braxonian planar guardian ice", "#Portal", "up"),
        ("Braxonian Desert", "zoneline:braxonia:braxonian:563.16:83.09:550.87", "Braxonian Desert", ""),
    ],
    "PlaneOfBrax": [
        ("Frost", "character:frost", "#Bridge", ""),
        ("Inferno", "character:inferno", "#Bridge", ""),
        ("Warder of Ice", "character:warder of ice", "#Ice", ""),
        ("Warder of Flame", "character:warder of flame", "#Fire", ""),
        ("Chunk of Amarion", "character:chunk of amarion", "#Chunk", ""),
        ("Elementalist Mizuki", "character:mizuki", "#Mizuki", ""),
        ("Brax, God of Elements", "character:god brax@spawn:planeofbrax:2530.06:75.55:404.02", "#Brax", ""),
    ],
}


def filename(scene: str) -> str:
    if scene == "Azure":
        return "Erenshor Azure north-up city and roads.jpg"
    return f"Erenshor {scene} north-up terrain.jpg"


def terrain(scene: str, output: Path, *, bounds: tuple[int, int, int, int] | None = None) -> None:
    from PIL import Image

    if scene in FLOOR_PLANS:
        mesh, arrival = FLOOR_PLANS[scene]
        db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
        try:
            draw(mesh, arrival, output, rotation(db, scene), bounds or BOUNDS[scene])
        finally:
            db.close()
        return
    cfg = json.loads((MAPS / "src/lib/data/zone-capture-config.json").read_text())[scene]
    size = cfg["tileSize"]
    zoom = min(cfg["maxZoom"], 1)
    scale = 2**zoom
    cols, rows = cfg["baseTilesX"] * scale, cfg["baseTilesY"] * scale
    canvas = Image.new("RGB", (cols * size, rows * size))
    for col in range(cols):
        for row in range(rows):
            tile = MAPS / f"static/tiles/{scene}/{zoom}/{col}/{row - rows}.webp"
            with Image.open(tile) as im:
                if im.size != (size, size):
                    raise ValueError(tile)
                canvas.paste(im, (col * size, row * size))
    x, z = cfg["originX"], cfg["originY"] + rows * size // scale
    left, top, right, bottom = bounds or BOUNDS[scene]
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        c, s = rotation(db, scene)
    finally:
        db.close()
    # Pillow samples source pixels from output coordinates. Invert the pin transform
    # and account for the tile resolution of the selected scene.
    inverse = (c, s, scale * (c * left + s * top - x), -s, c, scale * (z - s * left + c * top))
    canvas.transform(
        (scale * (right - left), scale * (bottom - top)),
        Image.Transform.AFFINE,
        inverse,
        resample=Image.Resampling.BICUBIC,
        fillcolor="#1c1c1c",
    ).save(output, quality=94, subsampling=0)


def location(db: sqlite3.Connection, scene: str, key: str) -> tuple[float, float]:
    """Resolve a single location. A character can have several distinct spawn points."""
    if key.startswith("zoneline:"):
        points = db.execute(
            "SELECT x,z FROM zone_line_connections WHERE scene=? AND stable_key=?", (scene, key)
        ).fetchall()
    else:
        character, _, spawn = key.partition("@")
        # Rare pool entries with zero probability are still listed in the export.
        # NULL probabilities include direct placements and triggered encounters.
        points = db.execute(
            """SELECT DISTINCT x,z FROM wiki_character_spawns
               WHERE scene=? AND character_stable_key=?
               AND (spawn_chance IS NULL OR spawn_chance > 0)
               AND (? = '' OR spawn_point_stable_key=?)""",
            (scene, character, spawn, spawn),
        ).fetchall()
    if len(points) != 1:
        raise ValueError(f"Expected one location for {key} in {scene}, found {len(points)}")
    return points[0]


# The second South Erenshor Road trigger is 380 units below zero.
# Recheck accessibility after updates. No crop is grounds for excluding a road.
UNVERIFIED = {"zoneline:brake:hidden:366.60:-380.00:782.40"}

# These triggers lie below the floor and catch players who fall. They aren't on the map.
FALLS = {
    "zoneline:stowawayportal:stowaway:-76.19:-53.80:-48.60",
    "zoneline:planeofsoluna:soluna:260.00:254.00:951.00",
}
# The map tiles of these buildings show a roof, so the ground is drawn from the
# walking mesh. Each needs its mesh and the point where players arrive.
FLOOR_PLANS = {"PlaneOfSoluna": ("NavMesh_1.asset", (601.0, 318.0, 998.0))}


def check_exits(db: sqlite3.Connection, scene: str, exits: list[tuple[str, str, str, str]]) -> None:
    """Compare every trigger, including separate doors into the same zone, before cropping."""
    expected = {
        key: page
        for key, page in db.execute(
            """SELECT c.stable_key, z.wiki_page_name FROM zone_line_connections c
               LEFT JOIN zones z ON z.stable_key=c.destination_zone_stable_key
               WHERE c.scene=? AND c.is_usable=1""",
            (scene,),
        )
        if key not in UNVERIFIED | FALLS
    }
    for _, key, target, _ in exits:
        if expected.pop(key, None) != target:
            raise ValueError(f"{scene}: unexpected, repeated or misdirected exit {key} to {target}")
    if expected:
        raise ValueError(f"{scene}: missing exits {expected}")


def render(db: sqlite3.Connection, scene: str) -> str:
    left, top, right, bottom = BOUNDS[scene]
    c, s = rotation(db, scene)
    pins, keys = [], []
    photos = [p for p in POINTS[scene] if p[1].startswith("character:")]
    exits = [p for p in POINTS[scene] if p[1].startswith("zoneline:")]
    check_exits(db, scene, exits)
    if len(exits) > len(ascii_uppercase) or len(photos) + len(exits) != len(POINTS[scene]):
        raise ValueError(f"Invalid landmark list for {scene}")
    bosses = BOSS_STOPS.get(scene, set())
    if not bosses.issubset({name for photo in photos for name in photo[1:3]}):
        raise ValueError(f"Unknown encounter in {scene}")
    previous = ""
    anchored: set[str] = set()
    marks = [str(n + 1) for n in range(len(photos))] + list(ascii_uppercase[: len(exits)])
    for mark, (label, key, target, offset) in zip(marks, photos + exits, strict=True):
        x, z = location(db, scene, key)
        u, v = c * x + s * z, s * x - c * z
        if not (left < u < right and top < v < bottom):
            raise ValueError(f"{key} outside {scene} map")
        pos = f"left:{100 * (u - left) / (right - left):.3f}%;top:{100 * (v - top) / (bottom - top):.3f}%"
        kind = "photo" if mark.isdigit() else "exit"
        role = kind
        if target in bosses or key in bosses:
            tier = db.execute(
                "SELECT encounter_tier FROM characters WHERE stable_key=?", (key.partition("@")[0],)
            ).fetchone()
            if tier != ("boss",):
                raise ValueError(f"Review boss marker for {key} in {scene}")
            role = "boss"
        classes = "lm-photo lm-boss" if role == "boss" else f"lm-{kind}"
        shift = "".join(f" lm-{part}" for part in offset.split()) if offset else ""
        coords = (
            f'<span class="lm-hidden lm-coords"> X {x:.0f}, Z {z:.0f}</span>' if kind == "exit" or "@" in key else ""
        )
        # Several stops can lead to one section, and only the first can own its anchor.
        first = target.startswith("#") and target not in anchored
        anchored.add(target)
        anchor = f' id="Map_{target[1:]}"' if first else ""
        pins.append(
            f'<span{anchor} class="lm-pin {classes}{shift}" style="{pos}">[[{target}|{mark}'
            f'<span class="lm-hidden"> {label}</span>{coords}]]</span>'
        )
        if role != previous:
            heading = {"photo": "Landmarks", "boss": "Bosses", "exit": "Entrances"}[role]
            keys.append(f"<strong>{heading}</strong>")
            previous = role
        keys.append(f'<div class="{classes}"><span>{mark}</span> [[{target}|{label}]]</div>')
    alt = ALT[scene]
    # Leave the northeast corner clear where it contains a stop or exit.
    compass = (
        "lm-north lm-southeast"
        if scene in {"Brake", "SaltedStrand", "Undercity", "Azure", "FernallaField"}
        else "lm-north"
    )
    return (
        f'<div class="lm-layout"><div class="lm-map">[[File:{filename(scene)}|1000px|link=|alt={alt}]]'
        f'<span class="{compass}" role="img" aria-label="North is up">N</span>'
        + "".join(pins)
        + '</div><div class="lm-key">'
        + "".join(keys)
        + "</div></div>"
    )


def template() -> str:
    db = sqlite3.connect(f"file:{ROOT}/variants/main/erenshor-main.sqlite?mode=ro", uri=True)
    try:
        cases = "\n".join(f"|{scene}={render(db, scene)}" for scene in POINTS)
    finally:
        db.close()
    return (
        "<includeonly>{{#switch:{{{1|}}}\n" + cases + "\n}}</includeonly><noinclude>"
        "Use <code><nowiki>{{Zone landmarks|Azure}}</nowiki></code> or "
        "<code><nowiki>{{Zone landmarks|Stowaway}}</nowiki></code> with Reader navigation/styles.css. "
        "Gold circles mark landmarks, red shields mark bosses and teal squares mark entrances. "
        "Numbers jump to descriptions. Letters open destination articles. North is up. "
        "Use the scene key, such as Hidden, Tutorial or Glowmere. "
        "Generated by wiki-dev/landmark_maps.py.</noinclude>"
    )


def terrain_files(folder: Path) -> dict[str, Path]:
    sources = {}
    for scene in POINTS:
        path = folder / filename(scene)
        terrain(scene, path)
        sources[path.name] = path
    return sources


if __name__ == "__main__":
    from seed_reader_maps import upload

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        upload(args.port, terrain_files(Path(folder)))
