using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>Which step of the shipping guide's quests comes next.</summary>
[Collection("Game state")]
public sealed class QuestProgressTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private readonly GameSnapshot _game = new();

    private static QuestEntry Quest(string key) => Guide.GetByStableKey(key)!;

    private QuestStateTracker State()
    {
        var state = new QuestStateTracker(Guide, _game);
        state.SyncFromGameData();
        return state;
    }

    private static int Current(QuestEntry quest, QuestStateTracker state) =>
        StepProgress.GetCurrentStepIndex(quest, state, Guide);

    [Fact]
    public void Every_completed_repeatable_quest_leads_through_its_hand_in_again()
    {
        var repeatable = Guide
            .All.Where(quest => quest is { Flags.Repeatable: true, HasSteps: true })
            .Where(quest => !quest.CannotComplete)
            .ToList();
        Assert.True(repeatable.Count > 30);
        foreach (var quest in repeatable)
            _game.Completed.Add(quest.DBName);
        var state = State();

        foreach (var quest in repeatable)
        {
            Assert.Equal(QuestRuntimeStatus.Completed, state.GetStatus(quest));
            var step = StepProgress.GetCurrentStep(quest, state, Guide);
            Assert.NotNull(step);
            // The game never puts it into the journal again, so accepting isn't a step.
            Assert.False(
                quest.Steps![0] == step && StepProgress.IsAcquisitionStep(quest, step),
                quest.StableKey
            );
        }
    }

    [Fact]
    public void A_completed_repeatable_quest_supplies_its_reward_again()
    {
        var quest = Quest("quest:bearmeat");
        var reward = new ItemSource { Type = "quest_reward", QuestKey = quest.StableKey };
        _game.Completed.Add(quest.DBName);
        Assert.Same(reward, ItemSourcePolicy.FirstRewardWay([reward], State(), Guide));

        var once = Quest("quest:kio's papers");
        reward.QuestKey = once.StableKey;
        Assert.Same(reward, ItemSourcePolicy.FirstRewardWay([reward], State(), Guide));
        _game.Completed.Add(once.DBName);
        Assert.Null(ItemSourcePolicy.FirstRewardWay([reward], State(), Guide));
    }

    [Theory]
    [InlineData(1, 2, false)]
    [InlineData(1, 5, false)]
    [InlineData(3, 0, true)]
    [InlineData(null, 0, true)]
    public void A_reward_leads_only_before_worse_direct_ways(int? tier, int depth, bool leads)
    {
        var direct = new ItemSource
        {
            Type = "vendor",
            Rank = tier == null ? null : new SourceRank { Tier = tier.Value, Depth = depth },
        };
        var reward = new ItemSource
        {
            Type = "quest_reward",
            QuestKey = "quest:kio's papers",
            Rank = new SourceRank { Tier = 1, Depth = 5 },
        };
        var found = ItemSourcePolicy.FirstRewardWay([direct, reward], State(), Guide);
        Assert.Same(leads ? reward : null, found);
    }

    [Theory]
    [InlineData(21.0, true)]
    [InlineData(24.9, true)]
    [InlineData(25.0, false)]
    [InlineData(null, false)]
    public void A_reward_leads_before_a_way_that_rarely_gives_the_item(double? chance, bool leads)
    {
        var fossil = new ItemSource
        {
            Type = "item_use",
            Chance = chance,
            Rank = new SourceRank { Tier = 1, Depth = 8 },
        };
        var reward = new ItemSource
        {
            Type = "quest_reward",
            QuestKey = "quest:kio's papers",
            Rank = new SourceRank { Tier = 3, Depth = 6 },
        };
        var found = ItemSourcePolicy.FirstRewardWay([fossil, reward], State(), Guide);
        Assert.Same(leads ? reward : null, found);
    }

    [Fact]
    public void Killing_a_friendly_character_is_the_last_way()
    {
        var friendly = new ItemSource
        {
            Type = "drop",
            StandingLoss = ["The Azure Guard"],
            Rank = new SourceRank { Tier = 1, Depth = 1 },
        };
        var reward = new ItemSource
        {
            Type = "quest_reward",
            QuestKey = "quest:kio's papers",
            Rank = new SourceRank { Tier = 3, Depth = 9 },
        };
        Assert.Same(reward, ItemSourcePolicy.FirstRewardWay([friendly, reward], State(), Guide));
    }

    [Theory]
    [InlineData("Braxon Elden")]
    [InlineData("Larviso Poltir")]
    public void A_quest_with_several_hand_ins_leads_to_the_nearest(string nearest)
    {
        var quest = Quest("quest:eldrichcrystalinfo");
        _game.Active.Add(quest.DBName);
        foreach (var item in quest.RequiredItems!)
            _game.Inventory[item.ItemStableKey] = item.Quantity;
        var state = State();
        var step = quest.Steps!.Single(step => step.TargetName == nearest);
        var scene = Guide.CharacterSpawns[step.TargetKey!][0].Scene;
        state.RouteCost = to => to == scene ? 1 : 4;

        Assert.Equal(nearest, quest.Steps![Current(quest, state)].TargetName);
    }

    [Fact]
    public void Worn_items_count_as_the_game_counts_them()
    {
        var quest = Quest("quest:tempeststone2");
        _game.Active.Add(quest.DBName);
        string ring = Assert.Single(quest.RequiredItems!).ItemStableKey;
        var state = State();
        Assert.Equal("collect", quest.Steps![Current(quest, state)].Action);

        _game.Equipped[ring] = 1;
        state.OnInventoryChanged();
        Assert.Equal("turn_in", quest.Steps[Current(quest, state)].Action);
        Assert.True(state.IsWorn(ring));

        // The game doesn't look into the aura, charm and cosmetic slots.
        _game.Equipped.Clear();
        _game.OtherWorn.Add(ring);
        state.OnInventoryChanged();
        Assert.Equal("collect", quest.Steps[Current(quest, state)].Action);
        Assert.True(state.IsWorn(ring));
    }

    [Fact]
    public void A_quest_in_both_lists_is_completed()
    {
        var quest = Quest("quest:bearmeat");
        _game.Active.Add(quest.DBName);
        _game.Completed.Add(quest.DBName);
        Assert.True(State().IsCompleted(quest));
    }

    [Fact]
    public void A_quest_that_a_script_completes_is_noticed()
    {
        var quest = Quest("quest:kio's papers");
        _game.Active.Add(quest.DBName);
        var state = State();
        int raised = 0;
        state.QuestListsChanged += () => raised++;
        state.Update();
        Assert.Equal(0, raised);

        _game.Completed.Add(quest.DBName);
        state.Update();
        Assert.Equal(1, raised);
        Assert.True(state.IsCompleted(quest));
        state.Update();
        Assert.Equal(1, raised);
    }

    private static readonly string Chain = "quest:mathersdemise2";

    private int Select(QuestEntry quest, int selected, ref bool pinned, QuestStateTracker state) =>
        NavigationResolutionPolicy.SelectOriginStepOrder(quest, selected, ref pinned, state, Guide);

    [Fact]
    public void A_picked_step_gives_way_to_the_current_one_once_it_is_done()
    {
        var quest = Quest(Chain);
        var state = State();
        var picked = quest.Steps![2];
        bool pinned = true;
        Assert.Equal(picked.Order, Select(quest, picked.Order, ref pinned, state));
        Assert.True(pinned);

        _game.Inventory[picked.TargetKey!] = picked.Quantity!.Value;
        state.OnInventoryChanged();
        // Finished before the first passage, which is still missing.
        Assert.Equal(quest.Steps[0].Order, Select(quest, picked.Order, ref pinned, state));
        Assert.False(pinned);
    }

    [Fact]
    public void Navigation_follows_the_current_step_back_when_an_item_is_lost()
    {
        var quest = Quest(Chain);
        var state = State();
        bool pinned = false;
        foreach (var item in quest.RequiredItems!)
            _game.Inventory[item.ItemStableKey] = item.Quantity;
        state.OnInventoryChanged();
        int order = Select(quest, quest.Steps![0].Order, ref pinned, state);
        Assert.Equal("turn_in", quest.Steps.Single(step => step.Order == order).Action);

        _game.Inventory.Remove(quest.Steps[1].TargetKey!);
        state.OnInventoryChanged();
        Assert.Equal(quest.Steps[1].Order, Select(quest, order, ref pinned, state));
    }

    [Fact]
    public void A_picked_hand_in_stays_picked_beside_a_nearer_one()
    {
        var quest = Quest("quest:eldrichcrystalinfo");
        foreach (var item in quest.RequiredItems!)
            _game.Inventory[item.ItemStableKey] = item.Quantity;
        var state = State();
        int current = Current(quest, state);
        foreach (var step in quest.Steps!.Where(step => step.OrGroup != null))
        {
            bool pinned = step != quest.Steps[current];
            Assert.Equal(step.Order, Select(quest, step.Order, ref pinned, state));
        }
    }

    [Fact]
    public void Another_class_skips_a_greeting_that_does_nothing_for_it()
    {
        var talk = new QuestStep
        {
            Order = 1,
            Action = "talk",
            Description = "Talk to Giver.",
            TargetType = "character",
            TargetName = "Giver",
            TargetKey = "character:giver",
            Classes = ["Druid"],
        };
        var collect = new QuestStep
        {
            Order = 2,
            Action = "collect",
            Description = "Collect Dust.",
            TargetType = "item",
            TargetName = "Dust",
            TargetKey = "item:dust",
            Quantity = 1,
        };
        var quest = new QuestEntry
        {
            StableKey = "quest:greeting",
            DBName = "GREETING",
            DisplayName = "Greeting",
            Steps = [talk, collect],
            Acquisition = [new() { Method = "dialog", SourceName = "Giver" }],
        };
        var data = TestData.Build(quest);
        var state = new QuestStateTracker(data, _game);

        Assert.Same(talk, StepProgress.GetCurrentStep(quest, state, data));
        _game.PlayerClass = "Druid";
        Assert.Same(talk, StepProgress.GetCurrentStep(quest, state, data));
        _game.PlayerClass = "Paladin";
        Assert.Same(collect, StepProgress.GetCurrentStep(quest, state, data));
    }

    [Fact]
    public void The_item_set_that_gives_the_needed_reward_leads()
    {
        var wrapper = TestData.NativeRequirements(("item:a", "Good", [1]), ("item:b", "Bad", [1]));
        var data = GuideData.FromWrapper(wrapper);
        var quest = data.All[0];
        var state = new QuestStateTracker(data, _game);

        Assert.Equal("item:a", StepProgress.GetCurrentStep(quest, state, data)!.TargetKey);
        Assert.Equal("item:b", StepProgress.GetCurrentStep(quest, state, data, "Bad")!.TargetKey);
        // Items for the wrong set don't finish the wanted one.
        _game.Inventory["item:a"] = 1;
        state.OnInventoryChanged();
        Assert.Equal("item:b", StepProgress.GetCurrentStep(quest, state, data, "Bad")!.TargetKey);
        Assert.Equal("turn_in", StepProgress.GetCurrentStep(quest, state, data)!.Action);
    }

    [Fact]
    public void Saved_step_numbers_survive_only_while_the_quests_steps_stay_the_same()
    {
        QuestEntry Build(params string[] targets) =>
            new()
            {
                Steps =
                [
                    .. targets.Select(
                        (target, i) =>
                            new QuestStep
                            {
                                Order = i + 1,
                                Action = "collect",
                                TargetKey = target,
                            }
                    ),
                ],
            };
        int saved = StepProgress.Fingerprint(Build("item:a", "item:b"));

        Assert.Equal(saved, StepProgress.Fingerprint(Build("item:a", "item:b")));
        Assert.NotEqual(saved, StepProgress.Fingerprint(Build("item:new", "item:a", "item:b")));
        Assert.NotEqual(saved, StepProgress.Fingerprint(Build("item:b", "item:a")));
        // Another game session must compute the same number.
        Assert.Equal(415047110, saved);
    }

    [Theory]
    [InlineData("item:gen - malaroth feed", "Malaroth Food")]
    [InlineData("item:gen - malaroth feed bad", "Malaroth Food Bad")]
    public void A_needed_feed_leads_to_the_recipe_that_makes_it(string feed, string recipe)
    {
        var step = new QuestStep
        {
            Action = "obtain",
            TargetType = "item",
            TargetKey = feed,
            Sources = Guide.GateItems[feed].Sources!.FindAll(way => way.Type == "quest_reward"),
        };
        var (next, quest) = StepProgress.ResolveActiveStep(
            step,
            Quest("quest:bearmeat"),
            State(),
            Guide
        );
        Assert.Equal("quest:malarothfeedmade", quest.StableKey);
        Assert.Equal(recipe, next.RequirementVariant);
        Assert.Equal(Guide.GateItems[feed].Name, next.Makes!.ItemName);
    }
}
