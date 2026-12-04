return {
	["byKey"] = {
		["item:magical_bag"] = {
			["sources"] = {
				{
					["conditions"] = "c1",
					["kind"] = "fishing",
					["place_set_key"] = "water:fixture",
					["probability_basis"] = "per_successful_catch",
					["probability_kind"] = "exact",
					["probability_max"] = 1.25e-06,
					["probability_min"] = 1.25e-06,
					["quantity_kind"] = "exact",
					["quantity_max"] = 1,
					["quantity_min"] = 1,
					["source_copy_stable_key"] = "water:fixture",
					["source_key"] = "acq:bag-day",
					["source_stable_key"] = "zone:PortAzure",
					["variant_key"] = "day",
				},
				{
					["conditions"] = "c2",
					["kind"] = "fishing",
					["probability_basis"] = "per_successful_catch",
					["probability_kind"] = "bounded",
					["probability_max"] = 7.5,
					["probability_min"] = 1.25,
					["quantity_kind"] = "bounded",
					["quantity_max"] = 3,
					["quantity_min"] = 1,
					["source_key"] = "acq:bag-night",
					["source_stable_key"] = "zone:PortAzure",
					["variant_key"] = "night",
				},
				{
					["conditions"] = "c3",
					["kind"] = "ui_grant",
					["mechanic"] = "planning_table",
					["probability_kind"] = "not_applicable",
					["quantity_kind"] = "exact",
					["quantity_max"] = 1,
					["quantity_min"] = 1,
					["source_key"] = "acq:bag-room",
					["source_stable_key"] = "ui:fixture:PlanningTableUI",
				},
				{
					["kind"] = "auction_house",
					["probability_basis"] = "per_listing_opportunity",
					["probability_kind"] = "unknown",
					["quantity_kind"] = "unknown",
					["source_key"] = "acq:bag-auction",
				},
			},
			["status"] = {
				["disposition"] = "current",
			},
			["usages"] = {
				{
					["kind"] = "crafting_material",
					["material_slot"] = 2,
					["quantity_kind"] = "exact",
					["quantity_max"] = 2,
					["quantity_min"] = 2,
					["target_stable_key"] = "item:copper_armor_mold",
					["use_key"] = "use:bag-recipe",
				},
				{
					["kind"] = "item_drop",
					["outcome_key"] = "acq:fixture-yield",
					["target_stable_key"] = "item:ember_longsword",
					["use_key"] = "use:bag-yield",
				},
			},
		},
	},
	["conditions"] = {
		["c1"] = {
			{
				["alternatives"] = {
					{
						{
							["predicate"] = "time_of_day",
							["value"] = "day",
						},
					},
				},
				["gate_key"] = "gate:day",
			},
		},
		["c2"] = {
			{
				["alternatives"] = {
					{
						{
							["predicate"] = "time_of_day",
							["value"] = "night",
						},
					},
				},
				["gate_key"] = "gate:night",
			},
		},
		["c3"] = {
			{
				["alternatives"] = {
					{
						{
							["predicate"] = "room_furnished",
							["reference_slot"] = "L1",
							["reference_stable_key"] = "item:furniture - stone training",
						},
						{
							["actor"] = "player",
							["maximum"] = 20,
							["maximum_inclusive"] = false,
							["minimum"] = 10,
							["minimum_inclusive"] = true,
							["predicate"] = "actor_level",
						},
					},
				},
				["gate_key"] = "gate:room",
			},
		},
	},
	mechanism_parameters = {},
	names = {},
}
