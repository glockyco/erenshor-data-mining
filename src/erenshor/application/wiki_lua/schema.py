"""The declared formats of the generated wiki datasets.

The generator writes records only through these declarations, and `Module:Erenshor/Data/Schema` publishes
them for the data guide. Source, use, condition and place fields carry the public view's column names.
"""

from __future__ import annotations

from pathlib import Path

from erenshor.application.wiki_lua.datasets import (
    BOOLEAN,
    GAME_TEXT,
    IDENTITY,
    KEY,
    NUMBER,
    TEXT,
    Dataset,
    Field,
    Record,
    Shared,
    fields_of,
    type_name,
)
from erenshor.application.wiki_lua.lua_writer import module_text

LINK = Record(
    "link",
    (
        Field("kind", TEXT, "The kind of the linked entity, such as class."),
        Field("stablekey", KEY, "The linked entity."),
        Field("page", TEXT, "The page of the linked entity."),
        Field("text", TEXT, "The text that the link shows."),
        Field("image", TEXT, "The icon file that the link shows."),
    ),
)
QUANTITY_LINK = Record(
    "recipe entry",
    (
        Field("quantity", NUMBER, "How many of the item the recipe takes or gives."),
        Field("link", LINK, "The item."),
    ),
)

_STAT_MEANINGS = {
    "weaponDamage": "Weapon damage.",
    "ac": "Armor class.",
    "hp": "Health points.",
    "mana": "Mana.",
    "str": "Strength.",
    "end": "Endurance.",
    "dex": "Dexterity.",
    "agi": "Agility.",
    "int": "Intelligence.",
    "wis": "Wisdom.",
    "cha": "Charisma.",
    "res": "Resonance.",
    "mr": "Magic resistance.",
    "er": "Elemental resistance.",
    "pr": "Poison resistance.",
    "vr": "Void resistance.",
    "strScaling": "Strength proficiency.",
    "endScaling": "Endurance proficiency.",
    "dexScaling": "Dexterity proficiency.",
    "agiScaling": "Agility proficiency.",
    "intScaling": "Intelligence proficiency.",
    "wisScaling": "Wisdom proficiency.",
    "chaScaling": "Charisma proficiency.",
    "resistScaling": "Resist proficiency.",
    "mitigationScaling": "Mitigation proficiency.",
}
ITEM_STATS = Record(
    "item stats",
    (
        Field("quality", TEXT, "The quality these stats belong to, such as Standard or Blessed."),
        *(Field(name, NUMBER, meaning) for name, meaning in _STAT_MEANINGS.items()),
    ),
)
ITEM_EFFECT = Record(
    "item effect",
    (
        Field("kind", TEXT, "The item field that holds the effect, such as weaponProc or wornEffect."),
        Field("spellKey", KEY, "The spell of the effect."),
        Field("skillKey", KEY, "The skill of the effect."),
        Field("trigger", TEXT, "What starts the effect: Attack, Bash, Cast, Click, Learn, Aura or Worn."),
        Field("chance", NUMBER, "The chance in percent that the trigger starts the effect."),
        Field("castTimeSeconds", NUMBER, "The seconds that clicking the item casts for."),
    ),
)
ITEM_NOTICE = Record(
    "lifecycle notice",
    (
        Field("update", TEXT, "The game update that removed the item or made it unobtainable."),
        Field("date", TEXT, "The date of that update."),
        Field("url", TEXT, "The patch notes of that update."),
        Field("chat", BOOLEAN, "Whether simulated players can still name the item in chat."),
    ),
)
_FLAG_MEANINGS = {
    "stackable": "Several fit in one inventory slot.",
    "unique": "A character can carry only one.",
    "shield": "The item is a shield.",
    "wand": "The item is a wand.",
    "bow": "The item is a bow.",
    "template": "The item is a mold that smithing uses.",
    "disposable": "Using the item consumes it.",
    "relic": "The item is a relic.",
    "noTradeNoDestroy": "The item cannot be traded or destroyed.",
    "mustBeEquippedToClick": "The item must be equipped to use its click effect.",
    "playerCannotSell": "Vendors do not buy the item.",
    "rareItem": "The game marks the item rare.",
    "fuelSource": "The forge burns the item as fuel.",
    "unavailableToSimPlayers": "Simulated players never get the item.",
    "furnitureSet": "The item places a furniture set in the Reliquary.",
    "auctionable": "The item can be listed in the Auction House.",
}
ITEM = Record(
    "item",
    (
        Field("stableKey", KEY, "The item."),
        Field("name", TEXT, "The name that the game shows."),
        Field("page", TEXT, "The item's wiki page."),
        Field("kind", TEXT, "The item kind, such as weapon, armor or general."),
        Field("type", TEXT, "The item type that the infobox shows."),
        Field("itemDbIndex", NUMBER, "The index that the game's /additem command takes."),
        Field("description", GAME_TEXT, "The item's lore text as the game shows it."),
        Field("bookTitle", TEXT, "The title of the book that reading the item opens."),
        Field("icon", TEXT, "The item's icon file."),
        Field("screenshot", TEXT, "The file of an editor's screenshot of the item."),
        Field(
            "renders",
            Record(
                "render",
                (
                    Field("title", TEXT, "The render file."),
                    Field("body", TEXT, "The body that the render shows the item on, when it differs by body."),
                ),
            ),
            "The item's render files.",
            lists=1,
        ),
        Field("aliases", TEXT, "Former page titles of the item.", lists=1),
        Field("notice", ITEM_NOTICE, "The notice of a removed or unobtainable item."),
        Field("slot", TEXT, "The equipment slot."),
        Field("weaponType", TEXT, "The weapon type, such as OneHandMelee."),
        Field("itemLevel", NUMBER, "The item level."),
        Field("damage", NUMBER, "The weapon damage at Standard quality."),
        Field("armor", NUMBER, "The armor class at Standard quality."),
        Field("weaponDelay", NUMBER, "The seconds between weapon attacks."),
        Field("wandRange", NUMBER, "The range of a wand."),
        Field("bowRange", NUMBER, "The range of a bow."),
        Field("buyValue", NUMBER, "The gold a vendor asks."),
        Field("sellValue", NUMBER, "The gold a vendor pays."),
        Field("castTime", NUMBER, "The cast time of the click effect in game ticks."),
        Field("fuelLevel", NUMBER, "The fuel level the item gives the forge."),
        Field("mining", NUMBER, "The mining power of a pickaxe."),
        Field("harmonyMod", NUMBER, "The harmony modifier of a Bard instrument."),
        Field("dissonanceMod", NUMBER, "The dissonance modifier of a Bard instrument."),
        Field("cosmeticEffect", TEXT, "What the item turns on in a cosmetic slot."),
        *(Field(name, BOOLEAN, meaning) for name, meaning in _FLAG_MEANINGS.items()),
        Field("weaponProc", KEY, "The spell that a weapon hit, shield bash or bracer cast can start."),
        Field("wandEffect", KEY, "The spell of a wand's attack."),
        Field("bowEffect", KEY, "The spell of a bow's attack."),
        Field("clickEffect", KEY, "The spell that using the item casts."),
        Field("skillUse", KEY, "The skill that using the item uses."),
        Field("teachesSpell", KEY, "The spell that the item teaches."),
        Field("teachesSkill", KEY, "The skill that the item teaches."),
        Field("aura", KEY, "The aura spell of the item."),
        Field("wornEffect", KEY, "The spell that wearing the item keeps up."),
        Field("assignQuestOnRead", KEY, "The quest that reading the item starts."),
        Field("completeQuestOnRead", KEY, "The quest that reading the item completes."),
        Field("weaponProcChance", NUMBER, "The chance in percent of weaponProc."),
        Field("wandProcChance", NUMBER, "The chance in percent of wandEffect."),
        Field("bowProcChance", NUMBER, "The chance in percent of bowEffect."),
        Field("effects", ITEM_EFFECT, "Every effect of the item with its trigger.", lists=1),
        Field("classes", TEXT, "The names of the classes that can equip the item.", lists=1),
        Field("classLinks", LINK, "The classes that can equip the item.", lists=1),
        Field(
            "zoneRestrictions",
            Record(
                "zone restriction",
                (
                    Field("zoneKey", KEY, "The zone."),
                    Field("outcome", TEXT, "What happens to the item there."),
                ),
            ),
            "Zones that limit the item.",
            lists=1,
        ),
        Field("ingredients", QUANTITY_LINK, "The materials of the item's recipe.", lists=1),
        Field("rewards", QUANTITY_LINK, "What the item's recipe gives.", lists=1),
        Field("stats", ITEM_STATS, "The stats at each quality.", lists=1),
    ),
)

