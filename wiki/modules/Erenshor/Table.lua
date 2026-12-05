-- Renders every list and view table of generated data, so all of them sort, filter, annotate and report
-- problems alike. A list module passes its columns, its filters and its rows, and this module writes the
-- table. Wording of the cells belongs to the list module. Its cell formatters return wikitext.

local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")

local p = {}

-- Tables with at least this many rows get the site's DataTables search, filters, fixed header and
-- sorting instead of MediaWiki's sortable tables. Using both would draw two sets of sort arrows.
p.DATATABLE_ROWS = 25
p.FILTER_CATEGORY = "Pages with unknown Erenshor list filters"
p.NOTE_CATEGORY = "Pages with unknown Erenshor list notes"

local function category(name)
	return "[[Category:" .. name .. "]]"
end

-- A visible message for a reader and a tracking category for editors.
function p.message(text, categoryName)
	return '<span class="erenshor-missing-data">'
		.. mw.text.nowiki(text)
		.. "</span>"
		.. (categoryName and category(categoryName) or "")
end

-- A plain value as cell text. Escaping covers the pipe, which would end the cell. A negative number
-- takes the typographic minus sign, as the wiki's tables write it.
function p.cellText(value)
	if value == nil then
		return ""
	end
	if type(value) == "number" then
		local text = Format.number(math.abs(value))
		return value < 0 and "&minus;" .. text or text
	end
	return mw.text.nowiki(tostring(value))
end

local function numberOf(value)
	if type(value) == "number" then
		return value
	end
	return tonumber(value)
end

local function cell(column, row)
	local value = column.value and column.value(row) or row[column.key]
	local text
	if column.format then
		text = column.format(row, value)
	else
		text = p.cellText(value)
	end
	if text == nil or text == "" then
		return "|"
	end
	local attributes = {}
	if column.numeric then
		local sortValue = column.sortValue and column.sortValue(row, value) or numberOf(value)
		if sortValue ~= nil then
			-- MediaWiki's sortable tables read data-sort-value, and DataTables reads data-order.
			attributes[#attributes + 1] = 'data-sort-value="'
				.. tostring(sortValue)
				.. '" data-order="'
				.. tostring(sortValue)
				.. '"'
		end
	end
	if column.class then
		attributes[#attributes + 1] = 'class="' .. column.class .. '"'
	end
	if #attributes > 0 then
		return "| " .. table.concat(attributes, " ") .. " | " .. text
	end
	return "| " .. text
end

local function header(column)
	if column.numeric then
		return '! class="numeric" data-sort-type="number" | ' .. column.header
	end
	return "! " .. column.header
end

-- The filters that the arguments set, and a message for each value that the list does not know.
local function activeFilters(spec, args)
	local active, problems = {}, {}
	local names = {}
	for name in pairs(spec.filters or {}) do
		names[#names + 1] = name
	end
	table.sort(names)
	for _, name in ipairs(names) do
		local filter = spec.filters[name]
		local value = Args.resolve(args, name, nil)
		if value ~= nil then
			local known = filter.known and filter.known(value)
			if known == nil then
				problems[#problems + 1] = p.message(
					"No " .. filter.label .. " is called " .. value .. ".",
					p.FILTER_CATEGORY
				)
			else
				active[#active + 1] = { name = name, filter = filter, value = known }
			end
		end
	end
	return active, problems
end

local function matches(row, active)
	for _, entry in ipairs(active) do
		if not entry.filter.match(row, entry.value) then
			return false
		end
	end
	return true
end

-- Named arguments that are neither options nor filters are notes, named by the page title of a row.
local function notes(spec, args, rows)
	local reserved = {}
	for name in pairs(spec.filters or {}) do
		reserved[name] = true
	end
	for _, name in ipairs(spec.options or {}) do
		reserved[name] = true
	end
	local byTitle = {}
	for _, row in ipairs(rows) do
		local title = spec.noteTitle and spec.noteTitle(row)
		if title ~= nil then
			byTitle[title] = row
		end
	end
	local found, unknown = {}, {}
	for name, value in pairs(args) do
		if type(name) == "string" and not reserved[name] and not Args.isBlank(value) then
			if byTitle[name] ~= nil then
				found[byTitle[name]] = value
			else
				unknown[#unknown + 1] = name
			end
		end
	end
	table.sort(unknown)
	return found, unknown
end

-- Render a list table.
--
-- spec.columns: list of { key, header, numeric, class, filter, value(row), format(row, value), sortValue(row, value) }
--   A column whose filter is set shows one value in every row, so the table leaves it out.
-- spec.filters: map of argument name to { label, known(value) -> normalized value or nil, match(row, value) }
-- spec.options: argument names that the list itself reads, such as a list name
-- spec.noteTitle(row): the page title that names a row's note
-- spec.caption, spec.class: optional caption and extra table classes
-- spec.empty: the message when no row matches the filters
function p.render(spec, rows, args)
	args = args or {}
	local active, out = activeFilters(spec, args)
	local shown = {}
	for _, row in ipairs(rows) do
		if matches(row, active) then
			shown[#shown + 1] = row
		end
	end
	local rowNotes, unknownNotes = notes(spec, args, rows)
	for _, name in ipairs(unknownNotes) do
		out[#out + 1] = p.message(
			"No row of this list is called " .. name .. ". Name a note after the page of its row.",
			p.NOTE_CATEGORY
		)
	end
	if #shown == 0 then
		out[#out + 1] = p.message(spec.empty or "No rows match.")
		return table.concat(out, "\n")
	end
	local classes =
		{ "wikitable", #shown >= p.DATATABLE_ROWS and "datatable compact hover" or "sortable" }
	if spec.class then
		classes[#classes + 1] = spec.class
	end
	local hasNotes = next(rowNotes) ~= nil
	if hasNotes then
		out[#out + 1] =
			mw.getCurrentFrame()
				:extensionTag("templatestyles", "", { src = "Template:Erenshor list/styles.css" })
	end
	out[#out + 1] = '{| class="' .. table.concat(classes, " ") .. '"'
	if spec.caption then
		out[#out + 1] = "|+ " .. spec.caption
	end
	local fixed = {}
	for _, entry in ipairs(active) do
		fixed[entry.name] = true
	end
	local columns = {}
	for _, column in ipairs(spec.columns) do
		if not (column.filter and fixed[column.filter]) then
			columns[#columns + 1] = column
		end
	end
	for _, column in ipairs(columns) do
		out[#out + 1] = header(column)
	end
	for _, row in ipairs(shown) do
		out[#out + 1] = "|-"
		for index, column in ipairs(columns) do
			local text = cell(column, row)
			-- A note sits under the row's first cell, so it takes no width from the other columns.
			-- It keeps the editor's wikitext, unlike generated values.
			if index == 1 and rowNotes[row] ~= nil then
				text = text .. '<div class="erenshor-list-note">' .. rowNotes[row] .. "</div>"
			end
			out[#out + 1] = text
		end
	end
	out[#out + 1] = "|}"
	return table.concat(out, "\n")
end

return p
