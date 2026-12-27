-- The changes that kills and quests make to the standing with the faction of the current page.
local p = {}
local function signed(n)
	return (n > 0 and "+" or "−") .. mw.getContentLanguage():formatNum(math.abs(n))
end
-- A link without the kind of page in its text. Other endings, such as "(To Lucian)", tell quests apart.
local function link(page)
	local text = page:gsub(" %(Character%)$", ""):gsub(" %(Faction%)$", ""):gsub(" %(Quest%)$", "")
	return text == page and "[[" .. page .. "]]" or "[[" .. page .. "|" .. text .. "]]"
end
local HEADINGS = { Quests = "Quests", Kills = "Enemies", ["NPC deaths"] = "NPCs" }
function p.render()
	local record = mw.loadData("Module:Erenshor/Data/Standing")[mw.title.getCurrentTitle().text]
	if not record then
		return ""
	end
	local root = mw.html.create("div"):addClass("rd-standing-changes")
	root:tag("p"):wikitext(
		"A new character starts at '''"
			.. (record.start < 0 and "−" or "")
			.. math.abs(record.start)
			.. "'''."
	)
	local last, kills
	for _, row in ipairs(record.rows) do
		if last ~= row.kind then
			last = row.kind
			root:tag("h3"):wikitext(HEADINGS[last])
			if last == "Quests" then
				root:tag("p"):wikitext("A quest only counts the first time.")
			elseif not kills then
				kills = true
				root:tag("p"):wikitext("A kill counts if you took part in the fight.")
			end
		end
		local line = root:tag("div"):addClass("rd-change")
		line:tag("b")
			:addClass(row.amount > 0 and "rd-gain" or "rd-loss")
			:wikitext(signed(row.amount))
		local text = line:tag("div")
		local names = {}
		for _, page in ipairs(row.sources) do
			table.insert(names, link(page))
		end
		text:wikitext(table.concat(names, " · "))
		local other = {}
		for _, effect in ipairs(row.other) do
			local name = effect.linked and link(effect.page) or effect.page
			table.insert(other, signed(effect.amount) .. " " .. name)
		end
		if #other > 0 then
			text:tag("small"):wikitext("Also " .. table.concat(other, " · "))
		end
	end
	return tostring(root)
end
return p
