local Table = require("Module:Erenshor/Table")

local p = {}

local function contains(text, expected, label)
	if not text:find(expected, 1, true) then
		error(label .. ": expected " .. expected .. " in " .. text, 2)
	end
end

local function equal(actual, expected, label)
	if actual ~= expected then
		error(label .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local function lacks(text, unexpected, label)
	if text:find(unexpected, 1, true) then
		error(label .. ": did not expect " .. unexpected .. " in " .. text, 2)
	end
end

local CLASSES = { bard = "Bard", druid = "Druid" }

local SPEC = {
	columns = {
		{ key = "name", header = "Name" },
		{ key = "level", header = "Level", numeric = true },
		{
			key = "classes",
			header = "Classes",
			format = function(row)
				return table.concat(row.classes, ", ")
			end,
		},
	},
	filters = {
		class = {
			label = "class",
			known = function(value)
				return CLASSES[mw.ustring.lower(value)]
			end,
			match = function(row, class)
				for _, name in ipairs(row.classes) do
					if name == class then
						return true
					end
				end
				return false
			end,
		},
	},
	options = { 1 },
	noteTitle = function(row)
		return row.name
	end,
	empty = "No weapon matches.",
}

local ROWS = {
	{ name = "Lute", level = 9, classes = { "Bard" } },
	{ name = "Staff", level = 10, classes = { "Druid" } },
	{ name = "Pipe | Drum", classes = { "Bard", "Druid" } },
}

function p.run()
	local all = Table.render(SPEC, ROWS, { "weapons" })
	contains(all, '{| class="wikitable sortable"', "a short table sorts without DataTables")
	lacks(all, "datatable", "a short table")
	contains(all, '! class="numeric" data-sort-type="number" | Level', "a numeric header")
	contains(all, '| data-sort-value="9" data-order="9" | 9', "a number sorts by its value")
	contains(
		all,
		'| data-sort-value="10" data-order="10" | 10',
		"10 sorts after 9 by value, not by text"
	)
	contains(all, "| Pipe &#124; Drum", "a pipe in a value does not end its cell")
	equal(Table.cellText(-10), "&minus;10", "a negative number takes the minus sign")
	equal(Table.cellText(1.5), "1.5", "a decimal keeps its digits")
	contains(all, "|-\n| Pipe &#124; Drum\n|\n", "a missing value is an empty cell")
	lacks(all, "Notes", "a table without notes")

	local bard = Table.render(SPEC, ROWS, { "weapons", class = "bard" })
	contains(bard, "| Lute", "a filter keeps matching rows")
	lacks(bard, "| Staff", "a filter drops other rows")

	local bySlot = {
		columns = {
			{ key = "name", header = "Name" },
			{ key = "slot", header = "Slot", filter = "slot" },
		},
		filters = {
			slot = {
				label = "slot",
				known = function(value)
					return value
				end,
				match = function(row, slot)
					return row.slot == slot
				end,
			},
		},
	}
	local slotRows = { { name = "Cap", slot = "Head" }, { name = "Boot", slot = "Feet" } }
	contains(Table.render(bySlot, slotRows, {}), "! Slot", "an unset filter keeps its column")
	lacks(
		Table.render(bySlot, slotRows, { slot = "Head" }),
		"! Slot",
		"a set filter leaves out its column"
	)

	local misspelt = Table.render(SPEC, ROWS, { class = "Bart" })
	contains(misspelt, "No class is called Bart.", "an unknown filter value says so")
	contains(
		misspelt,
		"[[Category:" .. Table.FILTER_CATEGORY .. "]]",
		"an unknown filter value is tracked"
	)

	local noted = Table.render(SPEC, ROWS, { Lute = "Sold in [[Port Azure]].", Harp = "Gone." })
	lacks(noted, "! Notes", "a note adds no column")
	contains(
		noted,
		'Lute<div class="erenshor-list-note">Sold in [[Port Azure]].</div>',
		"a note sits under its row's first cell with the editor's wikitext"
	)
	contains(noted, "No row of this list is called Harp.", "an unknown note says so")
	contains(noted, "[[Category:" .. Table.NOTE_CATEGORY .. "]]", "an unknown note is tracked")

	local none = Table.render(SPEC, { ROWS[1] }, { class = "druid" })
	contains(none, "No weapon matches.", "no matching row shows the list's message")
	lacks(none, "{|", "no table without rows")

	local many = {}
	for index = 1, Table.DATATABLE_ROWS do
		many[index] = { name = "Weapon " .. index, level = index, classes = { "Bard" } }
	end
	contains(
		Table.render(SPEC, many, {}),
		'{| class="wikitable datatable compact hover"',
		"a long table gets DataTables"
	)

	return "PASS Erenshor Table testcases"
end

return p
