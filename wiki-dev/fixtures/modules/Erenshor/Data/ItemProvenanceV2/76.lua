return {
	["byKey"] = {
		["item:ember_longsword"] = {
			["sources"] = {
				{
					["kind"] = "vendor",
					["probability_kind"] = "not_applicable",
					["quantity_kind"] = "exact",
					["quantity_max"] = 1,
					["quantity_min"] = 1,
					["source_key"] = "acq:fixture-vendor",
					["source_stable_key"] = "character:captain_rowan",
				},
				{
					["kind"] = "item_drop",
					["mechanic"] = "fixture_wells",
					["probability_basis"] = "per_use",
					["probability_kind"] = "exact",
					["probability_max"] = 12.5,
					["probability_min"] = 12.5,
					["quantity_kind"] = "exact",
					["quantity_max"] = 1,
					["quantity_min"] = 1,
					["source_key"] = "acq:fixture-yield",
					["source_stable_key"] = "item:magical_bag",
				},
			},
			["status"] = {
				["disposition"] = "current",
			},
		},
	},
	["mechanism_parameters"] = {
		["fixture_wells"] = {
			{
				["gate_key"] = "chance",
				["minimum"] = 40,
				["phase"] = "mechanic_parameter",
				["predicate"] = "formula_operand",
				["value"] = "chance_per_stone_pair",
			},
		},
	},
	conditions = {},
	names = {},
}
