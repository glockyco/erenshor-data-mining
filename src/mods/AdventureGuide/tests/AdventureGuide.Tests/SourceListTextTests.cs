using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

public sealed class SourceListTextTests
{
    private static ItemSource ParseSource(string json)
    {
        var data = GuideData.Parse(
            $$"""
            {"_version":14,
             "_encounters":{"encounter_placements":[],"encounter_conditions":[],"encounter_completions":[],"encounter_event_conditions":[]},
             "_zone_line_destination_contexts":{},
             "_sources":{}, "_place_sets":{}, "_item_uses":{}, "_quest_state_keys":{}, "quests":[{
              "stable_key":"quest:source","db_name":"Source","display_name":"Source",
              "steps":[{"order":1,"action":"collect","description":"Collect an item.",
                "target_type":"item","target_key":"item:test","target_name":"Item",
                "sources":[{{json}}]}]
            }]}
            """
        );
        return data.GetByStableKey("quest:source")!.Steps![0].Sources![0];
    }

    [Theory]
    [InlineData("drop")]
    [InlineData("mining")]
    [InlineData("fishing")]
    public void Tiny_positive_odds_never_display_as_zero(string type)
    {
        string chances =
            type == "fishing"
                ? "\"day_chance\":0.000000002,\"night_chance\":20"
                : "\"chance\":0.000000002";
        var source = ParseSource($$"""{"type":"{{type}}","name":"Rare source",{{chances}}}""");
        string? odds = SourceListText.OptionOdds(source);
        Assert.Contains("<0.01%", odds);
        Assert.Equal(type == "fishing" ? (double?)null : 0.000000002, source.Chance);
        if (type == "fishing")
        {
            Assert.Equal(0.000000002, source.DayChance);
            Assert.Contains("20%", odds);
            Assert.Null(source.Chance);
        }
    }

    [Theory]
    [InlineData("drop", 45.03, null, null, "45%")]
    [InlineData("drop", 0.4, null, null, "0.4%")]
    [InlineData("drop", 10.0, 30.0, null, "10% to 30%")]
    [InlineData("vendor", null, null, 500000, "500,000 gold")]
    public void A_row_compares_ways_by_their_chance_or_price(
        string type,
        double? chance,
        double? maximum,
        int? price,
        string expected
    ) =>
        Assert.Equal(
            expected,
            SourceListText.Side(
                new ItemSource
                {
                    Type = type,
                    Name = "Somebody",
                    Chance = chance,
                    ChanceMax = maximum,
                    Price = price,
                }
            )
        );

    [Fact]
    public void A_chest_is_opened_and_has_no_enemy_level()
    {
        var guide = GuideData.Load(NullModLogger.Instance);
        var quest = guide.GetByDBName("VithTokenMOB2")!;
        var chest = ItemSourcePolicy
            .SourcesFor(quest, quest.Steps![0])!
            .Find(source => source.Name == "Vithean Chest (Round 1)")!;
        Assert.Equal("Open Vithean Chest (Round 1)", SourceListText.Name(chest));
        Assert.Equal(
            "Open Vithean Chest (Round 1) for Vithean Arena Fee (2)",
            SourceListText.Goal(chest, "Vithean Arena Fee (2)")
        );
        Assert.Equal("Vitheo's Plane of Valor", SourceListText.Place(chest));
        Assert.Equal("Vitheo's Plane of Valor", SourceListText.Location(chest));
    }

    [Fact]
    public void A_place_names_the_level_of_an_enemy_but_not_of_a_merchant()
    {
        Assert.Equal(
            "Island Tomb, enemy level 6",
            SourceListText.Place(
                new ItemSource
                {
                    Type = "drop",
                    Zone = "Island Tomb",
                    Level = 6,
                }
            )
        );
        Assert.Equal(
            "Port Azure, level 10",
            SourceListText.Place(
                new ItemSource
                {
                    Type = "drop",
                    Zone = "Port Azure",
                    Level = 10,
                    Standing = new FactionStanding(100),
                }
            )
        );
        Assert.Equal(
            "Port Azure",
            SourceListText.Place(
                new ItemSource
                {
                    Type = "vendor",
                    Zone = "Port Azure",
                    Level = 2,
                }
            )
        );
    }

    [Theory]
    [InlineData("drop", "A Young Wolf", "Defeat A Young Wolf for Wolf Meat")]
    [InlineData("vendor", "Braxon Lolo", "Buy Wolf Meat from Braxon Lolo")]
    [InlineData("fishing", null, "Fish for Wolf Meat")]
    [InlineData("quest_reward", "The Lunchbag", "Finish The Lunchbag for Wolf Meat")]
    public void A_goal_names_the_action_and_its_item_on_one_line(
        string type,
        string? name,
        string expected
    ) =>
        Assert.Equal(
            expected,
            SourceListText.Goal(new ItemSource { Type = type, Name = name }, "Wolf Meat")
        );
}
