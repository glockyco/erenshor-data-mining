using AdventureGuide.Data;
using AdventureGuide.Navigation;

namespace AdventureGuide.UI;

/// <summary>What an action is for, such as "to finish Octorunners". It continues the action's sentence.</summary>
internal sealed class Purpose
{
    public readonly string Lead;
    public readonly string Name;

    /// <summary>The quest to finish or start, whose name is a link, or null for an item or a place.</summary>
    public readonly QuestEntry? Quest;
    public readonly string Text;

    public Purpose(string lead, string name, QuestEntry? quest = null)
    {
        Lead = lead;
        Name = name;
        Quest = quest;
        Text = lead + name;
    }
}

/// <summary>
/// The words for a plan. The guide leads to most of what is missing by itself,
/// so they say what to do now and what that is for. What the guide can't lead
/// to is a task for the player. The tracker and the quest page show the same
/// words, whether the player follows the quest or not.
/// </summary>
internal sealed class Guidance
{
    /// <summary>
    /// What to do now, such as "Defeat A Young Wolf for Wolf Meat", or null when
    /// the quest's step already says it. Without a full stop before a purpose.
    /// </summary>
    public string? Action { get; private set; }

    /// <summary>What the action is for, or null when it is the quest's own step or says so itself.</summary>
    public Purpose? Purpose { get; private set; }

    /// <summary>The same for the quest page, where the step stands right above the action.</summary>
    public Purpose? PurposeBelowStep { get; private set; }

    /// <summary>What the player has to do alone before the guide can lead on.</summary>
    public string? Task { get; private set; }

    /// <summary>What else helps with the action.</summary>
    public string? Notice { get; private set; }
    public string? Zone { get; private set; }
    public string? Place { get; private set; }

    /// <summary>Whether the way leads to a character that leaves the player alone.</summary>
    public bool IsPeaceful { get; private set; }

    /// <summary>Whether something other than the step itself comes now.</summary>
    public bool IsDetour { get; private set; }
    private readonly List<Purpose> _purposes = new();
    private bool _isStepItem;
    private string? _count;
    private string _withCount = "";

    public static Guidance For(
        RequirementResolution? plan,
        ItemSource? source,
        QuestEntry? origin,
        QuestStep? originStep,
        GuideData data
    )
    {
        var guidance = new Guidance { IsPeaceful = source is { IsPeaceful: true } };
        if (plan == null)
            return guidance;
        var step = plan.Step;
        var requirement = NavigationResolutionPolicy.LastRequirement(plan);
        bool isOtherQuest = plan.Quest.DBName != origin?.DBName;
        string? part =
            source == null ? null : PartFrom(ItemSourcePolicy.SourcesFor(plan.Quest, step), source);
        guidance._isStepItem = part == null && step.TargetKey == originStep?.TargetKey;
        bool isOwnStep = guidance._isStepItem && !isOtherQuest;
        string? wanted =
            !isOtherQuest
            && !isOwnStep
            && step.TargetType == "item"
            && requirement != null
            && data.GateItems.TryGetValue(requirement.Ref, out var item)
                ? item.Name
                : null;

        bool mustWear =
            requirement is { Kind: GateAtomKind.ItemWorn }
            && plan.Manual?.ItemKey == requirement.Ref
            && plan.Manual?.Source == null;
        if (mustWear)
            guidance.Task = WithoutStop(plan.Message!) + " first.";
        else if (source == null && (plan.Manual != null || plan.IsRandom))
            guidance.Action = plan.Message;
        else if (!plan.CanNavigate)
            guidance.Task = plan.Message;
        else
            guidance.Notice = plan.Message;

        if (source != null)
        {
            string name = part ?? step.TargetName ?? step.Description;
            guidance.Action =
                step.Action == "acquire" ? SourceListText.Start(source)
                // The purpose names the item, so the action needn't.
                : name == wanted ? SourceListText.Obtain(source, name)
                : SourceListText.Goal(source, name);
            guidance.Zone = source.Zone ?? source.Scene;
            guidance.Place = SourceListText.Place(source);
        }
        else if (!isOwnStep)
            guidance.Action ??= step.Description;
        guidance.IsDetour =
            isOtherQuest || requirement != null || guidance.Task != null || plan.Manual != null;

        if (isOtherQuest)
            guidance._purposes.Add(
                new Purpose(
                    step.Action == "acquire" ? "to start " : "to finish ",
                    plan.Quest.DisplayName,
                    plan.Quest
                )
            );
        else if (!isOwnStep)
        {
            if (wanted != null)
                guidance._purposes.Add(new Purpose("to get ", wanted));
            if (originStep?.TargetName is string goal)
                guidance._purposes.Add(
                    new Purpose(originStep.TargetType == "item" ? "to get " : "to reach ", goal)
                );
        }
        if (guidance.Action is string action)
        {
            guidance.Purpose = guidance.PurposeOf(action);
            guidance.PurposeBelowStep = guidance.PurposeOf(action, originStep?.Description);
            if (guidance.Purpose != null)
                guidance.Action = WithoutStop(action);
        }
        return guidance;
    }

    /// <summary>The first purpose that neither the line nor the heading above it names already.</summary>
    public Purpose? PurposeOf(string line, string? heading = null)
    {
        foreach (var purpose in _purposes)
            if (!Names(line, purpose.Name) && !(heading != null && Names(heading, purpose.Name)))
                return purpose;
        return null;
    }

    private static bool Names(string line, string name) =>
        line.Contains(name, StringComparison.OrdinalIgnoreCase);

    /// <summary>The line as the start of a sentence that a purpose ends.</summary>
    public static string WithoutStop(string line) =>
        line.EndsWith(".", StringComparison.Ordinal) ? line.Substring(0, line.Length - 1) : line;

    /// <summary>The action with the progress, which belongs to it only if it gives the step's own item.</summary>
    public string WithCount(string? count)
    {
        if (!_isStepItem || count == null)
            return Action!;
        if (_count != count)
        {
            _count = count;
            _withCount = $"{Action} {count}";
        }
        return _withCount;
    }

    /// <summary>The ingredient that the source gives, or null if it gives the step's item itself.</summary>
    private static string? PartFrom(
        List<ItemSource>? sources,
        ItemSource selected,
        string? part = null
    )
    {
        if (sources == null)
            return null;
        foreach (var source in sources)
        {
            if (ReferenceEquals(source, selected))
                return part;
            string? inside = source.Type == "ingredient" ? source.Name : part;
            if (PartFrom(source.Children, selected, inside) is string found)
                return found;
        }
        return null;
    }
}
