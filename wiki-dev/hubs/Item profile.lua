local Args = require("Module:Erenshor/Args")
local Game = require("Module:Erenshor/GameData")
local Link = require("Module:Erenshor/Link")
local p = {}

local function field(parent, label, value)
	if not value or value == "" then
		return
	end
	local row = parent:tag("div"):addClass("cp-row")
	row:tag("strong"):wikitext(label)
	row:tag("div"):addClass("values"):wikitext(value)
end

local function reference(key)
	return Link.render({ kind = key:match("^([^:]+)"), stablekey = key })
end

function p.render(frame)
	local args = Args.parentArgs(frame)
	local key = args.stablekey
	local item = assert(Game.item(key), "Unknown item")
	if args.view == "tooltip" then
		return require("Module:Erenshor/ItemData/Details").render(frame, item)
	end
	assert(not args.view or args.view == "card", "Unknown item profile view")
	local card =
		mw.html.create("div"):addClass("cp-card cp-item-card"):attr("aria-label", item.name)
	card:tag("div"):addClass("cp-name"):wikitext(item.name)
	local render = (item.renders or {})[1]
	local art = render and render.title or item.icon
	if art then
		card:tag("div"):addClass("cp-photo"):wikitext(
			"[[File:" .. art .. "|" .. (render and "300" or "96") .. "px|alt=" .. item.name .. "]]"
		)
	end
	local facts = card:tag("div"):addClass("facts")
	field(facts, "Type", args.type or (item.relic and "Relic" or item.type))
	if item.slot and item.slot ~= "General" then
		local slot = item.slot:gsub("PrimaryOrSecondary", "Primary or Secondary")
		field(facts, "Slot", "[[:Category:" .. slot .. " Weapons|" .. slot .. "]]")
		field(facts, "Classes", Link.join(item.classLinks, ", "))
	end
	for _, effect in ipairs(item.effects or {}) do
		if effect.kind == "weaponProc" then
			field(
				facts,
				"On attack",
				Link.render({ kind = "ability", stablekey = effect.spellKey })
			)
		end
	end
	if item.teachesSpell then
		field(facts, "Teaches", Link.render({ kind = "ability", stablekey = item.teachesSpell }))
	end
	if item.assignQuestOnRead then
		field(facts, "Starts", reference(item.assignQuestOnRead))
	end
	local rewards, dialog, starts, required, ingredients = {}, {}, {}, {}, {}
	local auction = false
	for _, source in ipairs(Game.sources(key)) do
		local group = ({ quest_reward = rewards, dialog = dialog, starting_class = starts })[source.kind]
		if group then
			table.insert(group, reference(source.source_stable_key))
		end
		if source.kind == "auction_house" then
			auction = true
		end
	end
	for _, use in ipairs(Game.usages(key)) do
		if use.kind == "quest_requirement" and use.target_stable_key ~= item.assignQuestOnRead then
			table.insert(required, reference(use.target_stable_key))
		end
		if use.kind == "crafting_material" then
			table.insert(ingredients, reference(use.target_stable_key))
		end
	end
	if args.relatedquest then
		table.insert(required, args.relatedquest)
	end
	field(facts, "Reward from", table.concat(rewards, "<br>"))
	field(facts, "Talk to", table.concat(dialog, "<br>"))
	field(facts, "Starting item of", args.starting or table.concat(starts, ", "))
	field(facts, "Used in", table.concat(required, "<br>"))
	field(facts, "Recipe", table.concat(ingredients, "<br>"))
	if item.buyValue > 0 or (not item.playerCannotSell and item.sellValue > 0) then
		card:tag("div"):addClass("cp-sub"):wikitext("Trade")
		local trade = card:tag("div"):addClass("trade")
		if item.buyValue > 0 then
			field(
				trade,
				"Buy",
				mw.language.getContentLanguage():formatNum(item.buyValue) .. " gold"
			)
		end
		if not item.playerCannotSell and item.sellValue > 0 then
			field(
				trade,
				"Sell",
				mw.language.getContentLanguage():formatNum(item.sellValue) .. " gold"
			)
		end
	end
	if auction then
		card:tag("div")
			:addClass("auction")
			:wikitext("Simulated players may list this on the [[Auction House]].")
	end
	return tostring(card)
end
return p