ATOM = Record(
    "condition",
    (
        Field("predicate", TEXT, "What the condition tests, such as quest_completed."),
        Field("reference_stable_key", IDENTITY, "The entity or game state that the condition names."),
        Field("reference_slot", TEXT, "The slot of the entity that the condition names."),
        Field("actor", TEXT, "Who must meet the condition."),
        Field("value", TEXT, "The value that the condition compares with."),
        Field("minimum", NUMBER, "The lowest value that meets the condition."),
        Field("maximum", NUMBER, "The highest value that meets the condition."),
        Field("minimum_inclusive", BOOLEAN, "Whether the minimum itself meets the condition.", default=True),
        Field("maximum_inclusive", BOOLEAN, "Whether the maximum itself meets the condition.", default=True),
    ),
)
# All gates hold, and one alternative of each gate holds. An alternative is a list of conditions.
GATE = Record(
    "gate",
    (
        Field("gate_key", TEXT, "The gate."),
        Field("phase", TEXT, "When the gate applies: availability or another phase.", default="availability"),
        Field("alternatives", ATOM, "The alternatives, one of which must hold. Each lists its conditions.", lists=2),
    ),
)
PARAMETER = Record(
    "mechanism parameter",
    (
        Field("gate_key", TEXT, "The gate that the parameter belongs to."),
        Field("predicate", TEXT, "What the parameter sets."),
        Field("value", TEXT, "Its value."),
        Field("minimum", NUMBER, "Its lowest value."),
        Field("maximum", NUMBER, "Its highest value."),
        Field("phase", TEXT, "When it applies."),
    ),
)
SOURCE = Record(
    "source",
    (
        Field("source_key", TEXT, "The identity of the source."),
        Field("kind", TEXT, "How the item is gained, such as drop or vendor."),
        Field("source_stable_key", IDENTITY, "The entity or mechanism that gives the item."),
        Field("source_group_key", TEXT, "The group of copies that the giver belongs to."),
        Field("source_copy_stable_key", KEY, "The copy of the giver."),
        Field("variant_key", TEXT, "The variant of the source."),
        Field("mechanic", TEXT, "The mechanism, whose parameters the part holds."),
        Field("probability_kind", TEXT, "How the chance is given."),
        Field("probability_min", NUMBER, "The lowest chance."),
        Field("probability_max", NUMBER, "The highest chance."),
        Field("probability_basis", TEXT, "What the chance is per, such as per kill."),
        Field("quantity_kind", TEXT, "How the quantity is given."),
        Field("quantity_min", NUMBER, "The lowest quantity."),
        Field("quantity_max", NUMBER, "The highest quantity."),
        Field("expected_quantity", NUMBER, "The expected quantity."),
        Field("guaranteed", BOOLEAN, "Whether the source always gives the item.", default=False),
        Field("place_set_key", TEXT, "The places of the source in the Places dataset."),
        Field("conditions", TEXT, "The id of the source's conditions in the part's conditions."),
    ),
)
USE = Record(
    "use",
    (
        Field("use_key", TEXT, "The identity of the use."),
        Field("kind", TEXT, "How the item is used, such as quest_requirement."),
        Field("target_stable_key", KEY, "The entity that the item is used for."),
        Field("variant_key", TEXT, "The variant of the use."),
        Field("material_slot", NUMBER, "The recipe slot of a material."),
        Field("quantity_kind", TEXT, "How the quantity is given."),
        Field("quantity_min", NUMBER, "The lowest quantity."),
        Field("quantity_max", NUMBER, "The highest quantity."),
        Field("mechanic", TEXT, "The mechanism, whose parameters the part holds."),
        Field("outcome_key", TEXT, "The source key of what the use yields."),
        Field("place_set_key", TEXT, "The places of the use in the Places dataset."),
        Field("conditions", TEXT, "The id of the use's conditions in the part's conditions."),
    ),
)
STATUS = Record(
    "status",
    (
        Field("disposition", TEXT, "Whether the item is current, removed, unobtainable or unused."),
        Field("reason", TEXT, "Why."),
        Field("current_pages", TEXT, "The pages that show the item.", lists=1),
        Field("former_pages", TEXT, "The pages that showed it before.", lists=1),
    ),
)
ITEM_FACTS = Record(
    "item facts",
    (
        Field("sources", SOURCE, "How the item is gained.", lists=1),
        Field("usages", USE, "What the item is used for.", lists=1),
        Field("status", STATUS, "The item's disposition."),
    ),
)
PLACE_ZONE = Record(
    "place zone",
    (
        Field("relation", TEXT, "How the places relate to the fact, such as spawn."),
        Field("scene", TEXT, "The scene."),
        Field("zone_stable_key", KEY, "The zone."),
        Field("player_level_min", NUMBER, "The lowest player level for these places."),
        Field("player_level_max", NUMBER, "The highest player level for these places."),
        Field("source_copy_stable_key", KEY, "The copy that stands at these places."),
        Field("place_count", NUMBER, "How many places the row stands for."),
        Field("marker_stable_key", TEXT, "The map marker of a single place."),
        Field("conditions", GATE, "The conditions of these places.", lists=1),
    ),
)
# What a quest step says about a character in its text: how often it spawns, how long it takes to come back,
# and where to find it. Each record covers the placements of one character key, the key that a step names.
SPAWNS = Dataset(
    "Spawns",
    1,
    "character",
    "How often each placed character spawns, when it comes back, and where it stands.",
    Record(
        "spawn facts",
        (
            Field("places", NUMBER, "How many placements the character has."),
            Field("chanceMin", NUMBER, "The lowest chance in percent that a spawn roll of a placement picks it."),
            Field("chanceMax", NUMBER, "The highest chance in percent that a spawn roll of a placement picks it."),
            Field(
                "respawnMin",
                NUMBER,
                "The shortest respawn time in seconds, with a full group and the default respawn time setting.",
            ),
            Field(
                "respawnMax",
                NUMBER,
                "The longest respawn time in seconds, with a full group and the default respawn time setting.",
            ),
            Field(
                "respawnOnEntry",
                BOOLEAN,
                "Whether a placement spawns again a few seconds after the player enters the zone.",
                default=False,
            ),
            Field(
                "x",
                NUMBER,
                "The X coordinate of the single placement, or of the event that spawns the character there.",
            ),
            Field(
                "z",
                NUMBER,
                "The Z coordinate of the single placement, or of the event that spawns the character there.",
            ),
        ),
    ),
)

