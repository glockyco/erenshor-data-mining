using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

using SpawnPoint = AdventureGuide.Data.SpawnPoint;

/// <summary>
/// The plan that navigation, the tracker and the quest page share. The tracker
/// once chose places by rules of its own and sent the player elsewhere than [NAV].
/// </summary>
[Collection("Game state")]
public sealed class StepPlannerTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly Dictionary<ItemSource, string> Rewards = QuestWalk.RewardItems(Guide);
    private readonly GameSnapshot _game = new();

    private static (StepPlan Plan, Guidance Words) PlanFor(string dbName, int level)
    {
        var walk = new QuestWalk(Guide, Rewards);
        walk.Game.PlayerLevel = level;
        walk.State.Update();
        var quest = Guide.GetByDBName(dbName)!;
        var step = StepProgress.GetCurrentStep(quest, walk.State, Guide)!;
        var plan = walk.Planner().Plan(quest, step);
        return (plan, Guidance.For(plan.Requirements, plan.Source, quest, step, Guide));
    }

    [Theory]
    [InlineData(5, 17)]
    [InlineData(17, 25)]
    [InlineData(30, 61)]
    [InlineData(35, 61)]
    public void Planar_shards_come_from_random_ways_and_send_nobody_to_a_locked_plane(
        int level,
        int chance
    )
    {
        var (plan, words) = PlanFor("ShardsToStones1", level);
        Assert.Null(plan.Where.Scene);
        Assert.Null(plan.Source);
        Assert.Null(words.Task);
        Assert.StartsWith(
            $"You can get Planar Stone Shards from treasure map chests ({chance}%)",
            words.Action
        );
    }

    [Fact]
    public void A_locked_quest_says_what_the_action_is_for()
    {
        var (plan, words) = PlanFor("VithTokenMOB2", 35);
        Assert.Equal("Azure", plan.Where.Scene);
        Assert.Equal("Say \"enter\" to Reliquary Guard", words.Action);
        Assert.Equal("to get Reliquary Key", words.Purpose?.Text);
        Assert.Null(words.Task);
    }

    /// <summary>What the tracker says for a quest that needs Wyland's Note.</summary>
    private static (string? Action, string? Purpose) LeavingTheIsland(
        string scene,
        Action<QuestWalk> prepare
    )
    {
        var walk = new QuestWalk(Guide, Rewards);
        walk.Game.PlayerLevel = 1;
        walk.State.OnSceneChanged(scene);
        prepare(walk);
        walk.State.Update();
        var planner = walk.Planner();
        var quest = Guide.GetByDBName("LEAVESTOWAWAY")!;
        var step = StepProgress.GetCurrentStep(quest, walk.State, Guide)!;
        var plan = planner.Plan(quest, step);
        var words = Guidance.For(plan.Requirements, plan.Source, quest, step, Guide);
        return (words.Action, words.Purpose?.Text);
    }

    [Theory]
    [InlineData("Stowaway")]
    [InlineData("Tutorial")]
    public void A_new_player_hears_of_Wyland_before_searching_for_his_note(string scene) =>
        Assert.Equal(
            ("Speak to Revan Gavault", "to finish Whispers of Wyland"),
            LeavingTheIsland(scene, _ => { })
        );

    [Fact]
    public void The_search_belongs_to_the_quest_in_the_journal() =>
        Assert.Equal(
            ("Mine Chunk of Iron Ore", "to finish Whispers of Wyland"),
            LeavingTheIsland("Stowaway", walk => walk.Accept(Guide.GetByDBName("WheresWyland")!))
        );

    [Fact]
    public void A_note_in_the_bags_needs_nobody_who_asks_for_it() =>
        Assert.Equal(
            ("You have Torn Note. Read it from your bags", "to finish Wyland's Note"),
            LeavingTheIsland("Stowaway", walk => walk.Game.Inventory["item:gen - a torn note"] = 1)
        );

    [Fact]
    public void A_giver_who_no_longer_asks_is_left_out() =>
        Assert.Equal(
            ("Mine Chunk of Iron Ore", "to finish Wyland's Note"),
            LeavingTheIsland("Stowaway", walk => walk.Game.Completed.Add("MEETBASSLE"))
        );

    [Fact]
    public void The_plan_stands_where_the_guide_leads_from_every_zone()
    {
        int compared = 0;
        var problems = new List<string>();
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        foreach (string scene in new[] { "Azure", "Stowaway", "Braxonian" })
        foreach (var quest in Guide.All)
        {
            if (!quest.HasSteps || quest.CannotComplete)
                continue;
            if (walk.PlaceFrom(scene, quest) is not { } place)
                continue;
            compared++;
            var step = StepProgress.GetCurrentStep(quest, walk.State, Guide)!;
            string? named = planner.Plan(quest, step).Where.Scene;
            if (!string.Equals(place, named, StringComparison.OrdinalIgnoreCase))
                problems.Add($"{scene} {quest.DBName}: {named} instead of {place}");
        }
        Assert.True(problems.Count == 0, string.Join("\n", problems));
        Assert.True(compared > 400);
    }

    private StepDistance Locate(string zone, QuestStep step)
    {
        var quest = new QuestEntry
        {
            StableKey = "quest:cub",
            DBName = "CUB",
            DisplayName = "Cub",
            Steps = [step],
        };
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [quest],
                ZoneLookup = new()
                {
                    ["Hidden"] = new ZoneInfo { StableKey = "zone:hidden" },
                    ["Stowaway"] = new ZoneInfo { StableKey = "zone:stowaway" },
                    ["Brake"] = new ZoneInfo { StableKey = "zone:brake" },
                },
                ZoneLines = [Line("Hidden", "zone:stowaway"), Line("Stowaway", "zone:brake")],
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
        var walk = new QuestWalk(data, [], _game);
        walk.State.OnSceneChanged(zone);
        return walk.Planner().Plan(quest, step).Where;
    }

    private static ZoneLineEntry Line(string scene, string destination) =>
        new()
        {
            StableKey = $"line:{scene}:{destination}",
            Scene = scene,
            DestinationZoneKey = destination,
        };

    [Fact]
    public void A_character_and_a_source_are_placed_by_the_same_rule()
    {
        var talk = new QuestStep
        {
            Order = 1,
            Action = "talk",
            Description = "Find the cub.",
            TargetType = "character",
            TargetKey = "character:cub",
        };
        var collect = new QuestStep
        {
            Order = 1,
            Action = "collect",
            Description = "Find the cub.",
            TargetType = "item",
            TargetKey = "item:pelt",
            Quantity = 1,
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
            Order = 1,
            Action = "read",
            Description = "Find the cub.",
            TargetType = "item",
            TargetKey = "item:note",
            Sources = [new ItemSource { Type = "drop", SourceKey = "character:cub" }],
        };
        Assert.Equal("Stowaway", Locate("Hidden", read).Scene);
        _game.Inventory["item:note"] = 1;
        Assert.Null(Locate("Hidden", read).Scene);
    }

    [Theory]
    [InlineData("ShardsToStones1", "PlaneOfBrax")]
    [InlineData("ShardsToStones1", "PlaneOfVitheo")]
    public void In_a_plane_the_strongest_player_is_led_to_its_enemies(string dbName, string scene)
    {
        var walk = new QuestWalk(Guide, Rewards);
        walk.State.OnSceneChanged(scene);
        var quest = Guide.GetByDBName(dbName)!;
        var step = quest.Steps!.Find(step =>
            step.TargetName is "Planar Stone Shards" or "Planar Shard"
        )!;
        var plan = walk.Planner().Plan(quest, step);
        Assert.Equal(scene, plan.Where.Scene);
        Assert.Equal("drop", plan.Source!.Type);
    }

    [Fact]
    public void A_chest_that_appears_after_a_round_changes_the_plan()
    {
        var walk = new QuestWalk(Guide, Rewards) { IsLive = _ => false };
        walk.State.OnSceneChanged("PlaneOfVitheo");
        var planner = walk.Planner();
        var quest = Guide.GetByDBName("VithTokenMOB2")!;
        string? Source()
        {
            return Round(planner, [(quest, quest.Steps![0])])[quest].Source?.Name;
        }
        bool Observe() => planner.ObserveScripted(key => walk.IsLive(key) ? 7 : 0);

        Assert.Equal("Fishing", Source());
        Assert.False(Observe());
        walk.IsLive = key => key == "character:arenachest 1";
        int before = planner.Revision;
        Assert.True(Observe());
        Assert.True(planner.IsBehind);
        Assert.NotEqual(before, planner.Revision);
        Assert.Equal("Vithean Chest (Round 1)", Source());

        walk.IsLive = _ => false;
        Assert.True(Observe());
        Assert.Equal("Fishing", Source());
    }

    [Fact]
    public void Another_living_one_of_a_kind_leaves_the_plans()
    {
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        Assert.True(planner.ObserveScripted(_ => 1));
        int before = planner.Revision;
        // The arrow follows the nearest of two arena fighters without a search.
        Assert.False(planner.ObserveScripted(_ => 2));
        Assert.Equal(before, planner.Revision);
    }

    [Fact]
    public void A_key_opens_its_way_in_the_next_plan()
    {
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        var quest = Guide.GetByDBName("BraxRune")!;
        // Without the Ancient Braxonian Key, the only way leads through the Reliquary.
        bool NeedsKey() =>
            planner
                .Plan(quest, quest.Steps![0])
                .Requirements.Chain.Any(link => link.Label.Contains("Reliquary Key"));
        Assert.True(NeedsKey());

        walk.Game.Inventory["item:key -  ancient braxonian key"] = 1;
        walk.State.Update();
        Assert.False(NeedsKey());
    }

    [Fact]
    public void A_round_resolves_one_changed_plan_and_catches_up_later()
    {
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        var quests = new[] { "WoflMeat", "VithTokenMOB2", "ANGLERRING" }
            .Select(name => Guide.GetByDBName(name)!)
            .ToList();
        int Rounds()
        {
            for (int round = 1; ; round++)
            {
                Round(
                    planner,
                    [
                        .. quests.Select(quest =>
                            (quest, StepProgress.GetCurrentStep(quest, walk.State, Guide)!)
                        ),
                    ]
                );
                if (!planner.IsBehind)
                    return round;
            }
        }
        // Nothing can stand in for a plan that was never made.
        Assert.Equal(1, Rounds());
        walk.Game.PlayerLevel--;
        walk.State.Update();
        Assert.Equal(3, Rounds());
        Assert.Equal(1, Rounds());
    }

    [Fact]
    public void The_plan_that_has_waited_longest_is_next_whatever_changes_meanwhile()
    {
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        (QuestEntry Quest, QuestStep)[] wanted =
        [
            .. new[] { "WoflMeat", "VithTokenMOB2", "ANGLERRING" }
                .Select(name => Guide.GetByDBName(name)!)
                .Select(quest => (quest, StepProgress.GetCurrentStep(quest, walk.State, Guide)!)),
        ];
        var before = Round(planner, wanted);
        for (int turn = 0; turn < wanted.Length; turn++)
        {
            walk.Game.PlayerLevel--;
            walk.State.Update();
            var after = Round(planner, wanted);
            Assert.All(wanted.Select((want, at) => (want.Quest, at)), row =>
                Assert.Equal(
                    row.at != turn,
                    ReferenceEquals(before[row.Quest].Requirements, after[row.Quest].Requirements)
                )
            );
            before = after;
        }
    }

    [Fact]
    public void A_round_waits_while_something_else_searches()
    {
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        var quest = Guide.GetByDBName("WoflMeat")!;
        var step = StepProgress.GetCurrentStep(quest, walk.State, Guide)!;
        Round(planner, [(quest, step)]);
        walk.Game.PlayerLevel--;
        walk.State.Update();

        UnityEngine.Time.frameCount++;
        planner.Resolve(quest, step, "Azure", null, null, out _, out _);
        planner.PlanRound([(quest, step)], []);
        Assert.True(planner.IsBehind);
        Round(planner, [(quest, step)]);
        Assert.False(planner.IsBehind);
    }

    private static Dictionary<QuestEntry, StepPlan> Round(
        StepPlanner planner,
        IReadOnlyList<(QuestEntry, QuestStep)> wanted
    )
    {
        UnityEngine.Time.frameCount++;
        var plans = new Dictionary<QuestEntry, StepPlan>();
        planner.PlanRound(wanted, plans);
        return plans;
    }
}
