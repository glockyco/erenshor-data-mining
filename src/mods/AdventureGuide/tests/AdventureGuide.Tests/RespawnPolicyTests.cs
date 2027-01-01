using AdventureGuide.Data;
using AdventureGuide.Navigation;

namespace AdventureGuide.Tests;

public sealed class RespawnPolicyTests
{
    private static SpawnPointFacts Facts(
        bool anyAlive = false,
        bool targetAlive = false,
        bool canSpawn = true,
        bool stopQuestCompleted = false,
        bool nightSpawn = false,
        int hour = 12,
        bool hasRespawnHistory = true
    ) =>
        new(
            anyAlive,
            targetAlive,
            canSpawn,
            stopQuestCompleted,
            nightSpawn,
            hour,
            hasRespawnHistory
        );

    [Fact]
    public void Living_npc_outranks_every_spawn_rule()
    {
        // Encounter scripts clear canSpawn while their boss is fighting.
        var fighting = Facts(anyAlive: true, targetAlive: true, canSpawn: false);
        Assert.Equal(SpawnPointPhase.TargetAlive, SpawnPointPolicy.Classify(fighting));

        // A night spawn stays until 07:00 after its window closes at 04:00.
        var lingering = Facts(anyAlive: true, targetAlive: true, nightSpawn: true, hour: 5);
        Assert.Equal(SpawnPointPhase.TargetAlive, SpawnPointPolicy.Classify(lingering));

        var other = Facts(anyAlive: true, targetAlive: false, stopQuestCompleted: true);
        Assert.Equal(SpawnPointPhase.OtherAlive, SpawnPointPolicy.Classify(other));
    }

    [Fact]
    public void Held_or_stopped_points_never_report_a_respawn()
    {
        var held = Facts(canSpawn: false, nightSpawn: true, hour: 12);
        Assert.Equal(SpawnPointPhase.Withheld, SpawnPointPolicy.Classify(held));

        var stopped = Facts(stopQuestCompleted: true, nightSpawn: true, hour: 12);
        Assert.Equal(SpawnPointPhase.Withheld, SpawnPointPolicy.Classify(stopped));
    }

    [Theory]
    [InlineData(22, true)]
    [InlineData(23, false)]
    [InlineData(0, false)]
    [InlineData(3, false)]
    [InlineData(4, true)]
    [InlineData(7, true)]
    public void Night_points_lock_outside_the_game_spawn_window(int hour, bool locked)
    {
        var phase = SpawnPointPolicy.Classify(Facts(nightSpawn: true, hour: hour));
        Assert.Equal(locked ? SpawnPointPhase.NightLocked : SpawnPointPhase.Respawning, phase);
    }

    [Fact]
    public void Empty_point_without_history_is_still_populating()
    {
        var populating = Facts(hasRespawnHistory: false);
        Assert.Equal(SpawnPointPhase.Populating, SpawnPointPolicy.Classify(populating));

        // A night-only quest target still reports its night lock before it
        // ever spawned, so the marker can say when it appears.
        var daytime = Facts(hasRespawnHistory: false, nightSpawn: true, hour: 12);
        Assert.Equal(SpawnPointPhase.NightLocked, SpawnPointPolicy.Classify(daytime));
    }

    [Theory]
    [InlineData(0f, 0)]
    [InlineData(-3f, 0)]
    [InlineData(0.01f, 1)]
    [InlineData(59.01f, 60)]
    [InlineData(60f, 60)]
    public void Respawn_timer_rounds_up_so_it_reaches_zero_only_when_due(float seconds, int shown)
    {
        Assert.Equal(shown, RespawnTimerText.DisplaySeconds(seconds));
    }

    [Theory]
    [InlineData(59, "~0:59")]
    [InlineData(60, "~1:00")]
    [InlineData(3599, "~59:59")]
    [InlineData(3600, "~1:00:00")]
    [InlineData(99999, "~27:46:39")]
    public void Respawn_timer_switches_to_hours_from_one_hour(int seconds, string expected)
    {
        Assert.Equal(expected, RespawnTimerText.Format(seconds));
    }

    [Fact]
    public void Due_respawn_timer_shows_the_due_text()
    {
        Assert.Equal("Respawning...", RespawnTimerText.Timer(0, "Respawning..."));
        Assert.Equal("~0:01", RespawnTimerText.Timer(1, "Respawning..."));
    }

    [Fact]
    public void Unnamed_respawn_marker_shows_only_its_status()
    {
        Assert.Equal("~1:00", RespawnTimerText.WithName(null, "~1:00"));
        Assert.Equal("~1:00", RespawnTimerText.WithName("", "~1:00"));
        Assert.Equal("Goblin Scout\n~1:00", RespawnTimerText.WithName("Goblin Scout", "~1:00"));
    }