# The names of the stable keys in a part that the link catalog has no page for.
NAMES = Shared("names", "stable key", TEXT, "The names of the keys in this part that have no page.")

ITEMS = Dataset("ItemsV2", 3, "item", "The items that have a wiki page.", ITEM, (NAMES,))
ITEM_PROVENANCE = Dataset(
    "ItemProvenanceV2",
    3,
    "item",
    "How each item is gained and used, and its disposition.",
    ITEM_FACTS,
    (
        Shared(
            "conditions",
            "the id in the conditions field of a source or use",
            GATE,
            "The gates of each set of conditions.",
            lists=1,
        ),
        Shared(
            "mechanism_parameters",
            "the mechanic of a source or use",
            PARAMETER,
            "The parameters that every fact of a mechanism shares.",
            lists=1,
        ),
        NAMES,
    ),
)
PLACES = Dataset(
    "Places",
    1,
    "place set",
    "Where the sources and uses of the item datasets happen, one row per zone.",
    Record("place set", (Field("zones", PLACE_ZONE, "One row per zone.", lists=1),)),
    (NAMES,),
)

# A reason is a need of the record's own step. Its key is the item, barrier, character or other node of that need.
REASON = Record(
    "reason",
    (
        Field("relation", TEXT, "How the step needs the key, such as requires_item."),
        Field("key", KEY, "The item, barrier, character or other node that the step needs."),
    ),
)
PREREQUISITE = Record(
    "prerequisite",
    (
        Field("key", KEY, "The quest or locked area."),
        Field("reasons", REASON, "Why the step needs it.", lists=1),
    ),
)
# `choice` marks a step that this one opens as one of several alternatives.
OPENED = Record(
    "opened step",
    (
        Field("key", KEY, "The quest or locked area that this one opens."),
        Field("choice", BOOLEAN, "Whether this one is one of several alternatives for it.", default=False),
        Field("reasons", REASON, "Why it needs this one.", lists=1),
    ),
)
PREREQUISITES = Dataset(
    "Prerequisites",
    1,
    "quest or locked area",
    "What each quest and locked area needs and opens, in playthrough order.",
    Record(
        "steps before and after",
        (
            Field("requires", PREREQUISITE, "What every way of this step needs.", lists=1),
            Field("oneOf", PREREQUISITE, "Alternatives, one of which is enough.", lists=2),
            Field("opens", OPENED, "The steps that need this one.", lists=1),
            Field(
                "chain",
                KEY,
                "The quests that this quest requires, the quest, and the line of quests after it.",
                lists=1,
            ),
            Field(
                "chainFork",
                KEY,
                "The quests that each require the last quest of the chain, which end it side by side.",
                lists=1,
            ),
            Field(
                "unreachable",
                BOOLEAN,
                "Whether the game gives no way to complete the quest or enter the area.",
                default=False,
            ),
        ),
    ),
    (NAMES,),
)

