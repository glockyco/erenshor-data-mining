using AdventureGuide.Data;

namespace AdventureGuide.Tests;

/// <summary>Markers on the places of an item that a quest needs.</summary>
[Collection("Game state")]
public sealed class SourceMarkerTests
{
    // No source in the guide has both today, so the comparison of two versions can't see it.
    [Fact]
    public void What_a_source_in_another_zone_is_made_of_has_a_marker_here()
    {
        var digger = new ItemSource
        {
            Type = "drop",
            Name = "Digger",
            SourceKey = "character:digger",
            Scene = "Home",
        };
        var seller = new ItemSource
        {
            Type = "vendor",
            Name = "Seller",
            SourceKey = "character:seller",
            Scene = "Away",
            Children = [digger],
        };
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                ZoneLookup = new()
                {
                    ["Home"] = new() { StableKey = "zone:home", DisplayName = "Home" },
                    ["Away"] = new() { StableKey = "zone:away", DisplayName = "Away" },
                },
                CharacterSpawns = new()
                {
                    ["character:digger"] =
                    [
                        new()
                        {
                            StableKey = "spawn:home:1:2:3",
                            Scene = "Home",
                            X = 1f,
                        },
                    ],
                    ["character:seller"] =
                    [
                        new()
                        {
                            StableKey = "spawn:away:1:2:3",
                            Scene = "Away",
                            X = 1f,
                        },
                    ],
                },
                Quests =
                [
                    new()
                    {
                        StableKey = "quest:dig",
                        DBName = "DIG",
                        DisplayName = "Dig",
                        Steps =
                        [
                            new()
                            {
                                Order = 1,
                                Action = "collect",
                                Description = "Collect ore.",
                                TargetType = "item",
                                TargetKey = "item:ore",
                                TargetName = "Ore",
                            },
                        ],
                        RequiredItems =
                        [
                            new()
                            {
                                ItemStableKey = "item:ore",
                                ItemName = "Ore",
                                Quantity = 1,
                                Sources = [seller],
                            },
                        ],
                    },
                ],
            }
        );
        var player = new TestPlayer("player", 20, "Home", ["DIG"], [], [], [], [], false, ["DIG"]);
        using var game = new TestGame(data, player);
        using var guide = new TestGuide(data, game, []);
        guide.Connect();
        game.Enter("Home");
        guide.Run(150);

        Assert.Contains("Digger", guide.Markers.Describe());
        Assert.DoesNotContain("Seller", guide.Markers.Describe());
    }
}
