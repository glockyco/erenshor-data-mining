local byKey = mw.loadData("Module:Erenshor/Data/Links").byKey
local item = "item:gen - skeleton eye"
local sources, places, references = {}, {}, {}
for index, row in ipairs({
	{ "vendor", "character:alyssa fearnon", "zone:hidden" },
	{ "character_drop", "character:dire_wolf_young", "zone:PortAzure", 20 },
	{ "character_drop", "character:dire_wolf_alpha", "zone:PortAzure", 20 },
	{ "vendor", "character:alexander farland", "zone:ElderstoneMines" },
	{ "vendor", "character:captain_rowan", "zone:PortAzure" },
	{ "vendor", "character:captain_rowan", "zone:PortAzure" },
	{ "character_drop", "character:candlekeeper", "zone:saltedstrand", 90 },
}) do
	local place = "fixture:" .. index
	places[place] = { { zone_stable_key = row[3] } }
	for _, key in ipairs({ row[2], row[3] }) do
		local entry = byKey[key]
		references[key] = { key = key, name = entry.name, page = entry.page }
	end
	sources[index] = {
		kind = row[1],
		source_stable_key = row[2],
		place_set_key = place,
		probability_min = row[4],
	}
end
return {
	byKey = { [item] = { sources = sources, usages = {}, references = references } },
	places = places,
}
