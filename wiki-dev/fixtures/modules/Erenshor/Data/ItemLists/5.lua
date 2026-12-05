return {
	["byKey"] = {
		["armor/Bracer"] = {
			["rows"] = {
				{
					["classes"] = {
						"class:arcanist",
					},
					["effects"] = {
						{
							["chance"] = 10,
							["kind"] = "weaponProc",
							["spellKey"] = "spell:flame_bolt",
							["trigger"] = "Cast",
						},
					},
					["item"] = "item:wrist - 21 - sivakayan bracer",
					["itemLevel"] = 21,
					["slot"] = "Bracer",
					["stats"] = {
						["int"] = 4,
						["quality"] = "Standard",
					},
				},
			},
		},
		["quest items"] = {
			["rows"] = {
				{
					["item"] = "item:gen - candlekeeper note",
					["needs"] = {
						{
							["key"] = "quest:catfordeer",
							["quest"] = "quest:catfordeer",
							["relation"] = "required item",
						},
					},
				},
				{
					["item"] = "item:healing_draught",
					["needs"] = {
						{
							["key"] = "spell:minor_heal",
							["quest"] = "quest:catfordeer",
							["relation"] = "casts",
						},
					},
				},
			},
		},
	},
	["names"] = {},
}
