local Link = require("Module:Erenshor/Link")
local p = {}
local sections = {
	{ "Outdoor", "Outdoor Zones", "Outdoor zones" },
	{ "Dungeon", "Dungeons", "Dungeons" },
	{ "Event", "Event Zones", "Event zones" },
	{ "Raid", "Raids", "Raids" },
}

local function range(a, b)
	if not a then
		return "—"
	end
	return a == b and tostring(a) or a .. "–" .. b
end

-- Count identities once even when the roster lists multiple placements.
local function identities(roster)
	local tiers = { boss = {}, elite = {} }
	for _, spawn in ipairs(roster or {}) do
		local set = tiers[spawn.tier]
		if set then
			set[spawn.character] = true
		end
	end
	return tiers
end

local function counts(row, roster, explorer)
	local tiers = identities(roster)
	for _, tier in ipairs({ "boss", "elite" }) do
		local names = {}
		for id in pairs(tiers[tier]) do
			table.insert(names, Link.resolve("character", { stablekey = id }).text)
		end
		table.sort(names)
		local cell = row:tag("td"):attr("data-sort-value", #names):attr("data-tier", tier)
		if explorer then
			row:attr("data-" .. tier, table.concat(names, " · "))
		end
		if #names > 0 then
			cell:tag("abbr"):attr("title", table.concat(names, ", ")):wikitext(tostring(#names))
		else
			cell:wikitext("—")
		end
	end
end

-- Map selections are case sensitive. Stable keys are normalized to lower case.
local function searchData(row, roster, index, quests, scene)
	local portraits = {}
	local people = { npc = {}, enemy = {} }
	for _, spawn in ipairs(roster or {}) do
		local actor = Link.resolve("character", { stablekey = spawn.character })
		portraits[actor.text] = actor.image
		local tier = people[spawn.tier]
		if tier then
			tier[spawn.character] = true
		end
	end
	for tier, keys in pairs(people) do
		local names = {}
		for id in pairs(keys) do
			table.insert(names, Link.resolve("character", { stablekey = id }).text)
		end
		table.sort(names)
		row:attr("data-" .. tier, table.concat(names, " · "))
	end
	local function labels(values)
		local names = {}
		for _, value in ipairs(values) do
			table.insert(names, value)
		end
		return table.concat(names, " · ")
	end
	-- Numeric keys may otherwise become a zero-based JSON array.
	local levels = {}
	for level, count in pairs(index.levels) do
		levels["L" .. level] = count
	end
	row:attr("data-scene", scene):attr("data-quests", (quests:gsub("\n", " · ")))
	row:attr("data-vendors", labels(index.vendors))
	local loot = {}
	for _, drop in ipairs(index.drops) do
		local item = loot[drop.key]
		if not item then
			item = {
				name = drop.name,
				image = Link.resolve("item", { stablekey = drop.key }).image,
				sources = {},
			}
			loot[drop.key] = item
		end
		table.insert(item.sources, drop.source)
	end
	row:attr("data-portraits", mw.text.jsonEncode(portraits))
	row:attr("data-loot", mw.text.jsonEncode(loot))
	row:attr("data-levels", mw.text.jsonEncode(levels))
end

local function navigation(frame, scene, settings)
	local zones = mw.loadData("Module:Erenshor/Data/Zones")
	local current = "zone:" .. string.lower(scene)
	if scene == "article" then
		local keys = Link.pageKeys("zone", mw.title.getCurrentTitle().prefixedText)
		-- Shared articles have different exits by phase. Never imply a combined route.
		current = #keys == 1 and keys[1] or nil
	end
	local destinations, seen = {}, {}
	for _, row in ipairs(zones[current] or {}) do
		local dest = row.type == "connection" and row.destination
		if dest and dest.page and not seen[dest.page] then
			seen[dest.page] = true
			table.insert(destinations, dest)
		end
	end
	table.sort(destinations, function(a, b)
		return a.page < b.page
	end)
	local root = mw.html.create("div"):addClass("zone-links")
	if #destinations > 0 then
		root:tag("h2"):wikitext("Connected zones")
		local list = root:tag("div"):addClass("zone-neighbors")
		if #destinations % 3 == 0 then
			list:addClass("zone-thirds")
		end
		for _, dest in ipairs(destinations) do
			local cell = list:tag("div")
			local config = settings[dest.key]
			if config then
				local file = frame:expandTemplate({
					title = "Zone photograph",
					args = { config.map, "Erenshor " .. config.map .. " overview.jpg" },
				})
				cell:tag("span"):wikitext("[[File:" .. file .. "|128px|link=|alt=]]")
			end
			local text = cell:tag("div")
				:wikitext(Link.render({ kind = "zone", stablekey = dest.key }))
			for _, entry in ipairs(zones[dest.key] or {}) do
				if entry.type == "summary" then
					text:tag("small"):wikitext(entry.zoneType)
				end
			end
		end
	end
	local browse = root:tag("div"):addClass("zone-browse")
	browse:tag("span"):wikitext("[[Zones|All zones →]]")
	for _, section in ipairs(sections) do
		browse:tag("span"):wikitext("[[Zones#" .. section[2] .. "|" .. section[3] .. "]]")
	end
	return tostring(root)
end

local function levelText(s, cell)
	if s.levelMin then
		local text = range(s.levelMin, s.levelMax)
		if s.scalingCount > 0 then
			return text .. (cell and "<small> + scaling</small>" or " + scaling")
		end
		return text
	end
	return s.hostileCount == 0 and "None" or "Scaling"
end

function p.facts(frame)
	local key = "zone:" .. string.lower(frame.args[1])
	local roster = mw.loadData("Module:Erenshor/Data/ZoneRosters")[key]
	if frame.args[2] then
		local low, high
		for _, row in ipairs(roster or {}) do
			if row.character == frame.args[2] and row.tier == "boss" then
				if row.scales then
					return "Scaling"
				end
				low = math.min(low or row.levelMin, row.levelMin)
				high = math.max(high or row.levelMax, row.levelMax)
			end
		end
		assert(low, "Unknown boss in " .. key .. ": " .. frame.args[2])
		return "Level " .. range(low, high)
	end
	for _, s in ipairs(mw.loadData("Module:Erenshor/Data/Zones")[key] or {}) do
		if s.type == "summary" then
			if key == "zone:azure" or key == "zone:ripper" then
				return "Settlement"
			end
			local parts = { s.zoneType }
			if s.hostileCount > 0 then
				table.insert(parts, "Enemy levels " .. levelText(s))
			end
			local count = 0
			for _ in pairs(identities(roster).boss) do
				count = count + 1
			end
			if count > 0 then
				table.insert(parts, count .. (count == 1 and " boss" or " bosses"))
			end
			return table.concat(parts, " · ")
		end
	end
	error("Unknown scene " .. key)
end

function p.render(frame)
	local args = frame:getParent().args
	local explorer = args.explorer == "yes"
	local index = explorer and mw.loadData("Module:Erenshor/Data/ExplorerIndex")

	local settings, groups = {}, {}
	for key, value in pairs(frame.args) do
		local file, note = value:match("^([^;]*);(.*)$")
		settings["zone:" .. string.lower(key)] = { map = key, file = file, note = note }
	end
	if args.connections and args.connections ~= "" then
		return navigation(frame, args.connections, settings)
	end
	local rosters = mw.loadData("Module:Erenshor/Data/ZoneRosters")
	for key, rows in pairs(mw.loadData("Module:Erenshor/Data/Zones")) do
		for _, s in ipairs(rows) do
			if s.type == "summary" then
				local kind = s.zoneType
				groups[kind] = groups[kind] or {}
				table.insert(
					groups[kind],
					{ s = s, key = key, name = Link.resolve("zone", { stablekey = key }).text }
				)
			end
		end
	end
	local root = mw.html.create("div")
	for _, section in ipairs(sections) do
		local list = groups[section[1]] or {}
		groups[section[1]] = nil
		table.sort(list, function(a, b)
			local x, y = a.s.levelMin or math.huge, b.s.levelMin or math.huge
			if x ~= y then
				return x < y
			end
			local u, v = a.s.levelMax or math.huge, b.s.levelMax or math.huge
			return u < v or u == v and a.key < b.key
		end)
		local group = root:tag("div"):addClass("rd-section")
		if section[2] ~= section[3] then
			group:attr("id", (section[2]:gsub(" ", "_")))
		end
		group:tag("h2"):wikitext(section[3])
		local tab = group:tag("table"):addClass("rd-zones sortable"):attr("aria-label", section[3])
		local head = tab:tag("tr")
		head:tag("th"):attr("scope", "col"):wikitext("Zone")
		head:tag("th")
			:attr("scope", "col")
			:attr("data-sort-type", "number")
			:wikitext("Enemy levels")
		if explorer then
			head:tag("th"):attr("scope", "col"):attr("data-sort-type", "number"):wikitext("Quests")
		end
		for _, t in ipairs({ "Bosses", "Elites" }) do
			head:tag("th"):attr("scope", "col"):attr("data-sort-type", "number"):wikitext(t)
		end
		head:tag("th"):attr("scope", "col"):addClass("unsortable"):wikitext("Map")
		local body = tab
		for _, zone in ipairs(list) do
			local s, key = zone.s, zone.key
			local config = settings[key] or {}
			local row = body:tag("tr")
				:attr("data-min", s.levelMin)
				:attr("data-max", s.levelMax)
				:attr("data-scales", s.scalingCount > 0 and "yes" or "no")
			local quests = args[key] or ""
			if explorer then
				searchData(row, rosters[key], index[key], quests, config.map)
				config.file = frame:expandTemplate({
					title = "Zone photograph",
					args = { config.map, "Erenshor " .. config.map .. " overview.jpg" },
				})
			end
			local title = row:tag("td"):attr("data-sort-value", zone.name)
			local label = title:tag("div"):addClass("rd-label")
			if config.file and config.file ~= "" then
				label
					:tag("span")
					:addClass("rd-thumb")
					:wikitext("[[File:" .. config.file .. "|144px|link=|alt=]]")
			end
			local name = label:tag("span"):wikitext(Link.render({ kind = "zone", stablekey = key }))
			if config.note and config.note ~= "" then
				name:tag("small"):wikitext(" " .. mw.text.nowiki(config.note))
			end
			local level = row:tag("td"):attr("data-sort-value", s.levelMin or 999)
			level:wikitext(levelText(s, true))
			if explorer then
				local n = quests == "" and 0 or #mw.text.split(quests, "\n", true)
				local cell = row:tag("td"):addClass("ex-quests"):attr("data-sort-value", n)
				cell:wikitext(n > 0 and "[[Quests#" .. zone.name .. "|" .. n .. "]]" or "—")
			end
			counts(row, rosters[key], explorer)
			local map = row:tag("td")
			if config.map then
				map:wikitext(
					"[https://erenshor.compendiums.org/map?sel=zone%3A"
						.. mw.uri.encode(config.map)
						.. (explorer and " ◈]" or " Map]")
				)
			end
		end
	end
	if next(groups) then
		error("Unknown zone type in Erenshor/Atlas")
	end
	return tostring(root)
end
return p
