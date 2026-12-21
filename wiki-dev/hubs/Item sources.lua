local Game = require("Module:Erenshor/GameData")
local Link = require("Module:Erenshor/Link")
local Args = require("Module:Erenshor/Args")
local p = {}
local function ref(key)
	return Link.render({ kind = key:match("^([^:]+)"), stablekey = key })
end
local function percent(n)
	return string.format("%.3g", n) .. "%"
end
local function unique(list, key, value)
	if not list[key] then
		list[key] = value
		table.insert(list, value)
	end
	return list[key]
end

-- Keep alternatives separate until we have all the copies of a character.
local function addPlaces(entry, source)
	for _, place in ipairs(Game.places(source.place_set_key)) do
		local conditions = {}
		for _, gate in ipairs(place.conditions or {}) do
			assert(
				gate.alternatives[1] and not gate.alternatives[2],
				"Review alternative spawn conditions"
			)
			for _, test in ipairs(gate.alternatives[1]) do
				table.insert(conditions, { test.predicate, test.reference_stable_key })
			end
		end
		local branch = { zone = place.zone_stable_key, conditions = conditions }
		unique(entry.places, mw.text.jsonEncode(branch), branch)
	end
end

local function region(places)
	local lines = {}
	local prefixes = {
		quest_done = "",
		quest_not_done = "only before ",
		encounter_won = "defeating ",
		key_held = "",
		room_furnished = "the ",
	}
	for _, branch in ipairs(places) do
		local terms = {}
		local before = true
		for _, pair in ipairs(branch.conditions) do
			local kind, key = pair[1], pair[2]
			before = before and kind == "quest_not_done"
			table.insert(
				terms,
				assert(prefixes[kind], "Review " .. kind)
					.. ref(key)
					.. (kind == "room_furnished" and " in its room" or "")
			)
		end
		local text = ref(branch.zone)
		if #terms > 0 then
			if #places == 1 and before then
				local quests = {}
				for _, pair in ipairs(branch.conditions) do
					table.insert(quests, ref(pair[2]))
				end
				text = text
					.. '<div class="before-quests">Only before '
					.. table.concat(quests, " and ")
					.. ".</div>"
			else
				text = text
					.. " ("
					.. (before and "" or "requires ")
					.. table.concat(terms, " and ")
					.. ")"
			end
		end
		table.insert(lines, text)
	end
	if #places == 2 and places[1].zone == places[2].zone then
		local zone = ref(places[1].zone)
		local a, b = places[1].conditions, places[2].conditions
		if #a == 0 and #b == 1 and b[1][1] == "key_held" then
			return zone
				.. '<div class="partial-access">Some spawn points require '
				.. ref(b[1][2])
				.. ".</div>"
		end
		if
			#a == 2
			and #b == 2
			and a[1][1] == "quest_done"
			and b[1][1] == "quest_done"
			and a[1][2] == b[1][2]
			and a[2][1] == "room_furnished"
			and b[2][1] == "room_furnished"
		then
			return zone
				.. '<div class="room-options">Complete '
				.. ref(a[1][2])
				.. ", then place either the "
				.. ref(a[2][2])
				.. " or the "
				.. ref(b[2][2])
				.. " in the room.</div>"
		end
	end
	return table.concat(lines, " or ")
end

