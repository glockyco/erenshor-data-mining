local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local Link = require("Module:Erenshor/Link")
local p = {}
local CATEGORY = "[[Category:Pages with missing Erenshor quest list data]]"

local function message(text)
	return '<span class="erenshor-missing-data">' .. mw.text.nowiki(text) .. "</span>" .. CATEGORY
end

local function entity(kind, reference, deferIcon)
	if reference.page then
		return Link.render({ kind = kind, stablekey = reference.key, deferIcon = deferIcon })
	end
	return Format.escape(reference.name)
end

local function item(reference, quantity, deferIcon)
	return tostring(quantity) .. " x " .. entity("item", reference, deferIcon)
end

local function sourceOption(row, data)
	if not row.sourceVariant or not row.source then
		return ""
	end
	local count, index = 0, nil
	for _, variant in ipairs(data[row.source.key] or {}) do
		if variant.type == "variant" then
			count = count + 1
			if variant.variant == row.sourceVariant then
				index = count
			end
		end
	end
	return count > 1 and index and (" (option " .. tostring(index) .. ")") or ""
end

local function route(row, data)
	local methods = {
		dialog = "Talk to ",
		item_read = "Read ",
		zone_entry = "Enter ",
		quest_chain = "Complete ",
		partial_turnin = "Partial item turn-in to ",
		item_turnin = "Item turn-in to ",
		talk = "Talk to ",
		read = "Read ",
		zone = "Enter ",
		chain = "Complete ",
		death = "Defeat ",
		shout = "Shout to ",
	}
	local text = (methods[row.method] or "Event")
		.. (row.source and entity(row.sourceKind, row.source) or "")
		.. sourceOption(row, data)
	if row.keywords then
		text = text .. ' ("' .. Format.escape(row.keywords) .. '")'
	end
	if row.prerequisites then
		local quests = {}
		for _, reference in ipairs(row.prerequisites) do
			table.insert(quests, entity("quest", reference))
		end
		text = text .. ". Requires " .. mw.text.listToText(quests)
	end
	if row.notOwnedItem then
		text = text .. ". Without " .. entity("item", row.notOwnedItem)
	end
	if row.blockedByQuest then
		text = text .. ". Before completing " .. entity("quest", row.blockedByQuest)
	end
	if row.furniture then
		text = text
			.. ". Requires "
			.. entity("item", row.furniture)
			.. " in room "
			.. Format.escape(row.room)
	end
	if row.note then
		text = text .. " (" .. Format.escape(string.gsub(row.note, "^[%w_]+%.cs %- ", "")) .. ")"
	end
	return text
end

