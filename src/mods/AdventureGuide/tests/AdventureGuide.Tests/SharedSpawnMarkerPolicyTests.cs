using AdventureGuide.Navigation;

namespace AdventureGuide.Tests;

public sealed class SharedSpawnMarkerPolicyTests
{
    [Theory]
    [InlineData(MarkerType.DeadSpawn)]
    [InlineData(MarkerType.NightSpawn)]
    public void Absence_intents_share_the_live_point_but_not_other_points(MarkerType type)
    {
        Assert.Equal(42, SharedSpawnMarkerPolicy.AbsencePointId(type, 42));
        Assert.NotEqual(
            SharedSpawnMarkerPolicy.AbsencePointId(type, 42),
            SharedSpawnMarkerPolicy.AbsencePointId(type, 43)
        );
        Assert.Null(SharedSpawnMarkerPolicy.AbsencePointId(type, null));
    }

    [Theory]
    [InlineData(MarkerType.Objective)]
    [InlineData(MarkerType.QuestGiver)]
    [InlineData(MarkerType.TurnInReady)]
    [InlineData(MarkerType.ZoneReentry)]
    public void Living_and_direct_placement_intents_keep_character_identity(MarkerType type)
    {
        Assert.Null(SharedSpawnMarkerPolicy.AbsencePointId(type, 42));
    }

    [Fact]
    public void A_shared_marker_names_each_creature_once()
    {
        var names = new SharedSpawnMarkerNames("Brittle Skeleton");
        names.Add("Sturdy Skeleton");
        names.Add("Brittle Skeleton");
        names.Add("Gort");
        names.Add("Sturdy Skeleton");
        Assert.Equal("Brittle Skeleton / Sturdy Skeleton / Gort", names.DisplayName);
        Assert.Contains(
            "~1:00",
            RespawnTimerText.WithName(
                names.DisplayName,
                RespawnTimerText.Timer(60, "Respawning...")
            )
        );
    }

    [Fact]
    public void Shared_marker_keeps_the_higher_priority_quest_intent()
    {
        Assert.True(MarkerDecision.ShouldReplace(MarkerType.Objective, MarkerType.TurnInReady));
        Assert.False(MarkerDecision.ShouldReplace(MarkerType.TurnInReady, MarkerType.Objective));
        Assert.False(MarkerDecision.ShouldReplace(MarkerType.Objective, MarkerType.Objective));
    }
}
