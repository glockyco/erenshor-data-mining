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

local function exits(rows)
	local order, destinations = {}, {}
	for _, row in ipairs(rows) do
		if row.type == "connection" then
			local dest = row.destination
			local key = dest and dest.key or row.kind
			if not destinations[key] then
				local name = "Stored return"
				if dest then
					name = dest.page and Link.render({ kind = "zone", stablekey = dest.key })
						or mw.text.nowiki(dest.name)
				end
				destinations[key] = { name = name, gated = true }
				table.insert(order, key)
			end
			if not row.conditional then
				destinations[key].gated = false
			end
		end
	end
	local out = {}
	for _, key in ipairs(order) do
		local dest = destinations[key]
		table.insert(
			out,
			dest.name
				.. (
					dest.gated
						and '<sup title="May require an unlock" aria-label="May require an unlock">*</sup>'
					or ""
				)
		)
	end
	return #out == 0 and "No recorded exits" or table.concat(out, " · ")
end

-- Map selections are case sensitive. Stable keys are normalized to lower case.
function p.zones(frame)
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
				table.insert(groups[kind], { s = s, key = key, rows = rows })
			end
		end
	end
	local root = mw.html.create("div")
	root:tag("p"):addClass("eh-bounds"):wikitext(
		"Each distinct enemy counts once, regardless of spawn frequency. Median low uses each enemy’s lowest possible level. Median high uses its highest."
	)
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
		local group = root:tag("div"):addClass("eh-group")
		if section[2] ~= section[3] then
			group:attr("id", (section[2]:gsub(" ", "_")))
		end
		group:tag("h2"):wikitext(section[3])
		for _, zone in ipairs(list) do
			local s, key = zone.s, zone.key
			local config = settings[key] or {}
			local row = group
				:tag("div")
				:addClass("eh-row eh-zone")
				:attr("data-min", s.levelMin)
				:attr("data-max", s.levelMax)
				:attr("data-scales", s.scalingCount > 0 and "yes" or "no")
			if config.file and config.file ~= "" then
				row:tag("div")
					:addClass("eh-art")
					:wikitext("[[File:" .. config.file .. "|180px|link=|alt=]]")
			end
			local title = row:tag("div"):addClass("eh-title")
			title:tag("strong"):wikitext(Link.render({ kind = "zone", stablekey = key }))
			if config.note and config.note ~= "" then
				title:tag("small"):wikitext(mw.text.nowiki(config.note))
			end
			if config.map then
				title:tag("span"):wikitext(
					"[https://erenshor.compendiums.org/map?sel=zone%3A"
						.. mw.uri.encode(config.map)
						.. " Map]"
				)
			end
			local levels = row:tag("div"):addClass("eh-level")
			levels:tag("b"):wikitext(
				s.levelMin and "Lv. " .. range(s.levelMin, s.levelMax)
					or s.hostileCount == 0 and "No hostiles"
					or "Scaling"
			)
			if s.levelMin and s.scalingCount > 0 then
				levels:tag("small"):wikitext("Also scales")
			end
			if s.levelMin then
				levels:tag("small"):addClass("eh-bounds"):wikitext(
					"Median low: " .. s.levelMedianMin .. "<br>Median high: " .. s.levelMedianMax
				)
			end
			row:tag("div"):addClass("eh-exits"):wikitext(exits(zone.rows))
		end
	end
	if next(groups) then
		error("Unknown zone type in Erenshor/Atlas")
	end
	return tostring(root)
end
return p
