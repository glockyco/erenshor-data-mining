local Format = require("Module:Erenshor/Format")
local GameData = require("Module:Erenshor/GameData")
local Link = require("Module:Erenshor/Link")
local Quality = require("Module:Erenshor/Item/Quality")

local p = {}
local IDENTITY_ATTRIBUTES = {
	["data-erenshor-reference"] = true,
	["data-erenshor-reference-slot"] = true,
	["data-erenshor-provenance"] = true,
}

local function preserveIdentities(html)
	return Format.preserveIdentityAttributes(html, IDENTITY_ATTRIBUTES)
end
local LABELS = {
	character_drop = "Dropped by",
	common_world_item = "World drop",
	special_world_drop = "World drop",
	vendor = "Sold by",
	dialog = "Given by",
	quest_reward = "Reward from",
	crafting = "Crafting recipe",
	item_drop = "Obtained by using",
	spell_created = "Obtained by using",
	mining = "Mined in",
	fishing = "Fished in",
	fishing_bonus = "Fishing reward",
	auction_house = "Auction House",
	item_bag = "Picked up in",
	starting_class = "Starting item of",
	ui_grant = "Obtained from",
	item_conversion = "Obtained by using",
	crafting_material = "Crafting material for",
	crafting_recipe = "Recipe for",
	quest_requirement = "Required for",
	smithing = "Smithing",
	quality_offering = "Quality offering",
	zone_restriction = "Zone restriction",
}
local USE_LABELS =
	{ item_drop = "Can yield", spell_created = "Creates", item_conversion = "Converts to" }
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
	source_replenishment = "Replenishes while open",
	route = "Route",
	quality = "Quality",
	zone_use = "Only in",
	formula_operand = "Chance",
}
local BASES = {
	per_kill = "per kill",
	per_successful_catch = "per catch",
	per_node = "per node",
	per_use = "per use",
	per_listing_opportunity = "",
}
local LOCATIONS = {
	fixed = "",
	spawn = "",
	possible_treasure = "Possible treasure location",
	interaction = "",
	mechanic_zone = "",
	unlocated = "Location varies",
}
local NATIVE_SOURCES = { cosmetic_panel = "Cosmetic panel", planning_table = "Planning table" }
local FORMULAS = {
	chance_per_stone_pair = "Chance per stone pair",
	chance_per_improvement_level = "Chance per improvement level",
	enhance_chance_per_stone_pair = "Enhancement chance per stone pair",
	normal_to_11_else_plus_1 = "Standard items become Improved +1. Matching Improved items gain one level",
	selected_fuel_level_plus_one = "Result quality follows the selected fuel",
	fuel_level = "Fuel level",
	matching_input_quality = "Matching input qualities",
	equal_positive_stone_counts = "Equal-sized stacks of both stones",
	all_offered_slots_consumed = "All offered stacks are used in the exchange",
	return_original_equipment_quality = "On failure, the gear is returned at its original quality",
	max_quality_minus_ten_or_zero = "The improvement bonus uses the gear's Improved level, or zero for Standard gear",
	integer_roll_0_99_lt_pair_chance_plus_improvement_bonus = "Success uses the stone-pair chance plus the improvement bonus",
	improved_input_and_second_integer_roll_0_99_lt_bonus_plus_pair_enhancement = "Improved gear uses a second roll for the enhanced quality: improvement bonus plus stone-pair enhancement chance",
}
local PERCENT_FORMULAS = {
	chance_per_stone_pair = true,
	chance_per_improvement_level = true,
	enhance_chance_per_stone_pair = true,
}
local QUALITY_ORDER = Quality.list(true)
local SMITHING_LABELS = {
	forge_fuel = "Fuel for",
	blessing_removal_fuel = "Fuel for blessing removal",
	combining_fuel = "Fuel for combining",
	upgrade_material = "Upgrade material",
	blessing_removal_material = "Blessing removal material",
	combine_quality = "Combining material",
	quality_upgrade = "Upgrade quality with",
	remove_blessing = "Remove a blessing with",
	combine_matching = "Combine matching items with",
}
local QUALITY_NAMES = {
	normal = "Standard",
	standard = "Standard",
	blessed = "Blessed",
	divine = "Ascended",
	ascended = "Ascended",
	matching = "Matching qualities",
}
for _, quality in ipairs(QUALITY_ORDER) do
	QUALITY_NAMES[tostring(quality.runtimeId)] = quality.name
	QUALITY_NAMES[string.lower(quality.name)] = quality.name
