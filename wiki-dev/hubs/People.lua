local Link = require("Module:Erenshor/Link")
local p = {}

local function sorted(set)
	local keys = {}
	for key in pairs(set) do
		table.insert(keys, key)
	end
	table.sort(keys)
	return keys
end

local function quests()
	local byPage = {}
	for key, rows in pairs(mw.loadData("Module:Erenshor/Data/Quests")) do
		for _, row in ipairs(rows) do
			local source = row.source
			if
				(row.type == "acquisition" or row.type == "completion")
				and row.sourceKind == "character"
				and source
				and source.page
			then
				byPage[source.page] = byPage[source.page] or {}
				byPage[source.page][Link.resolve("quest", { stablekey = key }).text] = true
			end
		end
	end
	return byPage
end

local function listings(npcs)
	local index = mw.loadData("Module:Erenshor/Data/ExplorerIndex")
	local stock = npcs and mw.loadData("Module:Erenshor/Data/VendorStock")
	local people = {}
	for zone, rows in pairs(mw.loadData("Module:Erenshor/Data/ZoneRosters")) do
		local destinations = {}
		local place = Link.resolve("zone", { stablekey = zone })
		for _, row in ipairs(rows) do
			if row.tier ~= "chest" and (row.tier == "npc") == npcs then
				local id = row.character
				local actor = Link.resolve("character", { stablekey = id })
				local page = actor.page
				if page then
					local entry = people[page]
						or { image = actor.image, areas = {}, roles = {}, items = {} }
					people[page] = entry
					entry.areas[place.page] = true
					if npcs then
						if stock[id] then
							entry.roles.Vendor = true
							for _, sale in ipairs(stock[id]) do
								entry.items[Link.resolve("item", { stablekey = sale.item }).text] =
									true
							end
						end
					else
						if row.tier == "boss" then
							entry.roles.Boss = true
						end
						if row.tier == "elite" then
							entry.roles.Elite = true
						end
						if row.tier == "boss" or row.tier == "elite" then
							destinations[actor.text] = destinations[actor.text] or {}
							destinations[actor.text][page] = true
						end
						if row.scales then
							entry.scales = true
						else
							entry.low = math.min(entry.low or row.levelMin, row.levelMin)
							entry.high = math.max(entry.high or row.levelMax, row.levelMax)
						end
					end
				end
			end
		end
		if not npcs and index[zone] then
			for _, drop in ipairs(index[zone].drops) do
				local sources = destinations[drop.source]
				if sources then
					local keys = sorted(sources)
					if #keys == 1 then
						people[keys[1]].items[drop.name] = true
					end
				end
			end
		end
	end
	return people
end

-- Group A Brackish Croc with B and The Crypt Guardian with C.
local function filingName(page)
	return mw.ustring.upper((page:gsub("^An ", ""):gsub("^A ", ""):gsub("^The ", "")))
end

function p.render(frame)
	local npcs = frame.args[1] == "npc"
	local people = listings(npcs)
	local related = quests()
	local root =
		mw.html.create("div"):addClass("people"):attr("data-kind", npcs and "npc" or "enemy")
	local letters = root:tag("div"):addClass("people-letters")
	local pages = sorted(people)
	local names = {}
	for _, page in ipairs(pages) do
		names[page] = filingName(page)
	end
	table.sort(pages, function(a, b)
		return names[a] < names[b] or (names[a] == names[b] and a < b)
	end)
	local letter, group
	for _, page in ipairs(pages) do
		local entry = people[page]
		local initial = mw.ustring.sub(names[page], 1, 1)
		if initial ~= letter then
			letter = initial
			letters:wikitext("[[#Names_" .. initial .. "|" .. initial .. "]] ")
			group = root:tag("div"):addClass("people-group")
			group:tag("h2"):attr("id", "Names_" .. initial):wikitext(initial)
			group = group:tag("div"):addClass("people-grid")
		end
		local card = group:tag("div"):addClass("people-card")
		local roles = sorted(entry.roles)
		if related[page] then
			table.insert(roles, "Quest")
		end
		card:attr("data-roles", table.concat(roles, " "))
		card:attr("data-items", mw.text.jsonEncode(sorted(entry.items)))
		card:attr("data-quests", mw.text.jsonEncode(sorted(related[page] or {})))
		if entry.image then
			card:attr("data-image", entry.image)
		end
		if entry.low then
			local levels = tostring(entry.low)
			if entry.low ~= entry.high then
				levels = levels .. "–" .. entry.high
			end
			table.insert(roles, 1, "Lv. " .. levels)
		end
		if entry.scales then
			table.insert(roles, "Scales")
		end
		local info = card:tag("div")
		info:tag("strong"):wikitext("[[" .. page .. "]]")
		if #roles > 0 then
			info:tag("small"):wikitext(table.concat(roles, " · "))
		end
		local areas = {}
		for _, area in ipairs(sorted(entry.areas)) do
			table.insert(areas, "[[" .. area .. "]]")
		end
		info:tag("div"):addClass("people-zones"):wikitext(table.concat(areas, " · "))
	end
	return tostring(root)
end

return p
