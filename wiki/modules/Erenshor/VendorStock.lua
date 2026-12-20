-- Renders what a vendor sells from Module:Erenshor/Data/VendorStock, whose
-- opening comment describes its fields. Names and icons come from
-- Module:Erenshor/Link.
local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local Link = require("Module:Erenshor/Link")

local p = {}

local MISSING_CATEGORY = "[[Category:Pages with missing Erenshor vendor stock data]]"

local function message(text)
	return '<span class="erenshor-missing-data">'
		.. Format.escape(text)
		.. "</span>"
		.. MISSING_CATEGORY
end

local function currentPage()
	return mw.title.getCurrentTitle().prefixedText
end

-- The vendor of an explicit stablekey, or the one vendor whose page is the
-- current page. Returns nil and a message when neither names one vendor.
local function vendorKey(args)
	local stableKey = Args.resolve(args, "stablekey", nil)
	if stableKey ~= nil then
		return stableKey
	end
	local page = Args.resolve(args, "page", nil) or currentPage()
	local keys = Link.pageKeys("character", page)
	if #keys == 0 then
		return nil, "No vendor has the page " .. page .. ". Pass stablekey."
	end
	if #keys > 1 then
		return nil,
			"Several characters have the page "
				.. page
				.. ": "
				.. table.concat(keys, ", ")
				.. ". Pass stablekey."
	end
	return keys[1]
end

local function itemCell(row)
	return Link.render({ kind = "item", stablekey = row.item })
end

local function typeCell(row)
	if row.typePage == nil then
		return Format.escape(row.type)
	end
	return Format.pageLink(row.typePage, row.type)
end

local function conditionCell(row)
	local conditions = {}
	for _, quest in ipairs(row.quests or {}) do
		table.insert(conditions, "Requires " .. Link.render({ kind = "quest", stablekey = quest }))
	end
	for _, furniture in ipairs(row.furniture or {}) do
		table.insert(
			conditions,
			"Requires the "
				.. Link.render({ kind = "item", stablekey = furniture })
				.. " in its room"
		)
	end
	return table.concat(conditions, "<br>")
end

local function hasConditions(rows)
	for _, row in ipairs(rows) do
		if row.quests ~= nil or row.furniture ~= nil then
			return true
		end
	end
	return false
end

local function stockTable(rows, profile)
	-- Without the item type column, a type-first order looks arbitrary. Keep equal prices stable.
	if profile then
		local order = {}
		for i in ipairs(rows) do
			table.insert(order, i)
		end
		table.sort(order, function(a, b)
			if rows[a].price == rows[b].price then
				return a < b
			end
			return rows[a].price < rows[b].price
		end)
		local sorted = {}
		for _, i in ipairs(order) do
			table.insert(sorted, rows[i])
		end
		rows = sorted
	end
	local conditions = hasConditions(rows)
	local header = profile and "! Item" or "! Item name !! Item type !! Price"
	if conditions then
		header = header .. (profile and " !! Unlock" or " !! Unlock condition")
	end
	local class = profile and conditions and "wikitable sortable cp-unlocks" or "wikitable sortable"
	local out = { '{| class="' .. class .. '"' }
	if profile then
		header = header .. " !! Gold"
	else
		table.insert(out, "|+ Store inventory")
	end
	table.insert(out, header)
	for _, row in ipairs(rows) do
		local cells = { "| " .. itemCell(row) }
		if not profile then
			table.insert(cells, typeCell(row))
			table.insert(cells, tostring(row.price))
		end
		if conditions then
			local condition = conditionCell(row)
			table.insert(cells, profile and condition == "" and "Always available" or condition)
		end
		if profile then
			table.insert(
				cells,
				'data-sort-value="'
					.. row.price
					.. '" | '
					.. mw.language.getContentLanguage():formatNum(row.price)
			)
		end
		table.insert(out, "|-")
		table.insert(out, table.concat(cells, " || "))
	end
	table.insert(out, "|}")
	return table.concat(out, "\n")
end

function p.render(args)
	args = args or {}
	local stableKey, problem = vendorKey(args)
	if stableKey == nil then
		return message(problem)
	end
	local rows = mw.loadData("Module:Erenshor/Data/VendorStock")[stableKey]
	if rows == nil then
		return message("Missing vendor stock data: " .. stableKey)
	end
	return stockTable(rows, Args.bool(args, "profile", false))
end

function p.stock(frame)
	return p.render(Args.parentArgs(frame))
end

return p
