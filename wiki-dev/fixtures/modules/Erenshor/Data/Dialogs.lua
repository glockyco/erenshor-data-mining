return {
	["character:angus hawer"] = {
		{
			index = 0,
			keywords = {},
			text = { "I barely got away... Goodsoil, it's gone..." },
		},
		{
			index = 1,
			keywords = { "happened", "remember", "Goodsoil" },
			text = { "I don't know... I can't... I don't... why us? Where was Fernalla?" },
		},
		{
			index = 2,
			keywords = { "yarren" },
			text = {
				"Good riddance to Yarren if he's truly gone. I'm tired of hearing his views on the Sivakayans. He's probably off with those other apologists down in Restful Valley... by the swamps where they all belong.",
			},
		},
		{
			index = 3,
			keywords = { "Yarren", "yarren" },
			requiredQuest = {
				key = "quest:goodsoil",
				name = "The Tragedy at Goodsoil",
				page = "The Tragedy at Goodsoil",
			},
			text = { "Yarren came back for the ashes. Don't let him near the camp." },
		},
	},
	-- Alyssa greets only some classes, but answers her keywords for everyone.
	["character:alyssa fearnon"] = {
		{
			index = 0,
			keywords = {},
			text = { "Well met, sister of the cloth." },
			classes = { "Paladin", "Druid" },
			rejection = "I have nothing to say to you.",
		},
		{
			index = 1,
			keywords = { "eye" },
			text = { "Bring me a skeleton eye." },
		},
	},
	-- A copy of Angus that his page does not show. Data/Links resolves it to the copy the page shows.
	["character:angus hawer:camp"] = {
		{
			index = 0,
			keywords = { "camp" },
			text = { "The camp is safer than Goodsoil ever was." },
		},
	},
}
