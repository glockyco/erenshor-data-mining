local p = {}
local function signed(n)
	return (n > 0 and "+" or "−") .. math.abs(n)
end
function p.render()
	local record = mw.loadData("Module:Erenshor/Data/Standing")[mw.title.getCurrentTitle().text]
	if not record then
		return ""
	end
	local root = mw.html.create("div"):addClass("rd-standing-changes")
	root:tag("p"):wikitext(
		"Starting standing is '''"
			.. record.start
			.. "'''. Use [[Consider]] to check the faction's attitude toward you."
	)
	local last
	for _, row in ipairs(record.rows) do
		if last ~= row.kind then
			last = row.kind
			root:tag("h3"):wikitext(last)
			if last == "Kills" then
				root:tag("p"):wikitext("Changes apply when you get credit for the kill.")
			elseif last == "NPC deaths" then
				root:tag("p"):wikitext(
					"These changes only apply if the game holds you responsible for the death."
				)
			end
		end
		local line = root:tag("div"):addClass("rd-change")
		line:tag("b")
			:addClass(row.amount > 0 and "rd-gain" or "rd-loss")
			:wikitext(signed(row.amount))
		local text = line:tag("div")
		local names = {}
		for _, page in ipairs(row.sources) do
			table.insert(names, "[[" .. page .. "]]")
		end
		text:wikitext(table.concat(names, " · "))
		local other = {}
		for _, effect in ipairs(row.other) do
			local name = effect.linked and ("[[" .. effect.page .. "]]") or effect.page
			table.insert(other, signed(effect.amount) .. " " .. name)
		end
		if #other > 0 then
			text:tag("small"):wikitext("Also " .. table.concat(other, " · "))
		end
	end
	return tostring(root)
end
return p
