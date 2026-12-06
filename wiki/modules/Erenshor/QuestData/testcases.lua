local QuestData = require("Module:Erenshor/QuestData")
local p = {}
local CATEGORY = "[[Category:Pages with missing Erenshor quest data]]"

local function contains(actual, expected, label)
	if actual == nil or string.find(actual, expected, 1, true) == nil then
		error(label .. ": missing " .. expected, 2)
	end
end

local function absent(actual, unexpected, label)
	if actual ~= nil and string.find(actual, unexpected, 1, true) ~= nil then
		error(label .. ": unexpected " .. unexpected, 2)
	end
end

local function empty(actual, label)
	if actual ~= nil then
		error(label .. ": expected no row, got " .. actual, 2)
	end
end

local function equal(actual, expected, label)
	if actual ~= expected then
		error(label .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local function withoutMarkers(text)
	return (string.gsub(text or "", "UNIQ%-%-[%w%-]+%-QINU", ""))
end

local function everything(fields)
	local out = {}
	for _, name in ipairs({
		"zone",
		"start",
		"turnin",
		"bring",
		"experience",
		"gold",
		"items",
		"factions",
		"unlocks",
		"rewardnote",
		"repeatable",
		"onturnin",
		"completes",
		"requires",
		"requiresoneof",
		"opens",
	}) do
		if fields[name] then
			table.insert(out, fields[name])
		end
	end
	return table.concat(out, "\n")
end

local function inOrder(actual, expected, label)
	local at = 1
	for _, needle in ipairs(expected) do
		local first, last = actual:find(needle, at, true)
		if not first then
			error(label .. ": missing or out of order: " .. needle, 2)
		end
		at = last + 1
	end
end

-- The route of a start or turn-in row that names this identity.
local function routeWith(text, key)
	for part in mw.text.gsplit(text or "", "<br>or ", true) do
		if string.find(part, key, 1, true) then
			return part
		end
	end
	return nil
end

function p.run()
	local kinds = {
		source = true,
		prerequisites = "quest",
		notOwnedItem = "item",
		blockedByQuest = "quest",
		requiredItem = "item",
		furniture = "item",
		item = "item",
		nextQuest = "quest",
		unlocksItem = "item",
		faction = "faction",
		quest = "quest",
		zones = "zone",
	}
	local lists = { prerequisites = true, zones = true }
	local seen = {}
	local function check(field, reference, expected)
		if
			type(reference) ~= "table"
			or type(reference.key) ~= "string"
			or string.sub(reference.key, 1, #expected + 1) ~= expected .. ":"
			or type(reference.name) ~= "string"
			or reference.name == ""
			or (reference.page ~= nil and type(reference.page) ~= "string")
		then
			error("Invalid fixture native reference: " .. field)
		end
	end
	for _, rows in pairs(mw.loadData("Module:Erenshor/Data/Quests")) do
		for _, row in ipairs(rows) do
			for field, kind in pairs(kinds) do
				local value = row[field]
				if value ~= nil then
					local expected = field == "source" and row.sourceKind or kind
					if lists[field] then
						-- mw.loadData tables support ipairs, not the length operator.
						local count = 0
						for _, reference in ipairs(value) do
							check(field, reference, expected)
							count = count + 1
						end
						if count == 0 then
							error("Empty fixture reference list: " .. field)
						end
					else
						check(field, value, expected)
					end
					seen[field] = true
				end
			end
		end
	end
	for field in pairs(kinds) do
		if not seen[field] then
			error("Missing native reference field coverage: " .. field)
		end
	end

	local eye = QuestData.fields({ stablekey = "quest:a skeleton eye for alyssa fearnon" })
	contains(eye.start, 'data-erenshor-key="character:alyssa fearnon"', "keyword giver identity")
	contains(
		eye.start,
		'<span style="color: #16ec00">[favor]</span>',
		"keyword in the game's style"
	)
	contains(eye.zone, 'data-erenshor-key="zone:hidden"', "zone of the giver")
	contains(eye.zone, 'data-erenshor-key="zone:PortAzure"', "zone of the giver's second copy")
	absent(eye.start, "<br>or ", "copies of one giver are one route")
	contains(eye.turnin, 'data-erenshor-quest-method="item_turnin"', "turn-in route")
	contains(eye.bring, "1 × ", "required quantity")
	absent(eye.bring, "you keep", "a consumed item is not given back")
	if eye.experience ~= "155" then
		error("experience: " .. tostring(eye.experience))
	end
	contains(eye.items, 'data-erenshor-key="item:belt - 5 - bonestudded belt"', "item reward")
	local _, beltCount =
		string.gsub(eye.items, 'data%-erenshor%-key="item:belt %- 5 %- bonestudded belt"', "")
	if beltCount ~= 1 then
		error("trade reward row repeats the variant item: " .. beltCount .. " belts")
	end
	empty(eye.gold, "no gold row for zero gold")
	contains(eye.factions, 'data-erenshor-key="faction:fernalla"', "faction effect identity")
	contains(eye.factions, "+1", "positive faction effect")
	contains(eye.factions, "-1", "negative faction effect")
	contains(eye.repeatable, 'data-erenshor-quest-repeatable="true"', "repeatable turn-in")
	empty(eye.rewardnote, "no reward note without another completion")
	if
		withoutMarkers(everything(eye))
		~= withoutMarkers(everything(QuestData.fields({
			page = "A Skeleton Eye for Alyssia Fearnon",
		})))
	then
		error("unambiguous quest page inference differs from explicit stablekey")
	end
	local journal =
		QuestData.renderJournal({ stablekey = "quest:a skeleton eye for alyssa fearnon" })
	contains(journal, "Return a Skeleton Eye to Alyssia Fernon in Hidden Hills.", "journal text")
	contains(journal, "<br>She has warned you", "journal paragraphs")
	local step = {
		stablekey = "quest:a skeleton eye for alyssa fearnon",
		title = "Take the quest",
		subject = "character:alyssa fearnon",
		dialogue = "start",
	}
	local start = QuestData.renderStep(step)
	contains(start, "mw-collapsible mw-collapsed", "starts collapsed")
	inOrder(start, {
		"Perhaps you can",
		"Alyssia Fearnon, to Paladin and Druid characters",
		"I have nothing to say to you.",
		"Alyssia Fearnon, to other classes",
		"You say</i> ",
		"[help]",
		"Why you know this word:",
		"Captain Rowan",
		"says Alyssia needs help.",
		"I have a",
		"You say</i> ",
		"[favor]",
		"Bring me a Skeleton Eye.",
		"(gives the quest)",
	}, "starting conversation")
	absent(start, "{source}", "source placeholder replaced")
	contains(
		start,
		"[https://erenshor.compendiums.org/map?sel=npc%3AAlyssia+Fearnon Map]",
		"a character at several spawn points opens the map's search for her"
	)
	contains(
		QuestData.renderStep({ title = "Find Rowan", subject = "character:captain_rowan" }),
		"map?sel=marker%3Aspawn%3Aportazure%3Arowan Map]",
		"a character at one spawn point opens its marker"
	)
	absent(
		QuestData.renderStep({ title = "Pick a draught", subject = "item:healing_draught" }),
		"erenshor-quest-step-map",
		"an identity the map does not show has no map link"
	)
	local gated = QuestData.renderStep({
		stablekey = "quest:a skeleton eye for alyssa fearnon",
		title = "Buy a sleeve",
		sources = "item:arm - 19  - ancient guardian sleeve",
	})
	contains(gated, 'data-erenshor-predicate="room_furnished"', "a source says who can use it")
	absent(
		gated,
		'data-erenshor-predicate="item_held"',
		"a condition of the operation stays on the item page"
	)
	contains(gated, "See all sources", "the item page lists what the step leaves out")
	step.dialogue = "turnin"
	local turnin = QuestData.renderStep(step)
	contains(turnin, "You found the eye!<br>Here is your belt.", "turn-in dialogue")
	absent(turnin, "Bring me a Skeleton Eye.", "turn-in excludes starting dialogue")
	step.dialogue = "event"
	local event = QuestData.renderStep(step)
	inOrder(event, {
		"Alyssia shouts: The eye glows!<br>Rest now, old bones.",
		"<small>Shout</small>",
		"SKELETON SHOUTS: THE EYE IS MINE!",
		"<small>Battle message, one line at random</small>",
	}, "event lines in the game's order, grouped by how the chat shows them")
	absent(event, "Here is your belt.", "event lines exclude the turn-in")
	local noEvent = QuestData.renderStep({
		stablekey = "quest:goodsoil",
		title = "Hear the news",
		dialogue = "event",
	})
	contains(noEvent, "Missing quest event dialogue: quest:goodsoil", "a quest without event lines")
	local talk = QuestData.renderStep({
		title = "Hear about Goodsoil",
		subject = "character:angus hawer",
		dialogue = "talk",
		greeting = "yes",
		keywords = " Goodsoil, , Fernalla, Yarren, remember ",
	})
	inOrder(talk, {
		"I barely got away",
		'<span style="color: #16ec00">[Goodsoil]</span>',
		"You say</i> ",
		"[Goodsoil]",
		mw.text.nowiki("I don't know"),
		'<span style="color: #16ec00">[Fernalla]</span>',
		"You say</i> ",
		"[Fernalla]",
		"Missing character dialogue: character:angus hawer (Fernalla)",
		"You say</i> ",
		"[Yarren]",
		"Good riddance to Yarren",
		"Yarren came back for the ashes",
		"Angus Hawer, after The Tragedy at Goodsoil",
		"You say</i> ",
		"[remember]",
		mw.text.nowiki("I don't know"),
	}, "greeting and requested replies in order, even after a missing word")
	contains(talk, CATEGORY, "missing talk keyword tracked")
	local _, gated = string.gsub(talk, "Yarren came back for the ashes", "")
	if gated ~= 1 then
		error(
			"a reply that answers two spellings of the word shows once, not " .. gated .. " times"
		)
	end
	local sourceTalk = QuestData.renderStep({
		title = "Hear about Yarren",
		subject = "character:alyssa fearnon",
		source = "character:angus hawer",
		dialogue = "talk",
		keywords = "yarren",
	})
	contains(sourceTalk, "Good riddance to Yarren", "explicit speaker overrides the subject")
	absent(sourceTalk, "I barely got away", "greeting is opt-in")
	absent(sourceTalk, CATEGORY, "valid talk does not require a quest")
	local classTalk = QuestData.renderStep({
		title = "Ask Alyssa",
		subject = "character:alyssa fearnon",
		dialogue = "talk",
		greeting = "yes",
		keywords = "eye",
	})
	inOrder(classTalk, {
		"Well met, sister of the cloth.",
		"Alyssia Fearnon, to Paladin and Druid characters",
		"I have nothing to say to you.",
		"Alyssia Fearnon, to other classes",
		"[eye]",
		"Bring me a skeleton eye.",
	}, "a class-limited greeting names its classes and what everyone else hears")
	local copyTalk = QuestData.renderStep({
		title = "Ask Angus at the camp",
		subject = "character:angus hawer:camp",
		dialogue = "talk",
		keywords = "camp",
	})
	inOrder(copyTalk, {
		"Angus Hawer render.png",
		"The camp is safer than Goodsoil ever was.",
		"Angus Hawer",
	}, "another copy of a character shows the picture and name of its page")
	local note = QuestData.renderStep({
		stablekey = "quest:shared-line-a",
		title = "Read the note",
		dialogue = "note",
	})
	contains(note, "The note", "note foldout title")
	contains(
		note,
		"First, search the ruins.<br>You will find the missing letter there.",
		"item-read lore"
	)
	local timeline = QuestData.renderChain({
		stablekey = "quest:shared-line-b",
		["summary quest:shared-line-b"] = "Return the letter.",
	})
	inOrder(timeline, {
		"Quest Line Fixture A",
		"Find the missing letter.",
		"25 experience",
		'erenshor-quest-chain-part erenshor-quest-chain-current"',
		"Quest Line Fixture B",
		"(this page)",
		"Return the letter.",
	}, "current part of quest chain")
	absent(timeline, "Its seal will tell", "uses only the first sentence")
	absent(
		timeline,
		"Lost Letters",
		"two quests of one page with the same game title go by their catalog names"
	)
	inOrder(timeline, {
		"Quest Line Fixture A",
		'erenshor-quest-chain-picture">[[File:Captain Rowan render.png',
		"Quest Line Fixture B",
	}, "a part without a note or required item shows the character who ends it")
	contains(
		QuestData.renderChain({ stablekey = "quest:shared-line-a" }),
		"The letter needs: 1 Seal, 1 Ribbon",
		"a first sentence that introduces a list takes the list with it"
	)
	local forked = QuestData.renderChain({ stablekey = "quest:shared-line-a" })
	inOrder(forked, {
		"Quest Line Fixture B",
		"<span>3</span>",
		"A Skeleton Eye",
		"<span>3</span>",
	}, "the quests that each follow the last part share the next number")
	contains(timeline, "<small>Reward option 1: ", "each reward line of the chain names its option")
	contains(timeline, "<br>Reward option 2: None</small>", "the second option has its own line")
	contains(timeline, "<small>Reward: ", "a reward that every option shares names no option")
	absent(
		QuestData.renderChain({ stablekey = "quest:a skeleton eye for alyssa fearnon" }),
		"erenshor-quest-chain",
		"standalone quest has no timeline"
	)
	local sources = QuestData.renderStep({
		stablekey = step.stablekey,
		title = "Find an eye",
		sources = "item:gen - skeleton eye",
		zone = "zone:PortAzure",
	})
	inOrder(sources, {
		"Captain Rowan",
		"sells it",
		"Dire Wolf",
		"drops it (5% to 20%)",
		"Alexander Farland",
		"Alyssia Fearnon",
		"See all sources",
	}, "local sources, then vendors in order of distance")
	absent(sources, "Candlekeeper", "at most four unique sources")
	absent(sources, "Lieutenant Ulrik", "a friendly NPC's drop comes after the enemies and vendors")
	contains(
		sources,
		'data-erenshor-key="character:dire_wolf_alpha"',
		"the likelier same-name drop is kept"
	)
	absent(
		sources,
		'data-erenshor-key="character:dire_wolf_young"',
		"a same-name source in the same zone joins the line with its chance"
	)
	local mixed = QuestData.renderStep({
		stablekey = step.stablekey,
		title = "Find both",
		sources = "item:gen - skeleton eye, item:shared-page-common",
		zone = "zone:PortAzure",
	})
	inOrder(mixed, {
		"<i>Skeleton Eye:</i>",
		"drops it (5% to 20%)",
		"<i>Shared Item Fixture:</i>",
	}, "items with different sources get a named list each")
	local shared = QuestData.renderStep({
		stablekey = step.stablekey,
		title = "Find the pair",
		sources = "item:shared-page-common, item:shared-page-rare",
	})
	local _, lists = shared:gsub('class="erenshor%-quest%-sources"', "")
	if lists ~= 1 then
		error("items with the same sources share one list, got " .. lists, 0)
	end
	absent(shared, "Fixture and", "same-name items are named once, as one item without a caption")
	contains(
		QuestData.renderStep({
			stablekey = step.stablekey,
			title = "Hear the story",
			optional = "yes",
		}),
		'<span class="erenshor-quest-optional">Optional</span> Hear the story',
		"optional step is labelled"
	)

	local chain = QuestData.fields({ page = "Secure Port Azure" })
	contains(chain.requiresoneof, 'data-erenshor-key="quest:inteltokilkay"', "first alternative")
	contains(chain.requiresoneof, 'data-erenshor-key="quest:inteltoripper"', "second alternative")
	absent(
		chain.requiresoneof,
		"erenshor-quest-progression-aside",
		"the Start row says how it starts"
	)
	inOrder(chain.requiresoneof, {
		'<div class="erenshor-quest-progression">',
		"quest:inteltokilkay",
		'<div class="erenshor-quest-progression">',
		"quest:inteltoripper",
	}, "each alternative has its own line")
	empty(chain.requires, "a quest with alternatives only has no required row")
	absent(
		QuestData.renderChain({ page = "Secure Port Azure" }),
		"erenshor-quest-chain",
		"a quest that either of two quests starts has no chain through them"
	)
	contains(chain.turnin, 'data-erenshor-key="character:guard captain azure"', "turn-in recipient")
	contains(chain.repeatable, 'data-erenshor-quest-repeatable="false"', "nonrepeatable turn-in")
	absent(everything(chain), "option", "single-outcome predecessor needs no option label")

	local goodsoil = QuestData.fields({ page = "The Tragedy at Goodsoil" })
	equal(
		QuestData.renderNotice({ page = "The Tragedy at Goodsoil" }),
		"This quest cannot be completed in the current version of the game. "
			.. "No character takes a turn-in for it, and no event or place finishes it.",
		"a quest that nothing ends says so"
	)
	equal(QuestData.renderNotice({ page = "Secure Port Azure" }), "", "a quest with a way")
	equal(QuestData.renderNotice({ page = "No Such Quest Page" }), "", "an unknown page")
	empty(goodsoil.experience, "no experience row")
	empty(goodsoil.gold, "no gold row")
	empty(goodsoil.items, "no item row")
	empty(goodsoil.turnin, "no invented completion")
	empty(goodsoil.repeatable, "no invented repeatable turn-in")
	if goodsoil.image ~= "Quests.png" then
		error("fallback picture: " .. tostring(goodsoil.image))
	end
	equal(
		QuestData.fields({ stablekey = "quest:shared-line-c" }).image,
		"Captain Rowan render.png",
		"a quest that starts when another ends shows who takes that turn-in"
	)

	local ambiguous = QuestData.render({ page = "Quest Line Fixture" })
	contains(ambiguous, "quest:shared-line-a, quest:shared-line-b", "shared page identities")
	contains(ambiguous, CATEGORY, "ambiguous page tracked")
	local missing = QuestData.render({ stablekey = "quest:magical_sword" })
	contains(missing, "Missing quest data: quest:magical_sword", "known quest without data")
	contains(missing, CATEGORY, "missing data tracked")
	local unknown = QuestData.render({ page = "No Such Quest Page" })
	contains(unknown, "No quest has the page No Such Quest Page", "unknown page")
	contains(unknown, CATEGORY, "unknown page tracked")

	local variants = QuestData.fields({ stablekey = "quest:shared-line-a" })
	local all = everything(variants)
	contains(variants.zone, 'data-erenshor-key="zone:PortAzure"', "zone of a zone-entry start")
	contains(variants.bring, "Option 1: 3 × ", "first variant required quantity")
	contains(variants.bring, "Option 2: 2 × ", "second variant required quantity")
	if
		string.find(variants.bring, "Option 1", 1, true)
		> string.find(variants.bring, "Option 2", 1, true)
	then
		error("variant ordering")
	end
	-- Variant B takes two longswords and hands one back. Variant A keeps the draughts it takes.
	local optionTwoAt = string.find(variants.bring, "Option 2", 1, true)
	contains(
		string.sub(variants.bring, optionTwoAt),
		'data-erenshor-quest-effect="returned">(you keep one)',
		"keeps one of two"
	)
	absent(
		string.sub(variants.bring, 1, optionTwoAt),
		"you keep",
		"a consumed item is not given back"
	)
	-- Each variant's talk route carries its own gate and keyword.
	local catGate = routeWith(variants.turnin, "[answer]")
	contains(catGate, 'data-erenshor-key="quest:catfordeer"', "first variant gate")
	contains(catGate, "option 1", "first variant gate keeps its option")
	absent(catGate, 'data-erenshor-key="quest:magical_sword"', "first gate does not leak")
	local swordGate = routeWith(variants.turnin, "[other]")
	contains(swordGate, 'data-erenshor-key="quest:magical_sword"', "second variant gate")
	contains(swordGate, "option 2", "second variant gate keeps its option")
	absent(swordGate, 'data-erenshor-key="quest:catfordeer"', "second gate does not leak")
	local _, shared = variants.turnin:gsub("%[both%]", "")
	if shared ~= 1 then
		error("a route that both options share shows once, got " .. shared, 0)
	end
	absent(routeWith(variants.turnin, "[both]"), "option", "a route of every option names none")
	contains(
		variants.onturnin,
		'data-erenshor-quest-effect="once-per-spawn"',
		"spawn-instance repeat limit"
	)
	contains(variants.onturnin, 'data-erenshor-quest-effect="partial-start"', "partial acquisition")
	contains(
		variants.onturnin,
		'data-erenshor-quest-effect="recipient-dies"',
		"turn-in holder death"
	)
	contains(
		variants.onturnin,
		'data-erenshor-quest-effect="recipient-attackable"',
		"holder vulnerability"
	)
	absent(variants.onturnin, "The recipient", "the turn-in effect names its trade partner")
	-- An option with several lines puts every label of the row on its own line.
	local first = string.match(variants.onturnin, "Option 1:<br>(.-)<br>Option 2:<br>")
	absent(first, "recipient-attackable", "dead holder cannot be attacked")
	contains(
		variants.completes,
		'data-erenshor-quest-effect="completes-quest"',
		"completion consequence"
	)
	contains(variants.completes, "Bellwain's Lost Letters", "pageless native completion condition")
	absent(all, 'data-erenshor-key="quest:bellwainletters2"', "no fabricated quest link")
	absent(all, "[[Bellwain's Lost Letters", "no fabricated quest page")
	inOrder(variants.opens, {
		'data-erenshor-key="zone:hidden"',
		'data-erenshor-key="quest:shared-line-b"',
		'data-erenshor-quest-effect="assigns-quest"',
		'data-erenshor-key="quest:magical_sword"',
		'<div class="erenshor-quest-progression-aside">starts on turn-in</div>',
	}, "what the quest opens, then the quest that only its turn-in starts")
	empty(variants.requires, "a quest without prerequisites has no row")
	local second = QuestData.fields({ stablekey = "quest:shared-line-b" })
	inOrder(second.requires, {
		'data-erenshor-key="quest:shared-line-a"',
		'<div class="erenshor-quest-progression-aside">for Ember Acolyte</div>',
		'data-erenshor-key="zone:hidden"',
		'<div class="erenshor-quest-progression-aside">to reach ',
	}, "required steps, each with its reason as an aside")
	absent(second.requires, 'data-erenshor-key="item:', "a reason links nothing")
	contains(
		routeWith(variants.turnin, "[answer]"),
		"requires ",
		"a route's condition uses the shared wording"
	)
	contains(variants.unlocks, 'data-erenshor-quest-effect="unlocks-item"', "vendor unlock")
	contains(all, "Event begins", "scripted acquisition note")
	absent(all, "ShiverEvent.cs", "script filenames stay internal")
	absent(all, "Variant A", "resource identifiers stay internal")
	absent(all, "The export", "no implementation disclaimer")
	contains(all, "In ", "located scripted completion")
	contains(all, ": Puzzle solved", "scripted completion note follows its place")
	contains(all, 'data-erenshor-quest-condition="carried"', "carried item condition")
	contains(all, 'data-erenshor-key="zone:PortAzure"', "semantic zone source")
	for _, method in ipairs({
		"item_read",
		"zone_entry",
		"scripted",
		"partial_turnin",
		"talk",
		"read",
		"zone",
		"chain",
		"death",
		"shout",
	}) do
		contains(all, 'data-erenshor-quest-method="' .. method .. '"', method .. " route")
	end

	local following = QuestData.fields({ stablekey = "quest:shared-line-b" })
	local followingAll = everything(following)
	contains(followingAll, "option 1", "source outcome condition stays visible")
	absent(followingAll, "Variant A", "source resource identity stays internal")
	local furniture = 'data-erenshor-key="item:lucky_charm"'
	local firstFurniture = string.find(followingAll, furniture, 1, true)
	contains(followingAll, furniture, "semantic furniture link")
	if string.find(followingAll, furniture, firstFurniture + 1, true) ~= nil then
		error("identical furniture actions should not repeat for internal room slots")
	end
	contains(followingAll, " placed", "furniture requirement stays visible")
	absent(followingAll, "L1", "internal room slot stays internal")
	absent(followingAll, "R4", "internal room slot stays internal")
	contains(
		following.items,
		'data-erenshor-quest-effect="dialog-reward"',
		"executed dialog item gift"
	)
	contains(followingAll, 'data-erenshor-quest-condition="not-owned"', "dialog inventory gate")
	contains(
		followingAll,
		'data-erenshor-quest-condition="quest-not-completed"',
		"dialog assignment gate"
	)
	contains(
		followingAll,
		'data-erenshor-key="quest:magical_sword"',
		"blocking completed quest identity"
	)
	contains(
		followingAll,
		'data-erenshor-key="quest:catfordeer"',
		"required completed quest identity"
	)
	contains(
		followingAll,
		'data-erenshor-key="quest:a skeleton eye for alyssa fearnon"',
		"every required completed quest of a route"
	)
	empty(following.repeatable, "dialog gifts do not inherit trade repeatability")

	local box = QuestData.render({ stablekey = "quest:a skeleton eye for alyssa fearnon" })
	-- The infobox extension returns a strip marker here; the page shows its HTML.
	if mw.text.trim(box) == "" then
		error("renders the quest infobox: empty")
	end
	absent(box, CATEGORY, "successful infobox")

	return "PASS Erenshor QuestData testcases"
end

return p
