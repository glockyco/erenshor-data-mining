-- Resource outcomes stay separate from canonical quest routes. Dialog gates
-- belong to their own route, never to every variant sharing a page.
local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local GameData = require("Module:Erenshor/GameData")
local Link = require("Module:Erenshor/Link")
local Requirement = require("Module:Erenshor/Requirement")

local p = {}
local CATEGORY = "[[Category:Pages with missing Erenshor quest data]]"
-- Shown when no character starts or completes the quest. It is the scroll that the
-- Main Page uses for quests.
local FALLBACK_IMAGE = "Quests.png"
-- NPCDialogManager colours keywords #16EC00, as editors' Template:Keyword does on the wiki.
local KEYWORD = '<span style="color: #16ec00">[%s]</span>'
local UNFINISHABLE = "This quest cannot be completed in the current version of the game."
local NO_ENDING = "No character takes a turn-in for it, and no event or place finishes it."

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

-- A condition of a route in the words that every page uses, inside the route's sentence.
local function condition(predicate, name)
	local phrase = Requirement.phrase(predicate, name)
	return mw.ustring.lower(mw.ustring.sub(phrase, 1, 1)) .. mw.ustring.sub(phrase, 2)
end

-- One entry of the progression rows: a quest or area on its own line, and under it a quiet
-- aside that says what connects the two. The aside is plain text, so the row keeps one link.
local function progressionEntry(text, aside)
	return '<div class="erenshor-quest-progression">'
		.. text
		.. (aside and aside ~= "" and ('<div class="erenshor-quest-progression-aside">' .. aside .. "</div>") or "")
		.. "</div>"
end

