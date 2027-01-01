using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

using SpawnPoint = AdventureGuide.Data.SpawnPoint;

public sealed class NavigationResolutionPolicyTests
{
    [Theory]
    [InlineData(10, 10, false)]
    [InlineData(11, 10, true)]
    [InlineData(9, 10, true)]
    public void Requirements_resolve_only_for_changed_versions(
        int state,
        int resolution,
        bool expected
    )
    {
        Assert.Equal(
            expected,
            NavigationResolutionPolicy.ShouldResolveRequirements(state, resolution)
        );
    }

    [Fact]
    public void Copied_quest_and_narrowed_step_retain_pin_identity()
    {
        var quest = new QuestEntry { DBName = "Quest", StableKey = "quest:original" };
        var copy = new QuestEntry { DBName = "Quest", StableKey = "quest:copy" };
        var step = new QuestStep
        {
            Order = 2,
            TargetKey = "item:target",
            Sources = [new ItemSource(), new ItemSource()],
        };
        var narrowed = new QuestStep
        {
            Order = 2,
            TargetKey = "item:target",
            Sources = [step.Sources[1]],
        };
        Assert.True(NavigationResolutionPolicy.SameStep(quest, step, copy, narrowed));
        copy.DBName = "Other";
        Assert.False(NavigationResolutionPolicy.SameStep(quest, step, copy, narrowed));
        copy.DBName = quest.DBName;
        narrowed.Order = 3;
        Assert.False(NavigationResolutionPolicy.SameStep(quest, step, copy, narrowed));
        narrowed.Order = step.Order;
        narrowed.TargetKey = "item:other";
        Assert.False(NavigationResolutionPolicy.SameStep(quest, step, copy, narrowed));
    }

    [Fact]
    public void Quest_identity_uses_native_database_name_not_stable_key()
    {
        var first = new QuestEntry { StableKey = "quest:shared", DBName = "FirstQuest" };
        var second = new QuestEntry { StableKey = "quest:shared", DBName = "SecondQuest" };
        var step = new QuestStep { Order = 1, TargetKey = "item:target" };
        Assert.False(NavigationResolutionPolicy.SameStep(first, step, second, step));
        second.DBName = first.DBName;
        Assert.True(NavigationResolutionPolicy.SameStep(first, step, second, step));
    }

