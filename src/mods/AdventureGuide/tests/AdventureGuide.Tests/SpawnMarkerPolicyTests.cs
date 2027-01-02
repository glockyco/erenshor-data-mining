using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

using SpawnPoint = AdventureGuide.Data.SpawnPoint;

public sealed class SpawnMarkerPolicyTests
{
    [Theory]
    [InlineData(3, MarkerType.DeadSpawn)]
    [InlineData(4, MarkerType.NightSpawn)]
    [InlineData(7, MarkerType.NightSpawn)]
    [InlineData(22, MarkerType.NightSpawn)]
    [InlineData(23, MarkerType.DeadSpawn)]
    public void Lost_night_target_uses_the_spawn_window_not_the_reset_timer(
        int hour,
        MarkerType expected
    )
    {
        var facts = new SpawnPointFacts(false, false, true, false, true, hour, true);
        Assert.Equal(
            expected,
            SpawnMarkerPolicy.TypeWhenTargetLost(SpawnPointPolicy.Classify(facts))
        );
    }

    [Theory]
    [InlineData(2)]
    [InlineData(4)]
    [InlineData(1)]
    [InlineData(0)]
    public void Non_respawning_phases_do_not_claim_a_countdown(int phase)
    {
        Assert.Null(SpawnMarkerPolicy.TypeWhenTargetLost((SpawnPointPhase)phase));
    }

    [Fact]
    public void Ordinary_death_still_shows_a_clock()
    {
        var facts = new SpawnPointFacts(false, false, true, false, false, 7, true);
        Assert.Equal(
            MarkerType.DeadSpawn,
            SpawnMarkerPolicy.TypeWhenTargetLost(SpawnPointPolicy.Classify(facts))
        );
    }

    [Theory]
    [InlineData(-1, 20, false)]
    [InlineData(20, 20, false)]
    [InlineData(20, 21, true)]
    [InlineData(20, 25, true)]
    public void Reset_rebuild_waits_until_deferred_destruction_finishes(
        int resetFrame,
        int currentFrame,
        bool expected
    )
    {
        Assert.Equal(expected, SpawnMarkerPolicy.ResetReady(resetFrame, currentFrame));
    }

    [Theory]
    [InlineData(null, null, null, true)]
    [InlineData("NPCFightEvent", null, null, false)]
    [InlineData(null, "trigger", null, false)]
    [InlineData(null, "script", null, false)]
    [InlineData(null, null, GateAtomKind.QuestDone, true)]
    [InlineData(null, null, GateAtomKind.EncounterWon, false)]
    [InlineData(null, null, GateAtomKind.RoomFurnished, false)]
    public void Only_characters_the_scene_holds_come_back_on_entry(
        string? script,
        string? appears,
        object? gate,
        bool comesBack
    )
    {
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [],
                GateItems = new()
                {
                    ["x"] = new GateItem { Name = "X", GameId = "1" },
                },
                Conditions = gate is GateAtomKind kind
                    ?
                    [
                        [
                            [
                                new GateAtom
                                {
                                    Kind = kind,
                                    Ref = "x",
                                    Slot = "L1",
                                },
                            ],
                        ],
                    ]
                    : [],
            }
        );
        var spawn = new SpawnPoint
        {
            IsDirectlyPlaced = true,
            SourceScript = script,
            Appears = appears,
            Condition = gate == null ? null : 0,
        };
        var gates = new GateConditions(data, new GateTestFacts());
        Assert.Equal(comesBack, SpawnMarkerPolicy.RespawnsOnEntry(spawn, gates));
        spawn.IsDirectlyPlaced = false;
        Assert.False(SpawnMarkerPolicy.RespawnsOnEntry(spawn, gates));
    }

    [Fact]
    public void The_restored_gods_do_not_promise_to_come_back_on_entry()
    {
        var guide = GuideData.Load(Config.NullModLogger.Instance);
        var gates = new GateConditions(guide, new GateTestFacts());
        int afterFights = 0;
        foreach (var spawn in guide.CharacterSpawns.Values.SelectMany(spawns => spawns))
            if (spawn.IsDirectlyPlaced && gates.FollowsFight(spawn.Condition))
            {
                afterFights++;
                Assert.False(SpawnMarkerPolicy.RespawnsOnEntry(spawn, gates));
            }
        Assert.True(afterFights >= 4);
    }
}
