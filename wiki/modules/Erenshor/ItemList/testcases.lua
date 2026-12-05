local ItemList = require("Module:Erenshor/ItemList")
local Table = require("Module:Erenshor/Table")

local p = {}

local function contains(text, expected, label)
	if not mw.text.unstrip(text):find(expected, 1, true) then
		error(label .. ": expected " .. expected .. " in " .. text, 2)
	end
end

local function lacks(text, unexpected, label)
	if mw.text.unstrip(text):find(unexpected, 1, true) then
		error(label .. ": did not expect " .. unexpected .. " in " .. text, 2)
	end
end

local function equal(actual, expected, label)
	if actual ~= expected then
		error(label .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

function p.run()
	local weapons = ItemList.rows("weapons")
	equal(#weapons, 3, "the weapon list reads every slot group")
	equal(weapons[1].item, "item:ember_longsword", "one-handed Primary sorts first")
	equal(weapons[2].item, "item:weap - 39 - reaver's steel", "two-handed Primary sorts after it")
	equal(weapons[3].item, "item:secondary - 24 - sivakayan shield", "the shield is a weapon")
	equal(ItemList.slotLabel(weapons[2]), "Primary - 2-Handed", "a two-handed slot")
	equal(ItemList.typeLabel(weapons[3]), "Shield", "a shield without damage")
	equal(#ItemList.rows("armor"), 2, "the armor list holds no shield")

	local all = ItemList.render({ "weapons" })
	contains(all, "| Harmony\n", "weapons have a Harmony column")
	contains(all, "| Dissonance\n", "weapons have a Dissonance column")
	contains(all, '| data-sort-value="1.5" data-order="1.5" | 1.5', "a harmony value")
	contains(all, "20% on attack", "a weapon proc with its chance")
	contains(all, "Worn: ", "a worn effect")
	contains(all, "On click: Fixture Fishing", "an ability without a page shows its name")
	lacks(all, "Unresolved", "every link resolves")

	local armor = ItemList.render({ "armor" })
	lacks(armor, "Harmony", "armor has no Harmony column")
	contains(armor, "10% on cast", "a bracer proc fires on cast")

	local paladin = ItemList.render({ "weapons", class = "paladin" })
	contains(paladin, "Ember Longsword", "a Paladin weapon")
	lacks(paladin, "Reaver's Steel", "a Reaver-only weapon")

	local level = ItemList.render({ "weapons", level = "20-40" })
	lacks(level, "Ember Longsword", "a level range drops lower items")
	contains(level, "Sivakayan Shield", "a level range keeps items inside it")

	contains(
		ItemList.render({ "weapons", class = "Bart" }),
		"No class is called Bart.",
		"an unknown class"
	)
	contains(
		ItemList.render({ "weapons", slot = "Chest" }),
		"No slot is called Chest.",
		"a slot that the list does not have"
	)
	contains(
		ItemList.render({ "shoes" }),
		"[[Category:" .. Table.FILTER_CATEGORY .. "]]",
		"an unknown list"
	)

	local auras = ItemList.render({ "auras" })
	contains(auras, "Hitpoints", "an aura shows its spell's stats")
	contains(auras, "Intelligence", "an aura shows every stat modifier")
	contains(auras, "25% chance to proc", "an aura shows the proc its spell adds")

	contains(ItemList.render({ "consumables" }), "! Effect", "consumables show their click effect")
	local masks = ItemList.render({ "cosmetics", effect = "mask" })
	contains(
		masks,
		'data-erenshor-key="item:different-image-a"',
		"a cosmetic filter by effect keeps masks"
	)
	lacks(masks, "! Effect", "a filter by effect leaves out the Effect column")
	local molds = mw.text.unstrip(ItemList.render({ "molds" }))
	contains(molds, "2x ", "a mold adds up the slots that take the same material")
	local _, ores = molds:gsub('data%-erenshor%-key="item:ore %- bronze ore"', "")
	equal(ores, 1, "a material in two slots is one line")

	local blueprints = ItemList.render({ "blueprints" })
	contains(
		blueprints,
		'data-erenshor-key="item:gen - candlekeeper note"',
		"a blueprint is an item that a furniture quest requires"
	)
	contains(
		blueprints,
		'data-erenshor-key="item:furniture - stone training"',
		"a blueprint names the furniture its quest gives"
	)
	contains(
		ItemList.render({ "quest items" }),
		'data-erenshor-key="item:gen - candlekeeper note"',
		"a quest requirement is a quest item"
	)
	local questItems = ItemList.render({ "quest items" })
	contains(questItems, ": Turned in", "a quest requirement says the item is turned in")
	contains(questItems, ": Casts ", "an item a quest needs for its effect says how")
	contains(
		questItems,
		'data-erenshor-key="item:healing_draught"',
		"an item that a quest needs without a hand-in is a quest item"
	)
	contains(
		ItemList.render({ "auras", slot = "Head" }),
		"No row of this list is called slot",
		"auras have no slot filter"
	)

	return "PASS Erenshor ItemList testcases"
end

return p
