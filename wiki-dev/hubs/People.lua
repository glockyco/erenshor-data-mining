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

-- Nameplate overrides in NPC.Start. These are services, not inventory sales.
local services = {
	["Validus Greencent"] = "Banker",
	["Prestigio Valusha"] = "Banker",
	["Comstock Retalio"] = "Banker",
	["Wealthen Giallara"] = "Banker",
	["Thella Steepleton"] = "Broker",
	["Goldie Retalio"] = "Broker",
}

local function levelText(levels)
	local labels = {}
	local first, last
	local function flush()
		if first then
			table.insert(labels, first == last and tostring(first) or first .. "–" .. last)
		end
	end
	for _, level in ipairs(sorted(levels)) do
		if not last or level > last + 1 then
			flush()
			first = level
		end
		last = level
	end
	flush()
	return table.concat(labels, ", ")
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
						or {
							image = actor.image,
							areas = {},
							roles = {},
							items = {},
							levels = {},
							specialties = {},
						}
					people[page] = entry
					local area = entry.areas[place.page] or { levels = {} }
					entry.areas[place.page] = area
					if npcs then
						if row.specialty then
							area.specialty = row.specialty
							entry.specialties[row.specialty] = true
							entry.roles.Vendor = true
						end
						if services[page] then
							entry.roles[services[page]] = true
						end
						if stock[id] then
							entry.roles.Vendor = true
							for _, sale in ipairs(stock[id]) do
								entry.items[Link.resolve("item", { stablekey = sale.item }).text] =
									true
							end
						end
					else
						if row.tier == "enemy" then
							entry.roles.Ordinary = true
						end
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
							area.scales = true
						else
							for level = row.levelMin, row.levelMax do
								area.levels[level] = true
								entry.levels[level] = true
							end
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
		for i, role in ipairs(roles) do
			if role == "Vendor" and next(entry.specialties) then
				roles[i] = table.concat(sorted(entry.specialties), " / ") .. " vendor"
			end
			if role == "Broker" then
				roles[i] = "Auction broker"
			end
			if role == "Quest" then
				roles[i] = "Quest contact"
			end
		end
		if entry.roles.Ordinary then
			for i, role in ipairs(roles) do
				if role == "Ordinary" then
					table.remove(roles, i)
					break
				end
			end
		end
		local levels = levelText(entry.levels)
		if levels ~= "" then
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
		local areas = info:tag("div"):addClass("people-zones")
		for i, name in ipairs(sorted(entry.areas)) do
			if i > 1 then
				areas:wikitext(" · ")
			end
			local area = entry.areas[name]
			local spot = areas:tag("span")
			local text = levelText(area.levels)
			if not npcs then
				spot:attr("data-levels", table.concat(sorted(area.levels), " "))
				if area.scales then
					spot:attr("data-scales", "yes")
				end
			end
			spot:wikitext("[[" .. name .. "]]")
			if text ~= levels or area.scales ~= entry.scales then
				if text ~= "" then
					spot:wikitext(" (" .. text .. ")")
				end
				if area.scales then
					spot:wikitext(" (scales)")
				end
			end
		end
	end
	return tostring(root)
end

function p.services()
	local areas = {}
	local aliases = {
		["The Duskenlight Coast"] = "Duskenlight Coast",
		["Loomingwood Forest"] = "Loomingwood",
		["Shivering Step"] = "Shivering Steps",
	}
	for page, entry in pairs(listings(true)) do
		for zone, area in pairs(entry.areas) do
			local job = services[page] or area.specialty
			if job then
				areas[zone] = areas[zone] or {}
				areas[zone][page] =
					{ job = job == "Broker" and "Auction broker" or job, image = entry.image }
			end
		end
	end
	local root = mw.html.create("div"):addClass("people-services")
	local jumps = root:tag("div"):addClass("service-jumps"):attr("id", "Service_index")
	for i, zone in ipairs(sorted(areas)) do
		if i > 1 then
			jumps:wikitext(" · ")
		end
		jumps:wikitext("[[#" .. zone .. "|" .. zone .. "]]")
		if aliases[zone] then
			root:tag("span"):attr("id", aliases[zone]:gsub(" ", "_"))
		end
		local group = root:tag("div"):addClass("service-zone")
		group:tag("h3"):attr("id", zone:gsub(" ", "_")):wikitext("[[" .. zone .. "]]")
		local names = sorted(areas[zone])
		if #names >= 6 then
			group:tag("small"):wikitext("[[#Service_index|↑ Zones]]")
		end
		local roster = group:tag("div")
		for _, page in ipairs(names) do
			local service = areas[zone][page]
			local person = roster:tag("div")
			if service.image then
				person:tag("span"):wikitext("[[File:" .. service.image .. "|40x50px|link=|alt=]]")
			end
			person
				:tag("div")
				:wikitext("[[" .. page .. "]]")
				:tag("small")
				:wikitext(mw.text.nowiki(service.job))
		end
	end
	return tostring(root)
end

return p
