using AdventureGuide.Data;
using AdventureGuide.State;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

[Collection("Game state")]
public sealed class StepTextTests
{
    private readonly GameSnapshot _game = new();

    private (QuestEntry Quest, QuestStateTracker State) Ring()
    {
        var data = GuideData.FromWrapper(TestData.NativeRequirements(("item:ring", null, [1])));
        return (data.All[0], new QuestStateTracker(data, _game));
    }

    [Fact]
    public void A_worn_item_is_named_until_one_is_in_the_bags()
    {
        var (quest, state) = Ring();
        var turnIn = quest.Steps![1];
        Assert.Empty(StepText.Notes(quest, turnIn, state));

        _game.Equipped["item:ring"] = 1;
        state.OnInventoryChanged();
        Assert.Equal(["You're wearing the item:ring."], StepText.Notes(quest, turnIn, state));
        Assert.Equal("Collect item:ring. (1/1)", StepText.Line(quest, quest.Steps[0], state));

        _game.Inventory["item:ring"] = 1;
        state.OnInventoryChanged();
        Assert.Empty(StepText.Notes(quest, turnIn, state));
    }

    [Fact]
    public void Notes_say_what_the_step_makes_and_gives_back()
    {
        var (quest, state) = Ring();
        var step = new QuestStep
        {
            Action = "turn_in",
            Hint = "The first artifact starts the quest.",
            Makes = new ItemReference { ItemStableKey = "item:food", ItemName = "Malaroth Food" },
            GivesBack = true,
        };
        Assert.Equal(
            [
                "The first artifact starts the quest.",
                "Makes Malaroth Food.",
                "You get the item back.",
            ],
            StepText.Notes(quest, step, state)
        );
    }

    [Fact]
    public void A_source_tells_its_price_fuel_and_risk()
    {
        Assert.Null(SourceListText.Detail(new ItemSource { Type = "drop" }));
        Assert.Equal(
            "Costs 1,250 gold.",
            SourceListText.Detail(new ItemSource { Type = "vendor", Price = 1250 })
        );
        Assert.Equal(
            "Needs fuel: Coal or Ember.",
            SourceListText.Detail(
                new ItemSource
                {
                    Type = "crafting",
                    Fuel =
                    [
                        new() { ItemStableKey = "item:coal", ItemName = "Coal" },
                        new() { ItemStableKey = "item:ember", ItemName = "Ember" },
                    ],
                }
            )
        );
        Assert.Equal(
            "Not hostile. Killing them lowers your standing with Ripper DeMerth, the Azure Guard and the Skyfolk.",
            SourceListText.Detail(
                new ItemSource
                {
                    Type = "drop",
                    Standing = new FactionStanding(40),
                    StandingLoss = ["Ripper DeMerth", "The Azure Guard", "The Skyfolk"],
                }
            )
        );
        Assert.Equal(
            "Killing them lowers your standing with Ripper DeMerth.",
            SourceListText.Detail(
                new ItemSource { Type = "drop", StandingLoss = ["Ripper DeMerth"] }
            )
        );
        Assert.Equal(
            "Not hostile.",
            SourceListText.Detail(
                new ItemSource { Type = "drop", Standing = new FactionStanding(100) }
            )
        );
    }
}
