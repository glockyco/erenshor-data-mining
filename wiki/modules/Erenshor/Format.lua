local p = {}

local function isBlank(value)
	return value == nil or tostring(value):match("^%s*$") ~= nil
end

function p.escape(value)
	if value == nil then
		return ""
	end

	local text = tostring(value)
	text = text:gsub("&", "&amp;")
	text = text:gsub("<", "&lt;")
	text = text:gsub(">", "&gt;")
	return text
end

-- MediaWiki collapses raw attribute whitespace. Encode serialized identity attributes, not raw values.
-- additionalAttributes is an optional set of exact attribute names whose values also carry identities.
function p.preserveIdentityAttributes(html, additionalAttributes)
	local output = tostring(html):gsub('(data%-erenshor%-[%w%-]+)="([^"]*)"', function(name, key)
		if not name:match("key$") and not (additionalAttributes and additionalAttributes[name]) then
			return name .. '="' .. key .. '"'
		end
		local encoded = key:gsub("%s+", function(spaces)
			if spaces == " " then
				return spaces
			end
			return spaces:gsub(".", function(character)
				return "&#" .. string.byte(character) .. ";"
			end)
		end)
		return name .. '="' .. encoded .. '"'
	end)
	return output
end

function p.pageLink(page, label)
	if isBlank(page) then
		return ""
	end

	if isBlank(label) or tostring(label) == tostring(page) then
		return string.format("[[%s]]", tostring(page))
	end

	return string.format("[[%s|%s]]", tostring(page), tostring(label))
end

function p.classList(classes)
	if classes == nil then
		return ""
	end

	local links = {}
	for _, class in ipairs(classes) do
		if not isBlank(class) then
			table.insert(links, p.pageLink(class))
		end
	end

	return table.concat(links, " / ")
end

local function classValues(value)
	if type(value) == "table" then
		value = value.args[1]
	end
	local values = {}
	for entry in tostring(value or ""):gmatch("[^,]+") do
		local trimmed = mw.text.trim(entry)
		if trimmed ~= "" then
			values[#values + 1] = trimmed
		end
	end
	return values
end

local function renderClassSpans(names)
	local spans = {}
	for _, name in ipairs(names) do
		spans[#spans + 1] = '<span class="item-tooltip-class">' .. p.escape(name) .. "</span>"
	end
	return table.concat(spans)
end

function p.classSpans(value)
	return renderClassSpans(classValues(value))
end

local function classLevels(value)
	local levels = {}
	for _, pair in ipairs(classValues(value)) do
		local name, level = pair:match("^(.-)%s*:%s*(%d+)$")
		name = name and mw.text.trim(name)
		local requiredLevel = tonumber(level)
		if isBlank(name) or requiredLevel == nil or requiredLevel <= 0 then
			error("Invalid class level pair: " .. pair, 2)
		end
		levels[#levels + 1] = { name = name, level = requiredLevel }
	end
	return levels
end

local function levelRows(levels)
	local rows = {}
	for _, entry in ipairs(levels) do
		rows[#rows + 1] = '<div class="item-tooltip-book-class-req">'
			.. p.escape(entry.name)
			.. ": "
			.. tostring(entry.level)
			.. "</div>"
	end
	return table.concat(rows)
end

function p.classLevelRows(value)
	return levelRows(classLevels(value))
end

-- ItemInfoWindow.DisplayItem uses a different order from the skill book's level rows.
local itemClassOrder = {
	Arcanist = 1,
	Windblade = 2,
	Druid = 3,
	Paladin = 4,
	Stormcaller = 5,
	Reaver = 6,
	Bard = 7,
}

function p.classBand(frame)
	local classes
	if isBlank(frame.args[1]) then
		classes = {}
		for _, entry in ipairs(classLevels(frame.args[2])) do
			classes[#classes + 1] = entry.name
		end
	else
		classes = classValues(frame.args[1])
	end
	table.sort(classes, function(left, right)
		local leftOrder = itemClassOrder[left] or math.huge
		local rightOrder = itemClassOrder[right] or math.huge
		if leftOrder == rightOrder then
			return left < right
		end
		return leftOrder < rightOrder
	end)
	local spans = renderClassSpans(classes)
	if spans == "" then
		return ""
	end
	return '<div class="item-tooltip-classes">' .. spans .. "</div>"
end

function p.bookLevels(frame)
	local levels = classLevels(frame.args[1])
	if #levels == 0 then
		return ""
	end
	local shared = frame.args[2] == "scroll"
	local first = levels[1].level
	for _, entry in ipairs(levels) do
		shared = shared and entry.level == first
	end
	local label = '<div class="item-tooltip-book-requirement">'
	if shared then
		return label .. "Required Level: " .. first .. "</div>"
	end
	return label
		.. (frame.args[2] == "scroll" and "Required Level:" or "REQUIRED LEVEL:")
		.. '</div><div class="item-tooltip-book-class-requirements">'
		.. levelRows(levels)
		.. "</div>"
end

-- Erenshor uses a single gold currency (Item.ItemValue is a flat integer the
-- game prints verbatim); there is no silver/copper. Render the raw value.
function p.currency(value)
	local amount = tonumber(value)
	if amount == nil then
		return ""
	end
	return tostring(math.floor(amount))
end

-- A number as the wiki shows it: "4", "1.66", "0.0455". The game stores most values as 32-bit floats,
-- which the exported data holds as doubles such as 1.6599999666214. Six significant digits are what a
-- 32-bit float carries, so they drop that noise without hiding a real digit. Whole numbers keep every digit.
function p.number(value)
	if value == math.floor(value) then
		return string.format("%d", value)
	end
	return string.format("%g", value)
end

function p.signedStat(value)
	local amount = tonumber(value) or 0
	if amount >= 0 then
		return "+" .. p.number(amount)
	end
	return p.number(amount)
end

function p.resistLabel(resist)
	if isBlank(resist) then
		return ""
	end

	local text = tostring(resist):lower()
	return text:sub(1, 1):upper() .. text:sub(2) .. " Resist"
end

-- A duration in seconds as the infobox shows it: "1 second", "9 seconds",
-- "13.33 seconds". A whole number has no decimal places.
function p.seconds(value)
	local number = tonumber(value)
	if number == nil then
		return ""
	end
	local text = p.number(number)
	return text .. (number == 1 and " second" or " seconds")
end

function p.categories(categories)
	if categories == nil then
		return ""
	end

	local out = {}
	for _, category in ipairs(categories) do
		if not isBlank(category) then
			table.insert(out, string.format("[[Category:%s]]", tostring(category)))
		end
	end

	return table.concat(out)
end

return p
