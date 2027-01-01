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
    /// What the followed quest shows in the tracker: what to do now, what that is
    /// for, and what the player has to do alone first. The quest's page has the
    /// rest. Returns the quest in it when the player clicked its name.
    /// </summary>
    internal static QuestEntry? DrawNextAction(
        NavigationController nav,
        string currentScene,
        string step,
        string? count,
        bool isElsewhere
    )
    {
        var guidance = Explain(nav);
        var clicked = DrawWords(
            guidance.Action == null ? step : guidance.WithCount(count),
            guidance.Purpose,
            isElsewhere && nav.Target != null ? guidance.Zone : null,
            guidance.IsPeaceful,
            guidance.Task
        );
        DrawConditions(nav, guidance.Notice);
        DrawEncounterChoices(nav, currentScene);
        return clicked;
    }

    /// <summary>The same on the quest's page, below the step.</summary>
    internal static QuestEntry? DrawBelowStep(NavigationController nav, string currentScene)
    {
        var clicked = DrawBelowStep(Explain(nav));
        DrawConditions(nav, Explain(nav).Notice);
        DrawEncounterChoices(nav, currentScene);
        return clicked;
    }

    private static QuestEntry? DrawBelowStep(Guidance guidance) =>
        DrawWords(
            guidance.Action,
            guidance.PurposeBelowStep,
            guidance.Place,
            guidance.IsPeaceful,
            guidance.Task
        );

    /// <summary>The same for a step that the player doesn't follow.</summary>
    internal static QuestEntry? DrawPlanned(Guidance guidance)
    {
        var clicked = DrawBelowStep(guidance);
        if (guidance.Notice != null)
            Controls.Text(guidance.Notice, Theme.TextPrimary);
        return clicked;
    }

    internal static QuestEntry? DrawWords(
        string? action,
        Purpose? purpose,
        string? place,
        bool isPeaceful,
        string? task
    )
    {
        QuestEntry? clicked = null;
        if (action != null)
            Controls.Text(action, Theme.TextPrimary);
        if (purpose is { Quest: null })
            Controls.Text(purpose.Text, Theme.TextSecondary);
        else if (
            purpose != null
            && Controls.LinkText(purpose.Lead, purpose.Name, "", Theme.TextSecondary)
        )
            clicked = purpose.Quest;
        if (place != null)
            Controls.Text(place, Theme.TextSecondary);
        if (isPeaceful)
            Controls.Text(SourceListText.NotHostile, Theme.TextSecondary);
        if (task != null)
            Controls.Text(task, Theme.Warning);
        return clicked;
    }

    /// <summary>What can stand between the player and the action, each of it rare.</summary>
    private static void DrawConditions(NavigationController nav, string? notice)
    {
        if (nav.SelectedSourceTiming is string timing)
            Controls.Text(timing, Theme.Warning);
        if (nav.RouteInstruction is string route)
            Controls.Text(route, Theme.TextPrimary);
        if (!string.IsNullOrEmpty(notice))
            Controls.Text(notice!, Theme.TextPrimary);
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
    internal static Guidance Explain(NavigationController nav)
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
        return _guidance = nav.Explain(nav.Requirements, source, origin, nav.OriginStep);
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