    [Theory]
    [InlineData(0, 5)]
    [InlineData(12, 5)]
    [InlineData(21, 5)]
    [InlineData(23, 59)]
    public void Night_status_clock_round_trips_the_game_hour_and_minute(int hour, int minute)
    {
        string status = RespawnTimerText.NightOnly(hour, minute);
        string clock = status.Substring(status.LastIndexOf('\n') + 1);
        clock = clock.Substring(clock.IndexOf(':') + 1).Trim();
        var time = DateTime.ParseExact(
            clock,
            "h:mm tt",
            System.Globalization.CultureInfo.InvariantCulture
        );
        Assert.Equal(hour, time.Hour);
        Assert.Equal(minute, time.Minute);
    }

    [Theory]
    [InlineData("Chosen Fawn ", "Chosen Fawn")]
    [InlineData("Kio The Darkbringer", "Kio the Darkbringer")]
    public void Target_name_ignores_case_and_surrounding_spaces(string npcName, string expected)
    {
        Assert.True(SpawnPointPolicy.IsTargetName(npcName, expected));
    }

    [Fact]
    public void Target_name_does_not_match_other_npcs()
    {
        // The guide's display name can carry a suffix the game's NPCName lacks;
        // the bridge resolves the NPCName from the spawn table's prefab instead.
        Assert.False(SpawnPointPolicy.IsTargetName("Gloopa", "Gloopa (Quarter)"));
        Assert.False(SpawnPointPolicy.IsTargetName(null, "Gloopa"));
    }

    // The export names prefabs after their files, in which some characters are replaced.
    [Fact]
    public void Real_names_lead_to_the_keys_of_the_export()
    {
        Assert.Contains("character:astral_ guardian of stars", SceneGates.Names.Keys);
        foreach (var (key, name) in SceneGates.Names)
            Assert.Equal(key, CharacterStableKey.FromPrefabName(name));
    }

    [Theory]
    [InlineData(" Braxonian Planar Guardian Fire ", "character:braxonian planar guardian fire")]
    [InlineData("ArenaChest 1", "character:arenachest 1")]
    [InlineData("A/B:C[1]", "character:a_b_c_1_")]
    public void Names_are_trimmed_lowercased_and_kept_valid_for_a_file(string name, string key) =>
        Assert.Equal(key, CharacterStableKey.FromPrefabName(name));

    [Theory]
    [InlineData(
        "character:catnip (1):ripperportal:339.55:0.17:757.54",
        "catnip (1)",
        "ripperportal",
        339.55f,
        0.17f,
        757.54f
    )]
    [InlineData(
        "character:a rift vendor:reliquary:269.77:1.44:328.25:1",
        "a rift vendor",
        "reliquary",
        269.77f,
        1.44f,
        328.25f
    )]
    [InlineData(
        "character:kio the lightkeeper:shiveringstep:799.34:20.07:585.85",
        "kio the lightkeeper",
        "shiveringstep",
        799.34f,
        20.07f,
        585.85f
    )]
    public void Placed_keys_name_the_scene_object_its_scene_and_placement(
        string key,
        string objectName,
        string scene,
        float x,
        float y,
        float z
    )
    {
        // NPC.Start renames placed objects to NPCName ("Catnip"), and Stowaway
        // has a Kio where Shivering Step's stands, so all three identify one.
        Assert.True(CharacterStableKey.TryParsePlaced(key, out var parsed));
        Assert.Equal(
            (objectName, scene, x, y, z),
            (parsed.ObjectName, parsed.Scene, parsed.X, parsed.Y, parsed.Z)
        );
    }

    [Theory]
    [InlineData("character:gloopa quarter loot")]
    [InlineData("character:fallen gladiator 1")]
    [InlineData("character::stowaway:1.00:2.00:3.00")]
    [InlineData("item:gen - an ancient bone")]
    public void Prefab_and_malformed_keys_name_no_placement(string key) =>
        Assert.False(CharacterStableKey.TryParsePlaced(key, out _));

    [Fact]
    public void An_enemy_of_another_kind_with_the_same_name_is_not_the_target()
    {
        var target = new SpawnTarget("character:bandit 2", "Bandit");
        Assert.True(SpawnPointPolicy.IsTarget("character:Bandit 2", "Bandit", target));
        Assert.False(SpawnPointPolicy.IsTarget("character:bandit", "Bandit", target));
        // Without a known prefab the name is all there is.
        Assert.True(SpawnPointPolicy.IsTarget(null, "Bandit", target));
        Assert.True(
            SpawnPointPolicy.IsTarget("character:bandit", "Bandit", new SpawnTarget(null, "Bandit"))
        );
    }
}
