"""The declared formats of the generated wiki datasets.

The generator writes records only through these declarations, and `Module:Erenshor/Data/Schema` publishes
them for the data guide. Source, use, condition and place fields carry the public view's column names.
"""

from __future__ import annotations

from erenshor.application.wiki_lua.datasets import BOOLEAN, KEY, NUMBER, TEXT, Dataset, Field, Record, Shared

LINK = Record(
    "link",
    (Field("kind", TEXT), Field("stablekey", KEY), Field("page", TEXT), Field("text", TEXT), Field("image", TEXT)),
)
QUANTITY_LINK = Record("recipe entry", (Field("quantity", NUMBER), Field("link", LINK)))

ITEM_STATS = Record(
    "item stats",
    (
        Field("quality", TEXT),
        *(
            Field(name, NUMBER)
            for name in [
                "weaponDamage",
                "ac",
                "hp",
                "mana",
                "str",
                "end",
                "dex",
                "agi",
                "int",
                "wis",
                "cha",
                "res",
                "mr",
                "er",
                "pr",
                "vr",
                "strScaling",
                "endScaling",
                "dexScaling",
                "agiScaling",
                "intScaling",
                "wisScaling",
                "chaScaling",
                "resistScaling",
                "mitigationScaling",
            ]
        ),
    ),
)
ITEM_EFFECT = Record(
    "item effect",
    (
        Field("kind", TEXT),
        Field("spellKey", KEY),
        Field("skillKey", KEY),
        Field("trigger", TEXT),
        Field("chance", NUMBER),
        Field("castTimeSeconds", NUMBER),
    ),
)
ITEM_NOTICE = Record(
    "lifecycle notice", (Field("update", TEXT), Field("date", TEXT), Field("url", TEXT), Field("chat", BOOLEAN))
)
ITEM = Record(
    "item",
    (
        Field("stableKey", KEY),
        Field("name", TEXT),
        Field("page", TEXT),
        Field("kind", TEXT),
        Field("type", TEXT),
        Field("itemDbIndex", NUMBER),
        Field("description", TEXT),
        Field("bookTitle", TEXT),
        Field("icon", TEXT),
        Field("screenshot", TEXT),
        Field("renders", Record("render", (Field("title", TEXT), Field("body", TEXT))), lists=1),
        Field("aliases", TEXT, lists=1),
        Field("notice", ITEM_NOTICE),
        Field("slot", TEXT),
        Field("weaponType", TEXT),
        Field("itemLevel", NUMBER),
        Field("damage", NUMBER),
        Field("armor", NUMBER),
        Field("weaponDelay", NUMBER),
        Field("wandRange", NUMBER),
        Field("bowRange", NUMBER),
        Field("buyValue", NUMBER),
        Field("sellValue", NUMBER),
        Field("castTime", NUMBER),
        Field("fuelLevel", NUMBER),
        Field("mining", NUMBER),
        Field("harmonyMod", NUMBER),
        Field("dissonanceMod", NUMBER),
        Field("cosmeticEffect", TEXT),
        *(
            Field(name, BOOLEAN)
            for name in [
                "stackable",
                "unique",
                "shield",
                "wand",
                "bow",
                "template",
                "disposable",
                "relic",
                "noTradeNoDestroy",
                "mustBeEquippedToClick",
                "playerCannotSell",
                "rareItem",
                "fuelSource",
                "unavailableToSimPlayers",
                "furnitureSet",
                "auctionable",
            ]
        ),
        Field("weaponProc", KEY),
        Field("wandEffect", KEY),
        Field("bowEffect", KEY),
        Field("clickEffect", KEY),
        Field("skillUse", KEY),
        Field("teachesSpell", KEY),
        Field("teachesSkill", KEY),
        Field("aura", KEY),
        Field("wornEffect", KEY),
        Field("assignQuestOnRead", KEY),
        Field("completeQuestOnRead", KEY),
        Field("weaponProcChance", NUMBER),
        Field("wandProcChance", NUMBER),
        Field("bowProcChance", NUMBER),
        Field("effects", ITEM_EFFECT, lists=1),
        Field("classes", TEXT, lists=1),
        Field("classLinks", LINK, lists=1),
        Field("zoneRestrictions", Record("zone restriction", (Field("zoneKey", KEY), Field("outcome", TEXT))), lists=1),
        Field("ingredients", QUANTITY_LINK, lists=1),
        Field("rewards", QUANTITY_LINK, lists=1),
        Field("stats", ITEM_STATS, lists=1),
    ),
)

