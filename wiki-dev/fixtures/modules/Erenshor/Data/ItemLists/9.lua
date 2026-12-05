return {
	["byKey"] = {
		["weapons/Primary"] = {
			["rows"] = {
				{
					["classes"] = {
						"class:paladin",
						"class:reaver",
					},
					["damage"] = 18,
					["effects"] = {
						{
							["chance"] = 20,
							["kind"] = "weaponProc",
							["spellKey"] = "spell:ember_proc",
							["trigger"] = "Attack",
						},
						{
							["kind"] = "skillUse",
							["skillKey"] = "skill:fixture fishing",
							["trigger"] = "Click",
						},
					},
					["item"] = "item:ember_longsword",
					["itemLevel"] = 12,
					["slot"] = "Primary",
					["stats"] = {
						["dex"] = 2,
						["mr"] = 3,
						["quality"] = "Standard",
						["str"] = 5,
						["weaponDamage"] = 18,
					},
					["weaponDelay"] = 2.5,
					["weaponType"] = "OneHandMelee",
				},
				{
					["classes"] = {
						"class:reaver",
					},
					["damage"] = 60,
					["dissonanceMod"] = 0.25,
					["harmonyMod"] = 1.5,
					["item"] = "item:weap - 39 - reaver's steel",
					["itemLevel"] = 39,
					["slot"] = "Primary",
					["stats"] = {
						["hp"] = 100,
						["quality"] = "Standard",
						["weaponDamage"] = 60,
					},
					["weaponDelay"] = 3.2,
					["weaponType"] = "TwoHandMelee",
				},
			},
		},
	},
	["names"] = {
		["skill:fixture fishing"] = "Fixture Fishing",
	},
}
