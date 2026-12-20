local Link = require("Module:Erenshor/Link")
local p = {}

local function row(label, value)
	if not value or value == "" then
		return ""
	end
	return '<div class="cp-row"><strong>' .. label .. "</strong><div>" .. value .. "</div></div>"
end

local function image(file, label, name)
	if not file or file == "" or not mw.title.new(file, 6).exists then
		return ""
	end
	return '<div class="cp-photo" data-label="'
		.. label
		.. '">[[File:'
		.. file
		.. "|600px|alt="
		.. name
		.. " ("
		.. label
		.. ")]]</div>"
end

function p.spawns(frame)
	local key, zone, terrain, points = frame.args[1], frame.args[2], frame.args[3], frame.args[4]
	local url = assert(Link.mapUrl(key), "Missing character selection")
	-- Old revisions without a camera still open the whole character selection.
	if frame.args[5] then
		local x, y, zoom = tonumber(frame.args[5]), tonumber(frame.args[6]), tonumber(frame.args[7])
		assert(x and y and zoom and zoom >= -6 and zoom <= 4, "Invalid spawn map camera")
		url = url .. "&x=" .. x .. "&y=" .. y .. "&z=" .. zoom
	end
	local locations = mw.text.split(points, ";", true)
	local label = #locations == 1 and "1 spawn point" or #locations .. " spawn points"
	local out = {
		'<div><div class="cp-area'
			.. (#locations > 20 and " cp-dense" or "")
			.. '">[[File:'
			.. terrain
			.. "|600px|link="
			.. url
			.. "|alt="
			.. zone
			.. ", "
			.. label
			.. " on the interactive map]]<b>↑ N</b>",
	}
	for _, coords in ipairs(locations) do
		local pair = mw.text.split(coords, ",", true)
		table.insert(
			out,
			'<span class="cp-pin" style="left:'
				.. tonumber(pair[1])
				.. "%;top:"
				.. tonumber(pair[2])
				.. '%"></span>'
		)
	end
	table.insert(
		out,
		"</div>[[" .. zone .. ']] <span class="cp-site-count">· ' .. label .. "</span></div>"
	)
	return table.concat(out)
end

function p.profile(frame)
	local a = frame:getParent().args
	local npc = a.type == "NPC"
	local url = Link.mapUrl(a.stablekey)
	local out =
		{ '<div class="cp-nav">', npc and "[[NPCs|← All NPCs]]" or "[[Enemies|← All enemies]]" }
	for section in mw.text.gsplit(a.sections or "", ";", true) do
		if section ~= "" then
			table.insert(out, "[[#" .. section .. "|" .. section .. "]]")
		end
	end
	if url then
		table.insert(out, "<span>[" .. url .. " Interactive map]</span>")
	end
	table.insert(out, '</div><div class="cp-card"><div class="cp-name">' .. a.name .. "</div>")
	local render = image(a.render, "Render", a.name)
	table.insert(out, render)
	if render == "" or a.illustrated ~= "yes" then
		table.insert(out, image(a.screenshot, "Screenshot", a.name))
	end
	local level = row(a.encounterlevels and "Level" or "Base level", a.encounterlevels or a.level)
	table.insert(out, row("Role", a.role or a.type))
	if not npc then
		table.insert(out, level)
	end
	if not a.locations then
		table.insert(out, row("Zone", a.zones))
	end
	table.insert(out, row("Position", a.position))
	table.insert(out, row("Faction", a.faction))
	table.insert(out, '<div class="cp-extra">')
	if url and a.terrain and a.x and a.y then
		table.insert(
			out,
			'<div class="cp-map">[[File:'
				.. a.terrain
				.. "|600px|link="
				.. (a.zoneentry or url)
				.. "|alt="
				.. a.name
				.. (a.zoneentry and " on the zone page" or " on the interactive map")
				.. ']]<span class="cp-pin" style="left:'
				.. tonumber(a.x)
				.. "%;top:"
				.. tonumber(a.y)
				.. '%"></span><b>↑ N</b></div>'
		)
		local localLink = a.zoneentry and ("[[" .. a.zoneentry .. "|Zone entry]] · ") or ""
		table.insert(
			out,
			'<div class="cp-caption">' .. localLink .. "[" .. url .. " Interactive map]</div>"
		)
	end
	if npc then
		table.insert(out, '</div><div class="cp-npc-combat">')
	else
		table.insert(out, '<div class="cp-sub">Combat</div>')
	end
	if npc then
		table.insert(out, level)
	end
	if not a.locations then
		table.insert(out, row("[[Enemy mechanics#Respawn timers|Respawn]] (full party)", a.respawn))
		table.insert(out, row("Spawn chance", a.spawnchance))
	end
	for _, field in ipairs({ { "Health", "health" }, { "Mana", "mana" }, { "Armor class", "ac" } }) do
		local value = a[field[2]]
		if value and value ~= "" then
			table.insert(
				out,
				row(field[1], mw.language.getContentLanguage():formatNum(tonumber(value) or value))
			)
		end
	end
	local res = {}
	for _, label in ipairs({ "Magic", "Poison", "Elemental", "Void" }) do
		local value = a[string.lower(label)]
		if value and value ~= "" then
			table.insert(res, row(label, value))
		end
	end
	if #res > 0 then
		table.insert(
			out,
			'<div class="cp-sub">Resistances</div><div class="cp-res">'
				.. table.concat(res)
				.. "</div>"
		)
	end
	if not a.abilities then
		table.insert(out, row("Spells", a.spells))
	end
	if a.factionChange and a.factionChange ~= "" then
		table.insert(
			out,
			'<div class="cp-sub">Standing on kill</div><div class="cp-standing">'
				.. a.factionChange
				.. "</div>"
		)
	end
	table.insert(out, "</div></div>")
	return table.concat(out)
end

-- mw.loadData exposes read-only proxies. Length and table.concat need ordinary arrays.
local function join(values, separator)
	local parts = {}
	for _, value in ipairs(values) do
		table.insert(parts, value)
	end
	return table.concat(parts, separator)
end

function p.dialogue(frame)
	local rows = mw.loadData("Module:Erenshor/Data/Dialogs")[frame.args[1]]
	if not rows then
		error("Missing dialogue for " .. frame.args[1])
	end
	local out = {}
	local function quote(label, text, prompt)
		table.insert(
			out,
			'<div class="cp-label">'
				.. (prompt and '<span class="cp-keyword">' .. mw.text.nowiki(prompt) .. "</span>" or "")
				.. mw.text.nowiki(label)
				.. '</div><div class="cp-quote">'
				.. mw.text.nowiki(text)
				.. "</div>"
		)
	end
	for _, line in ipairs(rows) do
		-- NPCDialogManager compares typed prompts case-insensitively.
		local seen, words = {}, {}
		for _, word in ipairs(line.keywords) do
			local key = mw.ustring.lower(word)
			if not seen[key] then
				table.insert(words, word)
				seen[key] = #words
			elseif word ~= key then
				words[seen[key]] = word
			end
		end
		local prompt = words[1] and ("[" .. table.concat(words, ", ") .. "]") or nil
		local label = prompt and "" or "Greeting"
		if line.classes then
			label = label .. " · " .. join(line.classes, ", ")
		end
		quote(label, join(line.text, " "), prompt)
		if line.rejection then
			quote("Other classes", line.rejection)
		end
		local quest = line.assignQuest
		if quest and quest.page then
			table.insert(
				out,
				'<div class="cp-start">Starts [[' .. quest.page .. "|" .. quest.name .. "]]</div>"
			)
		end
	end
	return table.concat(out)
end
return p
