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
        string markers = MarkersIn(
            "Home",
            [seller],
            new() { ["character:digger"] = [At("Home", 1)], ["character:seller"] = [At("Away", 1)] }
        );
        Assert.Contains("Digger", markers);
        Assert.DoesNotContain("Seller", markers);
    }

    [Fact]
    public void Every_spawn_point_here_has_a_marker_when_the_list_begins_in_another_zone()
    {
        var digger = new ItemSource
        {
            Type = "drop",
            Name = "Digger",
            SourceKey = "character:digger",
            ItemStableKey = "item:ore",
        };
        var fact = new SourceFact { Kind = "character_drop", PlaceSetKey = "places:digger" };
        fact.ApplyPresentation(digger);
        List<Data.SpawnPoint> spawns = [At("Away", 1), At("Away", 2), At("Home", 3), At("Home", 4)];
        string markers = MarkersIn(
            "Home",
            [new() { AcquisitionKey = "acquisition:digger" }],
            new() { ["character:digger"] = spawns },
            wrapper =>
            {
                wrapper.Sources.Add("acquisition:digger", fact);
                wrapper.PlaceSets.Add(
                    "places:digger",
                    [
                        .. spawns.Select(spawn => new SourceLocation
                        {
                            PlaceKey = spawn.StableKey,
                            MarkerStableKey = spawn.StableKey,
                            Relation = "spawn",
                        }),
                    ]
                );
            }
        );
        Assert.Equal(2, markers.Split("Digger").Length - 1);
    }

    private static Data.SpawnPoint At(string scene, int x) =>
        new()
        {
            StableKey = $"spawn:{scene.ToLowerInvariant()}:{x}:0:0",
            Scene = scene,
            X = 10f * x,
        };

    /// <summary>The markers for a quest that needs one item with these sources.</summary>
    private static string MarkersIn(
        string scene,
        List<ItemSource> sources,
        Dictionary<string, List<Data.SpawnPoint>> spawns,
        Action<GuideWrapper>? change = null
    )
    {
        var wrapper = new GuideWrapper
        {
            Version = GuideData.SchemaVersion,
            Encounters = TestData.EmptyEncounters(),
            ZoneLineDestinationContexts = new(),
            ZoneLookup = new()
            {
                ["Home"] = new() { StableKey = "zone:home", DisplayName = "Home" },
                ["Away"] = new() { StableKey = "zone:away", DisplayName = "Away" },
            },
            CharacterSpawns = spawns,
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
                            Sources = sources,
                        },
                    ],
                },
            ],
        };
        change?.Invoke(wrapper);
        var data = GuideData.FromWrapper(wrapper);
        var player = new TestPlayer("player", 20, scene, ["DIG"], [], [], [], [], false, ["DIG"]);
        using var game = new TestGame(data, player);
        using var guide = new TestGuide(data, game, []);
        guide.Connect();
        game.Enter(scene);
        guide.Run(150);
        return guide.Markers.Describe();
    }
}
