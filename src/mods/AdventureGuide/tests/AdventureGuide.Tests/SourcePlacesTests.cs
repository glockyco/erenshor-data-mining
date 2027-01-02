using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

using SpawnPoint = AdventureGuide.Data.SpawnPoint;

/// <summary>Which place of an item's sources the arrow leads to.</summary>
public sealed class SourcePlacesTests
{
    private const int Noon = 12;
    private const int Midnight = 0;
    private readonly GuideData _data = Data();
    private readonly GateTestFacts _facts = new();
    private readonly SourcePlaces _places;

    public SourcePlacesTests() =>
        _places = new SourcePlaces(_data, new GateConditions(_data, _facts), _ => 0);

    private static GuideData Data() =>
        GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [],
                CharacterSpawns = new()
                {
                    ["character:wolf"] = [Spawn("Far"), Spawn("Near", 5), Spawn("Here", 7)],
                    ["character:bear"] = [Spawn("Near")],
                    ["character:shopkeeper"] = [Spawn("Here"), Spawn("Near")],
                },
            }
        );

    private static SpawnPoint Spawn(string scene, float x = 0) => new() { Scene = scene, X = x };

    private static ItemSource Drop(string key, int level, bool friendly = false) =>
        new()
        {
            Type = "drop",
            Name = key,
            SourceKey = key,
            Level = level,
            Standing = new FactionStanding(friendly ? 100 : -200),
        };

    private static ItemSource Fish(string scene, int level, string? time) =>
        new()
        {
            Type = "fishing",
            Name = "Fishing",
            SourceKey = $"water:{scene}:1:2:3",
            Level = level,
            TimeRestriction = time,
            DayChance = time == "night" ? 0 : 5,
            NightChance = time == "day" ? 0 : 5,
        };

    private static int Cost(string scene) =>
        scene switch
        {
            "Here" => 0,
            "Near" => 1,
            "Far" => 3,
            "Locked" => ZoneGraph.LockedCost + 1,
            _ => int.MaxValue,
        };

    private void Select(string scene, int hour, params ItemSource[] sources)
    {
        _places.Collect([.. sources], _ => true);
        _places.SelectHere(scene, hour, Cost);
    }

    [Fact]
    public void A_character_is_followed_by_its_key_wherever_the_spawn_point_is()
    {
        Select("Here", Noon, Drop("character:wolf", 5));
        var place = Assert.Single(_places.Here);
        Assert.Equal(SourcePlaceKind.Character, place.Kind);
        Assert.Equal("character:wolf", place.CharacterKey);
        Assert.Equal(7, place.Position.x);
    }

    [Theory]
    [InlineData(5, "character:bear")]
    [InlineData(30, "character:wolf")]
    public void An_enemy_far_above_the_player_gives_way_to_an_easier_one_elsewhere(
        int playerLevel,
        string target
    )
    {
        _facts.PlayerLevel = playerLevel;
        Select("Here", Noon, Drop("character:bear", 6), Drop("character:wolf", 30));
        var source =
            _places.Here.Count > 0 ? _places.Here[0].Source : _places.Elsewhere(Cost, Noon)!.Source;
        Assert.Equal(target, source.Name);
    }

    [Theory]
    [InlineData(34, "character:bear")]
    [InlineData(35, "character:wolf")]
    public void Nothing_is_too_strong_for_a_player_who_cannot_grow_any_further(
        int playerLevel,
        string target
    )
    {
        _facts.PlayerLevel = playerLevel;
        Select("Here", Noon, Drop("character:bear", 20), Drop("character:wolf", 42));
        var source =
            _places.Here.Count > 0 ? _places.Here[0].Source : _places.Elsewhere(Cost, Noon)!.Source;
        Assert.Equal(target, source.Name);
    }

    [Fact]
    public void An_enemy_far_above_the_player_leads_when_nothing_easier_is_open()
    {
        _facts.PlayerLevel = 5;
        Select("Here", Noon, Drop("character:wolf", 30));
        Assert.Equal("character:wolf", Assert.Single(_places.Here).Source.Name);
    }

    [Fact]
    public void Shipping_drops_and_vendors_lead_to_living_characters()
    {
        var guide = GuideData.Load(NullModLogger.Instance);
        var places = new SourcePlaces(guide, new GateConditions(guide, new GateTestFacts()), _ =>
            0
        );
        int characters = 0;
        foreach (var item in guide.GateItems.Values)
        {
            if (item.Sources == null)
                continue;
            places.Collect(item.Sources, _ => true);
            foreach (var scene in guide.ZoneLookup.Keys)
            {
                places.SelectHere(scene, Noon, _ => 0);
                foreach (var place in places.Here)
                    if (place.Source.Type is "drop" or "vendor")
                    {
                        Assert.Equal(place.Source.SourceKey, place.CharacterKey);
                        characters++;
                    }
            }
        }
        Assert.True(characters > 100);
    }

    [Fact]
    public void Fixed_things_keep_their_place()
    {
        var ore = new ItemSource { Type = "mining", SourceKey = "mining:Here:1:2:3" };
        Select("Here", Noon, ore);
        var place = Assert.Single(_places.Here);
        Assert.Equal(SourcePlaceKind.Position, place.Kind);
        Assert.True(place.IsMining);
        Assert.Null(place.CharacterKey);
    }

    [Fact]
    public void The_nearest_zone_of_a_source_wins_over_its_first_one()
    {
        Select("Elsewhere", Noon, Drop("character:wolf", 5));
        Assert.Empty(_places.Here);
        Assert.Equal("Here", _places.Elsewhere(Cost, Noon)!.Scene);
        Assert.Equal(
            "Near",
            _places.Elsewhere(scene => scene == "Here" ? int.MaxValue : Cost(scene), Noon)!.Scene
        );
    }

    [Fact]
    public void Sources_of_one_level_compete_but_a_higher_level_does_not()
    {
        var wolf = Drop("character:wolf", 5);
        int WithoutHere(string scene) => scene == "Here" ? int.MaxValue : Cost(scene) + 1;
        int NoWolfNearby(string scene) => scene is "Near" or "Here" ? 9 : 4;

        Select("Elsewhere", Noon, wolf, Drop("character:bear", 5));
        Assert.Equal("Near", _places.Elsewhere(WithoutHere, Noon)!.Scene);
        Select("Elsewhere", Noon, Fish("Far", 5, null), Drop("character:bear", 9));
        // The enemy is nearer but four levels higher.
        Assert.Equal("Far", _places.Elsewhere(Cost, Noon)!.Scene);
        Select("Elsewhere", Noon, Fish("Near", 5, null), Drop("character:wolf", 5));
        Assert.Equal("Far", _places.Elsewhere(NoWolfNearby, Noon)!.Scene);
    }

    [Fact]
    public void An_open_route_beats_a_locked_one()
    {
        Select("Elsewhere", Noon, Fish("Locked", 1, null), Drop("character:bear", 9));
        Assert.Equal("Near", _places.Elsewhere(Cost, Noon)!.Scene);
        Select("Elsewhere", Noon, Fish("Nowhere", 1, null), Fish("Locked", 1, null));
        Assert.Equal("Locked", _places.Elsewhere(Cost, Noon)!.Scene);
    }

    [Fact]
    public void Night_fishing_waits_instead_of_leading_to_a_stronger_enemy()
    {
        var fish = Fish("Here", 6, "night");
        Select("Here", Noon, fish, Drop("character:wolf", 19));
        Assert.Same(fish, Assert.Single(_places.Here).Source);
        Assert.Equal("Wait for night.", SourceListText.Timing(fish, Noon));

        var weak = Drop("character:wolf", 6);
        Select("Here", Noon, fish, weak);
        Assert.Same(weak, Assert.Single(_places.Here).Source);

        Select("Here", Midnight, fish, weak);
        Assert.Same(fish, Assert.Single(_places.Here).Source);
    }

    [Fact]
    public void Fish_that_bite_now_beat_those_that_do_not()
    {
        var night = Fish("Here", 6, "night");
        var day = Fish("Here", 6, "day");
        Select("Here", Noon, night, day);
        Assert.Same(day, Assert.Single(_places.Here).Source);
        Select("Elsewhere", Noon, night, Fish("Far", 6, "day"));
        Assert.Equal("Far", _places.Elsewhere(Cost, Noon)!.Scene);
    }

    [Fact]
    public void A_friendly_character_is_a_target_only_when_nothing_else_is_left()
    {
        var friendly = Drop("character:shopkeeper", 1, friendly: true);
        var wolf = Drop("character:wolf", 9);
        Select("Here", Noon, friendly, wolf);
        Assert.Same(wolf, Assert.Single(_places.Here).Source);
        Select("Elsewhere", Noon, friendly, wolf);
        Assert.Same(wolf, _places.Elsewhere(Cost, Noon)!.Source);
        // Near or far, the other way leads.
        var far = Drop("character:bear", 9);
        Select("Here", Noon, friendly, far);
        Assert.Empty(_places.Here);
        Assert.Same(far, _places.Elsewhere(Cost, Noon)!.Source);
        // A place that nothing leads to is no way.
        _places.SelectHere("Here", Noon, scene => scene == "Here" ? 0 : int.MaxValue);
        Assert.Same(friendly, Assert.Single(_places.Here).Source);
        Select("Here", Noon, friendly);
        Assert.Same(friendly, Assert.Single(_places.Here).Source);
    }
}
