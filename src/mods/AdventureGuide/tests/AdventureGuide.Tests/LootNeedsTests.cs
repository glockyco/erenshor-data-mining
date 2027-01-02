using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

[Collection("Game state")]
public sealed class LootNeedsTests
{
    private static QuestEntry Hunt(bool repeatable) =>
        new()
        {
            StableKey = "quest:meat",
            DBName = "MEAT",
            DisplayName = "Wolf Meat",
            Flags = new() { Repeatable = repeatable },
            RequiredItems =
            [
                new()
                {
                    ItemName = "Wolf Meat",
                    ItemStableKey = "item:meat",
                    Quantity = 4,
                },
            ],
            Steps =
            [
                new()
                {
                    Order = 1,
                    Action = "collect",
                    Description = "Collect Wolf Meat.",
                    TargetType = "item",
                    TargetKey = "item:meat",
                    TargetName = "Wolf Meat",
                    Quantity = 4,
                },
                new()
                {
                    Order = 2,
                    Action = "turn_in",
                    Description = "Give it to Fredrick.",
                },
            ],
        };

    private static (LootNeeds Needs, GuideData Data, QuestStateTracker State) Completed(
        bool repeatable
    )
    {
        var data = TestData.Build(Hunt(repeatable));
        var game = new GameSnapshot();
        game.Completed.Add("MEAT");
        game.Inventory["item:meat"] = 1;
        var state = new QuestStateTracker(data, game);
        state.OnSceneChanged("Azure");
        return (new LootNeeds(), data, state);
    }

    [Theory]
    [InlineData("MEAT", false)]
    [InlineData(null, true)]
    public void Another_round_of_a_followed_quest_needs_its_items(string? navigated, bool tracked)
    {
        var (needs, data, state) = Completed(repeatable: true);
        needs.Fill(data, state);
        Assert.Equal(0, needs.Count);

        string[] pins = tracked ? ["MEAT"] : [];
        Assert.True(needs.Follow(navigated, pins));
        Assert.False(needs.Follow(navigated, pins));
        needs.Fill(data, state);
        Assert.True(needs.Contains("wolf meat"));
        Assert.Equal((1, 4), needs.ProgressOf("Wolf Meat"));

        Assert.True(needs.Follow(null, []));
        needs.Fill(data, state);
        Assert.Equal(0, needs.Count);
    }

    [Fact]
    public void The_first_round_of_a_followed_quest_needs_its_items()
    {
        // Such a quest has no start, so it is in the journal only where it ends.
        var data = TestData.Build(Hunt(repeatable: true));
        var state = new QuestStateTracker(data, new GameSnapshot());
        state.OnSceneChanged("Hidden");
        var needs = new LootNeeds();
        needs.Fill(data, state);
        Assert.Equal(0, needs.Count);
        needs.Follow("MEAT", []);
        needs.Fill(data, state);
        Assert.Equal((0, 4), needs.ProgressOf("Wolf Meat"));
    }

    [Fact]
    public void A_quest_that_is_over_needs_nothing()
    {
        var (needs, data, state) = Completed(repeatable: false);
        needs.Follow("MEAT", ["MEAT"]);
        needs.Fill(data, state);
        Assert.Equal(0, needs.Count);
    }
}
