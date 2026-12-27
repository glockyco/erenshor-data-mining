-- Lists of items, such as all weapons or all auras, from the generated ItemLists dataset.
-- {{Item list|weapons}} draws every weapon. Each list declares the filters that narrow it.

local AbilityCommon = require("Module:Erenshor/Ability/Common")
local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local GameData = require("Module:Erenshor/GameData")
local ItemDetails = require("Module:Erenshor/ItemData/Details")
local Link = require("Module:Erenshor/Link")
local Requirement = require("Module:Erenshor/Requirement")
local Table = require("Module:Erenshor/Table")

local p = {}

local MISSING = "Pages with missing Erenshor item list data"

local STAT_COLUMNS = {
	{ key = "hp", header = "HP" },
	{ key = "mana", header = "Mana" },
	{ key = "ac", header = "AC" },
	{ key = "str", header = "Str" },
	{ key = "end", header = "End" },
	{ key = "dex", header = "Dex" },
	{ key = "agi", header = "Agi" },
	{ key = "int", header = "Int" },
	{ key = "wis", header = "Wis" },
	{ key = "cha", header = "Cha" },
	{ key = "res", header = "Res" },
	{ key = "mr", header = "MR" },
	{ key = "pr", header = "PR" },
	{ key = "er", header = "ER" },
	{ key = "vr", header = "VR" },
}

local WEAPON_TYPES = {
	TwoHandBow = "Bow",
	OneHandDagger = "1H Dagger",
	OneHandMelee = "1H Melee",
	TwoHandMelee = "2H Melee",
	TwoHandStaff = "2H Staff",
}

local TWO_HANDED = { TwoHandMelee = true, TwoHandStaff = true }

local TRIGGERS = { Attack = "on attack", Bash = "on bash", Cast = "on cast" }

local function number(value)
	if value == nil or value == 0 then
		return nil
	end
	return value
end

-- The slot as players read it, such as "Primary or Secondary - 2-Handed".
function p.slotLabel(row)
	local slot = row.slot == "PrimaryOrSecondary" and "Primary or Secondary" or (row.slot or "")
	if TWO_HANDED[row.weaponType] then
		slot = slot .. " - 2-Handed"
	end
	return slot
end

-- The weapon type, such as "1H Melee", or "Shield" for a shield without weapon damage.
function p.typeLabel(row)
	if row.shield and (row.damage or 0) == 0 then
		return "Shield"
	end
	if row.wand then
		return "Wand"
	end
	if row.bow then
		return "Bow"
	end
	return WEAPON_TYPES[row.weaponType] or ""
end

-- An ability links its page. One without a page, such as the Fishing skill, shows the name that the list's
-- part gives it.
local function ability(effect)
	local key = effect.skillKey or effect.spellKey
	local name = GameData.name(key)
	if name ~= nil then
		return mw.text.nowiki(name)
	end
	return Link.render({ kind = "ability", stablekey = key })
end

