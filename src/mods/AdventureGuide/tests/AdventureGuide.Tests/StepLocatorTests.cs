using AdventureGuide.Data;
using AdventureGuide.State;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

/// <summary>Where the tracker says a step takes place.</summary>
[Collection("Game state")]
public sealed class StepLocatorTests
{
    private readonly GameSnapshot _game = new();

    private StepDistance Locate(string zone, QuestStep step)
    {
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [],
                CharacterSpawns = new()
                {
                    ["character:cub"] =
                    [
                        new SpawnPoint { Scene = "Brake" },
                        new SpawnPoint { Scene = "Stowaway", X = 30 },
                        new SpawnPoint { Scene = "Stowaway", X = 10 },
                    ],
                },
            }
        );
        var state = new QuestStateTracker(data, _game)
        {
            RouteCost = scene => scene == "Stowaway" ? 1 : 3,
        };
        state.OnSceneChanged(zone);
        return StepLocator.Locate(new QuestEntry(), step, state, data, default);
    }

    [Fact]
    public void A_character_and_a_source_are_placed_by_the_same_rule()
    {
        var talk = new QuestStep
        {
            Action = "talk",
            TargetType = "character",
            TargetKey = "character:cub",
        };
        var collect = new QuestStep
        {
            Action = "collect",
            TargetType = "item",
            TargetKey = "item:pelt",
            Sources = [new ItemSource { Type = "drop", SourceKey = "character:cub" }],
        };
        foreach (var step in new[] { talk, collect })
        {
            var here = Locate("Stowaway", step);
            Assert.True(here.InCurrentZone);
            Assert.Equal(10, here.Meters);

            var away = Locate("Hidden", step);
            Assert.False(away.InCurrentZone);
            Assert.False(away.HasDistance);
            Assert.Equal("Stowaway", away.Scene);
        }
    }

    [Fact]
    public void A_note_in_the_bags_needs_no_journey()
    {
        var read = new QuestStep
        {
            Action = "read",
            TargetType = "item",
            TargetKey = "item:note",
            Sources = [new ItemSource { Type = "drop", SourceKey = "character:cub" }],
        };
        Assert.Equal("Stowaway", Locate("Hidden", read).Scene);
        _game.Inventory["item:note"] = 1;
        Assert.Null(Locate("Hidden", read).Scene);
    }
}
