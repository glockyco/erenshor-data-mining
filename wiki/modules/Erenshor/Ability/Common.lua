-- Module:Erenshor/Ability/Common
--
-- Shared low-level primitives for the in-game-style tooltips (item proc detail,
-- spell tooltip, skill tooltip). Each consumer owns its content/order, which is
-- authoritative from the decompiled game source; this module only holds the
-- helpers and the canonical stat-modifier list so the surfaces cannot drift.
--
-- Damage-type colors: SpellbookSlot.GetColoredDamageType.
-- signedMod / stat list: SpellbookSlot.cs and Item/SpellDetails.

local Format = require("Module:Erenshor/Format")
local SpellData = mw.loadData("Module:Erenshor/Data/Spells")

local Common = {}

local DAMAGE_COLOR = {
	Physical = "#FFFFFF",
	Magic = "#8080FF",
	Elemental = "#FFA500",
	Poison = "#50C878",
	Void = "#B030B0",
}

-- Canonical stat-modifier rows in game order (SpellbookSlot.cs:196-271). Suffixes
-- differ per surface, so callers supply them; the item proc detail also appends a
-- Resonance row that the spellbook tooltip does not show.
Common.STAT_MODS = {
	{ label = "Hitpoints", key = "hp" },
	{ label = "Armor Class", key = "ac" },
	{ label = "Mana", key = "mana" },
	{ label = "Strength", key = "str" },
	{ label = "Dexterity", key = "dex" },
	{ label = "Endurance", key = "end" },
	{ label = "Agility", key = "agi" },
	{ label = "Wisdom", key = "wis" },
	{ label = "Intelligence", key = "int" },
	{ label = "Charisma", key = "cha" },
	{ label = "Magic Resist", key = "mr" },
	{ label = "Elemental Resist", key = "er" },
	{ label = "Poison Resist", key = "pr" },
	{ label = "Void Resist", key = "vr" },
	{ label = "Movement Speed", key = "movementSpeed" },
	{ label = "Damage Shield", key = "damageShield" },
	{ label = "Haste", key = "haste" },
	{ label = "Lifesteal", key = "lifesteal" },
	{ label = "Attack Roll Modifier", key = "atkRollModifier" },
}

local MOD_SUFFIX = { lifesteal = "%", haste = "%" }

