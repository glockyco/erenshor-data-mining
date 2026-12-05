local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local GameData = require("Module:Erenshor/GameData")
local Link = require("Module:Erenshor/Link")
local Details = require("Module:Erenshor/ItemData/Details")
local Provenance = require("Module:Erenshor/ItemData/Provenance")

local p = {}
p.EDITOR_FIELDS = { type = true, questsource = true, relatedquest = true, othersource = true }
local INVALID = "[[Category:Item data calls with invalid identities]]"
local UNSUPPORTED = "[[Category:Item data calls with unsupported parameters]]"
local COVERED = "[[Category:Item data notes covered by game data]]"

local function arguments(frame)
	local out = {}
	for key, v in pairs(Args.parentArgs(frame)) do
		out[key] = v
	end
	for key, v in pairs(frame.args or {}) do
		out[key] = v
	end
	return out
end

local function attribute(value)
	return Format.escape(value):gsub('"', "&quot;")
end

local function properties(row)
	local out = {}
	for _, pair in ipairs({
		{ "stackable", "Stackable" },
		{ "unique", "Unique" },
		{ "relic", "Relic" },
		{ "noTradeNoDestroy", "Cannot trade or destroy" },
		{ "playerCannotSell", "Cannot be sold" },
		{ "disposable", "Consumed on use" },
		{ "mustBeEquippedToClick", "Must equip to cast" },
		{ "rareItem", "Rare item" },
		{ "fuelSource", "Fuel source" },
		{ "auctionable", "Auctionable" },
		{ "unavailableToSimPlayers", "Unavailable to simulated players" },
	}) do
		if row[pair[1]] then
			out[#out + 1] = pair[2]
		end
	end
	if row.fuelLevel ~= nil and row.fuelSource then
		out[#out + 1] = "Fuel level: " .. tostring(row.fuelLevel)
	end
	if (row.mining or 0) > 0 then
		out[#out + 1] = "Mining power: " .. tostring(row.mining)
	end
	if row.cosmeticEffect then
		out[#out + 1] = "Cosmetic: " .. tostring(row.cosmeticEffect):gsub("_", " ")
	end
	return table.concat(out, "<br />")
end

local function invalid(key)
	return '<span class="error item-data-invalid">ItemData requires one current item stablekey: '
		.. Format.escape(tostring(key or ""))
		.. "</span>"
		.. INVALID
end

-- The source row that a use yields.
function p.outcome(use)
	local owner = GameData.outcomeItem(use.outcome_key)
	if type(owner) ~= "string" then
		error("Missing canonical ItemData outcome owner: " .. tostring(use.outcome_key), 2)
	end
	for _, outcome in ipairs(GameData.sources(owner)) do
		if outcome.source_key == use.outcome_key then
			return outcome
		end
	end
	error("Missing canonical ItemData outcome: " .. tostring(use.outcome_key), 2)
end

local function classifications(row, usages)
	local labels = { row.type or "Item" }
	if row.assignQuestOnRead or row.completeQuestOnRead then
		labels[#labels + 1] = "[[Quest Items|Quest Item]]"
	end
	local quest, crafting = false, false
	for _, use in ipairs(usages) do
		if use.kind == "quest_requirement" then
			quest = true
		end
		if use.kind == "crafting_material" then
			crafting = true
		end
	end
	if quest and not row.assignQuestOnRead and not row.completeQuestOnRead then
		labels[#labels + 1] = "[[Quest Items|Quest Item]]"
	end
	if crafting then
		labels[#labels + 1] = "[[Crafting]]"
	end
	return table.concat(labels, ", ")
end

local function infobox(frame, row, usages)
	local aliases = {}
	for _, alias in ipairs(row.aliases or {}) do
		aliases[#aliases + 1] = alias
	end
	local args = {
		title = row.name,
		stablekey = row.stableKey,
		icon = Details.existingFile(frame, row.icon),
		screenshot = row.screenshot or "",
		type = classifications(row, usages),
		aka = table.concat(aliases, ", "),
		classes = Link.join(row.classLinks),
		effects = Details.effectLinks(row),
		description = (row.kind == "charm" or row.kind == "spellscroll" or row.kind == "skillbook")
				and Details.description(row.description)
			or "",
		buy = row.buyValue and Format.currency(row.buyValue) or "",
		sell = row.playerCannotSell and "Cannot be sold"
			or (row.sellValue and Format.currency(row.sellValue) or ""),
		item_db_index = row.itemDbIndex ~= nil and tostring(row.itemDbIndex) or "",
		slot = row.slot or "",
		itemlevel = row.itemLevel or "",
		item_flags = properties(row),
		taughtspell = row.teachesSpell
				and Link.render({ kind = "ability", stablekey = row.teachesSpell })
			or "",
		taughtskill = row.teachesSkill
				and Link.render({ kind = "ability", stablekey = row.teachesSkill })
			or "",
		ingredients = Details.recipeLinks(row.ingredients),
		produces = Details.recipeLinks(row.rewards),
	}
	local readQuests = {}
	if row.assignQuestOnRead then
		readQuests[#readQuests + 1] = "Starts when inspected: "
			.. Provenance.identity(row.assignQuestOnRead)
	end
	if row.completeQuestOnRead then
		readQuests[#readQuests + 1] = "Completes when inspected: "
			.. Provenance.identity(row.completeQuestOnRead)
	end
	args.relatedquest = table.concat(readQuests, "<br />")
	for _, render in ipairs(row.renders or {}) do
		local field = render.body and "render_" .. render.body or "render"
		if field == "render" or field == "render_male" or field == "render_female" then
			args[field] = render.title
		end
	end
	local disposition = GameData.status(row.stableKey).disposition
	if disposition == "removed" or disposition == "unobtainable" or disposition == "unused" then
		args.historical_state = disposition
		local notice = row.notice or {}
		args.historical_update, args.historical_date, args.historical_url =
			notice.update or "", notice.date or "", notice.url or ""
		args.historical_chat = notice.chat and "yes" or ""
	end
	return frame:expandTemplate({ title = "Item", args = args })
end

local function editorial(args)
	local out = {}
	for _, field in ipairs({ "type", "questsource", "relatedquest", "othersource" }) do
		if args[field] ~= nil and tostring(args[field]) ~= "" then
			local label = ({
				type = "Additional classifications",
				questsource = "Additional rewards",
				relatedquest = "Additional quest associations",
				othersource = "Other source notes",
			})[field]
			out[#out + 1] = '<div class="item-data-editor-note" data-erenshor-editor-field="'
				.. field
				.. '"><h3>'
				.. label
				.. "</h3>"
				.. tostring(args[field])
				.. "</div>"
		end
	end
	if #out == 0 then
		return ""
	end
	return '<div class="item-data-editorial"><h2>Editor notes</h2>'
		.. table.concat(out, "\n")
		.. "</div>"
end

function p.renderArgs(frame, args)
	local key = args.stablekey
	local row = GameData.item(key)
	if row == nil then
		return invalid(key)
	end
	local sources, usages = GameData.sources(key), GameData.usages(key)
	local unsupported = false
	for name in pairs(args) do
		if name ~= "stablekey" and not p.EDITOR_FIELDS[name] then
			unsupported = true
		end
	end
	local out = {
		'<div class="item-data-root" data-erenshor-key="' .. attribute(key) .. '">',
		infobox(frame, row, usages),
		'<div class="item-data-details" data-erenshor-key="' .. attribute(key) .. '">',
		Details.render(frame, row),
		"</div>",
		Provenance.render(sources, usages, p.outcome, row.kind),
		editorial(args),
	}
	if row.bookTitle then
		out[#out + 1] = '<div class="item-data-book-title">Book: '
			.. Format.escape(row.bookTitle)
			.. "</div>"
	end
	out[#out + 1] = "</div>"
	if unsupported then
		out[#out + 1] = UNSUPPORTED
	end
	return Format.preserveIdentityAttributes(table.concat(out, "\n"))
end

function p.render(frame)
	return p.renderArgs(frame, arguments(frame))
end

function p.sourceNoteArgs(args)
	if GameData.item(args.item) == nil or Args.isBlank(args.kind) or Args.isBlank(args.source) then
		return invalid(args.item)
	end
	local out = '<span class="item-data-source-note">' .. tostring(args.text or "") .. "</span>"
	if Provenance.covered(GameData.sources(args.item), args.item, args.kind, args.source) then
		out = out .. COVERED
	end
	return out
end

function p.sourceNote(frame)
	return p.sourceNoteArgs(arguments(frame))
end

return p
