-- Numbers from the game data for running text, so that a walkthrough follows the data after an update:
-- spawn chances, respawn times and coordinates of characters, and drop chances of items.
local Args = require("Module:Erenshor/Args")
local Format = require("Module:Erenshor/Format")
local GameData = require("Module:Erenshor/GameData")
local p = {}
local category = "[[Category:Pages with missing Erenshor data values]]"

-- The kinds of item source whose chance the loot rate of the Server Admin Panel scales.
local LOOT_KINDS = { character_drop = true, special_world_drop = true }

local function message(text)
	return '<span class="erenshor-missing-data">' .. Format.escape(text) .. "</span>" .. category
end

-- A value whose number holds only under a setting, with that setting in its tooltip.
local function noted(text, note)
	return '<abbr class="erenshor-data-value" title="'
		.. Format.escape(note)
		.. '">'
		.. text
		.. "</abbr>"
end

local function percent(value)
	return string.format("%.3g%%", value)
end

local function range(low, high, format)
	local first, last = format(low), format(high or low)
	return first == last and first or (first .. " to " .. last)
end

-- Seconds as players say them: whole minutes from a minute and a half on, seconds below.
local function duration(seconds)
	if seconds < 90 then
		local whole = math.floor(seconds + 0.5)
		return whole .. (whole == 1 and " second" or " seconds")
	end
	local minutes = math.floor(seconds / 60 + 0.5)
	return minutes .. " minutes"
end

local function durations(low, high)
	if low < 90 and high < 90 or low >= 90 and high >= 90 then
		local first, last = duration(low), duration(high)
		if first == last then
			return first
		end
		return first:match("^%d+") .. " to " .. last
	end
	return duration(low) .. " to " .. duration(high)
end

local function spawns(key)
	if Args.isBlank(key) then
		return nil, message("Missing character key")
	end
	local record = GameData.spawns(key)
	if record == nil then
		return nil, message("No placements for " .. key)
	end
	return record
end

-- The chance that a spawn roll of the character's placement picks it, such as 75%.
function p.spawnChanceText(key)
	local record, problem = spawns(key)
	if record == nil then
		return problem
	end
	if record.chanceMin == nil then
		return message("No spawn chance for " .. key)
	end
	return range(record.chanceMin, record.chanceMax, percent)
end

-- How long the character takes to come back, with a full group and the default respawn setting.
function p.respawnTimeText(key)
	local record, problem = spawns(key)
	if record == nil then
		return problem
	end
	if record.respawnMin == nil then
		if record.respawnOnEntry then
			return "a few seconds after you enter the zone"
		end
		return message("No respawn time for " .. key)
	end
	return noted(
		durations(record.respawnMin, record.respawnMax),
		"With a full group and the default respawn time setting"
	)
end

-- Where the character's single placement is, such as X 54, Z 158.
function p.coordsText(key)
	local record, problem = spawns(key)
	if record == nil then
		return problem
	end
	if record.x == nil then
		return message(key .. " has " .. record.places .. " placements")
	end
	return "X " .. record.x .. ", Z " .. record.z
end

-- The chance that a source gives the item, such as 6.74% per kill of a character.
function p.dropChanceText(itemKey, sourceKey)
	if Args.isBlank(itemKey) or Args.isBlank(sourceKey) then
		return message("Missing item or source key")
	end
	local low, high, loot = nil, nil, false
	for _, fact in ipairs(GameData.sources(itemKey)) do
		if
			(fact.source_stable_key == sourceKey or fact.source_copy_stable_key == sourceKey)
			and fact.probability_min ~= nil
		then
			low = math.min(low or fact.probability_min, fact.probability_min)
			high = math.max(high or 0, fact.probability_max or fact.probability_min)
			loot = loot or LOOT_KINDS[fact.kind] == true
		end
	end
	if low == nil then
		return message("No chance for " .. itemKey .. " from " .. sourceKey)
	end
	local text = range(low, high, percent)
	return loot and noted(text, "At the default loot rate") or text
end

function p.spawnChance(frame)
	return p.spawnChanceText(Args.resolve(Args.parentArgs(frame), 1, nil))
end

function p.respawnTime(frame)
	return p.respawnTimeText(Args.resolve(Args.parentArgs(frame), 1, nil))
end

function p.coords(frame)
	return p.coordsText(Args.resolve(Args.parentArgs(frame), 1, nil))
end

function p.dropChance(frame)
	local args = Args.parentArgs(frame)
	return p.dropChanceText(Args.resolve(args, 1, nil), Args.resolve(args, 2, nil))
end

return p