local function collect(key)
	local groups = { character_drop = {}, vendor = {}, item_drop = {} }
	for _, source in ipairs(Game.sources(key)) do
		local group = groups[source.kind]
		if group then
			assert(not source.conditions[1], "Review conditional acquisition")
			if source.kind ~= "vendor" then
				assert(
					source.probability_min == source.probability_max and source.probability_min,
					"Review variable probability"
				)
			end
			local id = source.source_group_key or source.source_stable_key
			local sig = mw.text.jsonEncode({
				id,
				source.probability_min,
				source.quantity_min,
				source.quantity_max,
			})
			local entry =
				unique(group, sig, { key = id, source = source, places = {}, order = #group + 1 })
			if source.place_set_key then
				addPlaces(entry, source)
			end
		elseif source.kind == "common_world_item" then
			assert(not groups.common and not source.conditions[1], "Review world drops")
			groups.common = source
		end
	end
	return groups
end

local function draw(list, entry, location)
	local source = entry.source
	local line = list:tag("li"):addClass("source-line")
	if source.kind == "item_drop" then
		line:addClass("item-source"):wikitext(ref(entry.key))
	else
		local image = Link.resolve("character", { stablekey = entry.key }).image
		if image and image ~= "" then
			line:tag("div")
				:addClass("portrait")
				:wikitext("[[File:" .. image .. "|80x84px|link=|alt=]]")
		end
		local info = line:tag("div"):addClass("person-info"):wikitext(ref(entry.key))
		if location ~= "" then
			info:tag("div"):addClass("region"):wikitext(location)
		end
	end
	if source.probability_min then
		local rate = line:tag("div"):addClass("rate")
		rate:tag("strong"):wikitext(percent(source.probability_min))
		if source.quantity_max and source.quantity_max > 1 then
			local qty = tostring(source.quantity_min)
			if source.quantity_min ~= source.quantity_max then
				qty = qty .. "–" .. source.quantity_max
			end
			rate:tag("small"):wikitext(qty .. " items")
		end
	end
end

-- Factor out only quest gates shared by every placement in the same zone.
-- Keep narrower access requirements attached to the relevant enemies.
local function sharedAccess(entries)
	if #entries < 2 or entries[1].source.kind ~= "character_drop" then
		return
	end
	local zone, shared
	for _, entry in ipairs(entries) do
		if #entry.places == 0 then
			return
		end
		for _, place in ipairs(entry.places) do
			if zone and zone ~= place.zone then
				return
			end
			zone = place.zone
			local here = {}
			for _, term in ipairs(place.conditions) do
				if term[1] ~= "quest_done" then
					return
				end
				here[term[2]] = true
			end
			shared = shared or here
			for key in pairs(shared) do
				if not here[key] then
					shared[key] = nil
				end
			end
		end
	end
	local required = {}
	for _, term in ipairs(entries[1].places[1].conditions) do
		if shared[term[2]] then
			table.insert(required, ref(term[2]))
		end
	end
	if #required == 0 then
		return
	end
	local notes = {}
	for _, entry in ipairs(entries) do
		local restricted, extra = 0, {}
		for _, place in ipairs(entry.places) do
			local terms = {}
			for _, term in ipairs(place.conditions) do
				if not shared[term[2]] then
					table.insert(terms, ref(term[2]))
				end
			end
			if #terms > 0 then
				restricted = restricted + 1
				table.insert(extra, table.concat(terms, " and "))
			end
		end
		if restricted > 1 then
			return -- Preserve complex alternatives in the full per-row description.
		end
		local prefix = #entry.places > 1 and "Some spawn points also require " or "Also requires "
		notes[entry] = restricted == 0 and "" or prefix .. extra[1] .. "."
	end
	return "To reach these enemies in " .. ref(zone) .. ", complete " .. table.concat(
		required,
		" and "
	) .. ".",
		notes
end

local function section(root, entries, label, basis, common, args)
	if #entries == 0 and not common then
		return
	end
	local group = root:tag("div"):addClass("cp-sources")
	local heading = group:tag("div"):addClass("source-heading")
	heading:tag("h2"):attr("id", label:gsub(" ", "_")):wikitext(label)
	if basis then
		heading:tag("span"):wikitext(basis)
		table.sort(entries, function(a, b)
			local x, y = a.source.probability_min, b.source.probability_min
			if x == y then
				return a.order < b.order
			end
			return x > y
		end)
	end
	if common then
		group:tag("p"):addClass("global-rule"):wikitext(
			"Any enemy with common drops can also drop "
				.. common.quantity_min
				.. "–"
				.. common.quantity_max
				.. " "
				.. (args.unit or "items")
				.. " ("
				.. percent(common.probability_min)
				.. "–"
				.. percent(common.probability_max)
				.. " per kill)."
		)
	end
	local access, notes = sharedAccess(entries)
	if access then
		group:tag("p"):addClass("access"):wikitext(access)
	end
	local seen = {}
	local list = group:tag("ul"):addClass("conditions")
	local count = 0
	for _, entry in ipairs(entries) do
		local s = entry.source
		local location = notes and notes[entry] or region(entry.places)
		if args.location and s.kind == "character_drop" then
			assert(
				#entries == 1 and #entry.places == 1 and #entry.places[1].conditions == 0,
				"Review location override"
			)
			location = args.location
		end
		local target = Link.resolve(entry.key:match("^([^:]+)"), { stablekey = entry.key })
		local sig = mw.text.jsonEncode({
			target.page,
			target.text,
			location,
			s.probability_min,
			s.quantity_min,
			s.quantity_max,
		})
		if not seen[sig] then
			seen[sig] = true
			count = count + 1
			if count == 6 and #entries > 6 then
				group:addClass("catalogue")
				list = group:tag("ul"):addClass("conditions cp-source-extra")
			end
			draw(list, entry, location)
		end
	end
	if count > 5 and #entries > 6 then
		list:attr(
			"data-label",
			(basis and "More drops" or "More vendors") .. " (" .. (count - 5) .. ")"
		)
	end
end

function p.render(frame)
	local args = Args.parentArgs(frame)
	local groups = collect(args.stablekey)
	local root = mw.html.create("div"):addClass("sources"):attr("id", "Sources")
	section(root, groups.vendor, "Vendors", nil, nil, args)
	section(root, groups.character_drop, "Dropped by", "Chance per kill", groups.common, args)
	section(root, groups.item_drop, "From items", "Chance per use", nil, args)
	return tostring(root)
end
return p