-- What the spell does to its target besides damage and healing, one line each: its stat modifiers in game
-- order, each as "Name +N" with its colored sign, then the damage it absorbs, its resonance and the proc it
-- adds. Mana is "Mana Regen". The game adds LevelScaledManaRestoration times the player's level to it
-- (ItemInfoWindow.cs), so a spell with that scale shows it as "+1.5 × level".
function Common.effectLines(spell)
	local lines = {}
	local manaScale = Common.num(spell.levelScaledManaRestoration)
	for _, mod in ipairs(Common.STAT_MODS) do
		if mod.key == "mana" and manaScale ~= 0 then
			local base = Common.num(spell.mana)
			lines[#lines + 1] = 'Mana Regen <span class="item-spell-positive">+'
				.. (base ~= 0 and (Format.number(base) .. " + ") or "")
				.. Format.number(manaScale)
				.. " × level</span>"
		elseif Common.num(spell[mod.key]) ~= 0 then
			local name = mod.key == "mana" and "Mana Regen" or mod.label
			lines[#lines + 1] = name
				.. " "
				.. Common.signedMod(spell[mod.key])
				.. (MOD_SUFFIX[mod.key] or "")
		end
	end
	-- Stats.cs keeps a spell shield of ShieldingAmt that takes damage before hitpoints.
	if Common.num(spell.shieldAmount) > 0 then
		lines[#lines + 1] = "Absorbs up to " .. Common.num(spell.shieldAmount) .. " damage"
	end
	if Common.num(spell.resonance) ~= 0 then
		lines[#lines + 1] = "Resonance " .. Common.signedMod(spell.resonance)
	end
	local addProcLink = Common.spellLink(spell.addProcStableKey)
	if not Common.isBlank(addProcLink) then
		lines[#lines + 1] = Common.num(spell.addProcChance) .. "% chance to proc " .. addProcLink
	end
	return lines
end

-- A duration as a reader says it: "24 seconds", "50 minutes".
local function duration(seconds)
	if seconds >= 60 and seconds % 60 == 0 then
		local minutes = seconds / 60
		return Format.number(minutes) .. (minutes == 1 and " minute" or " minutes")
	end
	return Format.seconds(seconds)
end

-- What a spell does, one phrase each, for a list that has no room for its whole window: its damage or
-- healing, its effect lines, and the experience bonus of a buff, such as "+10% experience for
-- 50 minutes" (Stats.cs adds the XPBonus of each active status effect). A spell without any of these,
-- such as one that opens the bank, says what its game text says.
function Common.effectSummary(spell)
	local lines = {}
	local seconds = Common.num(spell.durationSeconds)
	local over = seconds > 0 and (" every 3 seconds for " .. duration(seconds)) or ""
	if Common.num(spell.targetDamage) > 0 then
		lines[#lines + 1] = Format.number(Common.num(spell.targetDamage))
			.. " "
			.. Common.colorDamageType(spell.damageType)
			.. " damage"
			.. over
	end
	if Common.num(spell.targetHealing) > 0 then
		lines[#lines + 1] = "Heals " .. Format.number(Common.num(spell.targetHealing)) .. over
	end
	for _, line in ipairs(Common.effectLines(spell)) do
		lines[#lines + 1] = line
	end
	if Common.num(spell.xpBonus) > 0 and seconds > 0 then
		lines[#lines + 1] = "+"
			.. Format.number(Common.num(spell.xpBonus) * 100)
			.. "% experience for "
			.. duration(seconds)
	end
	if #lines == 0 then
		local text = Common.isBlank(spell.specialDescriptor) and spell.description
			or spell.specialDescriptor
		if not Common.isBlank(text) then
			lines[1] = Format.escape(mw.text.trim(text))
		end
	end
	return lines
end

-- A spell's data by stable key, or nil.
function Common.spell(stableKey)
	return SpellData.spells[stableKey]
end

function Common.isBlank(value)
	return value == nil or tostring(value):match("^%s*$") ~= nil
end

function Common.num(value)
	return tonumber(value) or 0
end

function Common.truthy(value)
	return value ~= nil and value ~= false and value ~= 0 and value ~= "0" and value ~= ""
end

function Common.standaloneTooltipRoot(kind, stableKey)
	if
		Common.isBlank(kind)
		or Common.isBlank(stableKey)
		or (kind ~= "spell" and kind ~= "skill" and kind ~= "stance")
	then
		error(
			"Standalone ability tooltip requires spell, skill, or stance kind and a stable key",
			2
		)
	end
	return mw.html
		.create("div")
		:addClass("erenshor-ability-tooltip")
		:addClass("item-spell-details")
		:addClass("item-spell-details-standalone")
		:attr("data-erenshor-kind", kind)
		:attr("data-erenshor-key", stableKey)
end

function Common.bookHeader(root, name, kind)
	root:tag("div"):addClass("item-spell-details-header"):wikitext(Format.escape(name))
	root:tag("div"):addClass("item-ability-kind"):wikitext(kind)
end

-- "+N" green / "-N" red, matching SpellbookSlot.FormatMod and Item/SpellDetails.
function Common.signedMod(value, suffix)
	local n = Common.num(value)
	suffix = suffix or ""
	if n > 0 then
		return '<span class="item-spell-positive">+' .. Format.number(n) .. suffix .. "</span>"
	end
	return '<span class="item-spell-negative">' .. Format.number(n) .. suffix .. "</span>"
end

-- Colored damage-type name (SpellbookSlot.GetColoredDamageType); unknown types
-- fall back to the raw name.
function Common.colorDamageType(damageType)
	if Common.isBlank(damageType) then
		return ""
	end
	local color = DAMAGE_COLOR[damageType]
	if color ~= nil then
		return '<span style="color:' .. color .. '">' .. damageType .. "</span>"
	end
	return tostring(damageType)
end

function Common.damageType(frame)
	return Common.colorDamageType(frame.args[1])
end

-- durationSeconds <= 0 -> instant; else labelled "Damage over time:" when the
-- spell deals damage, else "Effect Duration:".
function Common.spellDuration(spell)
	local seconds = tonumber(spell.durationSeconds)
	if seconds == nil or seconds <= 0 then
		return "Instant Effect"
	end
	local label = Common.truthy(spell.targetDamage) and "Damage over time:" or "Effect Duration:"
	return label .. " " .. seconds .. " sec"
end

function Common.spellName(stableKey)
	local spell = SpellData.spells[stableKey]
	if spell == nil then
		return nil
	end
	return spell.name
end

function Common.spellLink(stableKey)
	local spell = SpellData.spells[stableKey]
	if spell == nil then
		return nil
	end
	local link = Format.pageLink(spell.page, spell.name)
	if Common.isBlank(link) then
		return spell.name
	end
	return link
end

return Common