ATOM = Record(
    "condition",
    (
        Field("predicate", TEXT),
        Field("reference_stable_key", KEY),
        Field("reference_slot", TEXT),
        Field("actor", TEXT),
        Field("value", TEXT),
        Field("minimum", NUMBER),
        Field("maximum", NUMBER),
        Field("minimum_inclusive", BOOLEAN, default=True),
        Field("maximum_inclusive", BOOLEAN, default=True),
    ),
)
# All gates hold, and one alternative of each gate holds. An alternative is a list of conditions.
GATE = Record(
    "gate",
    (Field("gate_key", TEXT), Field("phase", TEXT, default="availability"), Field("alternatives", ATOM, lists=2)),
)
PARAMETER = Record(
    "mechanism parameter",
    (
        Field("gate_key", TEXT),
        Field("predicate", TEXT),
        Field("value", TEXT),
        Field("minimum", NUMBER),
        Field("maximum", NUMBER),
        Field("phase", TEXT),
    ),
)
SOURCE = Record(
    "source",
    (
        Field("source_key", TEXT),
        Field("kind", TEXT),
        Field("source_stable_key", KEY),
        Field("source_group_key", TEXT),
        Field("source_copy_stable_key", KEY),
        Field("variant_key", TEXT),
        Field("mechanic", TEXT),
        Field("probability_kind", TEXT),
        Field("probability_min", NUMBER),
        Field("probability_max", NUMBER),
        Field("probability_basis", TEXT),
        Field("quantity_kind", TEXT),
        Field("quantity_min", NUMBER),
        Field("quantity_max", NUMBER),
        Field("expected_quantity", NUMBER),
        Field("guaranteed", BOOLEAN, default=False),
        Field("place_set_key", TEXT),
        Field("conditions", TEXT),
    ),
)
USE = Record(
    "use",
    (
        Field("use_key", TEXT),
        Field("kind", TEXT),
        Field("target_stable_key", KEY),
        Field("variant_key", TEXT),
        Field("material_slot", NUMBER),
        Field("quantity_kind", TEXT),
        Field("quantity_min", NUMBER),
        Field("quantity_max", NUMBER),
        Field("mechanic", TEXT),
        Field("outcome_key", TEXT),
        Field("place_set_key", TEXT),
        Field("conditions", TEXT),
    ),
)
STATUS = Record(
    "status",
    (
        Field("disposition", TEXT),
        Field("reason", TEXT),
        Field("current_pages", TEXT, lists=1),
        Field("former_pages", TEXT, lists=1),
    ),
)
ITEM_FACTS = Record(
    "item facts", (Field("sources", SOURCE, lists=1), Field("usages", USE, lists=1), Field("status", STATUS))
)
PLACE_ZONE = Record(
    "place zone",
    (
        Field("relation", TEXT),
        Field("scene", TEXT),
        Field("zone_stable_key", KEY),
        Field("player_level_min", NUMBER),
        Field("player_level_max", NUMBER),
        Field("source_copy_stable_key", KEY),
        Field("place_count", NUMBER),
        Field("marker_stable_key", TEXT),
        Field("conditions", GATE, lists=1),
    ),
)

# The names of the stable keys in a part that the link catalog has no page for.
NAMES = Shared("names", "stable key", TEXT)

ITEMS = Dataset("ItemsV2", 3, "item", ITEM, (NAMES,))
ITEM_PROVENANCE = Dataset(
    "ItemProvenanceV2",
    3,
    "item",
    ITEM_FACTS,
    (
        Shared("conditions", "the id in the conditions field of a source or use", GATE, lists=1),
        Shared("mechanism_parameters", "the mechanic of a source or use", PARAMETER, lists=1),
        NAMES,
    ),
)
PLACES = Dataset("Places", 1, "place set", Record("place set", (Field("zones", PLACE_ZONE, lists=1),)), (NAMES,))

# A reason is a need of the record's own step. Its key is the item, barrier, character or other node of that need.
REASON = Record("reason", (Field("relation", TEXT), Field("key", KEY)))
PREREQUISITE = Record("prerequisite", (Field("key", KEY), Field("reasons", REASON, lists=1)))
# `choice` marks a step that this one opens as one of several alternatives.
OPENED = Record(
    "opened step", (Field("key", KEY), Field("choice", BOOLEAN, default=False), Field("reasons", REASON, lists=1))
)
# `requires` holds what every way needs. `oneOf` lists alternatives, of which one is enough.
# `chain` lists, in order, the quests that a quest requires, the quest, and the line of quests after it.
# `unreachable` marks a quest or area that the game gives no way to complete or enter.
PREREQUISITES = Dataset(
    "Prerequisites",
    1,
    "quest or locked area",
    Record(
        "steps before and after",
        (
            Field("requires", PREREQUISITE, lists=1),
            Field("oneOf", PREREQUISITE, lists=2),
            Field("opens", OPENED, lists=1),
            Field("chain", KEY, lists=1),
            Field("unreachable", BOOLEAN, default=False),
        ),
    ),
    (NAMES,),
)
DATASETS = (ITEMS, ITEM_PROVENANCE, PLACES, PREREQUISITES)


def _fields(record: Record, prefix: str = "") -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for field in record.fields:
        kind = field.type.name if isinstance(field.type, Record) else field.type
        row: dict[str, object] = {"name": prefix + field.name, "type": kind}
        if field.lists:
            row["lists"] = field.lists
        if field.default is not None:
            row["default"] = field.default
        rows.append(row)
        if isinstance(field.type, Record):
            rows += _fields(field.type, prefix + field.name + ".")
    return rows


def schema_data() -> dict[str, object]:
    """The declarations as data, for the data guide to list every dataset and field."""
    return {
        "datasets": [
            {
                "title": dataset.title,
                "version": dataset.version,
                "key": dataset.key,
                "fields": _fields(dataset.record),
                "shared": [
                    {
                        "name": shared.name,
                        "key": shared.key,
                        "type": shared.type.name if isinstance(shared.type, Record) else shared.type,
                        "fields": _fields(shared.type) if isinstance(shared.type, Record) else [],
                    }
                    for shared in dataset.shared
                ],
            }
            for dataset in DATASETS
        ]
    }
