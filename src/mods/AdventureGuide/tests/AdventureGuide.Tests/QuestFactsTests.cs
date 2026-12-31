using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>The shipping guide's starts, prerequisites and endings against live game state.</summary>
[Collection("Game state")]
public sealed class QuestFactsTests
{
    private const string Papers = "item:gen - deportation papers";
    private const string TraitorsKey = "item:key - traitor's hall key";
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);

    [Fact]
    public void A_giver_disappears_while_the_player_carries_the_item()
    {
        var game = new Snapshot();
        var state = State(game);
        var quest = Quest("quest:kio's papers");
        var start = Assert.Single(quest.Acquisition!);

        Assert.True(QuestStarts.ShowsGiver(quest, start, state));
        Assert.Equal(0, StepProgress.GetCurrentStepIndex(quest, state, Guide));

        game.Inventory[Papers] = 1;
        state.OnInventoryChanged();
        Assert.False(QuestStarts.ShowsGiver(quest, start, state));
        // The turn-in works without accepting the quest, so the guide leads there.
        int current = StepProgress.GetCurrentStepIndex(quest, state, Guide);
        Assert.Equal("turn_in", quest.Steps![current].Action);
        var atom = Assert.Single(state.Gates.Explain(start.Condition));
        Assert.Equal("You already have Kio's Leave Order", state.Gates.Describe(atom));

        game.Inventory.Clear();
        state.OnInventoryChanged();
        Assert.True(QuestStarts.ShowsGiver(quest, start, state));
    }

    [Fact]
    public void A_giver_offers_a_quest_whose_prerequisite_is_open()
    {
        var state = State(new Snapshot());
        var quest = Quest("quest:sivakayanrunesfuse");

        Assert.NotNull(PrerequisitePolicy.Blocking(quest.Prerequisites!, _ => false));
        Assert.True(QuestStarts.ShowsGiver(quest, Assert.Single(quest.Acquisition!), state));
    }

    [Fact]
    public void An_accepted_or_finished_quest_has_no_giver()
    {
        var quest = Quest("quest:kio's papers");
        var start = Assert.Single(quest.Acquisition!);
        var active = new Snapshot();
        active.Active.Add(quest.DBName);
        var finished = new Snapshot();
        finished.Completed.Add(quest.DBName);

        Assert.False(QuestStarts.ShowsGiver(quest, start, State(active)));
        Assert.False(QuestStarts.ShowsGiver(quest, start, State(finished)));
    }

    [Fact]
    public void A_giver_with_two_lines_leads_to_the_one_that_works()
    {
        var game = new Snapshot();
        var state = State(game);
        var quest = Quest("quest:sepulcher3");
        string? Keyword() =>
            quest.Steps![StepProgress.GetCurrentStepIndex(quest, state, Guide)].Keyword;

        Assert.Equal("Elwio", Keyword());
        game.Inventory[TraitorsKey] = 1;
        state.OnInventoryChanged();
        Assert.Equal("sadness", Keyword());
        Assert.Equal(
            ["sadness"],
            quest
                .Acquisition!.Where(start => QuestStarts.ShowsGiver(quest, start, state))
                .Select(start => start.Keyword)
        );
    }

    [Fact]
    public void A_quest_that_opens_the_way_to_an_item_is_named()
    {
        var quest = Quest("quest:mathersdemise3");
        string? Blocking() =>
            PrerequisitePolicy
                .Blocking(quest.Prerequisites!, key => key != "quest:jawsseen")
                ?.Label;
        Assert.Equal("Requires She Sees You", Blocking());
    }

    [Fact]
    public void Aragath_names_either_way_and_never_requires_one()
    {
        var prerequisites = Quest("quest:aragath").Prerequisites!;
        var done = new HashSet<string>();

        Assert.False(PrerequisitePolicy.AllMet(prerequisites, done.Contains));
        done.Add("quest:aragath2");
        Assert.True(PrerequisitePolicy.AllMet(prerequisites, done.Contains));
        Assert.Null(PrerequisitePolicy.Blocking(prerequisites, done.Contains));
        done.Clear();
        done.UnionWith(["quest:soulgemleah", "quest:soulgemposta", "quest:soulgemrevid"]);
        Assert.False(PrerequisitePolicy.AllMet(prerequisites, done.Contains));
        done.Add("quest:soulgemstalzo");
        Assert.True(PrerequisitePolicy.AllMet(prerequisites, done.Contains));
    }

    [Fact]
    public void The_list_joins_quests_that_are_needed_together()
    {
        var entries = Quest("quest:breadedislandfinmade").Prerequisites!;
        Assert.Equal("Claiming the Reliquary", PrerequisitePolicy.Label(entries[0], null));
        Assert.Equal(
            "and " + entries[1].QuestName,
            PrerequisitePolicy.Label(entries[1], entries[0])
        );
        Assert.Equal(entries[2].QuestName, PrerequisitePolicy.Label(entries[2], entries[1]));
    }

    [Theory]
    [InlineData(12, 4)]
    [InlineData(0, 3)]
    public void Saved_navigation_resumes_at_the_current_step_after_a_guide_update(
        int savedGuide,
        int expected
    ) =>
        Assert.Equal(
            expected,
            NavigationPolicy.SavedStepOrder(4, savedGuide, 12, new QuestStep { Order = 3 })
        );

    [Fact]
    public void An_accepted_quest_without_an_ending_has_no_current_step()
    {
        var game = new Snapshot();
        var quest = Quest("quest:goodsoil");

        Assert.NotNull(StepProgress.GetCurrentStep(quest, State(game), Guide));
        game.Active.Add(quest.DBName);
        Assert.Null(StepProgress.GetCurrentStep(quest, State(game), Guide));
    }

    [Fact]
    public void Blocking_names_the_alternative_with_the_fewest_quests_left()
    {
        Prerequisite Entry(string name, int? alternative = null) =>
            new()
            {
                QuestKey = name,
                QuestName = name,
                Alternative = alternative,
            };
        Prerequisite[] prerequisites =
        [
            Entry("Hall"),
            Entry("Rune A", 1),
            Entry("Rune B", 2),
            Entry("Ring", 2),
        ];
        var done = new HashSet<string>();

        Assert.Equal(
            "Requires Hall",
            PrerequisitePolicy.Blocking(prerequisites, done.Contains)?.Label
        );
        prerequisites = [Entry("A", 1), Entry("B", 1), Entry("C", 2)];
        Assert.Equal(
            ("Requires C", "C"),
            PrerequisitePolicy.Blocking(prerequisites, done.Contains)
        );
        prerequisites = [Entry("A", 1), Entry("B", 1), Entry("C", 2), Entry("D", 2)];
        Assert.Equal(
            "Requires A and B or C and D",
            PrerequisitePolicy.Blocking(prerequisites, done.Contains)?.Label
        );
        prerequisites = [Entry("Hall"), Entry("Rune A", 1), Entry("Rune B", 2), Entry("Ring", 2)];
        done.UnionWith(["Hall", "Rune B"]);
        Assert.Equal(
            "Requires Rune A or Ring",
            PrerequisitePolicy.Blocking(prerequisites, done.Contains)?.Label
        );
        done.Add("Ring");
        Assert.Null(PrerequisitePolicy.Blocking(prerequisites, done.Contains));
    }

    [Fact]
    public void A_closed_talk_gives_way_to_the_other_ending()
    {
        var game = new Snapshot();
        var quest = Quest("quest:a way to erenshor");
        game.Active.Add(quest.DBName);
        var state = State(game);
        string Current() =>
            quest.Steps![StepProgress.GetCurrentStepIndex(quest, state, Guide)].Action;

        var talk = quest.Steps!.Single(step => step.Action == "talk");
        Assert.False(QuestStarts.IsEndingClosed(quest, talk, state.Gates));
        game.Inventory["item:gen - beta test note"] = 1;
        state.OnInventoryChanged();
        Assert.True(QuestStarts.IsEndingClosed(quest, talk, state.Gates));
        Assert.Equal("travel", Current());
    }

    [Fact]
    public void Quests_without_an_ending_are_marked()
    {
        Assert.True(Quest("quest:inteltokilkay3").CannotComplete);
        Assert.False(Quest("quest:inteltokilkay").CannotComplete);
    }

    private static QuestEntry Quest(string key) => Guide.GetByStableKey(key)!;

    private static QuestStateTracker State(Snapshot game)
    {
        var state = new QuestStateTracker(Guide, game);
        state.SyncFromGameData();
        return state;
    }

    private sealed class Snapshot : IQuestGameState
    {
        public HashSet<string> Active { get; } = [];
        public HashSet<string> Completed { get; } = [];
        public Dictionary<string, int> Inventory { get; } = [];

        public void CopyActiveQuestsTo(HashSet<string> destination) =>
            destination.UnionWith(Active);

        public void CopyCompletedQuestsTo(HashSet<string> destination) =>
            destination.UnionWith(Completed);

        public void CopyInventoryCountsTo(Dictionary<string, int> destination)
        {
            foreach (var pair in Inventory)
                destination.Add(pair.Key, pair.Value);
        }

        public bool ReadAccountState(string key) => false;

        public string? ReadCharacterZoneState(string key) => null;

        public UnityEngine.Vector3? ReadCharacterPositionState(string key) => null;

        public int PlayerLevel => 1;
    }
}
