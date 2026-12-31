-- How the wiki words a requirement, so that it reads the same on every kind of page.
-- A condition is one atom of a gate in the declared format of Module:Erenshor/Data/Schema.
-- A reason is what connects a quest or locked area to a step that it requires.

local Format = require("Module:Erenshor/Format")
local GameData = require("Module:Erenshor/GameData")
local Link = require("Module:Erenshor/Link")

local p = {}

local PREDICATES = {
	quest_done = "Requires",
	quest_not_done = "Only before",
	item_held = "Requires",
	key_held = "Requires",
	room_furnished = "Requires the",
	encounter_won = "Requires defeating",
	spoken_word = "Say",
	never = "Never",
	time_of_day = "Time",
	actor_level = "Requires level",
	actor_class = "Class",
	item_not_owned = "Only if you don't have",
}

-- What a reason says by the relation of its need. %s is the item, barrier or character of the need.
-- An empty reason says nothing, because the page shows the fact elsewhere: a quest that starts
-- another is in the Start row. The Python list REASON_RELATIONS names the same relations, and a
-- test compares the two.
local REASONS = {
	["required item"] = "for %s",
	["held"] = "for %s",
	["key"] = "for %s",
	["planning slot"] = "for %s",
	["read"] = "for %s",
	["barrier"] = "to pass %s",
	["turn in to"] = "to reach %s",
	["talk to"] = "to reach %s",
	["defeat"] = "to reach %s",
	["hear"] = "to reach %s",
	["enter"] = "to reach %s",
	["zone line"] = "to reach %s",
	["standing"] = "for a %s",
	["quest done"] = "after %s",
	["quest active"] = "during %s",
	["after"] = "after %s",
	["event"] = "for an event in %s",
	["started"] = "",
}
local REASON_ORDER = {
	"for %s",
	"to pass %s",
	"to reach %s",
	"for a %s",
	"for an event in %s",
	"after %s",
	"during %s",
}

-- How a quest uses an item it needs, by the relation of the need. %s is the node that needs the item,
-- such as the spell that a ring casts. The Python list ITEM_USE_RELATIONS names the same relations,
-- and a test compares the two. "read" is the game's CompleteOnRead and AssignQuestOnRead, which act
-- when the item window opens (ItemIcon.cs), so the wording says "inspect", and whether it starts or
-- finishes the quest.
local ITEM_USES = {
	["required item"] = "Turned in",
	["read"] = "",
	["held"] = "Carried for %s",
	["equipped"] = "Worn for %s",
	["key"] = "Opens %s",
	["material"] = "Material for %s",
	["mold"] = "Mold for %s",
	["summoned with"] = "Summons %s",
	["casts"] = "Casts %s",
	["release"] = "Frees %s",
	["created by"] = "Creates %s",
	["room furnished"] = "Placed in the Reliquary for %s",
	["planning slot"] = "Placed in the planning table for %s",
	["contained in"] = "Opened for %s",
	["converted from"] = "Turns into %s",
	["teaches"] = "Teaches %s",
}

local function words(v)
	return tostring(v or ""):gsub("_", " ")
end

local function escape(v)
	return Format.escape(tostring(v or "")):gsub('"', "&quot;")
end

local function number(v)
	return string.format("%.12g", v)
end

-- The link to the page of an item, ability, character, quest, zone, class or faction, or its plain
-- name when it has no page. Other kinds give "", and the caller says what stands in their place.
function p.identity(key)
	if key == nil or key == "" then
		return ""
	end
	local prefix = tostring(key):match("^([^:]+):")
	local kind = ({ spell = "ability", skill = "ability", stance = "ability" })[prefix] or prefix
	if
		kind == "item"
		or kind == "ability"
		or kind == "character"
		or kind == "quest"
		or kind == "zone"
		or kind == "class"
		or kind == "faction"
	then
		local name = GameData.name(key)
		if name ~= nil then
			return Format.escape(name)
		end
		return Link.render({ kind = kind, stablekey = key })
	end
	return ""
end

