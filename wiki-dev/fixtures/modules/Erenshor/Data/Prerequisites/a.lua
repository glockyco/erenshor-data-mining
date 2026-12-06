return {
	["byKey"] = {
		["quest:findazynthi"] = {
			["oneOf"] = {
				{
					{
						["key"] = "quest:inteltokilkay",
						["reasons"] = {
							{
								["key"] = "quest_start:quest:findazynthi",
								["relation"] = "started",
							},
						},
					},
				},
				{
					{
						["key"] = "quest:inteltoripper",
						["reasons"] = {
							{
								["key"] = "quest_start:quest:findazynthi",
								["relation"] = "started",
							},
						},
					},
				},
			},
		},
		["quest:inteltokilkay"] = {
			["opens"] = {
				{
					["choice"] = true,
					["key"] = "quest:findazynthi",
					["reasons"] = {
						{
							["key"] = "quest_start:quest:findazynthi",
							["relation"] = "started",
						},
					},
				},
			},
		},
		["quest:inteltoripper"] = {
			["opens"] = {
				{
					["choice"] = true,
					["key"] = "quest:findazynthi",
					["reasons"] = {
						{
							["key"] = "quest_start:quest:findazynthi",
							["relation"] = "started",
						},
					},
				},
			},
		},
		["quest:shared-line-a"] = {
			["opens"] = {
				{
					["key"] = "zone:hidden",
					["reasons"] = {
						{
							["key"] = "door:fixture:gate",
							["relation"] = "barrier",
						},
					},
				},
				{
					["key"] = "quest:shared-line-b",
					["reasons"] = {
						{
							["key"] = "item:quest - game piece ember",
							["relation"] = "required item",
						},
					},
				},
			},
			["chain"] = {
				"quest:shared-line-a",
				"quest:shared-line-b",
			},
			["chainFork"] = {
				"quest:a skeleton eye for alyssa fearnon",
				"quest:goodsoil",
			},
		},
		["quest:shared-line-b"] = {
			["requires"] = {
				{
					["key"] = "quest:shared-line-a",
					["reasons"] = {
						{
							["key"] = "item:quest - game piece ember",
							["relation"] = "required item",
						},
					},
				},
				{
					["key"] = "zone:hidden",
					["reasons"] = {
						{
							["key"] = 'character:captain  rowan "copy" & <test>',
							["relation"] = "turn in to",
						},
					},
				},
			},
			["chain"] = {
				"quest:shared-line-a",
				"quest:shared-line-b",
			},
		},
		["quest:goodsoil"] = {
			["unreachable"] = true,
		},
		["zone:hidden"] = {
			["opens"] = {
				{
					["key"] = "quest:shared-line-b",
					["reasons"] = {
						{
							["key"] = 'character:captain  rowan "copy" & <test>',
							["relation"] = "turn in to",
						},
					},
				},
			},
			["requires"] = {
				{
					["key"] = "quest:shared-line-a",
					["reasons"] = {
						{
							["key"] = "door:fixture:gate",
							["relation"] = "barrier",
						},
					},
				},
			},
		},
	},
	["names"] = {
		['character:captain  rowan "copy" & <test>'] = "Captain Rowan",
		["door:fixture:gate"] = "Gate of the Hidden Vale",
		["quest_start:quest:findazynthi"] = "Start of Secure Port Azure",
	},
}
