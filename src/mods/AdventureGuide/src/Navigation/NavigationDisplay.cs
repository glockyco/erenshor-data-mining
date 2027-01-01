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
            if (
                Controls.LinkText(
                    Guidance.NeededFirstLabel,
                    guidance.NeededQuest.DisplayName,
                    "",
                    Theme.Warning
                )
            )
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

    private static Guidance _guidance = new();
    private static (
        ItemSource? Source,
        RequirementResolution? Requirements,
        string? Origin
    ) _explained;

    /// <summary>The words about the current target, formatted once and not on every frame.</summary>
    private static Guidance Explain(NavigationController nav)
    {
        var source = nav.SelectedItemSource;
        var origin = nav.OriginQuest;
        if (
            ReferenceEquals(_explained.Source, source)
            && ReferenceEquals(_explained.Requirements, nav.Requirements)
            && _explained.Origin == origin?.DBName
            // Changes with the player's standing, while the source stays the same.
            && _guidance.IsPeaceful == source is { IsPeaceful: true }
        )
            return _guidance;
        _explained = (source, nav.Requirements, origin?.DBName);
        return _guidance = nav.Explain(
            nav.Requirements,
            source,
            origin,
            nav.OriginStep,
            nav.NextActionLabel
        );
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