-- The plain name of a key, for a reason. A reason is an aside that names things without links,
-- because the rows around it link them. A barrier or another node without a page has only a name.
local function nameOf(key)
	local name = GameData.name(key)
	if name == nil then
		local prefix = tostring(key):match("^([^:]+):")
		local kind = ({ spell = "ability", skill = "ability", stance = "ability" })[prefix]
			or prefix
		name = Link.resolve(kind, { stablekey = key }).text
	end
	name = name or error("No name for " .. tostring(key), 3)
	if tostring(key):find("^faction_standing:") then
		-- "Positive standing with Aquilimar" stands inside a sentence here.
		name = name:sub(1, 1):lower() .. name:sub(2)
	end
	return Format.escape(name)
end

-- A condition's bounds in words, or "" for a condition without bounds.
function p.range(condition)
	local minimum, maximum = condition.minimum, condition.maximum
	if minimum == nil and maximum == nil then
		return ""
	end
	local closed = condition.minimum_inclusive ~= false and condition.maximum_inclusive ~= false
	if minimum ~= nil and maximum ~= nil and closed then
		return minimum == maximum and number(minimum)
			or (number(minimum) .. "–" .. number(maximum))
	end
	local parts = {}
	if minimum ~= nil then
		parts[#parts + 1] = condition.minimum_inclusive == false and ("above " .. number(minimum))
			or (number(minimum) .. " or higher")
	end
	if maximum ~= nil then
		parts[#parts + 1] = condition.maximum_inclusive == false and ("below " .. number(maximum))
			or (number(maximum) .. " or lower")
	end
	return table.concat(parts, " and ")
end

local function accountText(condition, phase)
	if
		condition.actor ~= "account"
		or condition.reference_stable_key ~= "account_state:reliquary_claimed"
		or (condition.value ~= "true" and condition.value ~= "false")
		or phase ~= "availability"
	then
		error("Unsupported account condition", 3)
	end
	return condition.value == "true" and "Requires a claimed Reliquary"
		or "Only before claiming your Reliquary"
end

-- The words of a condition around a name that the caller has rendered, for a module whose data
-- does not hold its conditions as gates.
function p.phrase(predicate, name)
	local text = PREDICATES[predicate]
	if text == nil then
		error("Unsupported condition: " .. tostring(predicate), 2)
	end
	return text .. " " .. name
end

-- The wording of a condition that any kind of page can have, or nil for a predicate that only
-- one kind of page has, which that page's module words. `phase` is the phase of the condition's gate.
function p.condition(condition, phase)
	local predicate = condition.predicate
	if predicate == "account_state" then
		return accountText(condition, phase)
	end
	local text = PREDICATES[predicate]
	if text == nil then
		return nil
	end
	local reference = p.identity(condition.reference_stable_key)
	if condition.reference_stable_key and predicate ~= "spoken_word" then
		text = text .. " " .. reference
	end
	if
		predicate == "room_furnished"
		and condition.reference_slot
		and condition.reference_slot ~= ""
	then
		text = text .. " in room " .. escape(condition.reference_slot)
	end
	if predicate == "actor_level" then
		text = (
			({
				player = "Requires",
				sim = "Requires simulated player",
				sim_player = "Requires simulated player",
				enemy = "Requires enemy",
			})[condition.actor] or escape(words(condition.actor))
		) .. " level"
	elseif predicate == "actor_class" then
		if
			not ({ player = true, sim = true, sim_player = true, enemy = true })[condition.actor]
		then
			error("Unsupported class actor: " .. tostring(condition.actor), 2)
		end
		text = condition.actor == "player" and ("Requires the " .. reference .. " class")
			or ("Requires a simulated player of class " .. reference)
	elseif condition.actor then
		text = text .. " for " .. escape(words(condition.actor))
	end
	if predicate == "room_furnished" and condition.value then
		text = text .. ": " .. escape(condition.value)
	elseif predicate == "spoken_word" then
		text = 'Say "' .. escape(condition.value) .. '" at the wall'
	elseif condition.value then
		if predicate ~= "time_of_day" then
			error("Unsupported condition value: " .. tostring(predicate), 2)
		end
		text = condition.value == "day" and "Only during the day (6 AM to 10 PM)"
			or condition.value == "night" and "Only at night (10 PM to 6 AM)"
			or error("Unsupported time of day", 2)
	end
	local range = p.range(condition)
	if range ~= "" then
		text = text .. " " .. range
	end
	if predicate == "room_furnished" and not condition.reference_slot then
		text = text .. " in its room"
	elseif
		(predicate == "item_held" or predicate == "key_held")
		and condition.minimum
		and condition.minimum > 1
	then
		text = PREDICATES[predicate] .. " " .. reference .. " ×" .. number(condition.minimum)
	end
	return text
end

-- How a quest uses an item, from the needs of that quest: "Casts [[Invoke Storm]]", or
-- "Worn for A, B and C" when one kind of use names several nodes. Each need is { relation, key },
-- where the key is the node that needs the item. Copies of one character share a name, and the
-- reader needs it once. A need of the quest itself names no node, such as "Carried", and inspecting
-- the item starts or finishes the quest.
function p.itemUses(quest, needs)
	local order, groups, seen = {}, {}, {}
	for _, need in ipairs(needs or {}) do
		local pattern = ITEM_USES[need.relation]
		if pattern == nil then
			error("Unsupported item use: " .. tostring(need.relation), 2)
		end
		local name
		if need.key == quest and pattern:find(" for %%s$") then
			pattern = pattern:gsub(" for %%s$", "")
		elseif need.relation == "read" then
			pattern = tostring(need.key):find("^quest_start:") and "Inspect it to start the quest"
				or "Inspect it to finish the quest"
		else
			-- An item that a quest needs to get another item is not carried for a place or a person.
			if need.relation == "held" and tostring(need.key):find("^item:") then
				pattern = "Needed to get %s"
			end
			local identity = p.identity(need.key)
			name =
				{ text = identity ~= "" and identity or nameOf(need.key), label = nameOf(need.key) }
		end
		if groups[pattern] == nil then
			order[#order + 1] = pattern
			groups[pattern] = {}
		end
		if name ~= nil and not seen[pattern .. "\n" .. name.label] then
			seen[pattern .. "\n" .. name.label] = true
			table.insert(groups[pattern], name.text)
		end
	end
	local parts = {}
	for _, pattern in ipairs(order) do
		local names = groups[pattern]
		-- A function replacement keeps a % of a name out of the pattern's own escapes.
		parts[#parts + 1] = pattern:gsub("%%s", function()
			return mw.text.listToText(names)
		end)
	end
	return table.concat(parts, ", ")
end

-- Why a step requires another one, from the reasons of that prerequisite: "for A and B, to reach C".
-- `prerequisiteKey` is the required step, which a reason does not name again. The start of the
-- quest is no reason either, because the Start row says how the quest starts.
function p.reasons(reasons, prerequisiteKey)
	local groups, seen = {}, {}
	for _, reason in ipairs(reasons or {}) do
		local pattern = REASONS[reason.relation]
		if pattern == nil then
			error("Unsupported reason: " .. tostring(reason.relation), 2)
		end
		if
			pattern ~= ""
			and reason.key ~= prerequisiteKey
			and not tostring(reason.key):find("^quest_start:")
		then
			-- Copies of one character share a name, and the reader needs it once.
			local name = nameOf(reason.key)
			if not seen[pattern .. name] then
				seen[pattern .. name] = true
				groups[pattern] = groups[pattern] or {}
				table.insert(groups[pattern], name)
			end
		end
	end
	local parts = {}
	for _, pattern in ipairs(REASON_ORDER) do
		local names = groups[pattern]
		if names then
			-- Names with a comma of their own are told apart by semicolons.
			local commas = table.concat(names):find(",", 1, true) ~= nil
			local listed = mw.text.listToText(
				names,
				commas and "; " or ", ",
				commas and #names > 2 and "; " or " and "
			)
			-- A function replacement keeps a % of a name out of the pattern's own escapes.
			parts[#parts + 1] = pattern:gsub("%%s", function()
				return listed
			end)
		end
	end
	return table.concat(parts, ", ")
end

return p
