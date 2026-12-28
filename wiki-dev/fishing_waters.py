"""Write the cards of "Fish by zone" on *Fishing* from the game data.

The best waters and the chances in the sections above the cards are written by
hand, so compare them with the new cards. Run it again after a game update:

    uv run python wiki-dev/fishing_waters.py
"""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "wiki-dev/theme/pages/Fishing.wiki"
START, END = '<div class="er-waters">\n', "\n</div>\n"

# The zone, which of its waters, the selection on the interactive map, and the start of the
# water's key. The key ends in coordinates, which tell the waters of one zone apart.
WATERS = [
    ("Bellwain Island", "Pond", "marker%3Awater%3Asummerevent%3A106.43%3A-4.00%3A140.28", "summerevent:106"),
    ("Bellwain Island", "Sea", "zone%3ASummerEvent", "summerevent:98"),
    ("Blacksalt Strand", "", "zone%3ASaltedStrand", "saltedstrand"),
    ("Blooming Sepulcher", "", "zone%3ABloomingSepulcher", "bloomingsepulcher"),
    ("Braxonian Desert", "Oasis", "marker%3Awater%3Abraxonian%3A423.25%3A44.20%3A950.76", "braxonian:423"),
    ("Braxonian Desert", "Sea", "zone%3ABraxonian", "braxonian:211"),
    ("The Duskenlight Coast", "", "zone%3ADuskenlight", "duskenlight"),
    ("Elderstone Mines", "", "zone%3AElderstone", "elderstone"),
    ("Faerie's Brake", "", "zone%3ABrake", "brake"),
    ("Fernalla's Revival Plains", "", "zone%3AFernallaField", "fernallafield"),
    ("Glowmere Grotto", "", "zone%3AGlowmere", "glowmere"),
    ("Malaroth's Nesting Grounds", "", "zone%3AMalaroth", "malaroth"),
    ("Plane of the Willow", "Northwest", "zone%3APlaneOfFernalla", "planeoffernalla:446.00:-5.90:1588"),
    ("Plane of the Willow", "Southwest", "zone%3APlaneOfFernalla", "planeoffernalla:446.00:-5.90:211"),
    ("Port Azure", "", "zone%3AAzure", "azure"),
    ("Ripper's Keep", "", "zone%3ARipper", "ripper"),
    ("Rottenfoot", "", "zone%3ARottenfoot", "rottenfoot"),
    ("Shivering Step", "", "zone%3AShiveringStep", "shiveringstep"),
    ("Silkengrass Meadowlands", "", "zone%3ASilkengrass", "silkengrass"),
    ("Stowaway's Step", "", "zone%3AStowaway", "stowaway"),
    ("Vitheo's Plane of Valor", "", "zone%3APlaneOfVitheo", "planeofvitheo"),
    ("Vitheo's Watch", "", "zone%3AVitheo", "vitheo"),
    ("Willowwatch Ridge", "", "zone%3AWillowwatch", "willowwatch"),
    ("Windwashed Pass", "", "zone%3AWindwashed", "windwashed"),
]
MAP_PIECE = "item:gen - torn map"
# Every catch can be a map piece at this chance. The page says so once, above the cards.
MAP_PIECE_CHANCE = 1.25


def catches(db: sqlite3.Connection, water: str, kind: str) -> dict[str, float]:
    rows = db.execute(
        "SELECT water_stable_key, item_stable_key, drop_chance FROM water_fishables "
        "WHERE water_stable_key LIKE ? AND type = ?",
        (f"water:{water}%", kind),
    ).fetchall()
    by_water: dict[str, dict[str, float]] = {}
    for key, item, chance in rows:
        if not (item.startswith(MAP_PIECE) and chance <= MAP_PIECE_CHANCE):
            by_water.setdefault(key, {})[item] = chance
    lists = list(by_water.values())
    if not lists or any(other != lists[0] for other in lists):
        raise ValueError(f"{water}: no catches, or waters that differ and need their own cards")
    return lists[0]


def name(db: sqlite3.Connection, item: str) -> str:
    return str(db.execute("SELECT display_name FROM items WHERE stable_key = ?", (item,)).fetchone()[0])


def short(text: str) -> str:
    return text.removeprefix("A ").removeprefix("An ")


def link(item: str, text: str) -> str:
    if item.startswith("item:gen - a strange artifact"):
        return f"{{{{ItemLink|{text}|stablekey={item}|text={short(text)}}}}}"
    if item.startswith(MAP_PIECE):
        return f"{{{{ItemLink|{text}|text=Top right map piece}}}}"
    return f"{{{{ItemLink|{text}|text={short(text)}}}}}" if short(text) != text else f"{{{{ItemLink|{text}}}}}"


def percent(chance: float | None) -> str:
    return f"{int(chance + 0.5)}%" if chance else ""


def card(db: sqlite3.Connection, fish: set[str], water: tuple[str, str, str, str]) -> str:
    zone, part, selection, key = water
    day, night = catches(db, key, "DayFishable"), catches(db, key, "NightFishable")
    links = {item: link(item, name(db, item)) for item in {*day, *night}}
    items = sorted(
        links,
        key=lambda i: (-max(day.get(i, 0), night.get(i, 0)), -day.get(i, 0), name(db, i)),
    )
    # The planes have every fish. The ones at the lowest chance share a line.
    rest: list[str] = []
    if fish <= {*day, *night}:
        lowest = min(day[item] for item in fish)
        rest = [item for item in items if item in fish and day[item] == lowest]
        if len({night[item] for item in rest}) != 1:
            raise ValueError(f"{zone}: the other fish no longer share one chance at night")
    lines = [
        f"{{{{Catch|{links[item]}|{percent(day.get(item))}|{percent(night.get(item))}}}}}"
        for item in items
        if item not in rest
    ]
    if rest:
        lines.append(f"{{{{Catch|Every other fish, each|{percent(day[rest[0]])}|{percent(night[rest[0]])}}}}}")
    return f"{{{{Fishing water|zone={zone}|part={part}|map={selection}|catches=\n" + "\n".join(lines) + "}}"


def main() -> None:
    db = sqlite3.connect(ROOT / "variants/main/erenshor-main.sqlite")
    fish = {
        key
        for (key,) in db.execute("SELECT stable_key FROM items WHERE stable_key LIKE 'item:fish - %'")
        if not key.endswith("pumpkin")
    }
    listed = tuple(f"water:{key}" for *_, key in WATERS)
    missing = [
        key
        for (key,) in db.execute("SELECT DISTINCT water_stable_key FROM water_fishables")
        if not key.startswith(listed)
    ]
    if missing:
        raise ValueError(f"These waters have fish and no card: {missing}")
    before, rest = PAGE.read_text(encoding="utf-8").split(START)
    _, after = rest.split(END, 1)
    cards = "\n".join(card(db, fish, water) for water in WATERS)
    PAGE.write_text(before + START + cards + END + after, encoding="utf-8")


if __name__ == "__main__":
    main()
