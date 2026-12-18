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
local function counts(row, roster)
	local tiers = { boss = {}, elite = {} }
	for _, spawn in ipairs(roster or {}) do
		local set = tiers[spawn.tier]
		if set then
			set[spawn.character] = true
		end
	end
	for _, tier in ipairs({ "boss", "elite" }) do
		local names = {}
		for id in pairs(tiers[tier]) do
			table.insert(names, Link.resolve("character", { stablekey = id }).text)
		end
		table.sort(names)
		local cell = row:tag("td"):attr("data-sort-value", #names)
		if #names > 0 then
			cell:tag("abbr"):attr("title", table.concat(names, ", ")):wikitext(tostring(#names))
		else
			cell:wikitext("—")
		end
	end
end

-- Map selections are case sensitive. Stable keys are normalized to lower case.
function p.render(frame)
	local rosters = mw.loadData("Module:Erenshor/Data/ZoneRosters")
	local settings, groups = {}, {}
	for key, value in pairs(frame.args) do
		local file, note = value:match("^([^;]*);(.*)$")
		settings["zone:" .. string.lower(key)] = { map = key, file = file, note = note }
	end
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
			level:wikitext(
				s.levelMin and range(s.levelMin, s.levelMax)
					or s.hostileCount == 0 and "None"
					or "Scaling"
			)
			if s.levelMin and s.scalingCount > 0 then
				level:tag("small"):wikitext(" + scaling")
			end
			counts(row, rosters[key])
			local map = row:tag("td")
			if config.map then
				map:wikitext(
					"[https://erenshor.compendiums.org/map?sel=zone%3A"
						.. mw.uri.encode(config.map)
						.. " Map]"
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
