using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>
/// No quest of the shipping guide may stick, circle or end at an unknown
/// source, however the player goes about it. Quests without an ending are
/// marked as such in the guide, and the tests leave them out.
/// </summary>
[Collection("Game state")]
public sealed class QuestWalkTests : IDisposable
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly Dictionary<ItemSource, string> Rewards = QuestWalk.RewardItems(Guide);
    private static readonly List<QuestEntry> Quests = Guide
        .All.Where(quest => quest is { HasSteps: true, CannotComplete: false })
        .ToList();

    public void Dispose()
    {
        GameData.PlanningUI = null;
        GameData.Time.Hour = 12;
    }

    private static void AssertNone(List<string> problems) =>
        Assert.True(problems.Count == 0, string.Join("\n", problems));

    private static List<string> Problems(
        IEnumerable<QuestEntry> quests,
        Func<QuestWalk, QuestEntry, string?> play
    )
    {
        var problems = new List<string>();
        foreach (var quest in quests)
        {
            var walk = new QuestWalk(Guide, Rewards);
            if (play(walk, quest) is { } problem)
                problems.Add($"{quest.StableKey} {problem}");
        }
        return problems;
    }

    [Fact]
    public void The_guide_names_the_quests_that_have_no_ending() =>
        Assert.Equal(
            NoEnding,
            Guide.All.Where(quest => quest.CannotComplete).Select(quest => quest.StableKey).Order()
        );

    private static readonly string[] NoEnding =
    [
        "quest:endingthecorruptionofthegods",
        "quest:goodsoil",
        "quest:inteltokilkay3",
        "quest:kilkayquestline1",
        "quest:solunascelestialblade2",
        "quest:willowbranch",
    ];

    [Fact]
    public void Every_quest_can_be_finished_from_the_start()
    {
        Assert.True(Quests.Count > 170);
        AssertNone(Problems(Quests, (walk, quest) => walk.Finish(quest)));
    }

    [Fact]
    public void Every_quest_can_be_finished_with_its_items_in_the_bags_or_worn() =>
        AssertNone(
            Problems(Quests.Where(quest => quest.RequiredItems is { Count: > 0 }), (walk, quest) =>
            {
                // Every other item is worn, which counts like one in the bags.
                bool worn = false;
                foreach (var item in quest.RequiredItems!)
                {
                    worn = !worn;
                    var slots = worn ? walk.Game.Equipped : walk.Game.Inventory;
                    slots[item.ItemStableKey] = item.Quantity;
                }
                walk.State.OnInventoryChanged();
                return walk.Finish(quest);
            })
        );

    [Fact]
    public void Every_quest_can_be_finished_when_its_last_item_comes_first() =>
        AssertNone(
            Problems(Quests.Where(quest => quest.RequiredItems is { Count: > 1 }), (walk, quest) =>
            {
                var last = quest.RequiredItems![^1];
                walk.Game.Inventory[last.ItemStableKey] = last.Quantity;
                walk.State.OnInventoryChanged();
                return walk.Finish(quest);
            })
        );

    [Fact]
    public void Every_repeatable_quest_can_be_finished_again_and_again() =>
        AssertNone(
            Problems(Quests.Where(quest => quest.Flags is { Repeatable: true }), (walk, quest) =>
                walk.Finish(quest) ?? walk.Finish(quest) ?? walk.Finish(quest)
            )
        );

    [Fact]
    public void Quests_that_share_an_item_can_be_finished_side_by_side()
    {
        var problems = new List<string>();
        var shared = Quests
            .SelectMany(quest =>
                (quest.RequiredItems ?? [])
                    .Select(item => item.ItemStableKey)
                    .Distinct()
                    .Select(item => (item, quest))
            )
            .GroupBy(pair => pair.item, pair => pair.quest)
            .Where(group => group.Count() > 1)
            .ToList();
        Assert.True(shared.Count > 5);
        foreach (var group in shared)
        {
            var walk = new QuestWalk(Guide, Rewards);
            foreach (var quest in group)
                walk.Accept(quest);
            foreach (var quest in group)
                if (walk.Finish(quest) is { } problem)
                    problems.Add($"{group.Key}: {quest.StableKey} {problem}");
        }
        AssertNone(problems);
    }

    [Theory]
    [InlineData(12)]
    [InlineData(0)]
    public void One_character_can_finish_every_quest(int hour)
    {
        GameData.Time.Hour = hour;
        var walk = new QuestWalk(Guide, Rewards);
        var problems = new List<string>();
        // Some quests can no longer be finished after another one, so they go first.
        foreach (var quest in Quests.OrderBy(quest => !ClosesWithAnotherQuest(quest)))
            if (!walk.State.IsCompleted(quest) && walk.Finish(quest) is { } problem)
                problems.Add($"{quest.StableKey} {problem}");
        AssertNone(problems);
    }

    private static bool ClosesWithAnotherQuest(QuestEntry quest) =>
        quest.Completion?.Exists(ending =>
            ending.Condition is int condition
            && Guide
                .Conditions[condition]
                .Exists(group => group.Exists(atom => atom.Kind == GateAtomKind.QuestNotDone))
        ) == true;

    [Fact]
    public void A_walk_fails_at_an_ending_that_the_game_refuses()
    {
        // The giver hands over the lamp and finishes nothing while the player carries it.
        var quest = Guide.GetByStableKey("quest:shiver-torch")!;
        var walk = new QuestWalk(Guide, Rewards);
        walk.Game.Inventory["item:gen - shivering belt lamp"] = 1;
        walk.State.OnInventoryChanged();
        Assert.Contains("the game refuses this ending now", walk.Finish(quest));
    }

    [Theory]
    [InlineData("Azure")]
    [InlineData("Braxonian")]
    public void No_quest_leads_to_buying_a_container_for_luck(string scene)
    {
        var gambles = new HashSet<string>();
        foreach (var item in Guide.GateItems.Values)
        foreach (var source in item.Sources ?? [])
            if (ItemSourcePolicy.IsGamble(source))
                gambles.Add(source.SourceKey!);
        Assert.Equal(["item:gen - braxonian fossil"], gambles);
        AssertNone(
            Problems(Quests, (walk, quest) =>
                walk.PlanFrom(scene, quest) is { CanNavigate: true, Step.TargetKey: { } target }
                && gambles.Contains(target)
                    ? "leads to " + target
                    : null
            )
        );
    }

    [Fact]
    public void No_quest_leads_to_a_needless_kill_from_any_zone()
    {
        int plans = 0;
        var walk = new QuestWalk(Guide, Rewards);
        var problems = new SortedSet<string>();
        foreach (string scene in Guide.ZoneLookup.Keys)
        foreach (var quest in Quests)
        {
            if (walk.PlanFrom(scene, quest) is not { Step.TargetType: "item" } plan)
                continue;
            plans++;
            if (walk.NeedlessKill(plan) is { } problem)
                problems.Add($"{quest.StableKey} {problem}");
        }
        AssertNone([.. problems]);
        Assert.True(plans > 1000);
    }

    [Fact]
    public void A_walk_reports_a_quest_that_the_guide_cannot_finish()
    {
        var quest = new QuestEntry
        {
            StableKey = "quest:lost",
            DBName = "LOST",
            DisplayName = "Lost",
            Steps =
            [
                new()
                {
                    Order = 1,
                    Action = "collect",
                    Description = "Collect Nothing.",
                    TargetType = "item",
                    TargetKey = "item:nothing",
                    TargetName = "Nothing",
                    Quantity = 1,
                },
            ],
        };
        var problem = new QuestWalk(TestData.Build(quest), []).Finish(quest);
        Assert.Contains("No reachable source is known for Nothing.", problem);
    }
}