local ROUTE_FIELDS = {
	"method",
	"source",
	"sourceKind",
	"sourceVariant",
	"keywords",
	"prerequisites",
	"notOwnedItem",
	"blockedByQuest",
	"furniture",
	"room",
	"note",
	"item",
	"quantity",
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

local function uniqueRoutes(rows, kind, variant)
	local routes = {}
	for _, row in ipairs(rows) do
		if row.type == kind and (row.variant == nil or row.variant == variant) then
			local duplicate = false
			for _, previous in ipairs(routes) do
				local same = true
				for _, field in ipairs(ROUTE_FIELDS) do
					local left, right = identity(row[field]), identity(previous[field])
					if left ~= right then
						same = false
						break
					end
				end
				if same then
					duplicate = true
					break
				end
			end
			if not duplicate then
				table.insert(routes, row)
			end
		end
	end
	return routes
end

local function requirements(rows, variant)
	local grouped, order = {}, {}
	for _, row in ipairs(rows) do
		if row.type == "required" and row.variant == variant.variant then
			local key = row.item.key
			if grouped[key] == nil then
				grouped[key] = { reference = row.item, quantity = 0 }
				table.insert(order, key)
			end
			grouped[key].quantity = grouped[key].quantity + row.quantity
		end
	end
	local text = {}
	for _, key in ipairs(order) do
		local count = grouped[key].quantity
		local entry = item(grouped[key].reference, count)
		-- The turn-in takes the items and hands one back as its reward.
		if variant.returnsItem and variant.returnsItem.key == key then
			entry = entry .. (count == 1 and " (you keep it)" or " (you keep one)")
		end
		table.insert(text, entry)
	end
	return #text > 0 and table.concat(text, "<br>and ") or "None"
end

-- Compare game data before rendering. Icon template strip markers are unique
-- even when two different turn-ins give exactly the same item.
local function bundleFor(variant, completion)
	if completion.method == "item_turnin" and variant.rewardMethod == "item_turnin" then
		return variant.experience, variant.gold, variant.item, variant.quantity
	end
	return 0, 0, completion.item, completion.quantity
end

local function rewards(variant, completion, concise)
	local xp, gold, ref, qty = bundleFor(variant, completion)
	local text = {}
	if xp ~= 0 then
		table.insert(text, tostring(xp) .. (concise and " XP" or " experience"))
	end
	if gold ~= 0 then
		table.insert(text, tostring(gold) .. " gold")
	end
	if ref then
		local prize = concise and qty == 1 and entity("item", ref, true) or item(ref, qty, concise)
		if concise and #text > 0 then
			return prize .. ' <span class="jr-pay">' .. table.concat(text, ", ") .. "</span>"
		end
		table.insert(text, prize)
	end
	return #text > 0 and table.concat(text, ", ")
		or (concise and "—" or "No experience, gold, or item reward.")
end

local function addOutcome(results, seen, variant, finish, concise)
	local xp, gold, ref, qty = bundleFor(variant, finish)
	local id = table.concat({ xp, gold, ref and qty or 0, ref and ref.key or "" }, "|")
	if not seen[id] then
		table.insert(results, rewards(variant, finish, concise))
		seen[id] = true
	end
	return ref
end

function p.render(args, data)
	args = args or {}
	data = data or mw.loadData("Module:Erenshor/Data/Quests")
	local requested = Args.resolve(args, "stablekey", nil)
	if requested and data[requested] == nil then
		return message("Missing quest list data: " .. requested)
	end
	local keys = {}
	for key in pairs(data) do
		if requested == nil or key == requested then
			table.insert(keys, key)
		end
	end
	if #keys == 0 then
		return message("Missing quest list data. Report this at Erenshor Wiki:Game Data.")
	end
	table.sort(keys, function(a, b)
		local left = string.lower(Link.resolve("quest", { stablekey = a }).text)
		local right = string.lower(Link.resolve("quest", { stablekey = b }).text)
		return left < right or (left == right and a < b)
	end)
	local out = {
		"Options are alternatives. Required items within one option are all needed. Rewards belong to the listed completion route.",
		'{| class="wikitable sortable erenshor-quest-list"\n! Quest !! Start !! Required items !! Completion and rewards',
	}
	for _, key in ipairs(keys) do
		local rows, variants = data[key], {}
		for _, row in ipairs(rows) do
			if row.type == "variant" then
				table.insert(variants, row)
			end
		end
		if #variants == 0 then
			return message("Missing quest variants: " .. key)
		end
		for index, variant in ipairs(variants) do
			local starts, outcomes = {}, {}
			for _, row in ipairs(uniqueRoutes(rows, "acquisition", variant.variant)) do
				table.insert(starts, route(row, data))
			end
			for _, row in ipairs(uniqueRoutes(rows, "completion", variant.variant)) do
				local text = route(row, data) .. ": " .. rewards(variant, row)
				if row.method == "item_turnin" then
					text = text .. (variant.repeatable and " (repeatable)" or " (not repeatable)")
				end
				table.insert(outcomes, '<div class="erenshor-quest-outcome">' .. text .. "</div>")
			end
			if #outcomes == 0 then
				table.insert(outcomes, "No experience, gold, or item reward.")
			end
			table.insert(out, "|-")
			table.insert(
				out,
				"| "
					.. Link.render({ kind = "quest", stablekey = key })
					.. (#variants > 1 and ("<br>Option " .. tostring(index)) or "")
			)
			table.insert(
				out,
				"| " .. (#starts > 0 and table.concat(starts, "<br>or ") or "None recorded")
			)
			table.insert(out, '| class="erenshor-quest-required" | ' .. requirements(rows, variant))
			table.insert(
				out,
				'| class="erenshor-quest-outcomes" | ' .. table.concat(outcomes, "<br>or ")
			)
		end
	end
	table.insert(out, "|}")
	return table.concat(out, "\n")
end

function p.list(frame)
	return p.render(Args.parentArgs(frame))
end

-- Editors group quests by page. One page can represent several resources.
local function indexEntry(group, key, rows, anchor, rune)
	local starts, results, seen = {}, {}, {}
	local repeatable = false
	for _, variant in ipairs(rows) do
		if variant.type == "variant" then
			for _, start in ipairs(uniqueRoutes(rows, "acquisition", variant.variant)) do
				if start.source and not seen[start.source.key] then
					seen[start.source.key] = true
					table.insert(starts, entity(start.sourceKind, start.source))
				end
			end
			for _, finish in ipairs(uniqueRoutes(rows, "completion", variant.variant)) do
				addOutcome(results, seen, variant, finish, false)
				if finish.method == "item_turnin" and variant.repeatable then
					repeatable = true
				end
			end
		end
	end
	local row = group
		:tag("div")
		:addClass("eh-row eh-quest")
		:attr("data-repeat", repeatable and "yes" or "no")
	if anchor then
		row:attr("id", anchor)
	end
	local title = row:tag("div"):addClass("eh-title")
	if rune then
		title:tag("strong"):wikitext(Format.escape(Link.resolve("quest", { stablekey = key }).text))
		row:tag("div"):addClass("eh-rewards"):wikitext("Activate with [[" .. rune .. "]]")
		return
	end
	title:tag("strong"):wikitext(Link.render({ kind = "quest", stablekey = key }))
	if repeatable then
		title:tag("small"):wikitext("Repeatable")
	end
	if #starts > 0 then
		title:tag("span"):addClass("eh-source"):wikitext("From " .. table.concat(starts, " or "))
	end
	row:tag("div")
		:addClass("eh-rewards")
		:wikitext(#results == 0 and "—" or table.concat(results, "<br>or "))
end

function p.directory(frame)
	local data = mw.loadData("Module:Erenshor/Data/Quests")
	local pages, used = {}, {}
	for key in pairs(data) do
		local page = Link.resolve("quest", { stablekey = key }).page
		pages[page] = pages[page] or {}
		table.insert(pages[page], key)
	end
	for _, keys in pairs(pages) do
		table.sort(keys)
	end
	local root = mw.html.create("div")
	local function section(name)
		local group = root:tag("div"):addClass("eh-group")
		local heading = group:tag("h2")
		local target = name:gsub(" %(3%)$", ""):gsub("Stowaway's Step · ", "")
		if name == "Shivering Step" then
			heading:tag("span"):attr("id", "Event_Quests")
		end
		if name == "Stowaway's Step · Docks" then
			heading:tag("span"):attr("id", "Stowaway's_Step")
		end
		if name:find(" · ") then
			heading:tag("span"):attr("id", target)
		end
		if target == "Duskenlight Coast" then
			target = "The Duskenlight Coast"
		end
		if target == "Raid Quests" then
			group:attr("id", "Raid_Quests")
			heading:wikitext("[[Raids|Raid quests]]")
		elseif target == "Other quests" or target == "Island" then
			heading:wikitext(name)
		else
			heading:wikitext("[[" .. target .. "|" .. name .. "]]")
		end
		return group
	end
	for _, arg in ipairs(frame.args) do
		local group, anchor
		for line in mw.text.gsplit(arg, "\n", true) do
			-- Portal unlocks are journal entries without separate articles.
			local entry, rune = line:match("^(.-) > (.+)$")
			local page = mw.text.trim(entry or line)
			if page ~= "" then
				if not group then
					group = section(page)
				elseif page:sub(1, 1) == "@" then
					anchor = page:sub(2)
				elseif pages[page] then
					for _, key in ipairs(pages[page]) do
						indexEntry(group, key, data[key], anchor, rune)
						anchor = nil
					end
					used[page] = true
				else
					group
						:tag("div")
						:addClass("eh-row")
						:wikitext(message("Check quest title: " .. page))
				end
			end
		end
	end
	local other = {}
	for page in pairs(pages) do
		if not used[page] then
			table.insert(other, page)
		end
	end
	table.sort(other)
	local group = section("Other quests")
	for _, page in ipairs(other) do
		for _, key in ipairs(pages[page]) do
			indexEntry(group, key, data[key])
		end
	end
	return tostring(root)
end

-- A scripted follow-up starts where its specific parent resource finishes.
-- An unscoped finish is safe only when the parent has one resource.
local function routeZones(r, data)
	if r.method == "quest_chain" and r.sourceKind == "quest" and r.source and r.sourceVariant then
		local parent = data[r.source.key] or {}
		local variants, matched = 0, false
		for _, row in ipairs(parent) do
			if row.type == "variant" then
				variants = variants + 1
				matched = matched or row.variant == r.sourceVariant
			end
		end
		local locations = {}
		if matched then
			for _, row in ipairs(parent) do
				if
					row.type == "completion"
					and (row.variant == r.sourceVariant or (not row.variant and variants == 1))
				then
					for _, zone in
						ipairs(row.zones or (row.sourceKind == "zone" and { row.source }) or {})
					do
						table.insert(locations, zone)
					end
				end
			end
		end
		return locations
	end
	return r.zones or (r.sourceKind == "zone" and { r.source }) or {}
end

-- Prefer a single start location. Only fall back to a turn-in when no
-- acquisition location is known. Never pick an arbitrary alternative.
local function journalArea(rows, data)
	for _, kind in ipairs({ "acquisition", "completion" }) do
		local found
		for _, r in ipairs(rows) do
			if r.type == kind then
				for _, z in ipairs(routeZones(r, data)) do
					if found and found ~= z.key then
						return "other"
					end
					found = z.key
				end
			end
		end
		if found then
			return found
		end
	end
	return "other"
end

-- One item can occupy many slots. Sum within a resource, never across options.
local function journalItems(rows, variant)
	local list, byKey = {}, {}
	for _, r in ipairs(rows) do
		if r.type == "required" and r.variant == variant.variant then
			local id = r.item.key
			if not byKey[id] then
				byKey[id] = { item = r.item, count = 0 }
				table.insert(list, byKey[id])
			end
			byKey[id].count = byKey[id].count + r.quantity
		end
	end
	local text = {}
	for _, slot in ipairs(list) do
		table.insert(
			text,
			(slot.count > 1 and slot.count .. " × " or "") .. entity("item", slot.item, true)
		)
	end
	if #text <= 1 then
		return text[1] or "", false
	end
	local bundle = mw.html.create("span"):addClass("jr-bundle")
	for _, item in ipairs(text) do
		bundle:tag("span"):addClass("jr-component"):wikitext(item)
	end
	return tostring(bundle), true
end

local function actionText(route, items, multiple)
	if route.method == "scripted" then
		local note = (route.note or "Triggered by an event"):gsub("^[%w_]+%.cs %- ", "")
		return Format.escape(note:gsub("^%l", string.upper))
	end
	local verbs = {
		dialog = "Talk to ",
		talk = "Talk to ",
		item_read = "Read ",
		read = "Read ",
		zone_entry = "Enter ",
		zone = "Enter ",
		quest_chain = "Complete ",
		chain = "Complete ",
		death = "Defeat ",
		shout = "Shout to ",
		partial_turnin = "Start a turn-in with ",
	}
	local target = entity(route.sourceKind, route.source, true)
	if route.method ~= "item_turnin" then
		return (verbs[route.method] or "") .. target
	end
	if multiple then
		return "Bring to " .. target .. items
	end
	if items ~= "" then
		return "Bring " .. items .. " to " .. target
	end
	return "Turn in items to " .. target
end

-- Keep reading order separate from the set of places where a player can act.
local function indexPlaces(groups, byArea, data, objectives, zones, warn)
	local ordered, quests = {}, {}
	for _, group in ipairs(groups) do
		group.members = {}
		for _, entry in ipairs(group.entries) do
			local key = entry.key
			if not quests[key] then
				quests[key] = { home = group, places = {}, rune = entry.rune }
				table.insert(ordered, key)
			end
			group.members[key] = entry
		end
	end
	local function place(quest, id)
		quest.places[id] = quest.places[id] or {}
		return quest.places[id]
	end
	for line in mw.text.gsplit(objectives or "", "\n", true) do
		if mw.text.trim(line) ~= "" then
			local key, id, note = mw.text.trim(line):match("^(quest:.-) > (zone:.-) > (.+)$")
			if not quests[key] or not zones[id] or place(quests[key], id).note then
				warn("Check quest objective: " .. line)
			else
				place(quests[key], id).note = note
			end
		end
	end
	for _, key in ipairs(ordered) do
		local quest = quests[key]
		for _, r in ipairs(data[key]) do
			if r.type == "acquisition" or r.type == "completion" then
				for _, z in ipairs(routeZones(r, data)) do
					if zones[z.key] then
						place(quest, z.key)[r.type] = true
					else
						warn("Unknown route zone for " .. key .. ": " .. z.key)
					end
				end
			end
		end
		local ids, starts = {}, {}
		for id in pairs(quest.places) do
			table.insert(ids, id)
		end
		table.sort(ids)
		for _, id in ipairs(ids) do
			if quest.places[id].acquisition then
				table.insert(starts, Link.resolve("zone", { stablekey = id }).text)
			end
			if not byArea[id] then
				local group = { id = id, pic = "Quests.png", entries = {}, members = {} }
				byArea[id] = group
				table.insert(groups, group)
			end
			local group = byArea[id]
			if not group.members[key] then
				local visit = { key = key, anchors = {}, rune = quest.rune }
				group.members[key] = visit
				table.insert(group.entries, visit)
			end
		end
		quest.starts = table.concat(starts, " or ")
	end
	for _, group in ipairs(groups) do
		for _, entry in ipairs(group.entries) do
			local quest = quests[entry.key]
			entry.secondary = group ~= quest.home
			local here = quest.places[group.id] or {}
			local context = {}
			if here.note then
				table.insert(context, here.note)
			elseif entry.secondary then
				if here.acquisition then
					table.insert(context, "Starts here")
				elseif here.completion then
					table.insert(context, "Can finish here")
				end
			end
			if not here.acquisition and quest.starts ~= "" then
				entry.origin = quest.starts
				table.insert(context, "Starts in " .. quest.starts)
			end
			entry.context = table.concat(context, " · ")
		end
	end
end

local function journalRow(parent, entry, data, following)
	local key = entry.key
	if entry.secondary then
		local visit = parent:tag("div"):addClass("jr-visit"):attr("data-quest", key)
		visit:wikitext(Link.render({ kind = "quest", stablekey = key }))
		visit:tag("div"):addClass("jr-context"):wikitext(Format.escape(entry.context))
		for _, variant in ipairs(data[key]) do
			if variant.type == "variant" and variant.repeatable then
				return true
			end
		end
		return false
	end
	local row = parent:tag("div"):addClass("jr-row"):attr("data-quest", key)
	for _, anchor in ipairs(entry.anchors or {}) do
		row:tag("span"):attr("id", anchor):addClass("jr-anchor")
	end
	local art = row:tag("div"):addClass("jr-art")
	local info = row:tag("div"):addClass("jr-info")
	local title = info:tag("div"):addClass("jr-name")
	local task = row:tag("div"):addClass("jr-task")
	if entry.context ~= "" then
		info:tag("div"):addClass("jr-context"):wikitext(Format.escape(entry.context))
	end
	if entry.rune then
		title:wikitext(Format.escape(Link.resolve("quest", { stablekey = key }).text))
		art:wikitext("[[File:Quests.png|60px|link=|alt=]]")
		task:tag("div"):addClass("jr-action"):wikitext("Activate with [[" .. entry.rune .. "]]")

		return
	end
	title:wikitext(Link.render({ kind = "quest", stablekey = key }))
	local starts, outcomes, seen = {}, {}, {}
	local needs, unlocks, steps = {}, {}, {}
	local alternateZone, limitedGift, stepMethod
	local function append(list, text)
		if not seen[text] then
			table.insert(list, text)
			seen[text] = true
		end
	end
	local rows = data[key]
	local repeats = false
	local image
	local clues = {}
	for _, r in ipairs(rows) do
		if r.type == "required" then
			append(clues, r.item.name)
		elseif r.type == "completion" and r.source then
			append(clues, r.source.name)
		end
	end
	row:attr("data-clues", table.concat(clues, " · "))
	for _, variant in ipairs(rows) do
		if variant.type == "variant" then
			local actions = uniqueRoutes(rows, "acquisition", variant.variant)
			local finishes = uniqueRoutes(rows, "completion", variant.variant)
			local items, multiple = journalItems(rows, variant)
			local shown = false
			if variant.unlocksItem then
				append(unlocks, entity("item", variant.unlocksItem, true))
			end
			for _, r in ipairs(#actions > 0 and actions or finishes) do
				if r.method == "item_turnin" then
					shown = true
				end
				if
					not image
					and (r.sourceKind == "character" or r.sourceKind == "item")
					and r.source
				then
					image = Link.resolve(r.sourceKind, { stablekey = r.source.key }).image
					if image and r.sourceKind == "character" then
						art:addClass("jr-face")
					end
				end
				append(starts, actionText(r, items, multiple))
			end
			for _, r in ipairs(finishes) do
				if r.method == "item_turnin" then
					if variant.repeatable then
						repeats = true
					end
					if not shown and items ~= "" then
						append(needs, items)
					end
				end
				local prize = addOutcome(outcomes, seen, variant, r, true)
				-- Describe the actual route when entering a zone bypasses a one-time gift.
				if
					r.method == "talk"
					and prize
					and r.notOwnedItem
					and r.notOwnedItem.key == prize.key
				then
					limitedGift = r
				elseif r.method == "zone" and not prize then
					alternateZone = r
				end
				if
					#actions > 0
					and r.source
					and (r.method == "read" or r.method == "zone" or r.method == "talk")
				then
					if not stepMethod then
						stepMethod = r.method
					end
					if r.method ~= stepMethod then
						stepMethod = "mixed"
					end
					append(steps, entity(r.sourceKind, r.source, true))
				end
				if prize then
					row:attr("data-prize", "yes")
					local kind = Link.subtype(prize.key)
					if kind == "weapon" or kind == "armor" or kind == "aura" or kind == "charm" then
						row:attr("data-gear", "yes")
					end
				end
			end
		end
	end
	if repeats then
		row:attr("data-repeat", "yes")
		title
			:tag("span")
			:attr("title", "Repeatable")
			:attr("aria-label", "Repeatable")
			:wikitext(" ↻")
	end
	local fallback = "Start unknown"
	if #starts == 0 and require("Module:Erenshor/GameData").unreachable(key) then
		fallback = "Cannot be completed"
	end
	if #outcomes == 2 and alternateZone and limitedGift then
		local gift = outcomes[1] == "—" and outcomes[2] or outcomes[1]
		outcomes = {
			gift
				.. " from "
				.. entity(limitedGift.sourceKind, limitedGift.source, true)
				.. " if you don't already have it.",
		}
		stepMethod = "alternative"
		steps = {
			actionText(limitedGift, "")
				.. " or enter "
				.. entity(alternateZone.sourceKind, alternateZone.source, true),
		}
	elseif #outcomes > 1 then
		for i, v in ipairs(outcomes) do
			if v == "—" then
				outcomes[i] = "no item, gold or XP on this route"
			end
		end
	end
	art:wikitext("[[File:" .. (image or "Quests.png") .. "|110px|link=|alt=]]")
	task:tag("div")
		:addClass("jr-action")
		:wikitext(#starts > 0 and table.concat(starts, " or ") or fallback)
	if #needs > 0 then
		local required = task:tag("div"):addClass("jr-needs")
		required:tag("span"):addClass("jr-verb"):wikitext("Bring ")
		required:tag("span"):addClass("jr-items"):wikitext(table.concat(needs, " or "))
	elseif #steps > 0 and stepMethod ~= "mixed" then
		local verbs = { read = "Read ", zone = "Enter ", talk = "Talk to ", alternative = "" }
		task:tag("div")
			:addClass("jr-finish")
			:wikitext(verbs[stepMethod] .. table.concat(steps, " or "))
	end
	if following then
		local links = {}
		for _, id in ipairs(following) do
			table.insert(links, Link.render({ kind = "quest", stablekey = id }))
		end
		info:tag("div"):addClass("jr-next"):wikitext("May lead to " .. table.concat(links, " or "))
	end
	local hasReward = #outcomes > 0 and outcomes[1] ~= "—"
	if hasReward or #unlocks > 0 then
		local benefits = row:tag("div"):addClass("jr-benefits")
		benefits:tag("span"):addClass("jr-label"):wikitext("Rewards")
		local details = benefits:tag("div"):addClass("jr-details")
		if hasReward then
			local reward = details:tag("div"):addClass("jr-reward")
			for i, outcome in ipairs(outcomes) do
				reward:tag("div"):wikitext((i > 1 and "or " or "") .. outcome)
			end
		end
		if #unlocks > 0 then
			row:attr("data-unlock", "yes")
			details
				:tag("div")
				:addClass("jr-unlock")
				:wikitext("Vendor unlock · " .. table.concat(unlocks, " or "))
		end
	end
	return repeats
end

-- An article may cover several scenes. Keep each destination distinct,
-- particularly the numbered portals and both sides of Azynthi's Garden.
local function articleLinks(groups, mode)
	local title = mw.title.getCurrentTitle().text
	local links, origins, order = {}, {}, {}
	for _, group in ipairs(groups) do
		if group.id:sub(1, 5) == "zone:" and #group.entries > 0 then
			local zone = Link.resolve("zone", { stablekey = group.id })
			if zone.page == title then
				local n = #group.entries
				local label = n .. (n == 1 and " quest" or " quests")
				if zone.text ~= title then
					label = zone.text .. " (" .. n .. ")"
				elseif mode == "section" then
					label = "View " .. label .. " in the Quest Journal →"
				end
				table.insert(links, "[[Quests#" .. zone.text .. "|" .. label .. "]]")
				for _, entry in ipairs(group.entries) do
					if entry.origin and mode == "section" then
						if not origins[entry.origin] then
							table.insert(order, entry.origin)
							origins[entry.origin] = {}
						end
						table.insert(
							origins[entry.origin],
							Link.render({ kind = "quest", stablekey = entry.key })
						)
					end
				end
			end
		end
	end
	if #links == 0 then
		return "[[Quests#By_zone|Quests by zone]]"
	end
	if mode == "links" then
		return table.concat(links, " · ")
	end
	local block = mw.html.create("div"):addClass("zg-related")
	if #order > 0 then
		block:tag("h3"):wikitext("Quests that start elsewhere")
	end
	for _, origin in ipairs(order) do
		local line = block:tag("div")
		line:tag("strong"):wikitext(Format.escape(origin))
		line:tag("span"):wikitext(table.concat(origins[origin], " · "))
	end
	block:tag("div"):addClass("zg-journal"):wikitext(table.concat(links, " · "))
	return tostring(block)
end

function p.journal(frame)
	local data = mw.loadData("Module:Erenshor/Data/Quests")
	local zones = {}
	local issues, reported = {}, {}
	local function warn(text)
		if not reported[text] then
			reported[text] = true
			table.insert(issues, text)
		end
	end
	for id, rows in pairs(mw.loadData("Module:Erenshor/Data/Zones")) do
		local zone = Link.resolve("zone", { stablekey = id })
		if zone.page and zone.text then
			zones[id] = rows
		else
			warn("Missing zone link: " .. id)
		end
	end
	local pages, used, groups, byArea = {}, {}, {}, {}
	-- Invert actual assignments, including scripted acquisitions. Prerequisites
	-- and completing another active quest do not assign a follow-up.
	local following = {}
	for key, rows in pairs(data) do
		local parents = {}
		for _, r in ipairs(rows) do
			if
				r.type == "acquisition"
				and r.method == "quest_chain"
				and r.sourceKind == "quest"
				and r.source
			then
				local source = r.source.key
				if not parents[source] and source ~= key then
					following[source] = following[source] or {}
					table.insert(following[source], key)
					parents[source] = true
				end
			end
		end
		local page = Link.resolve("quest", { stablekey = key }).page
		if page then
			pages[page] = pages[page] or {}
			table.insert(pages[page], key)
		else
			warn("Missing quest link: " .. key)
			used[key] = true
		end
	end
	for _, keys in pairs(pages) do
		table.sort(keys)
	end
	for _, keys in pairs(following) do
		table.sort(keys)
	end
	for _, arg in ipairs(frame.args) do
		local group, anchors = nil, {}
		for raw in mw.text.gsplit(arg, "\n", true) do
			local line = mw.text.trim(raw)
			if line ~= "" then
				if not group then
					local id, pic = line:match("^([^;]+);(.*)$")
					if
						not id
						or byArea[id]
						or (id ~= "raid" and id ~= "other" and not zones[id])
					then
						warn("Invalid journal area: " .. line)
						break
					end
					group = { id = id, pic = pic, entries = {} }
					table.insert(groups, group)
					byArea[id] = group
				elseif line:sub(1, 1) == "@" then
					table.insert(anchors, line:sub(2))
				else
					local page, rune = line:match("^(.-) > (.+)$")
					page = page or line
					if not pages[page] then
						warn("Check quest title: " .. page)
					end
					for _, key in ipairs(pages[page] or {}) do
						if used[key] then
							warn("Duplicate quest home in " .. group.id .. ": " .. key)
						else
							table.insert(
								group.entries,
								{ key = key, rune = rune, anchors = anchors }
							)
							used[key] = true
							anchors = {}
						end
					end
					anchors = {}
				end
			end
		end
	end
	if not byArea.other then
		warn("Restore the fallback area named other.")
		byArea.other = { id = "other", pic = "Quests.png", entries = {} }
		table.insert(groups, byArea.other)
	end
	local rest = {}
	for key in pairs(data) do
		if not used[key] then
			table.insert(rest, key)
		end
	end
	table.sort(rest)
	for _, key in ipairs(rest) do
		local group = byArea[journalArea(data[key], data)] or byArea.other
		table.insert(group.entries, { key = key })
	end
	indexPlaces(groups, byArea, data, frame.args.objectives, zones, warn)
	-- Report errors once on the Journal, never inside every zone infobox.
	if frame.args.article == "links" or frame.args.article == "section" then
		return articleLinks(groups, frame.args.article)
	end
	-- Pass the actual journal entries to the directory. A zone is credited only
	-- for its own section, never for a general raid or unassigned listing.
	if frame.args.directory == "yes" then
		local params = { explorer = "yes" }
		for _, group in ipairs(groups) do
			if group.id:sub(1, 5) == "zone:" then
				local names = {}
				for _, entry in ipairs(group.entries) do
					table.insert(names, Link.resolve("quest", { stablekey = entry.key }).text)
				end
				params[group.id] = table.concat(names, "\n")
			end
		end
		return frame:expandTemplate({ title = "Zone directory", args = params })
	end
	local root = mw.html.create("div")
	local nav = root:tag("div"):addClass("jr-areas")
	local types = { raid = "Raid quests", other = "Other quests" }
	local sections = {}
	for _, section in ipairs({
		{ "Outdoor", "Outdoor zones" },
		{ "Dungeon", "Dungeons" },
		{ "Raid", "Raids" },
		{ "Event", "Events" },
		{ "Other", "More quests" },
	}) do
		local block = nav:tag("div"):addClass("jr-section")
		block:tag("h2"):wikitext(section[2])
		sections[section[1]] = block:tag("div"):addClass("jr-grid")
	end
	root:tag("div"):attr("id", "List_of_Quests")
	for _, group in ipairs(groups) do
		if #group.entries > 0 then
			local id = group.id
			local zone = not types[id] and Link.resolve("zone", { stablekey = id })
			local name = types[id] or zone.text
			local slug = (name:gsub(" ", "_"))
			local kind = id == "raid" and "Raid" or "Other"
			for _, summary in ipairs(zones[id] or {}) do
				if summary.type == "summary" then
					kind = summary.zoneType
				end
			end
			local card = sections[kind]:tag("div"):addClass("jr-area")
			if group.pic ~= "" then
				card:wikitext("[[File:" .. group.pic .. "|360px|link=|alt=]]")
			end
			card:tag("span"):wikitext("[[#" .. slug .. "|" .. name .. "]]")

			local panel = root:tag("div"):addClass("jr-panel"):attr("data-area", name)
			local heading = panel:tag("h2")
			if kind == "Event" then
				panel:attr("data-category", "Event_Quests")
			elseif kind == "Raid" then
				panel:attr("data-category", "Raid_Quests")
			end
			if id == "zone:shiveringstep" then
				heading:tag("span"):attr("id", "Event_Quests")
			end
			if id == "raid" then
				heading:tag("span"):attr("id", "Raid_Quests")
			end
			heading:wikitext(zone and "[[" .. zone.page .. "|" .. name .. "]]" or name)
			if group.pic ~= "" then
				heading
					:tag("span")
					:addClass("jr-scene")
					:wikitext("[[File:" .. group.pic .. "|360px|link=|alt=]]")
			end
			local columns = panel:tag("div"):addClass("jr-columns")
			for _, label in ipairs({ "Quest", "Quest steps", "Rewards" }) do
				columns:tag("strong"):wikitext(label)
			end
			local count = 0
			for _, entry in ipairs(group.entries) do
				if journalRow(panel, entry, data, following[entry.key]) then
					count = count + 1
				end
			end
			local n = #group.entries
			local summary = card:tag("small"):wikitext(n .. (n == 1 and " quest" or " quests"))
			if count > 0 then
				summary
					:tag("span")
					:attr("title", "Repeatable quests")
					:attr("aria-label", count .. " repeatable")
					:wikitext(" · ↻ " .. count)
			end
		end
	end
	if #issues > 0 then
		table.sort(issues)
		local report = root:tag("div"):addClass("jr-maintenance")
		report:wikitext("Editors: check [[Template:Quest areas]] against the current game export.")
		local list = report:tag("ul")
		for _, issue in ipairs(issues) do
			list:tag("li"):wikitext(message(issue))
		end
	end
	return tostring(root)
end

return p