-- A quest or locked area that this quest requires, with what connects the two.
local function prerequisite(entry)
	return progressionEntry(
		Requirement.identity(entry.key),
		Requirement.reasons(entry.reasons, entry.key)
	)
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
-- `questKey` is the quest of the route. A route that is closed once its own quest is done is
-- open once, which reads better than naming the quest on its own page.
-- `options` numbers the quest's options that the route belongs to, when it is not all of them.
local function route(row, data, options, questKey)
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
		table.insert(conditions, condition("quest_done", mw.text.listToText(quests)))
	end
	if row.requiredItem then
		table.insert(
			conditions,
			'<span data-erenshor-quest-condition="carried">'
				.. condition("item_held", entity("item", row.requiredItem))
				.. "</span>"
		)
	end
	if row.notOwnedItem then
		table.insert(
			conditions,
			'<span data-erenshor-quest-condition="not-owned">'
				.. condition("item_not_owned", entity("item", row.notOwnedItem))
				.. "</span>"
		)
	end
	if row.blockedByQuest then
		table.insert(
			conditions,
			'<span data-erenshor-quest-condition="quest-not-completed">'
				.. (row.blockedByQuest.key == questKey and "once per character" or condition(
					"quest_not_done",
					entity("quest", row.blockedByQuest)
				))
				.. "</span>"
		)
	end
	-- A route names the option of the quest it follows, or the options of its own quest it serves.
	local followed = optionIndex(row, data)
	if followed then
		table.insert(conditions, "option " .. tostring(followed))
	elseif options then
		table.insert(
			conditions,
			(#options > 1 and "options " or "option ") .. mw.text.listToText(options)
		)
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

-- Routes that differ only by the option they serve are one route with several options. Routes
-- that differ only by the copy of their character are one route in all the copies' zones.
local function appendRoute(routes, row, data, option)
	-- A character stands in its zones; an event or zone entry is its own zone.
	local own = row.sourceKind == "zone" and row.source and { row.source } or nil
	for _, zone in ipairs(row.zones or own or {}) do
		if not routes.zoneSeen[zone.key] then
			routes.zoneSeen[zone.key] = true
			table.insert(routes.zones, zone)
		end
	end
	-- Compare facts before rendering, since icon strip markers differ per call.
	for at, existing in ipairs(routes.rows) do
		local same = true
		for _, field in ipairs(ROUTE_FIELDS) do
			if identity(existing[field]) ~= identity(row[field]) then
				same = false
				break
			end
		end
		if same then
			local options = routes.options[at]
			if option and options[#options] ~= option then
				table.insert(options, option)
			end
			return
		end
	end
	table.insert(routes.rows, row)
	table.insert(routes.options, { option })
end

-- The routes as lines. A route that every one of the `count` options shares names no option.
local function routeTexts(routes, data, count)
	local out = {}
	for at, row in ipairs(routes.rows) do
		local options = routes.options[at]
		out[at] =
			route(row, data, #options > 0 and #options < count and options or nil, routes.quest)
	end
	return out
end

local function effect(kind, text)
	return '<span data-erenshor-quest-effect="' .. kind .. '">' .. text .. "</span>"
end

local function quantity(count, reference)
	return tostring(count) .. " × " .. entity("item", reference)
end

-- Values that differ by quest resource carry "Option N"; equal values show once. When any option
-- has several lines, each label stands on its own line, so that an option's lines align under it.
-- `label` names an option where the row has no label of its own, and `shared` leads a value
-- that every option has.
local function combine(values, count, label, shared)
	local first, same, any, lines = nil, true, false, false
	for index = 1, count do
		local value = values[index]
		if value ~= nil then
			any = true
			lines = lines or value:find("<br>", 1, true) ~= nil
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
		return (shared or "") .. first
	end
	local out = {}
	for index = 1, count do
		if values[index] ~= nil then
			table.insert(
				out,
				(label or "Option ")
					.. tostring(index)
					.. (lines and ":<br>" or ": ")
					.. values[index]
			)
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

-- The turn-ins of the quests whose completion starts this one. The character who takes such a
-- turn-in hands out this quest, as Captain Kilkay does with Kilkay's Questline.
local function predecessorTurnIns(rows, data)
	local turnIns = {}
	for _, row in ipairs(rows) do
		if row.type == "acquisition" and row.sourceKind == "quest" and row.source then
			for _, prior in ipairs(data[row.source.key] or {}) do
				if prior.type == "completion" then
					turnIns[#turnIns + 1] = prior
				end
			end
		end
	end
	return turnIns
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
	local starts = { rows = {}, options = {}, zones = {}, zoneSeen = {}, quest = key }
	local finishes = { rows = {}, options = {}, zones = {}, zoneSeen = {}, quest = key }
	local zones, assigned = {}, {}
	local bring, experience, gold, items, factions, unlocks, repeatable, onTurnIn, completes =
		{}, {}, {}, {}, {}, {}, {}, {}, {}
	local hasOtherCompletion, turnInRewards = false, false
	for index, variant in ipairs(variants) do
		local required, requiredIndex, factionList, completeList, itemList = {}, {}, {}, {}, {}
		local holders, holderSeen = {}, {}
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
				if row.method == "item_turnin" and row.sourceKind == "character" and row.source then
					if not holderSeen[row.source.key] then
						holderSeen[row.source.key] = true
						table.insert(holders, row.source)
					end
				end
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
			-- The turn-in takes the items and hands one back as its reward.
			if variant.returnsItem and variant.returnsItem.key == entry.item.key then
				required[at] = required[at]
					.. " "
					.. effect("returned", entry.count == 1 and "(you keep it)" or "(you keep one)")
			end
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
		if variant.nextQuest then
			assigned[variant.nextQuest.key] = variant.nextQuest
		end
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
		-- Name the trade partner, because "the recipient" reads as the player who gets the reward.
		local holder = #holders == 1 and entity("character", holders[1])
			or "The character you trade with"
		if variant.killsHolder then
			table.insert(behavior, effect("recipient-dies", holder .. " dies"))
		elseif variant.dropsInvulnerability then
			table.insert(
				behavior,
				effect("recipient-attackable", holder .. " can then be attacked")
			)
		end
		onTurnIn[index] = list(behavior)
	end
	-- The quest is where it starts, or where it ends when nothing starts it.
	for _, routes in ipairs({ starts, finishes }) do
		if #zones == 0 then
			for _, zone in ipairs(routes.zones) do
				table.insert(zones, entity("zone", zone))
			end
		end
	end
	local requires, oneOf, opens = {}, {}, {}
	for _, entry in ipairs(GameData.requires(key)) do
		table.insert(requires, prerequisite(entry))
	end
	-- One alternative is one line. Several steps of one alternative share it without asides.
	for _, alternative in ipairs(GameData.requiresOneOf(key)) do
		if alternative[2] == nil then
			table.insert(oneOf, prerequisite(alternative[1]))
		else
			local parts = {}
			for _, entry in ipairs(alternative) do
				table.insert(parts, Requirement.identity(entry.key))
			end
			table.insert(oneOf, progressionEntry(mw.text.listToText(parts)))
		end
	end
	-- The quest that a turn-in starts is listed even when another way starts it too.
	local function opened(openedKey, text)
		if assigned[openedKey] then
			text = progressionEntry(effect("assigns-quest", text), "starts on turn-in")
			assigned[openedKey] = nil
		else
			text = progressionEntry(text)
		end
		table.insert(opens, text)
	end
	for _, entry in ipairs(GameData.opens(key)) do
		opened(entry.key, Requirement.identity(entry.key))
	end
	for _, variant in ipairs(variants) do
		if variant.nextQuest and assigned[variant.nextQuest.key] then
			opened(variant.nextQuest.key, entity("quest", variant.nextQuest))
		end
	end
	-- The infobox shows who gives the quest, else who ends it, else who hands it out by ending
	-- the quest before it.
	local image, caption = characterImage(starts.rows)
	if image == nil then
		image, caption = characterImage(finishes.rows)
	end
	if image == nil then
		image, caption = characterImage(predecessorTurnIns(rows, data))
	end
	local record = Link.resolve("quest", { stablekey = key }).record
	return {
		title = record and record.name or mw.title.getCurrentTitle().text,
		image = image or FALLBACK_IMAGE,
		imagecaption = caption,
		zone = list(zones, ", "),
		start = list(routeTexts(starts, data, count), "<br>or "),
		turnin = list(routeTexts(finishes, data, count), "<br>or "),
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
		requires = list(requires, ""),
		requiresoneof = list(oneOf, ""),
		opens = list(opens, ""),
	}
end

function p.render(args)
	local fields, problem = p.fields(args)
	if fields == nil then
		return message(problem)
	end
	return mw.getCurrentFrame():expandTemplate({ title = "Quest data/Infobox", args = fields })
end

-- What the page of a quest that cannot be completed says at its top, or "" for every other quest.
-- Template:Quest data shows it in a box above the article and no infobox row, because it is the
-- first thing a reader of that page must know. The second sentence holds when nothing ends the quest.
function p.renderNotice(args)
	local key = questKey(args or {})
	if key == nil or not GameData.unreachable(key) then
		return ""
	end
	for _, row in ipairs(mw.loadData("Module:Erenshor/Data/Quests")[key] or {}) do
		if row.type == "completion" then
			return UNFINISHABLE
		end
	end
	return UNFINISHABLE .. " " .. NO_ENDING
end

local function quote(text, caption)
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
				table.insert(paragraphs, mw.text.nowiki(paragraph))
			end
			local text = table.concat(paragraphs, "<br>")
			if not seen[text] then
				seen[text] = true
				table.insert(out, quote(text, "Journal"))
			end
		end
	end
	return table.concat(out, "\n")
end

function p.infobox(frame)
	return p.render(Args.parentArgs(frame))
end

function p.notice(frame)
	return p.renderNotice(Args.parentArgs(frame))
end

function p.journal(frame)
	return p.renderJournal(Args.parentArgs(frame))
end

local function walkQuote(text, caption, assigns)
	return '<div class="erenshor-quest-walk-quote"><i>'
		.. text
		.. "</i><br><small>"
		.. mw.text.nowiki(caption)
		.. (assigns and " (gives the quest)" or "")
		.. "</small></div>"
end

local function keyword(text)
	return string.format(KEYWORD, mw.text.nowiki(text))
end

local function saidKeyword(text)
	return '<div class="erenshor-quest-speech"><i>You say</i> ' .. keyword(text) .. "</div>"
end

local function highlighted(reply, nextKeyword)
	if nextKeyword then
		local start = 1
		local lower = mw.ustring.lower(reply)
		while true do
			local first, last = mw.ustring.find(lower, mw.ustring.lower(nextKeyword), start, true)
			if first == nil then
				break
			end
			local before = mw.ustring.sub(reply, first - 1, first - 1)
			local after = mw.ustring.sub(reply, last + 1, last + 1)
			if
				(first == 1 or not mw.ustring.match(before, "[%w_]"))
				and not mw.ustring.match(after, "[%w_]")
			then
				local text = mw.text.nowiki(mw.ustring.sub(reply, 1, first - 1))
					.. keyword(mw.ustring.sub(reply, first, last))
					.. mw.text.nowiki(mw.ustring.sub(reply, last + 1))
				return text, true
			end
			start = last + 1
		end
	end
	return mw.text.nowiki(reply)
end

local function paragraphs(lines, nextKeyword)
	local out = {}
	for _, line in ipairs(lines) do
		local text, matched = highlighted(line, nextKeyword)
		out[#out + 1] = text
		if matched then
			nextKeyword = nil
		end
	end
	return table.concat(out, "<br>")
end

local function hintText(row)
	local hint = row.startHint
	if not row.startHintSource then
		return mw.text.nowiki(hint)
	end
	local source = row.startHintSource
	local parts = {}
	for part in mw.text.gsplit(hint, "{source}", true) do
		parts[#parts + 1] = mw.text.nowiki(part)
	end
	return table.concat(parts, entity(source.key:match("^([^:]+):"), source))
end

-- The classes a character's greeting answers, as text, and what the other classes hear, or nil for every class.
local function greetingGate(source)
	for _, line in ipairs(mw.loadData("Module:Erenshor/Data/Dialogs")[source] or {}) do
		if line.keywords[1] == nil and line.classes then
			local list = {}
			for _, class in ipairs(line.classes) do
				list[#list + 1] = class
			end
			return mw.text.listToText(list), line.rejection
		end
	end
	return nil
end

local function transcript(row)
	local out = {}
	local hintIndex = row.startHint and (row.startKeywords[1] == "" and 2 or 1)
	for index, said in ipairs(row.startKeywords) do
		if said ~= "" then
			out[#out + 1] = saidKeyword(said)
			if index == hintIndex then
				out[#out + 1] = '<div class="erenshor-quest-speech"><i>Why you know this word:</i> '
					.. hintText(row)
					.. "</div>"
			end
		end
		local nextKeyword = index + 1 ~= hintIndex and row.startKeywords[index + 1] or nil
		-- Only the greeting checks the class, so the keywords after it still answer everyone.
		local classes, rejection = nil, nil
		if said == "" then
			classes, rejection = greetingGate(row.sourceCopy or row.source.key)
		end
		out[#out + 1] = walkQuote(
			highlighted(row.startReplies[index], nextKeyword),
			classes and row.source.name .. ", to " .. classes .. " characters" or row.source.name,
			row.startKeywords[index + 1] == nil
		)
		if rejection then
			out[#out + 1] =
				walkQuote(mw.text.nowiki(rejection), row.source.name .. ", to other classes")
		end
	end
	return table.concat(out)
end

-- How the chat shows each kind of event line.
local EVENT_WAYS = {
	shout = "Shout",
	emote = "Zone emote",
	battle = "Battle message",
	say = "Say",
	keyword = "What you shout",
}

-- Consecutive lines that the chat shows the same way form one quote, in the game's order.
local function eventDialogue(rows)
	local out, lines, label = {}, {}, nil
	local function flush()
		if #lines > 0 then
			out[#out + 1] = walkQuote(table.concat(lines, "<br>"), label)
			lines = {}
		end
	end
	for _, row in ipairs(rows) do
		if row.type == "event" then
			local current = EVENT_WAYS[row.way] .. (row.random and ", one line at random" or "")
			if current ~= label then
				flush()
				label = current
			end
			lines[#lines + 1] = mw.text.nowiki((row.prefix or "") .. row.line)
		end
	end
	flush()
	return table.concat(out)
end

local function dialogue(rows, part, source, variant)
	if part == "event" then
		return eventDialogue(rows)
	end
	local out, seen = {}, {}
	local function add(text)
		if not seen[text] then
			seen[text] = true
			out[#out + 1] = text
		end
	end
	for _, row in ipairs(rows) do
		if part == "turnin" and row.turninDialogue and (not variant or row.variant == variant) then
			for _, speaker in ipairs(row.turninSpeakers or {}) do
				if not source or speaker.key == source then
					add(walkQuote(paragraphs(row.turninDialogue), speaker.name))
				end
			end
		elseif row.type == "acquisition" and row.source then
			if
				part == "start"
				and row.startReplies
				and (not source or row.source.key == source or row.sourceCopy == source)
				and (not variant or (row.dialogVariant or row.variant) == variant)
			then
				add(transcript(row))
			elseif part == "note" and row.noteText and (not source or row.source.key == source) then
				add(walkQuote(paragraphs(row.noteText), row.source.name))
			end
		end
	end
	return table.concat(out)
end

local function talkDialogue(args, subject)
	local source = Args.resolve(args, "source", subject)
	if not source then
		return message("Character dialogue needs a source.")
	end
	local rows = mw.loadData("Module:Erenshor/Data/Dialogs")[source]
	if not rows then
		return message("Missing character dialogue: " .. source)
	end
	local asked, replies, greeting = {}, {}, nil
	for word in mw.text.gsplit(Args.resolve(args, "keywords", ""), ",", true) do
		word = mw.text.trim(word)
		if word ~= "" then
			asked[#asked + 1] = word
		end
	end
	-- The game runs every line that matches a word in order, so the last line whose quest the
	-- player has done answers. A word with a quest-gated line shows each line with its quest.
	for _, row in ipairs(rows) do
		if row.keywords[1] == nil then
			greeting = greeting or row
		else
			local seen = {}
			for _, word in ipairs(row.keywords) do
				local lower = mw.ustring.lower(word)
				if not seen[lower] then
					seen[lower] = true
					replies[lower] = replies[lower] or {}
					table.insert(replies[lower], row)
				end
			end
		end
	end
	local name = Link.resolve("character", { stablekey = source }).text
	local out = {}
	if Args.bool(args, "greeting", false) then
		if not greeting then
			out[1] = message("Missing character dialogue: " .. source .. " (greeting)")
		elseif greeting.classes then
			-- Only the greeting checks the class, so the keywords below still answer everyone.
			local classes, rejection = greetingGate(source)
			out[1] = walkQuote(
				paragraphs(greeting.text, asked[1]),
				name .. ", to " .. classes .. " characters"
			)
			if rejection then
				out[2] = walkQuote(mw.text.nowiki(rejection), name .. ", to other classes")
			end
		else
			out[1] = walkQuote(paragraphs(greeting.text, asked[1]), name)
		end
	end
	for index, word in ipairs(asked) do
		local found = replies[mw.ustring.lower(word)]
		out[#out + 1] = saidKeyword(word)
		if found then
			for _, reply in ipairs(found) do
				local gate = reply.requiredQuest
				out[#out + 1] = walkQuote(
					paragraphs(reply.text, asked[index + 1]),
					gate and string.format("%s, after %s", name, gate.name) or name
				)
			end
		else
			out[#out + 1] = message("Missing character dialogue: " .. source .. " (" .. word .. ")")
		end
	end
	return #out > 0 and table.concat(out)
		or message("Character dialogue needs keywords or a greeting.")
end

local function routeZones(rows)
	for _, kind in ipairs({ "acquisition", "completion" }) do
		local zones = {}
		for _, row in ipairs(rows) do
			if row.type == kind then
				if row.sourceKind == "zone" then
					zones[#zones + 1] = row.source.key
				end
				for _, zone in ipairs(row.zones or {}) do
					zones[#zones + 1] = zone.key
				end
			end
		end
		if zones[1] then
			return zones
		end
	end
	return {}
end

local function zoneDistances(origins)
	local distances, queue = {}, {}
	for _, origin in ipairs(origins) do
		if distances[origin] == nil then
			distances[origin] = 0
			queue[#queue + 1] = origin
		end
	end
	if queue[1] == nil then
		return distances
	end
	local zones = mw.loadData("Module:Erenshor/Data/Zones")
	local index = 1
	while queue[index] do
		local origin = queue[index]
		for _, row in ipairs(zones[origin] or {}) do
			if row.destination and distances[row.destination.key] == nil then
				local destination = row.destination.key
				distances[destination] = distances[origin] + 1
				queue[#queue + 1] = destination
			end
		end
		index = index + 1
	end
	return distances
end

local SOURCE_PREFIX = {
	dialog = "Given by ",
	quest_reward = "Reward from ",
	crafting = "Crafting recipe",
	item_drop = "Obtained by using ",
	spell_created = "Obtained by using ",
	mining = "Mined in ",
	fishing = "Fished in ",
	fishing_bonus = "Fishing reward",
	item_bag = "Picked up in ",
	starting_class = "Starting item of ",
	item_conversion = "Obtained by using ",
}

-- A walkthrough sends players to enemies before it asks them to kill a friendly NPC for its drop.
local function sourceOrder(a, b)
	if a.npcDrop ~= b.npcDrop then
		return b.npcDrop
	elseif (a.distance == 0) ~= (b.distance == 0) then
		return a.distance == 0
	elseif (a.kind == "vendor") ~= (b.kind == "vendor") then
		return a.kind == "vendor"
	elseif a.distance ~= b.distance then
		return a.distance < b.distance
	elseif a.chance ~= b.chance then
		return a.chance > b.chance
	end
	return a.id < b.id
end

-- `many` words a line for several items that share their sources, under a caption naming them.
local function sourceText(row, identity, many)
	local source = identity(row.source)
	local zone = row.zone ~= row.source and identity(row.zone) or ""
	local where = source .. (zone ~= "" and (source ~= "" and " in " or "") .. zone or "")
	if row.kind == "vendor" then
		return where .. (many and " sells them" or " sells it")
	elseif row.kind == "character_drop" then
		local chance = ""
		if row.chanceMax and row.chanceMax ~= row.chance then
			chance = string.format(" (%.3g%% to %.3g%%)", row.chance, row.chanceMax)
		elseif row.chance > 0 then
			chance = string.format(" (%.3g%%)", row.chance)
		end
		return where .. (many and " drops each" or " drops it") .. chance
	elseif row.kind == "special_world_drop" or row.kind == "common_world_item" then
		return "World drop"
	elseif row.kind == "auction_house" then
		-- An auction listing depends on what others sell, so a walkthrough never recommends it.
		-- The item page still lists it under "See all sources".
		return nil
	end
	local prefix = SOURCE_PREFIX[row.kind]
	return prefix
		and (prefix .. (prefix:sub(-1) == " " and (where ~= "" and where or "see item page") or ""))
end

-- The page link and label of a key without its icon, which compares equal for sources that read the same.
local function visibleSourceIdentity(key)
	local kind = key and key:match("^([^:]+):")
	if kind ~= "character" and kind ~= "zone" and kind ~= "item" and kind ~= "quest" then
		return ""
	end
	local name = GameData.name(key)
	if name ~= nil then
		return Format.escape(name)
	end
	local link = Link.resolve(kind, { stablekey = key })
	return link.page and Format.pageLink(link.page, link.text) or ""
end

-- The shown source rows of one item, nearest first, and whether the item page lists more.
local function sourceRows(key, rows, zone)
	if not GameData.item(key) then
		return nil
	end
	local distances = zoneDistances(zone and { zone } or routeZones(rows))
	local candidates, ordered = {}, {}
	local more = false
	local Provenance = require("Module:Erenshor/ItemData/Provenance")
	for _, fact in ipairs(GameData.sources(key)) do
		local nearest, distance = nil, math.huge
		for _, place in ipairs(fact.place_set_key and GameData.places(fact.place_set_key) or {}) do
			local keyOfZone = place.zone_stable_key
			if nearest and keyOfZone and nearest ~= keyOfZone then
				more = true
			end
			local hops = distances[keyOfZone] or math.huge
			if
				keyOfZone
				and (not nearest or hops < distance or hops == distance and keyOfZone < nearest)
			then
				nearest, distance = keyOfZone, hops
			end
			more = more or (place.conditions and place.conditions[1] ~= nil)
		end
		-- A source that only some players can use says so, such as a vendor who sells the item
		-- after a quest. Conditions of other phases stay on the item page, and a quest reward
		-- names its quest, whose page lists the items it takes.
		local available = {}
		for _, gate in ipairs(fact.conditions or {}) do
			if (gate.phase or "availability") ~= "availability" then
				more = true
			elseif gate.gate_key ~= "turnin_items" then
				available[#available + 1] = gate
			end
		end
		local requires = #available > 0 and Provenance.conditions(available, fact) or ""
		local source = fact.source_stable_key
		local id = table.concat(
			{ fact.kind, tostring(source or ""), tostring(nearest or ""), requires },
			"|"
		)
		local row = {
			id = id,
			kind = fact.kind,
			source = source,
			zone = nearest,
			distance = distance,
			chance = fact.probability_min or 0,
			chanceMax = fact.probability_max,
			requires = requires,
			npcDrop = fact.kind == "character_drop" and Link.subtype(source) == "NPC",
		}
		if not candidates[id] or sourceOrder(row, candidates[id]) then
			candidates[id] = row
		end
	end
	for _, choice in pairs(candidates) do
		ordered[#ordered + 1] = choice
	end
	table.sort(ordered, sourceOrder)
	local identity = Provenance.identity
	-- Sources that read the same apart from a known chance are one line with the range of their
	-- chances, such as two enemies of one name in one zone.
	local merged, byPlace = {}, {}
	for _, row in ipairs(ordered) do
		local place = table.concat({
			row.kind,
			visibleSourceIdentity(row.source),
			visibleSourceIdentity(row.zone),
			row.chance > 0 and "chance" or "",
			row.requires,
		}, "|")
		local first = byPlace[place]
		if first then
			first.low = math.min(first.low, row.chance)
			first.high = math.max(first.high, row.chanceMax or row.chance)
		else
			row.low, row.high = row.chance, row.chanceMax or row.chance
			byPlace[place] = row
			merged[#merged + 1] = row
		end
	end
	local shown, seen = {}, {}
	for _, row in ipairs(merged) do
		row.chance, row.chanceMax = row.low, row.high
		local function described(text)
			return text and (row.requires ~= "" and (text .. " " .. row.requires) or text)
		end
		local signature = described(sourceText(row, visibleSourceIdentity))
		if not signature then
			more = true
		elseif not seen[signature] then
			if #shown == 4 then
				more = true
				break
			end
			seen[signature] = true
			row.signature = signature
			row.text = described(sourceText(row, identity))
			row.manyText = described(sourceText(row, identity, true))
			shown[#shown + 1] = row
		end
	end
	local link = Link.resolve("item", { stablekey = key })
	return { rows = shown, more = more, page = link.page, name = link.text or key }
end

-- "Passage 1" and "Passage 2" read as "Passage 1 and 2" when the names share their start.
local function itemNames(names)
	local prefix = names[1]:match("^(.* )") or ""
	for _, name in ipairs(names) do
		while prefix ~= "" and name:sub(1, #prefix) ~= prefix do
			prefix = prefix:sub(1, #prefix - 1):match("^(.* )") or ""
		end
	end
	local rest = {}
	for index, name in ipairs(names) do
		rest[index] = index == 1 and name or name:sub(#prefix + 1)
	end
	if #rest == 1 then
		return rest[1]
	end
	return table.concat(rest, ", ", 1, #rest - 1) .. " and " .. rest[#rest]
end

-- Up to four sources for each item of `keys` (comma-separated). One item reads "drops it"
-- under the step that names it. Items with the same sources share one list under their names.
local function itemSources(keys, rows, zone)
	local groups, byLines = {}, {}
	for key in mw.text.gsplit(keys, ",", true) do
		key = mw.text.trim(key)
		local found = sourceRows(key, rows, zone)
		if not found then
			return message("Missing item sources: " .. key)
		end
		local lines = {}
		for index, row in ipairs(found.rows) do
			lines[index] = row.signature
		end
		local signature = table.concat(lines, "\n") .. (found.more and "\n+" or "")
		local group = byLines[signature]
		if group then
			-- Same-name items, such as variants of one item, are named once.
			if group.names[#group.names] ~= found.name then
				group.names[#group.names + 1] = found.name
			end
		else
			group = { names = { found.name }, found = found }
			byLines[signature] = group
			groups[#groups + 1] = group
		end
	end
	local blocks = {}
	for _, group in ipairs(groups) do
		local many = #group.names > 1
		local out = {}
		if #groups > 1 or many then
			out[1] = "<i>" .. mw.text.nowiki(itemNames(group.names)) .. ":</i>"
		end
		for _, row in ipairs(group.found.rows) do
			out[#out + 1] = many and row.manyText or row.text
		end
		if group.found.more or #group.found.rows == 0 then
			out[#out + 1] = Format.pageLink(group.found.page, "See all sources")
		end
		blocks[#blocks + 1] = '<div class="erenshor-quest-sources">'
			.. table.concat(out, "<br>")
			.. "</div>"
	end
	return table.concat(blocks)
end

local function picture(subject, size)
	if subject then
		local kind = subject:match("^([^:]+):")
		if kind == "character" or kind == "item" then
			local resolved = Link.resolve(kind, { stablekey = subject })
			if resolved.image then
				return string.format(
					"[[File:%s|%dpx|link=%s]]",
					resolved.image,
					size,
					resolved.page or ""
				)
			end
		end
	end
end

function p.renderStep(args)
	local title = Args.resolve(args, "title", nil)
	if not title then
		return message("A quest step needs a title.")
	end
	local subject = Args.resolve(args, "subject", nil)
	local part = Args.resolve(args, "dialogue", nil)
	local sources = Args.resolve(args, "sources", nil)
	local text = Args.resolve(args, "text", "")
	local content = Args.resolve(args, "details", "")
	local details, sourceList = "", ""
	if part == "talk" then
		content = talkDialogue(args, subject)
	end
	if (part and part ~= "talk") or sources then
		local key, problem = questKey(args)
		if not key then
			return message(problem)
		end
		local rows = mw.loadData("Module:Erenshor/Data/Quests")[key]
		if not rows then
			return message("Missing quest data: " .. key)
		end
		if part and part ~= "talk" then
			local source = Args.resolve(
				args,
				"source",
				(part ~= "note" or (subject or ""):match("^item:")) and subject or nil
			)
			content = dialogue(rows, part, source, Args.resolve(args, "variant", nil))
			if content == "" then
				details = message("Missing quest " .. part .. " dialogue: " .. key)
			end
		end
		if sources then
			sourceList = itemSources(sources, rows, Args.resolve(args, "zone", nil))
		end
	end
	if content ~= "" then
		details = '<div class="mw-collapsible mw-collapsed erenshor-quest-foldout"><div><b>'
			.. Args.resolve(args, "detailslabel", part == "note" and "The note" or "Dialogue")
			.. '</b></div><div class="mw-collapsible-content">'
			.. content
			.. "</div></div>"
	end
	local pictured = subject or (sources and mw.text.trim(mw.text.split(sources, ",", true)[1]))
	local image = picture(pictured, 80)
	-- A step the quest completes without is marked, so readers can tell story from requirement.
	local optional = Args.resolve(args, "optional", nil)
	-- The map shows where the step's character stands or where its item comes from.
	local map = subject and Link.mapUrl(subject)
	return '<div class="erenshor-quest-step'
		.. (optional and " erenshor-quest-step-optional" or "")
		.. '">'
		.. (image and '<div class="erenshor-quest-step-picture">' .. image .. "</div>" or "")
		.. '<div class="erenshor-quest-step-content"><div class="erenshor-quest-step-title">'
		.. "<span>"
		.. (optional and '<span class="erenshor-quest-optional">Optional</span> ' or "")
		.. title
		.. "</span>"
		.. (map and ('<span class="erenshor-quest-step-map plainlinks">[' .. map .. " Map]</span>") or "")
		.. "</div>\n"
		.. text
		.. "\n"
		.. sourceList
		.. details
		.. "</div></div>"
end

-- The first sentence of a journal. A sentence that introduces a list, such as "The Ceremonial
-- Flame requires:", takes the listed lines with it, because it says nothing without them.
local function journalSummary(journal)
	local first = journal[1]
	local summary = first and mw.text.trim(first:match("^.-[.!?]%s") or first)
	if summary and summary:sub(-1) == ":" then
		-- Loaded data has no length, so the lines are walked.
		local listed = {}
		for at, line in ipairs(journal) do
			line = mw.text.trim(line)
			if at > 1 and line ~= "" then
				listed[#listed + 1] = line
			end
		end
		summary = summary .. " " .. table.concat(listed, ", ")
	end
	return summary
end

-- The picture of a chain part is the note that starts the quest or the first item it asks
-- for, else the character who gives the quest, else the one who ends it, else the one who
-- hands it out by ending the quest before it.
local function chainPart(rows, data)
	local readItem, required, title, summary, giver, ender = nil, nil, nil, nil, nil, nil
	local variants, gifts = {}, {}
	for _, row in ipairs(rows) do
		if row.sourceKind == "character" and row.source then
			if row.type == "acquisition" then
				giver = giver or row.source.key
			elseif row.type == "completion" then
				ender = ender or row.source.key
			end
		end
		if row.type == "variant" then
			variants[#variants + 1] = row
			title = title or row.resourceTitle
			if not summary and row.journal then
				summary = journalSummary(row.journal)
			end
		elseif row.type == "acquisition" and row.method == "item_read" then
			readItem = readItem or row.source.key
		elseif row.type == "required" then
			required = required or row.item.key
		elseif row.type == "completion" and row.item and not row.mechanic then
			gifts[#gifts + 1] = row
		end
	end
	local rewards = {}
	for index, variant in ipairs(variants) do
		local parts = {}
		local function reward(row)
			parts[#parts + 1] = row.quantity == 1 and entity("item", row.item)
				or quantity(row.quantity, row.item)
		end
		if variant.item then
			reward(variant)
		end
		for _, gift in ipairs(gifts) do
			if not gift.variant or gift.variant == variant.variant then
				reward(gift)
			end
		end
		if variant.experience > 0 then
			parts[#parts + 1] = tostring(variant.experience) .. " experience"
		end
		if variant.gold > 0 then
			parts[#parts + 1] = tostring(variant.gold) .. " gold"
		end
		rewards[index] = list(parts, ", ") or "None"
	end
	if not (readItem or required or giver or ender) then
		for _, prior in ipairs(predecessorTurnIns(rows, data)) do
			if prior.sourceKind == "character" and prior.source then
				giver = prior.source.key
				break
			end
		end
	end
	-- The chain has no row label, so each reward line says what it is.
	return readItem or required or giver or ender,
		title,
		summary,
		combine(rewards, #variants, "Reward option ", "Reward: ")
end

function p.renderChain(args)
	local current, problem = questKey(args)
	if not current then
		return message(problem)
	end
	local data = mw.loadData("Module:Erenshor/Data/Quests")
	if not data[current] then
		return message("Missing quest data: " .. current)
	end
	-- A chain has two quests or more, and a quest alone has none.
	local ordered = {}
	for number, key in ipairs(GameData.chain(current)) do
		ordered[#ordered + 1] = { key = key, number = number }
	end
	if ordered[1] == nil then
		return ""
	end
	-- Where several quests follow the last one, each gets the next number.
	local forkNumber = #ordered + 1
	for _, key in ipairs(GameData.chainFork(current)) do
		ordered[#ordered + 1] = { key = key, number = forkNumber }
	end
	local out = { '<ol class="erenshor-quest-chain">' }
	for _, entry in ipairs(ordered) do
		local key, number = entry.key, entry.number
		local resolved = Link.resolve("quest", { stablekey = key })
		local item, resourceTitle, summary, reward = chainPart(data[key], data)
		local title = resolved.text or resourceTitle
		-- Quests that share a page are named by their own title. When the game gives one the page's
		-- title, or gives two of them the same title, as the two Bellwain's Lost Letters, the catalog
		-- name tells them apart.
		local sharing = resolved.page and Link.pageKeys("quest", resolved.page) or {}
		if #sharing > 1 then
			local own = resourceTitle ~= resolved.page and resourceTitle or nil
			for _, other in ipairs(sharing) do
				if
					own
					and other ~= key
					and data[other]
					and select(2, chainPart(data[other], data)) == own
				then
					own = nil
				end
			end
			title = own or (resolved.record and resolved.record.name) or title
		end
		local name = mw.text.nowiki(title or key)
		local active = key == current
		-- A page names the quest of a summary or picture, because each page of a story shows its own chain.
		local image = picture(Args.resolve(args, "image " .. key, item), 44)
			or "[[File:" .. FALLBACK_IMAGE .. "|44px|link=]]"
		out[#out + 1] = '<li class="erenshor-quest-chain-part'
			.. (active and ' erenshor-quest-chain-current">' or '">')
			.. '<span class="erenshor-quest-chain-number" aria-hidden="true"><span>'
			.. number
			.. '</span></span><div class="erenshor-quest-chain-picture">'
			.. image
			.. "</div><div><b>"
			.. (not active and resolved.page and Format.pageLink(resolved.page, name) or name)
			.. "</b>"
			.. (active and " <small>(this page)</small>" or "")
			.. "<br>"
			.. Args.resolve(args, "summary " .. key, mw.text.nowiki(summary or ""))
			.. (reward and "<br><small>" .. reward .. "</small>" or "")
			.. "</div></li>"
	end
	out[#out + 1] = "</ol>"
	return table.concat(out)
end

function p.step(frame)
	return p.renderStep(Args.parentArgs(frame))
end

function p.chain(frame)
	return p.renderChain(Args.parentArgs(frame))
end

return p
