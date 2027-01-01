using AdventureGuide.Data;
using AdventureGuide.UI;
using ImGuiNET;

namespace AdventureGuide.Navigation;

/// <summary>Navigation guidance shared by the quest panel and tracker.</summary>
internal static class NavigationDisplay
{
    internal const float GroundOffset = 0.50f;

    internal static bool IsOrigin(NavigationController nav, QuestEntry quest, QuestStep step) =>
        nav.IsNavigating(quest.DBName, step.Order)
        && nav.OriginQuest?.DBName == quest.DBName
        && nav.OriginStep?.Order == step.Order;

    internal static bool HasGuidance(NavigationController nav) =>
        nav.SelectedItemSource != null
        || nav.RouteInstruction != null
        || (
            nav.Requirements is RequirementResolution requirements
            && (
                requirements.Chain.Count > 1
                || requirements.Advisories.Count > 0
                || !string.IsNullOrEmpty(requirements.Message)
            )
        );

    /// <summary>
    /// What the followed quest shows in the tracker. Mostly that is one line
    /// with the action. When something is locked, one more line names what the
    /// player needs first, however long the way there is. The quest's page has
    /// the rest.
    /// </summary>
    internal static void DrawNextAction(
        NavigationController nav,
        string currentScene,
        string step,
        string? count,
        bool isElsewhere
    )
    {
        var guidance = Explain(nav);
        string? message = nav.Requirements?.Message;
        if (guidance.Action != null)
            Controls.Text(guidance.WithCount(count), Theme.TextPrimary);
        else
            Controls.Text(
                nav.Target == null ? step : nav.NextActionLabel ?? step,
                Theme.TextPrimary
            );
        if (isElsewhere && nav.Target != null && guidance.Zone != null)
            Controls.Text(guidance.Zone, Theme.TextSecondary);
        if (guidance.IsPeaceful)
            Controls.Text(SourceListText.NotHostile, Theme.TextSecondary);
        if (guidance.NeededFirst != null)
            Controls.Text(guidance.NeededFirst, Theme.Warning);
        DrawConditions(nav, message);
        DrawEncounterChoices(nav, currentScene);
    }

    /// <summary>
    /// The same on the quest's page, where the quest that the player needs first
    /// is a link. Returns that quest when the player clicked it.
    /// </summary>
    internal static QuestEntry? DrawRequirements(NavigationController nav, string currentScene)
    {
        var guidance = Explain(nav);
        QuestEntry? clicked = null;
        if (guidance.NeededQuest != null)
        {
            if (Controls.LinkText(NeededFirst, guidance.NeededQuest.DisplayName, "", Theme.Warning))
                clicked = guidance.NeededQuest;
        }
        else if (guidance.NeededFirst != null)
            Controls.Text(guidance.NeededFirst, Theme.Warning);
        if ((guidance.Action ?? nav.NextActionLabel) is string action && guidance.ShowsAction)
            Controls.Text(action, Theme.TextPrimary);
        if (guidance.Place != null)
            Controls.Text(guidance.Place, Theme.TextSecondary);
        if (guidance.IsPeaceful)
            Controls.Text(SourceListText.NotHostile, Theme.TextSecondary);
        DrawConditions(nav, nav.Requirements?.Message);
        DrawEncounterChoices(nav, currentScene);
        return clicked;
    }

    /// <summary>What can stand between the player and the action, each of it rare.</summary>
    private static void DrawConditions(NavigationController nav, string? message)
    {
        if (nav.SelectedSourceTiming is string timing)
            Controls.Text(timing, Theme.Warning);
        if (nav.RouteInstruction is string route)
            Controls.Text(route, Theme.TextPrimary);
        if (!string.IsNullOrEmpty(message))
            Controls.Text(message!, Theme.TextPrimary);
        else if (
            nav.SelectedItemSource is { Type: "drop" } source
            && nav.Requirements?.Activation == null
            && SourceListText.Preparation(source) is string preparation
        )
            Controls.Text(preparation, Theme.TextPrimary);
    }

    private const string NeededFirst = "Needed first: ";
    private static Guidance _guidance = new();

    /// <summary>The lines about one target, formatted once and not on every frame.</summary>
    private sealed class Guidance
    {
        public ItemSource? Source;
        public RequirementResolution? Requirements;
        public string? Origin;

        /// <summary>Changes with the player's standing, while the source stays the same.</summary>
        public bool IsPeaceful;
        public string? Action;
        public string? NeededFirst;
        public QuestEntry? NeededQuest;
        public string? Zone;
        public string? Place;

        /// <summary>Whether the action says more than the step's own text.</summary>
        public bool ShowsAction;
        public bool IsStepItem;
        private string? _count;
        private string _withCount = "";

        /// <summary>Progress belongs to the action only if it gives the step's own item.</summary>
        public string WithCount(string? count)
        {
            if (!IsStepItem || count == null)
                return Action!;
            if (_count != count)
            {
                _count = count;
                _withCount = $"{Action} {count}";
            }
            return _withCount;
        }
    }

    private static Guidance Explain(NavigationController nav)
    {
        var requirements = nav.Requirements;
        var source = nav.SelectedItemSource;
        string? origin = nav.OriginQuest?.DBName;
        bool isPeaceful = source is { IsPeaceful: true };
        if (
            ReferenceEquals(_guidance.Source, source)
            && ReferenceEquals(_guidance.Requirements, requirements)
            && _guidance.Origin == origin
            && _guidance.IsPeaceful == isPeaceful
        )
            return _guidance;

        var guidance = new Guidance
        {
            Source = source,
            Requirements = requirements,
            Origin = origin,
            IsPeaceful = isPeaceful,
        };
        _guidance = guidance;
        if (requirements == null)
            return guidance;

        string? blocker = nav.ImmediateRequirement;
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
            guidance.IsStepItem =
                part == null && requirements.Step.TargetKey == nav.OriginStep?.TargetKey;
        }
        guidance.ShowsAction = source != null || blocker != null;
        if (blocker == null || blocker == nav.NextActionLabel)
            return guidance;
        // The quest that opens the way is easier to follow than what blocks it.
        if (requirements.Quest.DBName != origin && requirements.Quest.HasSteps)
        {
            guidance.NeededQuest = requirements.Quest;
            guidance.NeededFirst = NeededFirst + requirements.Quest.DisplayName;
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

    /// <summary>Say every blocker in the same words: "Needed first: Reliquary Key".</summary>
    internal static string AsNeededFirst(string blocker)
    {
        foreach (string start in new[] { "Needs ", "Requires " })
            if (blocker.StartsWith(start, StringComparison.Ordinal))
                return NeededFirst + blocker.Substring(start.Length);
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

    private static void DrawEncounterChoices(NavigationController nav, string currentScene)
    {
        var requirements = nav.Requirements;
        ImGui.PushID("navigation-requirements");
        for (int i = 0; requirements != null && i < requirements.Chain.Count; i++)
        {
            var link = requirements.Chain[i];
            if (link.Atom is { Kind: GateAtomKind.SpokenWord })
            {
                Theme.TextWrapped(link.Label);
                continue;
            }
            if (link.Atom is not { Kind: GateAtomKind.EncounterWon } atom)
                continue;
            ImGui.PushID(i);
            bool selected = nav.RequirementCharacterKey == atom.Ref;
            if (Controls.NavButton("##nav", selected, true, "Show the way to this fight"))
                nav.NavigateToRequirementCharacter(atom.Ref, link.Label, currentScene);
            ImGui.PopID();
            ImGui.SameLine();
            Theme.TextWrapped(link.Label);
        }
        ImGui.PopID();
    }
}
