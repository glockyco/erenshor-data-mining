-- The one reader of the datasets in the declared format. It alone knows their titles, parts and versions.
-- Renderers and editors' modules call these functions and never load such a dataset themselves.

local p = {}

local ROOT = "Module:Erenshor/Data/"
local VERSIONS =
	{ ItemsV2 = 3, ItemProvenanceV2 = 3, Places = 1, Prerequisites = 1, ItemLists = 1, Spawns = 1 }
local indexes, parts = {}, {}

-- Each index loads by its literal title, so a deploy sees that this module depends on it.
local INDEXES = {
	ItemsV2 = function()
		return mw.loadData("Module:Erenshor/Data/ItemsV2")
	end,
	ItemProvenanceV2 = function()
		return mw.loadData("Module:Erenshor/Data/ItemProvenanceV2")
	end,
	Prerequisites = function()
		return mw.loadData("Module:Erenshor/Data/Prerequisites")
	end,
	Places = function()
		return mw.loadData("Module:Erenshor/Data/Places")
	end,
	ItemLists = function()
		return mw.loadData("Module:Erenshor/Data/ItemLists")
	end,
	Spawns = function()
		return mw.loadData("Module:Erenshor/Data/Spawns")
	end,
}

-- Fail unless a loaded index has the format version that this module reads.
function p.checkVersion(dataset, loaded)
	if VERSIONS[dataset] == nil then
		error("Unknown dataset " .. tostring(dataset), 2)
	end
	if type(loaded) ~= "table" or loaded.version ~= VERSIONS[dataset] then
		error(
			"Unsupported version of "
				.. dataset
				.. ": "
				.. tostring(type(loaded) == "table" and loaded.version or nil)
				.. ", expected "
				.. VERSIONS[dataset],
			2
		)
	end
	return loaded
end

local function index(dataset)
	if indexes[dataset] == nil then
		if INDEXES[dataset] == nil then
			error("Unknown dataset " .. tostring(dataset), 3)
		end
		indexes[dataset] = p.checkVersion(dataset, INDEXES[dataset]())
	end
	return indexes[dataset]
end

-- The part that holds a key, or nil for a key the dataset lacks.
local function partOf(dataset, key)
	if type(key) ~= "string" then
		return nil
	end
	local name = index(dataset).byKey[key]
	if name == nil then
		return nil
	end
	if type(name) ~= "string" or not name:match("^[0-9a-f]+$") then
		error("Invalid part of " .. dataset .. " for " .. key, 3)
	end
	local title = dataset .. "/" .. name
	if parts[title] == nil then
		parts[title] = mw.loadData(ROOT .. title)
	end
	return parts[title]
end

local function copy(row)
	local out = {}
	for field, value in pairs(row) do
		out[field] = value
	end
	return out
end

local function facts(itemKey)
	local part = partOf("ItemProvenanceV2", itemKey)
	return part, part and part.byKey[itemKey]
end

-- The rows of one list of an item's facts. Each row names its item, holds its conditions as gates,
-- and holds the parameters that every fact of its mechanism shares.
local function rows(itemKey, list)
	local part, record = facts(itemKey)
	local out = {}
	for position, row in ipairs(record and record[list] or {}) do
		local fact = copy(row)
		fact.item_stable_key = itemKey
		fact.conditions = row.conditions and part.conditions[row.conditions] or {}
		fact.parameters = row.mechanic and part.mechanism_parameters[row.mechanic] or {}
		out[position] = fact
	end
	return out
end

-- The record of a key in a dataset, or nil for a key that the dataset lacks.
function p.record(dataset, key)
	local part = partOf(dataset, key)
	return part and part.byKey[key]
end