-- One line per effect: a proc with its chance and trigger, a worn effect, an aura or a click effect.
function p.effects(row)
	local lines = {}
	for _, effect in ipairs(row.effects or {}) do
		local trigger = TRIGGERS[effect.trigger]
		if trigger and effect.chance then
			lines[#lines + 1] = ability(effect)
				.. ", "
				.. Format.number(effect.chance)
				.. "% "
				.. trigger
		elseif effect.trigger == "Worn" then
			lines[#lines + 1] = "Worn: " .. ability(effect)
		elseif effect.trigger == "Aura" then
			lines[#lines + 1] = "Aura: " .. ability(effect)
		elseif effect.trigger == "Click" then
			lines[#lines + 1] = "On click: " .. ability(effect)
		end
	end
	return table.concat(lines, "<br>")
end

local function classes(row)
	local links = {}
	for _, key in ipairs(row.classes or {}) do
		links[#links + 1] = Link.render({ kind = "class", stablekey = key })
	end
	return table.concat(links, ", ")
end

local function stat(key)
	return function(row)
		return number(row.stats and row.stats[key])
	end
end

local function statColumns()
	local columns = {}
	for _, column in ipairs(STAT_COLUMNS) do
		columns[#columns + 1] = { header = column.header, numeric = true, value = stat(column.key) }
	end
	return columns
end

local function append(target, items)
	for _, item in ipairs(items) do
		target[#target + 1] = item
	end
	return target
end

local function nameColumn(header)
	return {
		header = header,
		format = function(row)
			return Link.render({ kind = "item", stablekey = row.item })
		end,
	}
end
local SLOT = { header = "Slot", filter = "slot", value = p.slotLabel }
local LEVEL = {
	header = "Level",
	numeric = true,
	value = function(row)
		return row.itemLevel
	end,
}
local EFFECTS = { header = "Effects", format = p.effects }
local CLASSES = { header = "[[Classes]]", format = classes }

local COSMETIC_LABELS = { mask = "Mask", ["belt lamp"] = "Belt lamp", lens = "Lens" }

-- What a cosmetic item turns on, such as Mask.
function p.cosmeticLabel(row)
	return COSMETIC_LABELS[row.cosmeticEffect] or row.cosmeticEffect
end

local function abilityOf(effect)
	return ability(effect)
end

-- What an effect's spell does, such as "Wisdom +4", its damage or a proc it adds, from the spell data.
local function summaryOf(effect)
	local spell = effect.spellKey and AbilityCommon.spell(effect.spellKey)
	if spell == nil then
		return nil
	end
	return table.concat(AbilityCommon.effectSummary(spell), ", ")
end

-- A cell of the effects with one trigger, one line each.
local function effectsBy(trigger, render)
	return function(row)
		local lines = {}
		for _, effect in ipairs(row.effects or {}) do
			if effect.trigger == trigger then
				local text = render(effect)
				if text ~= nil and text ~= "" then
					lines[#lines + 1] = text
				end
			end
		end
		return table.concat(lines, "<br>")
	end
end

-- What goes in with a forge template that has no recipe, and what comes out, by its smithing use.
-- Smithing.Combine handles these templates by their ids. See Item quality for the quality names.
local QUALITY = "[[Item Quality|"
local function itemLink(key)
	return Link.render({ kind = "item", stablekey = key })
end
local TEMPLATE_USES = {
	quality_upgrade = {
		ingredients = function()
			return "1 "
				.. QUALITY
				.. "Blessed]] weapon, armor item or charm<br>"
				.. itemLink("item:ore - planar stone")
				.. " as fuel"
		end,
		rewards = function()
			return "The same item, " .. QUALITY .. "Ascended]]"
		end,
	},
	remove_blessing = {
		ingredients = function()
			return "1 " .. QUALITY .. "Blessed or Ascended]] weapon, armor item or charm"
		end,
		rewards = function()
			return "The same item, "
				.. QUALITY
				.. "Standard]]<br>"
				.. itemLink("item:ore - planar shard")
		end,
	},
	combine_matching = {
		ingredients = function()
			return "2 matching " .. QUALITY .. "Standard or Improved]] weapons or armor items"
		end,
		rewards = function()
			return "The same item, one " .. QUALITY .. "Improved]] tier higher, up to Improved +5"
		end,
	},
}

-- A cell of recipe entries, such as "2x Chunk of Copper Ore", as item pages show them. A template
-- without a recipe says in words what goes in and what comes out.
local function quantities(field)
	return function(row)
		local use = TEMPLATE_USES[row.smithing]
		if use ~= nil then
			return use[field]()
		end
		return ItemDetails.recipeLinks(row[field], true)
	end
end

-- What a mold makes, by the slot of its result. The molds that change an item's quality have no recipe.
function p.moldLabel(row)
	if row.smithing ~= nil then
		return "Upgrade"
	end
	local reward = row.rewards and row.rewards[1]
	local item = reward and GameData.item(reward.link.stablekey)
	if item == nil or item.slot == nil or item.slot == "General" then
		return "Other"
	end
	return item.slot == "Charm" and "Charm" or "Gear"
end

-- A cell of links to the keys of one field.
local function links(kind, field)
	return function(row)
		local out = {}
		for _, key in ipairs(row[field] or {}) do
			out[#out + 1] = Link.render({ kind = kind, stablekey = key })
		end
		return table.concat(out, "<br>")
	end
end

-- A cell of the quests that need the item and how each uses it, one quest per line, such as
-- "[[The Scent of Brashell]]: Casts [[Invoke Storm]]".
local function questNeeds(row)
	local order, byQuest = {}, {}
	for _, need in ipairs(row.needs or {}) do
		if byQuest[need.quest] == nil then
			order[#order + 1] = need.quest
			byQuest[need.quest] = {}
		end
		table.insert(byQuest[need.quest], need)
	end
	local lines = {}
	for _, quest in ipairs(order) do
		lines[#lines + 1] = Link.render({ kind = "quest", stablekey = quest })
			.. ": "
			.. Requirement.itemUses(quest, byQuest[quest])
	end
	return table.concat(lines, "<br>")
end

local LISTS = {
	weapons = {
		noun = "weapon",
		columns = append(
			append({
				nameColumn("Weapon"),
				SLOT,
				{ header = "Type", filter = "type", value = p.typeLabel },
				LEVEL,
				{
					header = "Damage",
					numeric = true,
					value = function(row)
						return number(row.damage)
					end,
				},
				{
					header = "Delay",
					numeric = true,
					value = function(row)
						return row.weaponDelay
					end,
				},
			}, statColumns()),
			{
				{
					header = "Harmony",
					numeric = true,
					value = function(row)
						return row.harmonyMod
					end,
				},
				{
					header = "Dissonance",
					numeric = true,
					value = function(row)
						return row.dissonanceMod
					end,
				},
				EFFECTS,
				CLASSES,
			}
		),
		order = function(row)
			return { p.slotLabel(row), p.typeLabel(row) }
		end,
		filters = { "class", "slot", "type", "level" },
	},
	armor = {
		noun = "armor item",
		filters = { "class", "slot", "level" },
		columns = append(
			append({ nameColumn("Armor"), SLOT, LEVEL }, statColumns()),
			{ EFFECTS, CLASSES }
		),
		order = function(row)
			return { p.slotLabel(row) }
		end,
	},
	auras = {
		noun = "aura",
		columns = {
			nameColumn("Item"),
			{ header = "Aura", format = effectsBy("Aura", abilityOf) },
			{ header = "Does", format = effectsBy("Aura", summaryOf) },
			CLASSES,
		},
		filters = { "class" },
	},
	consumables = {
		noun = "consumable",
		columns = {
			nameColumn("Item"),
			{ header = "Effect", format = effectsBy("Click", abilityOf) },
			{ header = "Does", format = effectsBy("Click", summaryOf) },
		},
		filters = { "effect" },
	},
	cosmetics = {
		noun = "cosmetic item",
		columns = {
			nameColumn("Item"),
			{ header = "Effect", filter = "effect", value = p.cosmeticLabel },
		},
		filters = { "effect" },
	},
	molds = {
		noun = "mold",
		columns = {
			nameColumn("Mold"),
			{ header = "Materials", format = quantities("ingredients") },
			{ header = "Result", format = quantities("rewards") },
		},
		filters = { "makes" },
	},
	blueprints = {
		noun = "blueprint",
		columns = {
			nameColumn("Blueprint"),
			{ header = "Quest", format = links("quest", "quests") },
			{ header = "Furniture", format = links("item", "furniture") },
		},
	},
	["quest items"] = {
		noun = "quest item",
		columns = { nameColumn("Item"), { header = "Needed for", format = questNeeds } },
	},
}

local LIST_NAMES = "weapons, armor, auras, consumables, cosmetics, molds, blueprints or quest items"

local function itemName(row)
	return Link.resolve("item", { stablekey = row.item }).text or row.item
end

local function sortKey(list, row)
	local key = {}
	for _, part in ipairs(list.order and list.order(row) or {}) do
		key[#key + 1] = mw.ustring.lower(part)
	end
	key[#key + 1] = mw.ustring.lower(itemName(row))
	key[#key + 1] = row.item
	return key
end

local function before(left, right)
	for index = 1, #left do
		if left[index] ~= right[index] then
			return left[index] < right[index]
		end
	end
	return false
end

-- The rows of a list from every group of the list, in the list's order.
function p.rows(name)
	local list = LISTS[name]
	local prefix = name .. "/"
	local rows, keys = {}, {}
	for _, key in ipairs(GameData.keys("ItemLists")) do
		if key == name or key:sub(1, #prefix) == prefix then
			for _, row in ipairs(GameData.record("ItemLists", key).rows) do
				rows[#rows + 1] = row
				keys[row] = sortKey(list, row)
			end
		end
	end
	table.sort(rows, function(left, right)
		return before(keys[left], keys[right])
	end)
	return rows
end

local function lower(value)
	return mw.ustring.lower(mw.text.trim(value))
end

-- A filter whose values are the labels that the list's rows have, matched without case.
local function labelFilter(label, rowLabels)
	return function(rows)
		local known = {}
		for _, row in ipairs(rows) do
			for _, value in ipairs(rowLabels(row)) do
				known[mw.ustring.lower(value)] = value
			end
		end
		return {
			label = label,
			known = function(value)
				return known[lower(value)]
			end,
			match = function(row, wanted)
				for _, value in ipairs(rowLabels(row)) do
					if value == wanted then
						return true
					end
				end
				return false
			end,
		}
	end
end

local function classNames(row)
	local names = {}
	for _, key in ipairs(row.classes or {}) do
		names[#names + 1] = Link.resolve("class", { stablekey = key }).text
	end
	return names
end

local FILTERS = {
	class = labelFilter("class", classNames),
	slot = labelFilter("slot", function(row)
		return { p.slotLabel(row) }
	end),
	type = labelFilter("type", function(row)
		return { p.typeLabel(row) }
	end),
	makes = labelFilter("kind of mold", function(row)
		return { p.moldLabel(row) }
	end),
	effect = labelFilter("effect", function(row)
		if row.cosmeticEffect then
			return { p.cosmeticLabel(row) }
		end
		local names = {}
		for _, effect in ipairs(row.effects or {}) do
			names[#names + 1] =
				Link.resolve("ability", { stablekey = effect.spellKey or effect.skillKey }).text
		end
		return names
	end),
}

-- A level filter takes one level, such as 30, or a range, such as 20-30.
local LEVEL_FILTER = {
	label = "level range",
	known = function(value)
		local low, high = mw.text.trim(value):match("^(%d+)%s*%-%s*(%d+)$")
		low = tonumber(low or mw.text.trim(value))
		high = tonumber(high) or low
		if low == nil or high < low then
			return nil
		end
		return { low = low, high = high }
	end,
	match = function(row, range)
		return row.itemLevel ~= nil and row.itemLevel >= range.low and row.itemLevel <= range.high
	end,
}

function p.render(args)
	args = args or {}
	local name = Args.resolve(args, 1, nil)
	local list = name and LISTS[lower(name)]
	if list == nil then
		return Table.message(
			"Unknown item list " .. tostring(name) .. ". Use " .. LIST_NAMES .. ".",
			Table.FILTER_CATEGORY
		)
	end
	name = lower(name)
	local rows = p.rows(name)
	if #rows == 0 then
		return Table.message(
			"Missing item list data: " .. name .. ". Report this at Erenshor Wiki:Game Data.",
			MISSING
		)
	end
	local filters = {}
	for _, filterName in ipairs(list.filters or {}) do
		filters[filterName] = filterName == "level" and LEVEL_FILTER or FILTERS[filterName](rows)
	end
	return Table.render({
		columns = list.columns,
		filters = filters,
		options = { 1 },
		noteTitle = function(row)
			return Link.resolve("item", { stablekey = row.item }).page
		end,
		empty = "No " .. list.noun .. " matches these filters.",
	}, rows, args)
end

function p.list(frame)
	return p.render(Args.parentArgs(frame))
end

return p
