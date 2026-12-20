local Quest = require("Module:Erenshor/QuestData")
local Args = require("Module:Erenshor/Args")
local p = {}

local labels = {
	zone = "Zone",
	start = "Start",
	turnin = "Turn in",
	bring = "Bring",
	experience = "Experience",
	gold = "Gold",
	items = "Items",
	factions = "Factions",
	unlocks = "Vendor unlock",
	rewardnote = "Note",
	repeatable = "Repeatable",
	onturnin = "On turn-in",
	completes = "Also completes",
	requires = "Requires",
	requiresoneof = "Requires one of",
	opens = "Opens",
	recipes = "Recipes",
}

local function rows(card, fields, keys, heading)
	for _, key in ipairs(keys) do
		local value = fields[key]
		if value and value ~= "" then
			if heading then
				card:tag("div"):addClass("cp-sub"):wikitext(heading)
				heading = nil
			end
			local row = card:tag("div"):addClass("cp-row"):attr("data-source", key)
			row:tag("strong"):wikitext(labels[key])
			row:tag("div"):addClass("values"):wikitext(value)
		end
	end
end

function p.card(frame)
	local args = Args.parentArgs(frame)
	local fields, problem = Quest.fields(args)
	if not fields then
		return tostring(mw.html.create("span"):addClass("error"):wikitext(mw.text.nowiki(problem)))
	end
	local card = mw.html.create("div"):addClass("cp-card cp-quest-card")
	card:tag("div"):addClass("cp-name"):wikitext(fields.title)
	local photo = card:tag("div"):addClass("cp-photo")
	photo:wikitext(
		"[[File:" .. fields.image .. "|260px|alt=" .. (fields.imagecaption or fields.title) .. "]]"
	)
	if fields.imagecaption and fields.imagecaption ~= fields.title then
		photo:tag("div"):addClass("caption"):wikitext(fields.imagecaption)
	end
	-- Use a short link only when the complete list is present in the article.
	if args.recipes then
		fields.recipes = args.recipes
		fields.bring, fields.items = nil, nil
	elseif args.collection then
		fields.bring = args.collection
	end
	local details = card:tag("div"):addClass("cp-quest-details")
	rows(details, fields, { "zone", "start", "turnin", "bring", "recipes" })
	rows(details, fields, { "requires", "requiresoneof", "opens" })
	rows(
		card,
		fields,
		{ "experience", "gold", "items", "factions", "unlocks", "rewardnote" },
		"Rewards"
	)
	rows(card, fields, { "repeatable", "onturnin", "completes" })
	return tostring(card)
end

return p
