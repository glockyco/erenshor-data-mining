using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

/// <summary>
/// What the player reads at each move through the real quests. A player must see
/// at once whether the guide leads to what is missing or leaves it to them.
/// </summary>
[Collection("Game state")]
public sealed class GuidanceTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly Dictionary<ItemSource, string> Rewards = QuestWalk.RewardItems(Guide);

    /// <summary>Walk through the quest and read the words before each move.</summary>
    private static void Read(QuestEntry quest, Action<StepPlan, QuestStep, Guidance> read)
    {
        var walk = new QuestWalk(Guide, Rewards);
        var planner = walk.Planner();
        walk.BeforeMove = () =>
        {
            if (StepProgress.GetCurrentStep(quest, walk.State, Guide) is not { } step)
                return;
            planner.RebuildRoutes();
            var plan = planner.Plan(quest, step);
            read(plan, step, Guidance.For(plan.Requirements, plan.Source, quest, step, Guide));
        };
        walk.Finish(quest);
    }

    private static List<string> Lines(string dbName)
    {
        var lines = new List<string>();
        Read(Guide.GetByDBName(dbName)!, (_, _, words) =>
            lines.Add(
                string.Join(
                    " / ",
                    new[] { words.Action, words.Purpose?.Text, words.Task }.OfType<string>()
                )
            )
        );
        return lines;
    }

    [Fact]
    public void A_purpose_is_named_only_where_the_action_serves_it()
    {
        int quests = 0;
        int items = 0;
        var problems = new HashSet<string>();
        foreach (var quest in Guide.All)
        {
            if (!quest.HasSteps || quest.CannotComplete)
                continue;
            Read(quest, (plan, step, words) =>
            {
                string line = $"{quest.DBName}: {words.Action} / {words.Purpose?.Text}";
                bool isOther = plan.Requirements.Quest != quest;
                if (words.Purpose is not { } purpose)
                {
                    if (isOther && !words.Action!.Contains(plan.Requirements.Quest.DisplayName))
                        problems.Add($"{line} hides {plan.Requirements.Quest.DisplayName}");
                    return;
                }
                if (words.Action!.EndsWith('.'))
                    problems.Add($"{line} breaks the sentence");
                if (words.Action.Contains(purpose.Name))
                    problems.Add($"{line} says it twice");
                if (isOther)
                {
                    quests++;
                    if (purpose.Quest != plan.Requirements.Quest)
                        problems.Add($"{line} belongs to {plan.Requirements.Quest.DBName}");
                    return;
                }
                items++;
                // The step that waits for the action, or an item that the place gives.
                if (
                    purpose.Quest != null
                    || purpose.Name != step.TargetName
                        && !Gives(plan.Requirements, plan.Source, purpose.Name)
                )
                    problems.Add($"{line} doesn't come from there");
            });
        }
        Assert.True(problems.Count == 0, string.Join("\n", problems));
        Assert.True(quests > 1000 && items > 100, $"{quests} quests, {items} items");
    }

    /// <summary>Whether the item comes from the source, or is made with what it gives.</summary>
    private static bool Gives(RequirementResolution plan, ItemSource? source, string itemName)
    {
        var sources = Guide.GateItems.Values.First(item => item.Name == itemName).Sources;
        return source != null && Lists(sources, source)
            // What is in the bags already, such as the materials for a key.
            || plan.Manual?.Source is { } manual && Lists(sources, manual);

        static bool Lists(List<ItemSource>? ways, ItemSource wanted) =>
            ways?.Exists(way => way == wanted || Lists(way.Children, wanted)) == true;
    }

    [Fact]
    public void A_task_is_given_exactly_where_the_guide_cannot_lead()
    {
        var tasks = new HashSet<string>();
        var problems = new HashSet<string>();
        foreach (var quest in Guide.All)
        {
            if (!quest.HasSteps || quest.CannotComplete)
                continue;
            Read(quest, (plan, _, words) =>
            {
                bool isAction =
                    plan.Requirements.Manual is { } manual
                    && words.Action?.StartsWith(Guidance.WithoutStop(manual.Text)) == true;
                if (words.Task == null != (plan.Requirements.CanNavigate || isAction))
                    problems.Add($"{quest.DBName}: {words.Action} / {words.Task}");
                if (words.Task != null)
                    tasks.Add(words.Task);
            });
        }
        Assert.True(problems.Count == 0, string.Join("\n", problems));
        Assert.Contains("Wear the Pupil's Pin first.", tasks);
        Assert.Contains(tasks, task => task.StartsWith("You need to leave this zone first"));
    }

    [Theory]
    // The place gives the key itself.
    [InlineData("VithTokenMOB2", "Say \"enter\" to Reliquary Guard / to get Reliquary Key")]
    // The action names the item, so the line below says what the item is for.
    [InlineData("BELLWAIN", "Find Bellwain Study Key / to get Rainbow Flint")]
    [InlineData(
        "Alice Hewer's Necklace",
        "Defeat Spark Hatchling for Luminstone / to finish The Angler's Ring"
    )]
    // The quest starts in a zone that isn't among its steps.
    [InlineData("SHIVER-TORCH", "Travel to Shivering Step / to start Meet Shivering Step")]
    [InlineData("TheLossStone", "Wear the Pupil's Pin first.")]
    // The quest's own step needs no purpose.
    [InlineData("A Hermit's Request", "Defeat A Highwayman Raider for Ornate Toolbox")]
    public void An_action_and_its_purpose_read_as_one_sentence(string quest, string line) =>
        Assert.Contains(line, Lines(quest));
}
