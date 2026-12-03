-- Resource outcomes stay separate from canonical quest routes. Dialog gates
-- belong to their own route, never to every variant sharing a page.
local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local Link = require("Module:Erenshor/Link")

local p = {}
local CATEGORY = "[[Category:Pages with missing Erenshor quest data]]"
-- Shown when no character starts or completes the quest. It is the scroll that the
-- Main Page uses for quests.
local FALLBACK_IMAGE = "Quests.png"
local KEYWORD = '<span style="color: #15e300;">[%s]</span>'

local function message(text)
	return '<span class="erenshor-missing-data">' .. Format.escape(text) .. "</span>" .. CATEGORY
end

local function questKey(args)
	local key = Args.resolve(args, "stablekey", nil)
	if key ~= nil then
		return key
	end
	local page = Args.resolve(args, "page", nil) or mw.title.getCurrentTitle().prefixedText
	local keys = Link.pageKeys("quest", page)
	if #keys == 0 then
		return nil, "No quest has the page " .. page .. ". Pass stablekey."
	end
	if #keys > 1 then
		return nil,
			"Several quests have the page "
				.. page
				.. ": "
				.. table.concat(keys, ", ")
				.. ". Pass stablekey."
	end
	return keys[1]
end

local function entity(kind, reference)
	if
		type(kind) ~= "string"
		or type(reference) ~= "table"
		or type(reference.key) ~= "string"
		or string.sub(reference.key, 1, #kind + 1) ~= kind .. ":"
		or type(reference.name) ~= "string"
		or reference.name == ""
		or (reference.page ~= nil and type(reference.page) ~= "string")
	then
		error("Invalid native " .. tostring(kind) .. " reference")
	end
	if reference.page ~= nil then
		return Link.render({ kind = kind, stablekey = reference.key })
	end
	return Format.escape(reference.name)
end

-- The game shows a dialog keyword as green text in brackets.
local function keywords(text)
	local out = {}
	for keyword in mw.text.gsplit(text, ",%s*") do
		if keyword ~= "" then
			table.insert(out, string.format(KEYWORD, Format.escape(keyword)))
		end
	end
	return table.concat(out, " or ")
end

local function optionIndex(row, data)
	if not row.sourceVariant then
		return nil
	end
	local index, count = nil, 0
	for _, sourceRow in ipairs(data[row.source.key] or {}) do
		if sourceRow.type == "variant" then
			count = count + 1
			if sourceRow.variant == row.sourceVariant then
				index = count
			end
		end
	end
	return count > 1 and index or nil
end

local STARTS = {
	dialog = "%s, say %s",
	item_read = "Read %s",
	zone_entry = "Enter %s",
	quest_chain = "Complete %s",
	partial_turnin = "Give part of the items to %s",
}

local FINISHES = {
	item_turnin = "%s",
	talk = "Talk to %s",
	read = "Read %s",
	zone = "Enter %s",
	chain = "Complete %s",
	death = "Defeat %s",
	shout = "Shout to %s",
}

-- One route as the infobox reads it: who or what, then its conditions.
local function route(row, data, resource)
	local source = row.source and entity(row.sourceKind, row.source) or ""
	local note = row.note and string.gsub(row.note, "^[%w_]+%.cs %- ", "") or nil
	local text
	if row.method == "scripted" then
		-- A located event leads with its place, then what happens there.
		text = (source ~= "" and ("In " .. source .. ": ") or "") .. Format.escape(note or "Event")
		note = nil
	elseif row.type == "acquisition" then
		local pattern = STARTS[row.method] or "%s"
		if row.method == "dialog" then
			text = row.keywords and string.format(pattern, source, keywords(row.keywords))
				or ("Talk to " .. source)
		else
			text = string.format(pattern, source)
		end
	else
		text = string.format(FINISHES[row.method] or "%s", source)
		if row.keywords then
			text = text .. ", say " .. keywords(row.keywords)
		end
	end
	local conditions = {}
	if row.prerequisites then
		local quests = {}
		for _, reference in ipairs(row.prerequisites) do
			table.insert(quests, entity("quest", reference))
		end
		table.insert(conditions, "after " .. mw.text.listToText(quests))
	end
	if row.requiredItem then
		table.insert(
			conditions,
			'<span data-erenshor-quest-condition="carried">while carrying '
				.. entity("item", row.requiredItem)
				.. "</span>"
		)
	end
	if row.notOwnedItem then
		table.insert(
			conditions,
			'<span data-erenshor-quest-condition="not-owned">only without '
				.. entity("item", row.notOwnedItem)
				.. "</span>"
		)
	end
	if row.blockedByQuest then
		table.insert(
			conditions,
			'<span data-erenshor-quest-condition="quest-not-completed">before completing '
				.. entity("quest", row.blockedByQuest)
				.. "</span>"
		)
	end
	-- A route of one quest resource names its option, as the reward rows do.
	local option = optionIndex(row, data) or resource
	if option then
		table.insert(conditions, "option " .. tostring(option))
	end
	if row.furniture then
		table.insert(conditions, "with " .. entity("item", row.furniture) .. " placed")
	end
	if note then
		table.insert(conditions, Format.escape(note))
	end
	if #conditions > 0 then
		text = text .. " (" .. table.concat(conditions, ", ") .. ")"
	end
	return '<span data-erenshor-quest-route="'
		.. row.type
		.. '" data-erenshor-quest-method="'
		.. row.method
		.. '">'
		.. text
		.. "</span>"
end

local ROUTE_FIELDS = {
	"method",
	"source",
	"sourceKind",
	"keywords",
	"prerequisites",
	"sourceVariant",
	"furniture",
	"note",
	"notOwnedItem",
	"blockedByQuest",
	"requiredItem",
	"variant",
}

-- A reference compares by its key and a list of references by its keys in order.
local function identity(value)
	if type(value) ~= "table" then
		return value
	end
	if value.key ~= nil then
		return value.key
	end
	local keys = {}
	for _, reference in ipairs(value) do
		table.insert(keys, reference.key)
	end
	return table.concat(keys, "\n")
end

local function appendRoute(routes, row, data, resource)
	-- Compare facts before rendering, since icon strip markers differ per call.
	for _, existing in ipairs(routes.rows) do
		local same = true
		for _, field in ipairs(ROUTE_FIELDS) do
			if identity(existing[field]) ~= identity(row[field]) then
				same = false
				break
			end
		end
		if same then
			return
		end
	end
	table.insert(routes.rows, row)
	table.insert(routes.text, route(row, data, resource))
end

local function effect(kind, text)
	return '<span data-erenshor-quest-effect="' .. kind .. '">' .. text .. "</span>"
end

local function quantity(count, reference)
	return tostring(count) .. " × " .. entity("item", reference)
end

-- Values that differ by quest resource carry "Option N"; equal values show once.
local function combine(values, count)
	local first, same, any = nil, true, false
	for index = 1, count do
		local value = values[index]
		if value ~= nil then
			any = true
		end
		if index == 1 then
			first = value
		elseif value ~= first then
			same = false
		end
	end
	if not any then
		return nil
	end
	if same then
		return first
	end
	local out = {}
	for index = 1, count do
		if values[index] ~= nil then
			table.insert(out, "Option " .. tostring(index) .. ": " .. values[index])
		end
	end
	return table.concat(out, "<br>")
end

local function list(values, separator)
	return #values > 0 and table.concat(values, separator or "<br>") or nil
end

local function characterImage(rows)
	for _, row in ipairs(rows) do
		if row.sourceKind == "character" and row.source then
			local record = Link.resolve("character", { stablekey = row.source.key }).record
			if record and record.image then
				local file = mw.title.new("File:" .. record.image)
				if file and file.file and file.file.exists then
					return record.image, row.source.name
				end
			end
		end
	end
	return nil
end

-- Returns the infobox parameters of one quest, or nil and the problem.
function p.fields(args)
	local key, problem = questKey(args or {})
	if key == nil then
		return nil, problem
	end
	local data = mw.loadData("Module:Erenshor/Data/Quests")
	local rows = data[key]
	if rows == nil or rows[1] == nil then
		return nil, "Missing quest data: " .. key
	end
	local variants = {}
	for _, row in ipairs(rows) do
		if row.type == "variant" then
			table.insert(variants, row)
		end
	end
	if #variants == 0 then
		return nil, "Missing quest variant data: " .. key
	end
	local count = #variants
	local starts = { rows = {}, text = {} }
	local finishes = { rows = {}, text = {} }
	local zones, zoneSeen, previous = {}, {}, {}
	local bring, experience, gold, items, factions, unlocks, repeatable, onTurnIn, completes, nextQuest =
		{}, {}, {}, {}, {}, {}, {}, {}, {}, {}
	local hasOtherCompletion, turnInRewards = false, false
	for index, variant in ipairs(variants) do
		local required, requiredIndex, factionList, completeList, itemList = {}, {}, {}, {}, {}
		if variant.item then
			table.insert(itemList, quantity(variant.quantity, variant.item))
		end
		for _, row in ipairs(rows) do
			local mine = row.variant == nil or row.variant == variant.variant
			if row.type == "acquisition" and mine then
				appendRoute(starts, row, data, row.variant and count > 1 and index or nil)
			elseif row.type == "completion" and mine then
				hasOtherCompletion = hasOtherCompletion or row.method ~= "item_turnin"
				appendRoute(finishes, row, data, row.variant and count > 1 and index or nil)
				-- A trade reward row repeats the variant's own item; only a dialog gift adds one.
				if row.item and row.mechanic == nil then
					table.insert(
						itemList,
						effect("dialog-reward", quantity(row.quantity, row.item))
					)
				end
			elseif row.variant == variant.variant then
				if row.type == "required" then
					-- The game lists each slot of a stack separately; the reader needs the total.
					local at = requiredIndex[row.item.key]
					if at then
						required[at].count = required[at].count + row.quantity
					else
						table.insert(required, { count = row.quantity, item = row.item })
						requiredIndex[row.item.key] = #required
					end
				elseif row.type == "faction" then
					local amount = row.amount > 0 and "+" .. tostring(row.amount)
						or tostring(row.amount)
					table.insert(factionList, entity("faction", row.faction) .. " " .. amount)
				elseif row.type == "completes" then
					table.insert(completeList, entity("quest", row.quest))
				end
			end
		end
		for at, entry in ipairs(required) do
			required[at] = quantity(entry.count, entry.item)
		end
		bring[index] = list(required)
		experience[index] = variant.experience > 0 and tostring(variant.experience) or nil
		gold[index] = variant.gold > 0 and tostring(variant.gold) or nil
		items[index] = list(itemList)
		factions[index] = list(factionList)
		completes[index] = #completeList > 0 and effect("completes-quest", list(completeList))
			or nil
		unlocks[index] = variant.unlocksItem
				and effect("unlocks-item", entity("item", variant.unlocksItem))
			or nil
		nextQuest[index] = variant.nextQuest
				and effect("assigns-quest", entity("quest", variant.nextQuest))
			or nil
		if variant.rewardMethod == "item_turnin" then
			turnInRewards = turnInRewards
				or variant.experience > 0
				or variant.gold > 0
				or variant.item ~= nil
			repeatable[index] = '<span data-erenshor-quest-repeatable="'
				.. tostring(variant.repeatable)
				.. '">'
				.. (variant.repeatable and "Yes" or "No")
				.. "</span>"
		end
		local behavior = {}
		if variant.oncePerSpawn then
			table.insert(behavior, effect("once-per-spawn", "Once per spawn"))
		end
		if variant.partialAssigns then
			table.insert(
				behavior,
				effect("partial-start", "Giving part of the items starts the quest")
			)
		end
		if variant.killsHolder then
			table.insert(behavior, effect("recipient-dies", "The recipient dies"))
		elseif variant.dropsInvulnerability then
			table.insert(behavior, effect("recipient-attackable", "The recipient can be attacked"))
		end
		onTurnIn[index] = list(behavior)
	end
	for _, rowsOf in ipairs({ starts.rows, finishes.rows }) do
		if #zones == 0 then
			for _, row in ipairs(rowsOf) do
				-- A character stands in its zones; an event or zone entry is its own zone.
				local own = row.sourceKind == "zone" and row.source and { row.source } or nil
				for _, zone in ipairs(row.zones or own or {}) do
					if not zoneSeen[zone.key] then
						zoneSeen[zone.key] = true
						table.insert(zones, entity("zone", zone))
					end
				end
			end
		end
	end
	for _, row in ipairs(starts.rows) do
		if row.method == "quest_chain" and row.source then
			table.insert(previous, entity("quest", row.source))
		end
	end
	local image, caption = characterImage(starts.rows)
	if image == nil then
		image, caption = characterImage(finishes.rows)
	end
	local record = Link.resolve("quest", { stablekey = key }).record
	return {
		title = record and record.name or mw.title.getCurrentTitle().text,
		image = image or FALLBACK_IMAGE,
		imagecaption = caption,
		zone = list(zones, ", "),
		start = list(starts.text, "<br>or "),
		turnin = list(finishes.text, "<br>or "),
		bring = combine(bring, count),
		experience = combine(experience, count),
		gold = combine(gold, count),
		items = combine(items, count),
		factions = combine(factions, count),
		unlocks = combine(unlocks, count),
		rewardnote = (turnInRewards and hasOtherCompletion)
				and "Only the item turn-in gives these rewards."
			or nil,
		repeatable = combine(repeatable, count),
		onturnin = combine(onTurnIn, count),
		completes = combine(completes, count),
		previous = list(previous, "<br>or "),
		next = combine(nextQuest, count),
	}
end

function p.render(args)
	local fields, problem = p.fields(args)
	if fields == nil then
		return message(problem)
	end
	return mw.getCurrentFrame():expandTemplate({ title = "Quest data/Infobox", args = fields })
end

-- A quoted text beside the article, such as the journal or an NPC's words, with a
-- small caption below it. Template:Quest quote uses it for hand-written quotes.
function p.renderQuote(text, caption)
	return '<div class="erenshor-quest-journal" style="border-left:3px solid #b8860b;padding:0.2em 0 0.2em 0.8em;margin:0.6em 0 1em">'
		.. "''"
		.. text
		.. "''"
		.. (caption and caption ~= "" and "<br><small>" .. caption .. "</small>" or "")
		.. "</div>"
end

-- The journal text of each quest resource, as the game's journal shows it.
function p.renderJournal(args)
	local key, problem = questKey(args or {})
	if key == nil then
		return message(problem)
	end
	local rows = mw.loadData("Module:Erenshor/Data/Quests")[key]
	if rows == nil then
		return message("Missing quest data: " .. key)
	end
	local out, seen = {}, {}
	for _, row in ipairs(rows) do
		if row.type == "variant" and row.journal then
			local paragraphs = {}
			for _, paragraph in ipairs(row.journal) do
				table.insert(paragraphs, Format.escape(paragraph))
			end
			local text = table.concat(paragraphs, "<br>")
			if not seen[text] then
				seen[text] = true
				table.insert(out, p.renderQuote(text, "Journal"))
			end
		end
	end
	return table.concat(out, "\n")
end

function p.infobox(frame)
	return p.render(Args.parentArgs(frame))
end

function p.journal(frame)
	return p.renderJournal(Args.parentArgs(frame))
end

function p.quote(frame)
	local args = Args.parentArgs(frame)
	return p.renderQuote(Args.resolve(args, 1, ""), Args.resolve(args, "caption", nil))
end

return p
