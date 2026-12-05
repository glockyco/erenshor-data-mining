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

	return "PASS Erenshor ItemList testcases"
end

return p