-- Every key of a dataset in sorted order.
function p.keys(dataset)
	local out = {}
	for key in pairs(index(dataset).byKey) do
		out[#out + 1] = key
	end
	table.sort(out)
	return out
end

-- The item record, or nil for a key that has no item page.
function p.item(key)
	return p.record("ItemsV2", key)
end

function p.sources(itemKey)
	return rows(itemKey, "sources")
end

function p.usages(itemKey)
	return rows(itemKey, "usages")
end

-- The item's disposition with its current and former pages, or nil for an unknown item.
function p.status(itemKey)
	local _, record = facts(itemKey)
	return record and record.status
end

-- The zones of a place set. Each row counts the places it stands for.
function p.places(placeSetKey)
	local part = partOf("Places", placeSetKey)
	return part and part.byKey[placeSetKey].zones or {}
end

-- How often a character key spawns, when it comes back and where it stands, or nil for a key without placements.
function p.spawns(characterKey)
	return p.record("Spawns", characterKey)
end

local function steps(key, list)
	local part = partOf("Prerequisites", key)
	return part and part.byKey[key][list] or {}
end

-- The quests and locked areas that every way of this quest or locked area needs, in playthrough
-- order. Each has a key and the reasons that connect it, which are needs of this step.
function p.requires(key)
	return steps(key, "requires")
end

-- The alternatives of which one is enough. Each is a list like the one of p.requires.
function p.requiresOneOf(key)
	return steps(key, "oneOf")
end

-- The quests and locked areas that need this one. An entry with `choice` needs it as one alternative.
function p.opens(key)
	return steps(key, "opens")
end

-- The quests that this quest requires, directly or through other quests, then the quest, then
-- the quests after it for as long as exactly one follows. Empty for a quest alone.
function p.chain(key)
	return steps(key, "chain")
end

-- The quests that each require the last quest of p.chain and end the chain side by side.
function p.chainFork(key)
	return steps(key, "chainFork")
end

-- Whether the game gives no way to complete this quest or to enter this area.
function p.unreachable(key)
	local part = partOf("Prerequisites", key)
	return part ~= nil and part.byKey[key].unreachable == true
end

-- The name of a key without a page, which the link catalog therefore lacks. A key is named in the
-- part that refers to it, so the name is known once that part's rows were read.
function p.name(key)
	for _, part in pairs(parts) do
		local name = part.names and part.names[key]
		if name ~= nil then
			return name
		end
	end
	return nil
end

-- The item that a use yields, by the source key that the use names as its outcome.
function p.outcomeItem(sourceKey)
	return index("ItemProvenanceV2").outcomes[sourceKey]
end

local function fieldRows(fields)
	local rows = {}
	for _, field in ipairs(fields) do
		rows[#rows + 1] = "|-\n| <code>"
			.. field.name
			.. "</code> || "
			.. field.type
			.. " || "
			.. (field.default ~= nil and tostring(field.default) or "")
			.. " || "
			.. field.meaning
	end
	return '{| class="wikitable"\n! Field !! Type !! Value when left out !! Meaning\n'
		.. table.concat(rows, "\n")
		.. "\n|}"
end

-- The datasets and their fields for the data guide, from the generated declarations.
-- Keep incoming links to generated headings usable after splitting the guide.
function p.guideIndex(frame)
	local links = {}
	for _, dataset in ipairs(mw.loadData("Module:Erenshor/Data/Schema").datasets) do
		local title = dataset.title
		local link = "[[Erenshor Wiki:Game Data/Technical reference#"
			.. title
			.. "|"
			.. title
			.. "]]"
		if frame.args.anchors == "yes" then
			link = tostring(
				mw.html.create("span"):attr("id", mw.uri.anchorEncode(title)):wikitext(link)
			)
		end
		links[#links + 1] = link
	end
	return table.concat(links, frame.args.anchors == "yes" and "" or " · ")
end

function p.guide(frame)
	local out = {}
	for _, dataset in ipairs(mw.loadData("Module:Erenshor/Data/Schema").datasets) do
		out[#out + 1] = "=== "
			.. dataset.title
			.. " ===\n"
			.. dataset.description
			.. " One record per "
			.. dataset.key
			.. "."
		out[#out + 1] = fieldRows(dataset.fields)
		for _, shared in ipairs(dataset.shared) do
			out[#out + 1] = "Each part also holds <code>"
				.. shared.name
				.. "</code>, keyed by "
				.. shared.key
				.. ": "
				.. shared.meaning
			if shared.fields[1] ~= nil then
				out[#out + 1] = fieldRows(shared.fields)
			end
		end
	end
	return frame:preprocess(table.concat(out, "\n\n"))
end

return p
