return {
	["datasets"] = {
		{
			["description"] = "The items that have a wiki page.",
			["fields"] = {
				{
					["meaning"] = "The item.",
					["name"] = "stableKey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The name that the game shows.",
					["name"] = "name",
					["type"] = "text",
				},
				{
					["meaning"] = "The item's wiki page.",
					["name"] = "page",
					["type"] = "text",
				},
				{
					["meaning"] = "The item kind, such as Weapon, Armor or General.",
					["name"] = "kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The item type that the infobox shows.",
					["name"] = "type",
					["type"] = "text",
				},
				{
					["meaning"] = "The index that the game's /additem command takes.",
					["name"] = "itemDbIndex",
					["type"] = "number",
				},
				{
					["meaning"] = "The item's lore text as the game shows it.",
					["name"] = "description",
					["type"] = "game text",
				},
				{
					["meaning"] = "The title of the book that reading the item opens.",
					["name"] = "bookTitle",
					["type"] = "text",
				},
				{
					["meaning"] = "The item's icon file.",
					["name"] = "icon",
					["type"] = "text",
				},
				{
					["meaning"] = "The file of an editor's screenshot of the item.",
					["name"] = "screenshot",
					["type"] = "text",
				},
				{
					["meaning"] = "The item's render files.",
					["name"] = "renders",
					["type"] = "list of render",
				},
				{
					["meaning"] = "The render file.",
					["name"] = "renders.title",
					["type"] = "text",
				},
				{
					["meaning"] = "The body that the render shows the item on, when it differs by body.",
					["name"] = "renders.body",
					["type"] = "text",
				},
				{
					["meaning"] = "Former page titles of the item.",
					["name"] = "aliases",
					["type"] = "list of text",
				},
				{
					["meaning"] = "The notice of a removed or unobtainable item.",
					["name"] = "notice",
					["type"] = "lifecycle notice",
				},
				{
					["meaning"] = "The game update that removed the item or made it unobtainable.",
					["name"] = "notice.update",
					["type"] = "text",
				},
				{
					["meaning"] = "The date of that update.",
					["name"] = "notice.date",
					["type"] = "text",
				},
				{
					["meaning"] = "The patch notes of that update.",
					["name"] = "notice.url",
					["type"] = "text",
				},
				{
					["meaning"] = "Whether simulated players can still name the item in chat.",
					["name"] = "notice.chat",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The equipment slot.",
					["name"] = "slot",
					["type"] = "text",
				},
				{
					["meaning"] = "The weapon type, such as OneHandMelee.",
					["name"] = "weaponType",
					["type"] = "text",
				},
				{
					["meaning"] = "The item level.",
					["name"] = "itemLevel",
					["type"] = "number",
				},
				{
					["meaning"] = "The weapon damage at Standard quality.",
					["name"] = "damage",
					["type"] = "number",
				},
				{
					["meaning"] = "The armor class at Standard quality.",
					["name"] = "armor",
					["type"] = "number",
				},
				{
					["meaning"] = "The seconds between weapon attacks.",
					["name"] = "weaponDelay",
					["type"] = "number",
				},
				{
					["meaning"] = "The range of a wand.",
					["name"] = "wandRange",
					["type"] = "number",
				},
				{
					["meaning"] = "The range of a bow.",
					["name"] = "bowRange",
					["type"] = "number",
				},
				{
					["meaning"] = "The gold a vendor asks.",
					["name"] = "buyValue",
					["type"] = "number",
				},
				{
					["meaning"] = "The gold a vendor pays.",
					["name"] = "sellValue",
					["type"] = "number",
				},
				{
					["meaning"] = "The cast time of the click effect in game ticks.",
					["name"] = "castTime",
					["type"] = "number",
				},
				{
					["meaning"] = "The fuel level the item gives the forge.",
					["name"] = "fuelLevel",
					["type"] = "number",
				},
				{
					["meaning"] = "The mining power of a pickaxe.",
					["name"] = "mining",
					["type"] = "number",
				},
				{
					["meaning"] = "The harmony modifier of a Bard instrument.",
					["name"] = "harmonyMod",
					["type"] = "number",
				},
				{
					["meaning"] = "The dissonance modifier of a Bard instrument.",
					["name"] = "dissonanceMod",
					["type"] = "number",
				},
				{
					["meaning"] = "What the item turns on in a cosmetic slot.",
					["name"] = "cosmeticEffect",
					["type"] = "text",
				},
				{
					["meaning"] = "Several fit in one inventory slot.",
					["name"] = "stackable",
					["type"] = "boolean",
				},
				{
					["meaning"] = "A character can carry only one.",
					["name"] = "unique",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item is a shield.",
					["name"] = "shield",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item is a wand.",
					["name"] = "wand",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item is a bow.",
					["name"] = "bow",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item is a mold that smithing uses.",
					["name"] = "template",
					["type"] = "boolean",
				},
				{
					["meaning"] = "Using the item consumes it.",
					["name"] = "disposable",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item is a relic.",
					["name"] = "relic",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item cannot be traded or destroyed.",
					["name"] = "noTradeNoDestroy",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item must be equipped to use its click effect.",
					["name"] = "mustBeEquippedToClick",
					["type"] = "boolean",
				},
				{
					["meaning"] = "Vendors do not buy the item.",
					["name"] = "playerCannotSell",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The game marks the item rare.",
					["name"] = "rareItem",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The forge burns the item as fuel.",
					["name"] = "fuelSource",
					["type"] = "boolean",
				},
				{
					["meaning"] = "Simulated players never get the item.",
					["name"] = "unavailableToSimPlayers",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item places a furniture set in the Reliquary.",
					["name"] = "furnitureSet",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The item can be listed in the Auction House.",
					["name"] = "auctionable",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The spell that a weapon hit, shield bash or bracer cast can start.",
					["name"] = "weaponProc",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The spell of a wand's attack.",
					["name"] = "wandEffect",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The spell of a bow's attack.",
					["name"] = "bowEffect",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The spell that using the item casts.",
					["name"] = "clickEffect",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The skill that using the item uses.",
					["name"] = "skillUse",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The spell that the item teaches.",
					["name"] = "teachesSpell",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The skill that the item teaches.",
					["name"] = "teachesSkill",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The aura spell of the item.",
					["name"] = "aura",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The spell that wearing the item keeps up.",
					["name"] = "wornEffect",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The quest that reading the item starts.",
					["name"] = "assignQuestOnRead",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The quest that reading the item completes.",
					["name"] = "completeQuestOnRead",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The chance in percent of weaponProc.",
					["name"] = "weaponProcChance",
					["type"] = "number",
				},
				{
					["meaning"] = "The chance in percent of wandEffect.",
					["name"] = "wandProcChance",
					["type"] = "number",
				},
				{
					["meaning"] = "The chance in percent of bowEffect.",
					["name"] = "bowProcChance",
					["type"] = "number",
				},
				{
					["meaning"] = "Every effect of the item with its trigger.",
					["name"] = "effects",
					["type"] = "list of item effect",
				},
				{
					["meaning"] = "The item field that holds the effect, such as weaponProc or wornEffect.",
					["name"] = "effects.kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The spell of the effect.",
					["name"] = "effects.spellKey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The skill of the effect.",
					["name"] = "effects.skillKey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "What starts the effect: Attack, Bash, Cast, Click, Learn, Aura or Worn.",
					["name"] = "effects.trigger",
					["type"] = "text",
				},
				{
					["meaning"] = "The chance in percent that the trigger starts the effect.",
					["name"] = "effects.chance",
					["type"] = "number",
				},
				{
					["meaning"] = "The seconds that clicking the item casts for.",
					["name"] = "effects.castTimeSeconds",
					["type"] = "number",
				},
				{
					["meaning"] = "The names of the classes that can equip the item.",
					["name"] = "classes",
					["type"] = "list of text",
				},
				{
					["meaning"] = "The classes that can equip the item.",
					["name"] = "classLinks",
					["type"] = "list of link",
				},
				{
					["meaning"] = "The kind of the linked entity, such as class.",
					["name"] = "classLinks.kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The linked entity.",
					["name"] = "classLinks.stablekey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The page of the linked entity.",
					["name"] = "classLinks.page",
					["type"] = "text",
				},
				{
					["meaning"] = "The text that the link shows.",
					["name"] = "classLinks.text",
					["type"] = "text",
				},
				{
					["meaning"] = "The icon file that the link shows.",
					["name"] = "classLinks.image",
					["type"] = "text",
				},
				{
					["meaning"] = "Zones that limit the item.",
					["name"] = "zoneRestrictions",
					["type"] = "list of zone restriction",
				},
				{
					["meaning"] = "The zone.",
					["name"] = "zoneRestrictions.zoneKey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "What happens to the item there.",
					["name"] = "zoneRestrictions.outcome",
					["type"] = "text",
				},
				{
					["meaning"] = "The materials of the item's recipe.",
					["name"] = "ingredients",
					["type"] = "list of recipe entry",
				},
				{
					["meaning"] = "How many of the item the recipe takes or gives.",
					["name"] = "ingredients.quantity",
					["type"] = "number",
				},
				{
					["meaning"] = "The item.",
					["name"] = "ingredients.link",
					["type"] = "link",
				},
				{
					["meaning"] = "The kind of the linked entity, such as class.",
					["name"] = "ingredients.link.kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The linked entity.",
					["name"] = "ingredients.link.stablekey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The page of the linked entity.",
					["name"] = "ingredients.link.page",
					["type"] = "text",
				},
				{
					["meaning"] = "The text that the link shows.",
					["name"] = "ingredients.link.text",
					["type"] = "text",
				},
				{
					["meaning"] = "The icon file that the link shows.",
					["name"] = "ingredients.link.image",
					["type"] = "text",
				},
				{
					["meaning"] = "What the item's recipe gives.",
					["name"] = "rewards",
					["type"] = "list of recipe entry",
				},
				{
					["meaning"] = "How many of the item the recipe takes or gives.",
					["name"] = "rewards.quantity",
					["type"] = "number",
				},
				{
					["meaning"] = "The item.",
					["name"] = "rewards.link",
					["type"] = "link",
				},
				{
					["meaning"] = "The kind of the linked entity, such as class.",
					["name"] = "rewards.link.kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The linked entity.",
					["name"] = "rewards.link.stablekey",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The page of the linked entity.",
					["name"] = "rewards.link.page",
					["type"] = "text",
				},
				{
					["meaning"] = "The text that the link shows.",
					["name"] = "rewards.link.text",
					["type"] = "text",
				},
				{
					["meaning"] = "The icon file that the link shows.",
					["name"] = "rewards.link.image",
					["type"] = "text",
				},
				{
					["meaning"] = "The stats at each quality.",
					["name"] = "stats",
					["type"] = "list of item stats",
				},
				{
					["meaning"] = "The quality these stats belong to, such as Standard or Blessed.",
					["name"] = "stats.quality",
					["type"] = "text",
				},
				{
					["meaning"] = "Weapon damage.",
					["name"] = "stats.weaponDamage",
					["type"] = "number",
				},
				{
					["meaning"] = "Armor class.",
					["name"] = "stats.ac",
					["type"] = "number",
				},
				{
					["meaning"] = "Health points.",
					["name"] = "stats.hp",
					["type"] = "number",
				},
				{
					["meaning"] = "Mana.",
					["name"] = "stats.mana",
					["type"] = "number",
				},
				{
					["meaning"] = "Strength.",
					["name"] = "stats.str",
					["type"] = "number",
				},
				{
					["meaning"] = "Endurance.",
					["name"] = "stats.end",
					["type"] = "number",
				},
				{
					["meaning"] = "Dexterity.",
					["name"] = "stats.dex",
					["type"] = "number",
				},
				{
					["meaning"] = "Agility.",
					["name"] = "stats.agi",
					["type"] = "number",
				},
				{
					["meaning"] = "Intelligence.",
					["name"] = "stats.int",
					["type"] = "number",
				},
				{
					["meaning"] = "Wisdom.",
					["name"] = "stats.wis",
					["type"] = "number",
				},
				{
					["meaning"] = "Charisma.",
					["name"] = "stats.cha",
					["type"] = "number",
				},
				{
					["meaning"] = "Resonance.",
					["name"] = "stats.res",
					["type"] = "number",
				},
				{
					["meaning"] = "Magic resistance.",
					["name"] = "stats.mr",
					["type"] = "number",
				},
				{
					["meaning"] = "Elemental resistance.",
					["name"] = "stats.er",
					["type"] = "number",
				},
				{
					["meaning"] = "Poison resistance.",
					["name"] = "stats.pr",
					["type"] = "number",
				},
				{
					["meaning"] = "Void resistance.",
					["name"] = "stats.vr",
					["type"] = "number",
				},
				{
					["meaning"] = "Strength proficiency.",
					["name"] = "stats.strScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Endurance proficiency.",
					["name"] = "stats.endScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Dexterity proficiency.",
					["name"] = "stats.dexScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Agility proficiency.",
					["name"] = "stats.agiScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Intelligence proficiency.",
					["name"] = "stats.intScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Wisdom proficiency.",
					["name"] = "stats.wisScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Charisma proficiency.",
					["name"] = "stats.chaScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Resist proficiency.",
					["name"] = "stats.resistScaling",
					["type"] = "number",
				},
				{
					["meaning"] = "Mitigation proficiency.",
					["name"] = "stats.mitigationScaling",
					["type"] = "number",
				},
			},
			["key"] = "item",
			["shared"] = {
				{
					["fields"] = {},
					["key"] = "stable key",
					["meaning"] = "The names of the keys in this part that have no page.",
					["name"] = "names",
					["type"] = "text",
				},
			},
			["title"] = "ItemsV2",
			["version"] = 3,
		},
		{
			["description"] = "How each item is gained and used, and its disposition.",
			["fields"] = {
				{
					["meaning"] = "How the item is gained.",
					["name"] = "sources",
					["type"] = "list of source",
				},
				{
					["meaning"] = "The identity of the source.",
					["name"] = "sources.source_key",
					["type"] = "text",
				},
				{
					["meaning"] = "How the item is gained, such as drop or vendor.",
					["name"] = "sources.kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The entity or mechanism that gives the item.",
					["name"] = "sources.source_stable_key",
					["type"] = "identity",
				},
				{
					["meaning"] = "The group of copies that the giver belongs to.",
					["name"] = "sources.source_group_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The copy of the giver.",
					["name"] = "sources.source_copy_stable_key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The variant of the source.",
					["name"] = "sources.variant_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The mechanism, whose parameters the part holds.",
					["name"] = "sources.mechanic",
					["type"] = "text",
				},
				{
					["meaning"] = "How the chance is given.",
					["name"] = "sources.probability_kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The lowest chance.",
					["name"] = "sources.probability_min",
					["type"] = "number",
				},
				{
					["meaning"] = "The highest chance.",
					["name"] = "sources.probability_max",
					["type"] = "number",
				},
				{
					["meaning"] = "What the chance is per, such as per kill.",
					["name"] = "sources.probability_basis",
					["type"] = "text",
				},
				{
					["meaning"] = "How the quantity is given.",
					["name"] = "sources.quantity_kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The lowest quantity.",
					["name"] = "sources.quantity_min",
					["type"] = "number",
				},
				{
					["meaning"] = "The highest quantity.",
					["name"] = "sources.quantity_max",
					["type"] = "number",
				},
				{
					["meaning"] = "The expected quantity.",
					["name"] = "sources.expected_quantity",
					["type"] = "number",
				},
				{
					["default"] = false,
					["meaning"] = "Whether the source always gives the item.",
					["name"] = "sources.guaranteed",
					["type"] = "boolean",
				},
				{
					["meaning"] = "The places of the source in the Places dataset.",
					["name"] = "sources.place_set_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The id of the source's conditions in the part's conditions.",
					["name"] = "sources.conditions",
					["type"] = "text",
				},
				{
					["meaning"] = "What the item is used for.",
					["name"] = "usages",
					["type"] = "list of use",
				},
				{
					["meaning"] = "The identity of the use.",
					["name"] = "usages.use_key",
					["type"] = "text",
				},
				{
					["meaning"] = "How the item is used, such as quest_requirement.",
					["name"] = "usages.kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The entity that the item is used for.",
					["name"] = "usages.target_stable_key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The variant of the use.",
					["name"] = "usages.variant_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The recipe slot of a material.",
					["name"] = "usages.material_slot",
					["type"] = "number",
				},
				{
					["meaning"] = "How the quantity is given.",
					["name"] = "usages.quantity_kind",
					["type"] = "text",
				},
				{
					["meaning"] = "The lowest quantity.",
					["name"] = "usages.quantity_min",
					["type"] = "number",
				},
				{
					["meaning"] = "The highest quantity.",
					["name"] = "usages.quantity_max",
					["type"] = "number",
				},
				{
					["meaning"] = "The mechanism, whose parameters the part holds.",
					["name"] = "usages.mechanic",
					["type"] = "text",
				},
				{
					["meaning"] = "The source key of what the use yields.",
					["name"] = "usages.outcome_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The places of the use in the Places dataset.",
					["name"] = "usages.place_set_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The id of the use's conditions in the part's conditions.",
					["name"] = "usages.conditions",
					["type"] = "text",
				},
				{
					["meaning"] = "The item's disposition.",
					["name"] = "status",
					["type"] = "status",
				},
				{
					["meaning"] = "Whether the item is current, removed, unobtainable or unused.",
					["name"] = "status.disposition",
					["type"] = "text",
				},
				{
					["meaning"] = "Why.",
					["name"] = "status.reason",
					["type"] = "text",
				},
				{
					["meaning"] = "The pages that show the item.",
					["name"] = "status.current_pages",
					["type"] = "list of text",
				},
				{
					["meaning"] = "The pages that showed it before.",
					["name"] = "status.former_pages",
					["type"] = "list of text",
				},
			},
			["key"] = "item",
			["shared"] = {
				{
					["fields"] = {
						{
							["meaning"] = "The gate.",
							["name"] = "gate_key",
							["type"] = "text",
						},
						{
							["default"] = "availability",
							["meaning"] = "When the gate applies: availability or another phase.",
							["name"] = "phase",
							["type"] = "text",
						},
						{
							["meaning"] = "The alternatives, one of which must hold. Each lists its conditions.",
							["name"] = "alternatives",
							["type"] = "list of list of condition",
						},
						{
							["meaning"] = "What the condition tests, such as quest_completed.",
							["name"] = "alternatives.predicate",
							["type"] = "text",
						},
						{
							["meaning"] = "The entity or game state that the condition names.",
							["name"] = "alternatives.reference_stable_key",
							["type"] = "identity",
						},
						{
							["meaning"] = "The slot of the entity that the condition names.",
							["name"] = "alternatives.reference_slot",
							["type"] = "text",
						},
						{
							["meaning"] = "Who must meet the condition.",
							["name"] = "alternatives.actor",
							["type"] = "text",
						},
						{
							["meaning"] = "The value that the condition compares with.",
							["name"] = "alternatives.value",
							["type"] = "text",
						},
						{
							["meaning"] = "The lowest value that meets the condition.",
							["name"] = "alternatives.minimum",
							["type"] = "number",
						},
						{
							["meaning"] = "The highest value that meets the condition.",
							["name"] = "alternatives.maximum",
							["type"] = "number",
						},
						{
							["default"] = true,
							["meaning"] = "Whether the minimum itself meets the condition.",
							["name"] = "alternatives.minimum_inclusive",
							["type"] = "boolean",
						},
						{
							["default"] = true,
							["meaning"] = "Whether the maximum itself meets the condition.",
							["name"] = "alternatives.maximum_inclusive",
							["type"] = "boolean",
						},
					},
					["key"] = "the id in the conditions field of a source or use",
					["meaning"] = "The gates of each set of conditions.",
					["name"] = "conditions",
					["type"] = "list of gate",
				},
				{
					["fields"] = {
						{
							["meaning"] = "The gate that the parameter belongs to.",
							["name"] = "gate_key",
							["type"] = "text",
						},
						{
							["meaning"] = "What the parameter sets.",
							["name"] = "predicate",
							["type"] = "text",
						},
						{
							["meaning"] = "Its value.",
							["name"] = "value",
							["type"] = "text",
						},
						{
							["meaning"] = "Its lowest value.",
							["name"] = "minimum",
							["type"] = "number",
						},
						{
							["meaning"] = "Its highest value.",
							["name"] = "maximum",
							["type"] = "number",
						},
						{
							["meaning"] = "When it applies.",
							["name"] = "phase",
							["type"] = "text",
						},
					},
					["key"] = "the mechanic of a source or use",
					["meaning"] = "The parameters that every fact of a mechanism shares.",
					["name"] = "mechanism_parameters",
					["type"] = "list of mechanism parameter",
				},
				{
					["fields"] = {},
					["key"] = "stable key",
					["meaning"] = "The names of the keys in this part that have no page.",
					["name"] = "names",
					["type"] = "text",
				},
			},
			["title"] = "ItemProvenanceV2",
			["version"] = 3,
		},
		{
			["description"] = "Where the sources and uses of the item datasets happen, one row per zone.",
			["fields"] = {
				{
					["meaning"] = "One row per zone.",
					["name"] = "zones",
					["type"] = "list of place zone",
				},
				{
					["meaning"] = "How the places relate to the fact, such as spawn.",
					["name"] = "zones.relation",
					["type"] = "text",
				},
				{
					["meaning"] = "The scene.",
					["name"] = "zones.scene",
					["type"] = "text",
				},
				{
					["meaning"] = "The zone.",
					["name"] = "zones.zone_stable_key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The lowest player level for these places.",
					["name"] = "zones.player_level_min",
					["type"] = "number",
				},
				{
					["meaning"] = "The highest player level for these places.",
					["name"] = "zones.player_level_max",
					["type"] = "number",
				},
				{
					["meaning"] = "The copy that stands at these places.",
					["name"] = "zones.source_copy_stable_key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "How many places the row stands for.",
					["name"] = "zones.place_count",
					["type"] = "number",
				},
				{
					["meaning"] = "The map marker of a single place.",
					["name"] = "zones.marker_stable_key",
					["type"] = "text",
				},
				{
					["meaning"] = "The conditions of these places.",
					["name"] = "zones.conditions",
					["type"] = "list of gate",
				},
				{
					["meaning"] = "The gate.",
					["name"] = "zones.conditions.gate_key",
					["type"] = "text",
				},
				{
					["default"] = "availability",
					["meaning"] = "When the gate applies: availability or another phase.",
					["name"] = "zones.conditions.phase",
					["type"] = "text",
				},
				{
					["meaning"] = "The alternatives, one of which must hold. Each lists its conditions.",
					["name"] = "zones.conditions.alternatives",
					["type"] = "list of list of condition",
				},
				{
					["meaning"] = "What the condition tests, such as quest_completed.",
					["name"] = "zones.conditions.alternatives.predicate",
					["type"] = "text",
				},
				{
					["meaning"] = "The entity or game state that the condition names.",
					["name"] = "zones.conditions.alternatives.reference_stable_key",
					["type"] = "identity",
				},
				{
					["meaning"] = "The slot of the entity that the condition names.",
					["name"] = "zones.conditions.alternatives.reference_slot",
					["type"] = "text",
				},
				{
					["meaning"] = "Who must meet the condition.",
					["name"] = "zones.conditions.alternatives.actor",
					["type"] = "text",
				},
				{
					["meaning"] = "The value that the condition compares with.",
					["name"] = "zones.conditions.alternatives.value",
					["type"] = "text",
				},
				{
					["meaning"] = "The lowest value that meets the condition.",
					["name"] = "zones.conditions.alternatives.minimum",
					["type"] = "number",
				},
				{
					["meaning"] = "The highest value that meets the condition.",
					["name"] = "zones.conditions.alternatives.maximum",
					["type"] = "number",
				},
				{
					["default"] = true,
					["meaning"] = "Whether the minimum itself meets the condition.",
					["name"] = "zones.conditions.alternatives.minimum_inclusive",
					["type"] = "boolean",
				},
				{
					["default"] = true,
					["meaning"] = "Whether the maximum itself meets the condition.",
					["name"] = "zones.conditions.alternatives.maximum_inclusive",
					["type"] = "boolean",
				},
			},
			["key"] = "place set",
			["shared"] = {
				{
					["fields"] = {},
					["key"] = "stable key",
					["meaning"] = "The names of the keys in this part that have no page.",
					["name"] = "names",
					["type"] = "text",
				},
			},
			["title"] = "Places",
			["version"] = 1,
		},
		{
			["description"] = "What each quest and locked area needs and opens, in playthrough order.",
			["fields"] = {
				{
					["meaning"] = "What every way of this step needs.",
					["name"] = "requires",
					["type"] = "list of prerequisite",
				},
				{
					["meaning"] = "The quest or locked area.",
					["name"] = "requires.key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "Why the step needs it.",
					["name"] = "requires.reasons",
					["type"] = "list of reason",
				},
				{
					["meaning"] = "How the step needs the key, such as requires_item.",
					["name"] = "requires.reasons.relation",
					["type"] = "text",
				},
				{
					["meaning"] = "The item, barrier, character or other node that the step needs.",
					["name"] = "requires.reasons.key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "Alternatives, one of which is enough.",
					["name"] = "oneOf",
					["type"] = "list of list of prerequisite",
				},
				{
					["meaning"] = "The quest or locked area.",
					["name"] = "oneOf.key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "Why the step needs it.",
					["name"] = "oneOf.reasons",
					["type"] = "list of reason",
				},
				{
					["meaning"] = "How the step needs the key, such as requires_item.",
					["name"] = "oneOf.reasons.relation",
					["type"] = "text",
				},
				{
					["meaning"] = "The item, barrier, character or other node that the step needs.",
					["name"] = "oneOf.reasons.key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The steps that need this one.",
					["name"] = "opens",
					["type"] = "list of opened step",
				},
				{
					["meaning"] = "The quest or locked area that this one opens.",
					["name"] = "opens.key",
					["type"] = "stable key",
				},
				{
					["default"] = false,
					["meaning"] = "Whether this one is one of several alternatives for it.",
					["name"] = "opens.choice",
					["type"] = "boolean",
				},
				{
					["meaning"] = "Why it needs this one.",
					["name"] = "opens.reasons",
					["type"] = "list of reason",
				},
				{
					["meaning"] = "How the step needs the key, such as requires_item.",
					["name"] = "opens.reasons.relation",
					["type"] = "text",
				},
				{
					["meaning"] = "The item, barrier, character or other node that the step needs.",
					["name"] = "opens.reasons.key",
					["type"] = "stable key",
				},
				{
					["meaning"] = "The quests that this quest requires, the quest, and the line of quests after it.",
					["name"] = "chain",
					["type"] = "list of stable key",
				},
				{
					["default"] = false,
					["meaning"] = "Whether the game gives no way to complete the quest or enter the area.",
					["name"] = "unreachable",
					["type"] = "boolean",
				},
			},
			["key"] = "quest or locked area",
			["shared"] = {
				{
					["fields"] = {},
					["key"] = "stable key",
					["meaning"] = "The names of the keys in this part that have no page.",
					["name"] = "names",
					["type"] = "text",
				},
			},
			["title"] = "Prerequisites",
			["version"] = 1,
		},
	},
}
