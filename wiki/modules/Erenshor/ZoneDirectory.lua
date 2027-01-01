local Link = require("Module:Erenshor/Link")
local p = {}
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

-- Everything the search on Zones matches besides the name of the zone.
local function searchData(row, roster, index, quests)
	local portraits = {}
	local people = { npc = {}, enemy = {}, boss = {}, elite = {} }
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
	row:attr("data-quests", (quests:gsub("\n", " · ")))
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
end

-- The list in Template:Zone directory. Map selections are case sensitive, stable keys are lower case.
local function readZones(text)
	local groups, byKey = {}, {}
	for line in mw.text.gsplit(text, "\n", true) do
		line = mw.text.trim(line)
		local heading = line:match("^==%s*(.+)$")
		if heading then
			table.insert(groups, { name = heading, zones = {} })
		elseif line ~= "" then
			local fields = mw.text.split(line, "%s*>%s*")
			local zone = {
				scene = fields[1],
				key = "zone:" .. string.lower(fields[1]),
				levels = fields[2],
				way = fields[3],
			}
			table.insert(groups[#groups].zones, zone)
			byKey[zone.key] = zone
		end
	end
	return groups, byKey
end

local function photograph(frame, scene)
	return frame:expandTemplate({ title = "Zone photograph", args = { scene } })
end

local function navigation(frame, scene, byKey)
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
			local zone = byKey[dest.key]
			if zone then
				cell:tag("span")
					:wikitext("[[File:" .. photograph(frame, zone.scene) .. "|128px|link=|alt=]]")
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
	root:tag("div")
		:addClass("zone-browse")
		:wikitext("<span>[[Zones|All zones →]]</span><span>[[Where to go next]]</span>")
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
			local category = ""
			if s.zoneType == "Dungeon" and mw.title.getCurrentTitle().namespace == 0 then
				category = "[[Category:Dungeons]]"
			end
			return table.concat(parts, " · ") .. category
		end
	end
	error("Unknown scene " .. key)
end

-- The zones from which you reach each zone. Leave out the ones that only this zone leads to.
local function entrances(zones)
	local ways = {}
	for from, rows in pairs(zones) do
		for _, row in ipairs(rows) do
			if row.type == "connection" and row.destination then
				local to = row.destination.key
				ways[to] = ways[to] or {}
				ways[to][from] = true
			end
		end
	end
	local result = {}
	for to, origins in pairs(ways) do
		local keys, inner = {}, {}
		for from in pairs(origins) do
			local list = inner
			for before in pairs(ways[from] or {}) do
				if before ~= to then
					list = keys
				end
			end
			table.insert(list, from)
		end
		keys = #keys > 0 and keys or inner
		table.sort(keys)
		for i, from in ipairs(keys) do
			keys[i] = Link.render({ kind = "zone", stablekey = from })
		end
		result[to] = mw.text.listToText(keys, ", ", " or ")
	end
	return result
end

local KINDS = { Dungeon = "Dungeon", Raid = "Raid" }

-- A level range, or a word such as City.
local function describe(zone, kind)
	if not zone.levels:match("^%d") then
		return zone.levels
	end
	return KINDS[kind] and KINDS[kind] .. ", level " .. zone.levels or "Level " .. zone.levels
end

function p.render(frame)
	local args = frame:getParent().args
	local groups, byKey = readZones(frame.args.zones)
	if args.connections and args.connections ~= "" then
		return navigation(frame, args.connections, byKey)
	end
	local index = mw.loadData("Module:Erenshor/Data/ExplorerIndex")
	local rosters = mw.loadData("Module:Erenshor/Data/ZoneRosters")
	local zones = mw.loadData("Module:Erenshor/Data/Zones")
	local from = entrances(zones)
	local root = mw.html.create("div")
	for _, group in ipairs(groups) do
		local section = root:tag("div"):addClass("rd-section")
		section:tag("h2"):wikitext(group.name)
		local tiles = section:tag("div"):addClass("er-tiles")
		for _, zone in ipairs(group.zones) do
			local kind
			for _, row in ipairs(zones[zone.key] or error("Unknown scene " .. zone.scene)) do
				if row.type == "summary" then
					kind = row.zoneType
				end
			end
			local tile = tiles:tag("div"):addClass("er-tile"):attr("data-kind", kind)
			searchData(tile, rosters[zone.key], index[zone.key], args[zone.key] or "")
			local link = Link.resolve("zone", { stablekey = zone.key })
			tile:tag("div"):addClass("er-photo"):wikitext(
				"[[File:"
					.. photograph(frame, zone.scene)
					.. "|480px|link="
					.. link.page
					.. "|alt=]]"
			)
			tile:tag("div")
				:addClass("er-name")
				:wikitext(Link.render({ kind = "zone", stablekey = zone.key }))
			tile:tag("div"):addClass("er-sub"):wikitext(describe(zone, kind))
			local way = zone.way == "exits" and from[zone.key] or zone.way
			if way then
				tile:tag("p"):wikitext("From " .. way)
			end
		end
	end
	return tostring(root)
end
return p