# One use of an item by a quest: the need of a node on every way of the quest, such as a ring that casts a spell.
QUEST_ITEM_NEED = Record(
    "quest item need",
    (
        Field("quest", KEY, "The quest."),
        Field("relation", TEXT, "How the node needs the item, such as casts or required item."),
        Field("key", KEY, "The node that needs the item, such as the spell it casts, or the quest itself."),
    ),
)
# One row of an item list: the values of its columns, from the same item record that ItemsV2 publishes.
ITEM_LIST_ROW = Record(
    "item list row",
    (
        Field("item", KEY, "The item."),
        Field("slot", TEXT, "The equipment slot."),
        Field("weaponType", TEXT, "The weapon type, such as OneHandMelee."),
        Field("shield", BOOLEAN, "The item is a shield.", default=False),
        Field("wand", BOOLEAN, "The item is a wand.", default=False),
        Field("bow", BOOLEAN, "The item is a bow.", default=False),
        Field("itemLevel", NUMBER, "The item level."),
        Field("damage", NUMBER, "The weapon damage at Standard quality."),
        Field("weaponDelay", NUMBER, "The seconds between weapon attacks."),
        Field("harmonyMod", NUMBER, "The harmony modifier of a Bard instrument."),
        Field("dissonanceMod", NUMBER, "The dissonance modifier of a Bard instrument."),
        Field("stats", ITEM_STATS, "The stats at Standard quality."),
        Field("cosmeticEffect", TEXT, "What the item turns on in a cosmetic slot, such as mask."),
        Field("effects", ITEM_EFFECT, "Every effect of the item with its trigger.", lists=1),
        Field("classes", KEY, "The classes that can equip the item.", lists=1),
        Field("ingredients", QUANTITY_LINK, "The materials of the item's recipe.", lists=1),
        Field("rewards", QUANTITY_LINK, "What the item's recipe gives.", lists=1),
        Field(
            "smithing",
            TEXT,
            "What a forge template without a recipe does to the item put in with it: quality_upgrade "
            "(Blessed to Ascended), remove_blessing (Blessed or Ascended to Standard) or combine_matching "
            "(two matching items to the next Improved tier).",
        ),
        Field("quests", KEY, "The quests that require the item, or that inspecting it starts or completes.", lists=1),
        Field("needs", QUEST_ITEM_NEED, "How each quest that needs the item on every way uses it.", lists=1),
        Field(
            "furniture",
            KEY,
            "The furniture sets that a vendor sells once a quest that requires the blueprint is done.",
            lists=1,
        ),
    ),
)
ITEM_LISTS = Dataset(
    "ItemLists",
    1,
    "list, such as auras, or list and group, such as armor/Head",
    "The items of each item list with the values of its columns. A large list is split into groups by slot.",
    Record("item list", (Field("rows", ITEM_LIST_ROW, "The items of the list.", lists=1),)),
    (NAMES,),
)
DATASETS = (ITEMS, ITEM_PROVENANCE, PLACES, PREREQUISITES, ITEM_LISTS, SPAWNS)


def _fields(record: Record) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for path, field in fields_of(record):
        row: dict[str, object] = {"name": path, "type": type_name(field), "meaning": field.meaning}
        if field.default is not None:
            row["default"] = field.default
        rows.append(row)
    return rows


def schema_data() -> dict[str, object]:
    """The declarations as data, for the data guide to list every dataset and field."""
    return {
        "datasets": [
            {
                "title": dataset.title,
                "version": dataset.version,
                "key": dataset.key,
                "description": dataset.description,
                "fields": _fields(dataset.record),
                "shared": [
                    {
                        "name": shared.name,
                        "key": shared.key,
                        "type": type_name(shared),
                        "meaning": shared.meaning,
                        "fields": _fields(shared.type) if isinstance(shared.type, Record) else [],
                    }
                    for shared in dataset.shared
                ],
            }
            for dataset in DATASETS
        ]
    }


def write_schema_module(output_root: Path) -> Path:
    """Write ``Data/Schema.lua``, the declarations that the data guide lists, below an output root."""
    path = output_root / "Erenshor" / "Data" / "Schema.lua"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(module_text(schema_data()), encoding="utf-8")
    return path
