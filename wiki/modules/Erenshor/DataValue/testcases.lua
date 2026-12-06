local DataValue = require("Module:Erenshor/DataValue")
local p = {}
local category = "[[Category:Pages with missing Erenshor data values]]"

local function equals(actual, expected)
	if actual ~= expected then
		error("Expected " .. expected .. ", got " .. tostring(actual))
	end
end

local function contains(text, expected)
	if not string.find(text, expected, 1, true) then
		error("Missing output: " .. expected .. " in " .. text)
	end
end

function p.run()
	equals(DataValue.spawnChanceText("character:dire_wolf_alpha"), "75%")
	equals(DataValue.spawnChanceText("character:dire_wolf_young"), "33.3% to 75%")
	local respawn = DataValue.respawnTimeText("character:dire_wolf_alpha")
	contains(respawn, ">5 minutes</abbr>")
	contains(respawn, 'title="With a full group and the default respawn time setting"')
	contains(DataValue.respawnTimeText("character:dire_wolf_young"), ">5 to 9 minutes</abbr>")
	equals(
		DataValue.respawnTimeText("character:captain_rowan"),
		"a few seconds after you enter the zone"
	)
	equals(DataValue.coordsText("character:dire_wolf_alpha"), "X 54, Z 158")
	local several = DataValue.coordsText("character:dire_wolf_young")
	contains(several, "character:dire_wolf_young has 3 placements")
	contains(several, category)
	local drop = DataValue.dropChanceText("item:gen - skeleton eye", "character:dire_wolf_alpha")
	contains(drop, ">20%</abbr>")
	contains(drop, 'title="At the default loot rate"')
	contains(
		DataValue.dropChanceText("item:gen - skeleton eye", "character:captain_rowan"),
		category
	)
	local missing = DataValue.spawnChanceText("character:missing")
	contains(missing, "No placements for character:missing")
	contains(missing, category)
	contains(DataValue.coordsText(""), "Missing character key")
	return "PASS Erenshor DataValue testcases"
end

return p
