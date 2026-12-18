-- One result per item page, with the same icon used by generated links.
local p = {}

function p.index(frame)
	local pages, rows = {}, {}
	for key, entry in pairs(mw.loadData("Module:Erenshor/Data/Links").byKey) do
		if entry.kind == "item" and entry.page and entry.page ~= "" then
			local prior = pages[entry.page]
			if not prior or key < prior.key then
				pages[entry.page] = entry
			end
		end
	end
	-- Older pages without a game key can be supplied as title=icon.png[;removed].
	for title, file in pairs(frame.args) do
		if type(title) == "string" and not pages[title] and file ~= "" then
			local image, removed = string.gsub(file, ";removed$", "")
			table.insert(rows, { title, image, removed > 0 })
		end
	end
	for title, entry in pairs(pages) do
		table.insert(rows, { title, entry.image or "" })
	end
	table.sort(rows, function(a, b)
		return a[1] < b[1]
	end)
	return tostring(
		mw.html.create("div"):attr("class", "ix-data"):attr("data-items", mw.text.jsonEncode(rows))
	)
end

return p
