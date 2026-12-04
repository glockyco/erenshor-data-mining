return {
	["byKey"] = {
		["item:arm - 19  - ancient guardian sleeve"] = {
			["sources"] = {
				{
					["conditions"] = "c1",
					["kind"] = "vendor",
					["place_set_key"] = 'character:captain  rowan "copy" & <test>',
					["probability_kind"] = "not_applicable",
					["quantity_kind"] = "exact",
					["quantity_max"] = 1,
					["quantity_min"] = 1,
					["source_copy_stable_key"] = 'character:captain  rowan "copy" & <test>',
					["source_group_key"] = "character:captain_rowan",
					["source_key"] = "acq:key  fixture",
					["source_stable_key"] = "character:captain_rowan",
					["variant_key"] = 'variant  "quoted" & <test>',
				},
			},
			["status"] = {
				["disposition"] = "current",
			},
		},
	},
	["conditions"] = {
		["c1"] = {
			{
				["alternatives"] = {
					{
						{
							["minimum"] = 1,
							["predicate"] = "item_held",
							["reference_stable_key"] = "item:arm - 19  - ancient guardian sleeve",
						},
					},
				},
				["gate_key"] = "key-input",
				["phase"] = "operation_input",
			},
			{
				["alternatives"] = {
					{
						{
							["predicate"] = "room_furnished",
							["reference_slot"] = "L1",
							["reference_stable_key"] = "item:furniture - stone training",
						},
					},
				},
				["gate_key"] = "key-room",
			},
		},
	},
	["names"] = {
		['character:captain  rowan "copy" & <test>'] = "Rowan <copy> & name",
	},
	mechanism_parameters = {},
}
