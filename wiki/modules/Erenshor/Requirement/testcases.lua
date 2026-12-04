local Requirement = require("Module:Erenshor/Requirement")
local GameData = require("Module:Erenshor/GameData")

local p = {}

local function equal(actual, expected, label)
	if actual ~= expected then
		error(label .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local function contains(text, expected, label)
	if not mw.text.unstrip(text):find(expected, 1, true) then
		error(label .. ": expected " .. expected .. " in " .. text, 2)
	end
end

function p.run()
	equal(
		Requirement.condition({ predicate = "time_of_day", value = "night" }, "availability"),
		"Only at night (10 PM to 6 AM)",
		"time of day"
	)
	contains(
		Requirement.condition({
			predicate = "quest_done",
			reference_stable_key = "quest:catfordeer",
		}),
		'Requires <span class="erenshor-link erenshor-link--quest"',
		"a completed quest links its page"
	)
	contains(
		Requirement.condition({
			predicate = "item_held",
			reference_stable_key = "item:quest - game piece ember",
			minimum = 3,
		}),
		" ×3",
		"a held item counts above one"
	)
	equal(
		Requirement.condition({ predicate = "actor_level", actor = "player", minimum = 10 }),
		"Requires level 10 or higher",
		"level"
	)
	equal(
		Requirement.condition({ predicate = "quality", value = "blessed" }),
		nil,
		"item-only predicate"
	)

	-- A reason names what connects the step to its prerequisite, once per kind of connection.
	local requires = GameData.requires("quest:shared-line-b")
	local byItem = Requirement.reasons(requires[1].reasons, requires[1].key)
	contains(byItem, "for Ember Acolyte", "a required item is the reason")
	if byItem:find("<", 1, true) then
		error("a reason is plain text without links: " .. byItem)
	end
	contains(
		Requirement.reasons(requires[2].reasons, requires[2].key),
		"to reach ",
		"a character inside a locked area"
	)
	equal(
		Requirement.reasons(GameData.requires("zone:hidden")[1].reasons, "quest:shared-line-a"),
		"to pass Gate of the Hidden Vale",
		"a barrier has a name and no page"
	)
	equal(
		Requirement.reasons(
			GameData.requiresOneOf("quest:findazynthi")[1][1].reasons,
			"quest:inteltokilkay"
		),
		"",
		"the Start row says that another quest starts it"
	)
	equal(
		Requirement.reasons({
			{ relation = "quest done", key = "quest:catfordeer" },
			{ relation = "started", key = "quest_start:quest:x" },
			{ relation = "quest active", key = "quest_start:quest:x" },
		}, "quest:catfordeer"),
		"",
		"the prerequisite is not named again, and its start is no reason"
	)
	equal(
		Requirement.reasons({
			{ relation = "required item", key = "item:quest - game piece ember" },
			{ relation = "barrier", key = "door:fixture:gate" },
		}, "quest:catfordeer"),
		"for Ember Acolyte, to pass Gate of the Hidden Vale",
		"reasons of several kinds in a fixed order"
	)
	equal(
		Requirement.reasons({
			{ relation = "talk to", key = "door:fixture:gate" },
			{ relation = "turn in to", key = "door:fixture:gate" },
			{ relation = "talk to", key = 'character:captain  rowan "copy" & <test>' },
		}, "quest:catfordeer"),
		"to reach Gate of the Hidden Vale and Captain Rowan",
		"one name is given once, whatever leads to it"
	)
	if pcall(Requirement.reasons, { { relation = "unknown", key = "item:x" } }, "quest:y") then
		error("an unknown relation must fail")
	end

	equal(#GameData.requires("quest:a skeleton eye for alyssa fearnon"), 0, "a quest without steps")
	equal(
		GameData.opens("quest:inteltokilkay")[1].choice,
		true,
		"an alternative is marked where it opens"
	)

	return "PASS Erenshor Requirement testcases"
end

return p