    [Fact]
    public void Permanent_lines_are_filtered_but_missing_key_lines_remain_available_for_guidance()
    {
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [],
                GateItems = new()
                {
                    ["item:key"] = new GateItem { Name = "Key", GameId = "key-id" },
                },
                Conditions =
                [
                    [],
                    [
                        [new GateAtom { Kind = GateAtomKind.KeyHeld, Ref = "item:key" }],
                    ],
                    [
                        [new GateAtom { Kind = GateAtomKind.QuestNotDone, Ref = "finished" }],
                    ],
                ],
            }
        );
        var facts = new GateTestFacts();
        facts.Quests.Add("finished");
        var gates = new GateConditions(data, facts);
        Assert.False(NavigationResolutionPolicy.CanUseZoneLine(new() { Condition = 0 }, gates));
        Assert.False(NavigationResolutionPolicy.CanUseZoneLine(new() { Condition = 2 }, gates));
        Assert.False(gates.IsAvailable(1));
        Assert.True(NavigationResolutionPolicy.CanUseZoneLine(new() { Condition = 1 }, gates));
        Assert.True(NavigationResolutionPolicy.CanUseZoneLine(new(), gates));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Same_effective_plan_reuses_endpoint_with_shared_or_new_wrapper_lists(bool newLists)
    {
        var sources = new List<ItemSource> { new(), new() };
        var spawns = new List<SpawnPoint> { new(), new() };
        var location = new StepLocation();
        var line = new ZoneLineEntry();
        var previous = EndpointResolution(
            new() { DBName = "Quest" },
            new()
            {
                Order = 1,
                TargetKey = "item:target",
                Sources = sources,
                Location = location,
            },
            selectedSpawn: spawns[0],
            entryLine: line,
            availableSpawns: spawns
        );
        var current = EndpointResolution(
            new() { DBName = "QUEST" },
            new()
            {
                Order = 1,
                TargetKey = "ITEM:TARGET",
                Sources = newLists ? new List<ItemSource>(sources) : sources,
                Location = location,
            },
            selectedScene: "SCENE",
            selectedSpawn: spawns[0],
            entryLine: line,
            availableSpawns: newLists ? new List<SpawnPoint>(spawns) : spawns
        );

        Assert.True(NavigationResolutionPolicy.CanReuseEndpoint(previous, current, true, false));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Effective_sources_compare_required_item_fallback_against_step_sources(bool changed)
    {
        var source = new ItemSource();
        var previous = EndpointResolution(
            new()
            {
                DBName = "Quest",
                RequiredItems = [new() { ItemStableKey = "item:target", Sources = [source] }],
            },
            new() { Order = 1, TargetKey = "item:target" }
        );
        var current = EndpointResolution(
            new() { DBName = "Quest" },
            new()
            {
                Order = 1,
                TargetKey = "item:target",
                Sources = [changed ? new ItemSource() : source],
            }
        );

        Assert.Equal(
            !changed,
            NavigationResolutionPolicy.CanReuseEndpoint(previous, current, true, false)
        );
    }

    [Theory]
    [InlineData("quest")]
    [InlineData("order")]
    [InlineData("target")]
    [InlineData("location")]
    [InlineData("missing-location")]
    [InlineData("scene")]
    [InlineData("selected-spawn")]
    [InlineData("entry-line")]
    [InlineData("source")]
    [InlineData("source-order")]
    [InlineData("source-count")]
    [InlineData("placement")]
    [InlineData("placement-order")]
    [InlineData("placement-count")]
    [InlineData("blocked-previous")]
    [InlineData("blocked-current")]
    public void Changed_effective_plan_requires_endpoint_resolution(string change)
    {
        var sourceA = new ItemSource();
        var sourceB = new ItemSource();
        var spawnA = new SpawnPoint();
        var spawnB = new SpawnPoint();
        var location = new StepLocation { X = 1 };
        var line = new ZoneLineEntry();
        var previous = EndpointResolution(
            new() { DBName = "Quest" },
            new()
            {
                Order = 1,
                TargetKey = "item:target",
                Sources = [sourceA, sourceB],
                Location = location,
            },
            canNavigate: change != "blocked-previous",
            selectedSpawn: spawnA,
            entryLine: line,
            availableSpawns: [spawnA, spawnB]
        );
        var quest = new QuestEntry { DBName = change == "quest" ? "Other" : "Quest" };
        var step = new QuestStep
        {
            Order = change == "order" ? 2 : 1,
            TargetKey = change == "target" ? "item:other" : "item:target",
            Location = change switch
            {
                "location" => new StepLocation { X = 2 },
                "missing-location" => null,
                _ => location,
            },
            Sources = change switch
            {
                "source" => [sourceA, new ItemSource()],
                "source-order" => [sourceB, sourceA],
                "source-count" => [sourceA],
                _ => [sourceA, sourceB],
            },
        };
        var current = EndpointResolution(
            quest,
            step,
            canNavigate: change != "blocked-current",
            selectedScene: change == "scene" ? "Other" : "Scene",
            selectedSpawn: change == "selected-spawn" ? new SpawnPoint() : spawnA,
            entryLine: change == "entry-line" ? new ZoneLineEntry() : line,
            availableSpawns: change switch
            {
                "placement" => [spawnA, new SpawnPoint()],
                "placement-order" => [spawnB, spawnA],
                "placement-count" => [spawnA],
                _ => [spawnA, spawnB],
            }
        );

        Assert.False(NavigationResolutionPolicy.CanReuseEndpoint(previous, current, true, false));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Null_and_empty_source_or_placement_constraints_are_distinct(bool sources)
    {
        var quest = new QuestEntry { DBName = "Quest" };
        var previous = EndpointResolution(quest, new() { Order = 1, TargetKey = "item:target" });
        var current = EndpointResolution(
            quest,
            new()
            {
                Order = 1,
                TargetKey = "item:target",
                Sources = sources ? [] : null,
            },
            availableSpawns: sources ? null : []
        );

        Assert.False(NavigationResolutionPolicy.CanReuseEndpoint(previous, current, true, false));
        Assert.False(NavigationResolutionPolicy.CanReuseEndpoint(current, previous, true, false));
    }

    [Fact]
    public void Missing_previous_endpoint_or_target_and_item_use_require_resolution()
    {
        var resolution = EndpointResolution(
            new() { DBName = "Quest" },
            new()
            {
                Order = 1,
                TargetKey = "item:target",
                Sources = [new() { Children = [new() { Type = "item_use" }] }],
            }
        );

        Assert.False(NavigationResolutionPolicy.CanReuseEndpoint(null, resolution, true, false));
        Assert.False(
            NavigationResolutionPolicy.CanReuseEndpoint(resolution, resolution, false, false)
        );
        Assert.False(
            NavigationResolutionPolicy.CanReuseEndpoint(resolution, resolution, true, true)
        );
    }

    private static RequirementResolution EndpointResolution(
        QuestEntry quest,
        QuestStep step,
        bool canNavigate = true,
        string? selectedScene = "Scene",
        SpawnPoint? selectedSpawn = null,
        ZoneLineEntry? entryLine = null,
        IReadOnlyList<SpawnPoint>? availableSpawns = null
    ) =>
        new(
            quest,
            step,
            canNavigate,
            null,
            [],
            [],
            selectedScene,
            selectedSpawn,
            entryLine,
            availableSpawns
        );

    [Theory]
    [InlineData("PlaneOfBrax", false, true, "Mooring Coin")]
    [InlineData("Detention", false, true, "released from prison")]
    [InlineData("Azure", true, true, "The reason.")]
    [InlineData("PlaneOfBrax", false, false, "The reason.")]
    public void A_zone_without_an_open_exit_names_the_way_out(
        string scene,
        bool hasOpenExit,
        bool isWayBlocked,
        string expected
    )
    {
        var blocked = new RequirementResolution(
            new(),
            new QuestStep { Order = 1 },
            false,
            "The reason.",
            [],
            []
        )
        {
            IsWayBlocked = isWayBlocked,
        };
        // The same holds when the step needs another quest first.
        var explained = NavigationResolutionPolicy.ExplainDeadEnd(
            NavigationResolutionPolicy.StartingWith(blocked, "Other quest"),
            scene,
            hasOpenExit
        );
        Assert.Equal("Other quest", Assert.Single(explained.Chain).Label);
        Assert.Contains(expected, explained.Message);
        Assert.False(explained.CanNavigate);
    }

    [Theory]
    [InlineData("PlaneOfBrax")]
    [InlineData("Azynthi")]
    public void No_quest_elsewhere_leaves_the_player_without_a_way_out(string scene)
    {
        var guide = GuideData.Load(Config.NullModLogger.Instance);
        var rewards = QuestWalk.RewardItems(guide);
        int explained = 0;
        foreach (var quest in guide.All)
        {
            if (quest is not { HasSteps: true, CannotComplete: false })
                continue;
            var walk = new QuestWalk(guide, rewards);
            var plan = walk.PlanFrom(scene, quest);
            if (plan is not { CanNavigate: false, Manual: null })
                continue;
            Assert.Contains("no path leads out of it.", plan.Message);
            explained++;
        }
        Assert.True(explained > 100, $"{explained} quests");
    }

    [Fact]
    public void The_planes_have_no_open_exit_and_an_item_leads_to_the_dark_garden()
    {
        var guide = GuideData.Load(Config.NullModLogger.Instance);
        var graph = new ZoneGraph(guide, new GateConditions(guide, new GateTestFacts()));
        foreach (string plane in new[] { "PlaneOfBrax", "PlaneOfFernalla", "PlaneOfVitheo" })
            Assert.False(graph.HasOpenExit(plane));
        Assert.True(graph.HasOpenExit("Azure"));

        var route = Assert.Single(guide.ItemRoutes, route => route.Scene == "AzynthiClear");
        Assert.Equal(
            route,
            graph.FindItemRoute("AzynthiClear", guide.ZoneLookup["Azynthi"].StableKey)
        );
        // Without the stone the way is known but closed.
        Assert.False(graph.HasOpenExit("Azynthi"));
        Assert.Equal(ZoneGraph.LockedCost + 1, graph.RouteCost("AzynthiClear", "Azynthi"));
        var facts = new GateTestFacts();
        facts.Inventory[route.Item] = 1;
        graph = new ZoneGraph(guide, new GateConditions(guide, facts));
        Assert.Equal(1, graph.RouteCost("AzynthiClear", "Azynthi"));
        Assert.True(graph.HasOpenExit("Azynthi"));
    }
}