end

local function words(v)
	return tostring(v or ""):gsub("_", " ")
end

local function escape(v)
	return Format.escape(tostring(v or "")):gsub('"', "&quot;")
end

local function number(v)
	return string.format("%.12g", v)
end

-- The link to a key's page, or its plain name when it has no page.
local function identity(key)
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

local function interval(minimum, maximum)
	if minimum == nil and maximum == nil then
		return ""
	end
	if maximum == minimum then
		return number(minimum)
	end
	if maximum == nil then
		return "at least " .. number(minimum)
	end
	if minimum == nil then
		return "up to " .. number(maximum)
	end
	return number(minimum) .. " to " .. number(maximum)
end

local function qualityRange(condition)
	local names, improved = {}, true
	for _, quality in ipairs(QUALITY_ORDER) do
		local id = quality.runtimeId
		local above = condition.minimum == nil
			or id > condition.minimum
			or (id == condition.minimum and condition.minimum_inclusive ~= false)
		local below = condition.maximum == nil
			or id < condition.maximum
			or (id == condition.maximum and condition.maximum_inclusive ~= false)
		if above and below then
			names[#names + 1] = quality.name
			improved = improved and Quality.isImproved(quality.name)
		end
	end
	if #names == 0 then
		error("Unsupported ItemData quality bounds", 2)
	end
	if #names == #QUALITY_ORDER then
		return "Any quality"
	end
	if #names == 1 then
		return names[1]
	end
	if improved then
		if #names == 5 then
			return "Improved"
		end
		return names[1] .. " to " .. names[#names]
	end
	return table.concat(names, " or ")
end

local function conditionRange(condition)
	local minimum, maximum = condition.minimum, condition.maximum
	if minimum == nil and maximum == nil then
		return ""
	end
	if condition.predicate == "quality" then
		return qualityRange(condition)
	end
	if condition.predicate == "formula_operand" then
		if condition.value == "equal_positive_stone_counts" then
			return interval(minimum, maximum) .. " each"
		end
		if condition.value == "normal_to_11_else_plus_1" then
			local quality = maximum and QUALITY_NAMES[tostring(maximum)]
			return quality and ("up to " .. quality) or ""
		end
		if PERCENT_FORMULAS[condition.value] or condition.value == "fuel_level" then
			return number(minimum or maximum)
		end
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

local PHASE_GROUPS = {
	availability = "requirements",
	operation_input = "requirements",
	source_initialization = "initialization",
	operation_outcome = "outcomes",
	mechanic_parameter = "parameters",
}

local function accountConditionText(condition, phase)
	if
		condition.actor ~= "account"
		or condition.reference_stable_key ~= "account_state:reliquary_claimed"
		or (condition.value ~= "true" and condition.value ~= "false")
		or phase ~= "availability"
	then
		error("Unsupported ItemData account condition", 2)
	end
	return condition.value == "true" and "Requires a claimed Reliquary"
		or "Only before claiming your Reliquary"
end

-- `gate` holds the gate key and the phase of the condition. A mechanism parameter is its own gate.
local function conditionText(condition, gate, fact)
	local phase = gate.phase or "availability"
	local account = condition.predicate == "account_state"
	local spoken = condition.predicate == "spoken_word"
	local text = account and accountConditionText(condition, phase)
		or PREDICATES[condition.predicate]
	if text == nil then
		error("Unsupported ItemData condition: " .. tostring(condition.predicate), 2)
	end
	if gate.gate_key == "result_quality" and not account then
		text = "Result quality"
	end
	if gate.gate_key == "enhanced_quality" and not account then
		text = "Improved result quality"
	end
	if condition.reference_stable_key and not (account or spoken) then
		text = text .. " " .. identity(condition.reference_stable_key)
	end
	if
		condition.predicate == "room_furnished"
		and condition.reference_slot
		and condition.reference_slot ~= ""
	then
		text = text .. " in room " .. escape(condition.reference_slot)
	end
	if condition.predicate == "actor_level" then
		text = (
			({
				player = "Requires",
				sim = "Requires simulated player",
				sim_player = "Requires simulated player",
				enemy = "Requires enemy",
			})[condition.actor] or escape(words(condition.actor))
		) .. " level"
	elseif condition.predicate == "actor_class" then
		local actor = ({
			player = "Player",
			sim = "Simulated player",
			sim_player = "Simulated player",
			enemy = "Enemy",
		})[condition.actor]
		if actor == nil then
			error("Unsupported ItemData class actor: " .. tostring(condition.actor), 2)
		end
		local reference = identity(condition.reference_stable_key)
		text = condition.actor == "player" and ("Requires the " .. reference .. " class")
			or ("Requires a simulated player of class " .. reference)
	elseif condition.actor and not account then
		text = text .. " for " .. escape(words(condition.actor))
	end
	if condition.predicate == "formula_operand" then
		text = FORMULAS[condition.value]
		if text == nil then
			error("Unsupported ItemData formula: " .. tostring(condition.value), 2)
		end
	elseif
		condition.predicate == "route"
		and condition.value == "normal_pointer_inventory_transfer"
	then
		text = "Drag it into your inventory"
	elseif
		condition.predicate == "source_replenishment"
		and condition.value == "while_source_active"
	then
		text = "Replenishes while open"
	elseif condition.predicate == "quality" and condition.value then
		local quality = QUALITY_NAMES[string.lower(condition.value)]
		if quality == nil then
			error("Unsupported ItemData quality: " .. tostring(condition.value), 2)
		end
		text = text .. ": " .. quality
	elseif condition.predicate == "room_furnished" and condition.value then
		text = text .. ": " .. escape(condition.value)
	elseif spoken then
		text = 'Say "' .. escape(condition.value) .. '" at the wall'
	elseif condition.value and not account then
		if condition.predicate ~= "time_of_day" then
			error("Unsupported ItemData condition value: " .. tostring(condition.predicate), 2)
		end
		text = condition.value == "day" and "Only during the day (6 AM to 10 PM)"
			or condition.value == "night" and "Only at night (10 PM to 6 AM)"
			or error("Unsupported ItemData time", 2)
	end
	local range = account and "" or conditionRange(condition)
	if range ~= "" then
		text = text .. " " .. range
		if PERCENT_FORMULAS[condition.value] then
			text = text .. "%"
		end
	end
	if
		condition.predicate == "quality"
		and phase ~= "operation_outcome"
		and gate.gate_key ~= "result_quality"
		and gate.gate_key ~= "enhanced_quality"
		and gate.gate_key ~= "output_quality"
	then
		local quality = condition.value and QUALITY_NAMES[string.lower(condition.value)]
			or qualityRange(condition)
		quality = string.gsub(quality, " to Improved %+", " to +")
		local article = string.match(quality, "^[AEIOU]") and "an" or "a"
		text = "Requires " .. article .. " " .. quality .. " item"
	elseif condition.predicate == "room_furnished" and not condition.reference_slot then
		text = text .. " in its room"
	elseif
		(condition.predicate == "item_held" or condition.predicate == "key_held")
		and condition.minimum
		and condition.minimum > 1
	then
		text = PREDICATES[condition.predicate]
			.. " "
			.. identity(condition.reference_stable_key)
			.. " ×"
			.. number(condition.minimum)
	end
	if
		fact
		and condition.predicate == "quest_not_done"
		and fact.kind == "quest_reward"
		and condition.reference_stable_key == fact.source_stable_key
	then
		text = "Once per character"
	elseif
		fact
		and condition.predicate == "item_not_owned"
		and condition.reference_stable_key == fact.item_stable_key
	then
		text = "Only if you don't have one"
	end
	return '<span data-erenshor-predicate="'
		.. escape(condition.predicate)
		.. '" data-erenshor-phase="'
		.. escape(phase)
		.. '" data-erenshor-reference="'
		.. escape(condition.reference_stable_key)
		.. '" data-erenshor-reference-slot="'
		.. escape(condition.reference_slot)
		.. '">'
		.. text
		.. "</span>"
end

local function conditionSections(out)
	local rendered = {}
	if #out.requirements > 0 then
		rendered[#rendered + 1] = table.concat(out.requirements, " and ")
	end
	for _, section in ipairs({
		{ "initialization", "Source" },
		{ "outcomes", "Result" },
		{ "parameters", "Mechanics" },
	}) do
		local entries = out[section[1]]
		if #entries > 0 then
			rendered[#rendered + 1] = section[2] .. ": " .. table.concat(entries, " and ")
		end
	end
	return preserveIdentities(table.concat(rendered, "<br />"))
end

-- `gates` are a fact's conditions: every gate holds, and one alternative of each gate holds.
function p.conditions(gates, fact)
	local out = { requirements = {}, initialization = {}, outcomes = {}, parameters = {} }
	for _, gate in ipairs(gates or {}) do
		local category = PHASE_GROUPS[gate.phase or "availability"]
		if category == nil then
			error("Unsupported ItemData condition phase: " .. tostring(gate.phase), 2)
		end
		local alternatives = {}
		for _, atoms in ipairs(gate.alternatives) do
			local parts = {}
			for _, condition in ipairs(atoms) do
				parts[#parts + 1] = conditionText(condition, gate, fact)
			end
			alternatives[#alternatives + 1] = "(" .. table.concat(parts, " and ") .. ")"
		end
		local bucket = out[category]
		local gateText = table.concat(alternatives, " or ")
		bucket[#bucket + 1] = #alternatives > 1 and ("(" .. gateText .. ")") or gateText
	end
	return conditionSections(out)
end

function p.parameters(rows)
	local out = { requirements = {}, initialization = {}, outcomes = {}, parameters = {} }
	for _, parameter in ipairs(rows or {}) do
		local category = PHASE_GROUPS[parameter.phase]
		if category == nil then
			error("Unsupported ItemData parameter phase: " .. tostring(parameter.phase), 2)
		end
		local entries = out[category]
		entries[#entries + 1] = "(" .. conditionText(parameter, parameter) .. ")"
	end
	return conditionSections(out)
end

local MAP = "https://erenshor.compendiums.org/map?sel="

-- One line per zone of a place set, with the number of its spawn points and a map link for a single one.
local function locations(rows)
	local out = {}
	for _, location in ipairs(rows or {}) do
		local parts = {}
		if location.source_copy_stable_key then
			parts[#parts + 1] = identity(location.source_copy_stable_key)
		end
		if location.zone_stable_key then
			parts[#parts + 1] = identity(location.zone_stable_key)
		elseif location.scene then
			parts[#parts + 1] = escape(location.scene)
		end
		local label = LOCATIONS[location.relation]
		if label == nil then
			error("Unsupported ItemData location: " .. tostring(location.relation), 2)
		end
		if label ~= "" then
			parts[#parts + 1] = label
		end
		if location.place_count > 1 then
			parts[#parts + 1] = number(location.place_count) .. " spawn points"
		end
		local minimum, maximum = location.player_level_min, location.player_level_max
		local levels = minimum
				and (maximum == nil and (number(minimum) .. " or higher") or minimum == maximum and number(
					minimum
				) or (number(minimum) .. "–" .. number(maximum)))
			or ""
		if levels ~= "" then
			parts[#parts + 1] = "level " .. levels
		end
		local conditions = p.conditions(location.conditions)
		if conditions ~= "" then
			parts[#parts + 1] = conditions
		end
		if location.marker_stable_key then
			parts[#parts + 1] = "["
				.. MAP
				.. mw.uri.encode("marker:" .. location.marker_stable_key, "QUERY")
				.. " Map]"
		end
		out[#out + 1] = table.concat(parts, ", ")
	end
	return table.concat(out, "<br />")
end

local function facts(row)
	local parts = {}
	local amount = interval(row.quantity_min, row.quantity_max)
	if amount ~= "" then
		parts[#parts + 1] = "Quantity: " .. amount
	end
	if row.quantity_kind == "bounded" then
		parts[#parts + 1] = "quantity varies"
	end
	if row.expected_quantity ~= nil then
		parts[#parts + 1] = "Average yield: " .. number(row.expected_quantity)
	end
	if row.probability_kind == "exact" or row.probability_kind == "bounded" then
		local chance = interval(row.probability_min, row.probability_max)
		parts[#parts + 1] = "Chance: " .. chance .. "%"
	end
	if BASES[row.probability_basis] and BASES[row.probability_basis] ~= "" then
		parts[#parts + 1] = BASES[row.probability_basis]
	end
	if row.guaranteed then
		parts[#parts + 1] = "Guaranteed item"
	end
	if row.kind == "zone_restriction" and row.mechanic then
		parts[#parts + 1] = "Outcome: " .. escape(words(row.mechanic))
	end
	local conditions = p.conditions(row.conditions, row)
	if conditions ~= "" then
		parts[#parts + 1] = conditions
	end
	local parameters = p.parameters(row.parameters)
	if parameters ~= "" then
		parts[#parts + 1] = parameters
	end
	local place = locations(row.place_set_key and GameData.places(row.place_set_key))
	if place ~= "" then
		parts[#parts + 1] = place
	end
	return table.concat(parts, "<br />")
end

function p.acquisitionDetails(row)
	return preserveIdentities(facts(row))
end

function p.locations(rows)
	return locations(rows)
end

-- Whether the item's sources hold one of this kind from this source.
function p.covered(sources, item, kind, source)
	for _, row in ipairs(sources) do
		if row.item_stable_key == item and row.kind == kind and row.source_stable_key == source then
			return true
		end
	end
	return false
end

-- `resolveOutcome` returns the source row that a use yields.
function p.render(sources, usages, resolveOutcome, itemKind)
	local rows = {}
	local equipment = itemKind == "weapon" or itemKind == "armor"
	local qualityUpgrades = false
	local function put(row, isUse, outcome)
		local key = isUse and row.use_key or row.source_key
		local target = isUse and row.target_stable_key or row.source_stable_key
		local source = identity(target)
		if row.kind == "fishing" and row.mechanic == "fishing_global_replacement" then
			source = "Any water"
		elseif row.kind == "special_world_drop" then
			source = "Any enemy"
		elseif row.kind == "common_world_item" then
			source = "Any enemy with common drops"
		elseif source == "" then
			source = LABELS[row.kind]
				or error("Unsupported ItemData relationship: " .. tostring(row.kind), 2)
		end
		if row.kind == "ui_grant" then
			source = NATIVE_SOURCES[row.mechanic]
			if source == nil then
				error("Unknown ItemData interface mechanic: " .. tostring(row.mechanic), 2)
			end
		end
		if row.kind == "auction_house" then
			source = "May be listed by simulated players"
		end
		local attributes = ' data-erenshor-provenance="'
			.. escape(key)
			.. '" data-erenshor-'
			.. (isUse and "use-key" or "source-key")
			.. '="'
			.. escape(key)
			.. '"'
		attributes = attributes
			.. " data-erenshor-"
			.. (isUse and "target-key" or "source-stable-key")
			.. '="'
			.. escape(target)
			.. '"'
		for _, field in ipairs({
			"source_group_key",
			"source_copy_stable_key",
			"variant_key",
			"outcome_key",
			"material_slot",
			"mechanic",
		}) do
			if row[field] ~= nil then
				attributes = attributes
					.. " data-erenshor-"
					.. field:gsub("_", "-")
					.. '="'
					.. escape(row[field])
					.. '"'
			end
		end
		local details = facts(row)
		if row.kind == "special_world_drop" then
			details = details .. "<br />At the default loot rate."
		end
		if outcome then
			local produced = ""
			if outcome.item_stable_key ~= row.target_stable_key then
				produced = "Produces: " .. identity(outcome.item_stable_key) .. "<br />"
			end
			details = details
				.. '<div class="item-data-outcome" data-erenshor-outcome-key="'
				.. escape(outcome.source_key)
				.. '">'
				.. produced
				.. facts(outcome)
				.. "</div>"
		end
		local label = (isUse and USE_LABELS[row.kind])
			or LABELS[row.kind]
			or escape(words(row.kind))
		if
			row.kind == "crafting"
			and row.mechanic == "remove_blessing"
			and row.variant_key == "blessing_removal_byproduct"
		then
			label = "From removing a blessing"
		elseif isUse and row.kind == "smithing" then
			label = SMITHING_LABELS[row.mechanic] or label
		end
		rows[#rows + 1] = "<tr"
			.. attributes
			.. '><th scope="row">'
			.. label
			.. "</th><td>"
			.. source
			.. "</td><td>"
			.. details
			.. "</td></tr>"
	end
	for _, row in ipairs(sources or {}) do
		put(row, false)
	end
	for _, row in ipairs(usages or {}) do
		if equipment and (row.kind == "smithing" or row.kind == "quality_offering") then
			if not qualityUpgrades then
				rows[#rows + 1] = '<tr><td colspan="3">[[Item Quality|Quality upgrades]]</td></tr>'
				qualityUpgrades = true
			end
		else
			local outcome
			if row.outcome_key then
				if resolveOutcome == nil then
					error("ItemData use requires canonical outcome resolver", 2)
				end
				outcome = resolveOutcome(row)
			end
			put(row, true, outcome)
		end
	end
	local rendered = ""
	if #rows > 0 then
		rendered = '\n<div class="item-data-provenance"><h2>Sources and uses</h2><table class="wikitable"><tr><th>Relationship</th><th>Source or use</th><th>Details</th></tr>'
			.. table.concat(rows, "\n")
			.. "</table></div>"
	end
	return preserveIdentities(rendered)
end

p.identity = identity

return p
