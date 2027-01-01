using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

public sealed class FactionStandingTests
{
    [Fact]
    public void A_source_turns_hostile_and_peaceful_with_the_players_standing()
    {
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [],
                Standings = new() { ["Guard"] = 100, ["Molarai"] = -300 },
            }
        );
        var guard = new ItemSource { Type = "drop", Standing = data.Standings["Guard"] };
        var cultist = new ItemSource { Type = "drop", Standing = data.Standings["Molarai"] };
        var game = new GameSnapshot();
        var state = new QuestStateTracker(data, game);
        int changes = 0;
        state.PrimitiveStateChanged += () => changes++;
        Assert.Equal((true, false), (guard.Friendly, cultist.Friendly));

        game.Standings["Guard"] = 5;
        state.Update();
        Assert.Equal(0, changes);

        // The game's characters attack at zero too.
        game.Standings["Guard"] = 0;
        game.Standings["Molarai"] = 1;
        state.Update();
        state.Update();
        Assert.Equal(1, changes);
        Assert.Equal((false, true), (guard.Friendly, cultist.Friendly));
    }
}
