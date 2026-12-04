local GameData = require("Module:Erenshor/GameData")

local p = {}

local function equal(actual, expected, label)
	if actual ~= expected then
		error(label .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local function fails(call, expected, label)
	local ok, message = pcall(call)
	if ok then
		error(label .. ": expected an error", 2)
	end
	if not tostring(message):find(expected, 1, true) then
		error(label .. ": expected " .. expected .. " in " .. tostring(message), 2)
	end
end

function p.run()
	equal(
		GameData.record("ItemsV2", "item:ember_longsword").name,
		"Ember Longsword",
		"a record by its key"
	)
	equal(GameData.record("ItemsV2", "item:no such item"), nil, "a key that the dataset lacks")
	equal(
		GameData.item("item:ember_longsword"),
		GameData.record("ItemsV2", "item:ember_longsword"),
		"the typed reader"
	)

	local keys = GameData.keys("ItemsV2")
	equal(keys[1], "item:abyssal_plate", "keys start with the first key in sort order")
	for position = 2, #keys do
		if keys[position - 1] >= keys[position] then
			error("keys are not sorted at " .. position)
		end
	end

	fails(function()
		GameData.record("NoSuchDataset", "item:ember_longsword")
	end, "Unknown dataset NoSuchDataset", "an unknown dataset")
	fails(function()
		GameData.checkVersion("ItemsV2", { version = 2, byKey = {} })
	end, "Unsupported version of ItemsV2: 2, expected 3", "an index of another version")
	equal(
		GameData.checkVersion("ItemsV2", { version = 3, byKey = {} }).version,
		3,
		"an index of this version"
	)

	return "PASS Erenshor GameData testcases"
end

return p
