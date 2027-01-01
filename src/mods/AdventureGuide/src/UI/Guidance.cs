using AdventureGuide.Data;
using AdventureGuide.Navigation;

namespace AdventureGuide.UI;

/// <summary>
/// The words for a plan: what to do now, and what is needed first. The tracker
/// and the quest page show the same words, whether the player follows the quest
/// or not.
/// </summary>
internal sealed class Guidance
{
    internal const string NeededFirstLabel = "Needed first: ";

    /// <summary>The whole action, such as "Defeat A Young Wolf for Wolf Meat", or null without a source.</summary>
    public string? Action { get; private set; }
    public string? NeededFirst { get; private set; }

    /// <summary>The quest that <see cref="NeededFirst"/> names, when it is one.</summary>
    public QuestEntry? NeededQuest { get; private set; }
    public string? Zone { get; private set; }
    public string? Place { get; private set; }

    /// <summary>Whether the way leads to a character that leaves the player alone.</summary>
    public bool IsPeaceful { get; private set; }

    /// <summary>Whether the action says more than the step's own text.</summary>
    public bool ShowsAction { get; private set; }
    private bool _isStepItem;
    private string? _count;
    private string _withCount = "";

    public static Guidance For(
        RequirementResolution? requirements,
        ItemSource? source,
        QuestEntry? origin,
        QuestStep? originStep,
        string? nextAction,
        GuideData data
    )
    {
        var guidance = new Guidance { IsPeaceful = source is { IsPeaceful: true } };
        if (requirements == null)
            return guidance;
        string? blocker = NavigationResolutionPolicy.ImmediateRequirement(requirements, data);
        if (source != null)
        {
            string? part = PartFrom(
                ItemSourcePolicy.SourcesFor(requirements.Quest, requirements.Step),
                source
            );
            string item = part ?? requirements.Step.TargetName ?? requirements.Step.Description;
            guidance.Action = SourceListText.Goal(source, item);
            guidance.Zone = source.Zone ?? source.Scene;
            guidance.Place = SourceListText.Place(source);
            guidance._isStepItem =
                part == null && requirements.Step.TargetKey == originStep?.TargetKey;
        }
        guidance.ShowsAction = source != null || blocker != null;
        if (blocker == null || blocker == nextAction)
            return guidance;
        // The quest that opens the way is easier to follow than what blocks it.
        if (requirements.Quest.DBName != origin?.DBName && requirements.Quest.HasSteps)
        {
            guidance.NeededQuest = requirements.Quest;
            guidance.NeededFirst = NeededFirstLabel + requirements.Quest.DisplayName;
        }
        else
        {
            guidance.NeededFirst = AsNeededFirst(blocker);
            // The line below already names the item, so the action needn't.
            if (source != null && blocker == $"Needs {requirements.Step.TargetName}")
                guidance.Action = SourceListText.Name(source);
        }
        return guidance;
    }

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

    /// <summary>Say every blocker in the same words: "Needed first: Reliquary Key".</summary>
    private static string AsNeededFirst(string blocker)
    {
        foreach (string start in new[] { "Needs ", "Requires " })
            if (blocker.StartsWith(start, StringComparison.Ordinal))
                return NeededFirstLabel + blocker.Substring(start.Length);
        return blocker;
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
