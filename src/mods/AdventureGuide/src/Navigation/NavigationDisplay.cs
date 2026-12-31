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
    /// What to do now and where, for the tracker. Drop chances, prices and the
    /// enemy's level are on the quest page and in the tracker's tooltip.
    /// </summary>
    internal static void DrawNextAction(
        NavigationController nav,
        string currentScene,
        string stepLine,
        string step,
        bool travels,
        bool showsDistance
    )
    {
        var requirements = nav.Requirements;
        string? next = nav.NextActionLabel;
        // Without a target there is nowhere to travel to. The message says why,
        // such as an item that only drops at random.
        if (travels && nav.Target == null && !string.IsNullOrEmpty(requirements?.Message))
        {
            travels = false;
            stepLine = step;
        }
        if (travels || next == null)
            Controls.Text(stepLine, Theme.TextPrimary);
        if (next != null)
            Controls.Text(next, Theme.TextPrimary);
        if (nav.RouteInstruction is string route)
            Controls.Text(route, Theme.TextPrimary);
        if (nav.SelectedSourceTiming is string timing)
            Controls.Text(timing, Theme.Warning);
        if (!string.IsNullOrEmpty(requirements?.Message))
            Controls.Text(requirements!.Message!, Theme.TextPrimary);
        else if (Preparation(nav) is string preparation)
            Controls.Text(preparation, Theme.TextPrimary);
        // "Travel to" already names the place, and a distance says it is in this zone.
        if (!travels && !showsDistance && nav.SelectedItemSource is ItemSource source)
        {
            string? place = source.Zone ?? source.Scene;
            if (place != null)
                Controls.Text(place, Theme.TextSecondary);
        }
        if (nav.ImmediateRequirement is string blocker && blocker != next)
            Controls.Text(blocker, Theme.TextSecondary);
        if (!travels && next != null && next != stepLine)
            Controls.Text(stepLine, Theme.TextSecondary);
        DrawEncounterChoices(nav, currentScene);
    }

    private static string? Preparation(NavigationController nav) =>
        nav.SelectedItemSource is { Type: "drop" } source && nav.Requirements?.Activation == null
            ? SourceListText.Preparation(source)
            : null;

    internal static void DrawRequirements(NavigationController nav, string currentScene)
    {
        var requirements = nav.Requirements;
        if (requirements == null && nav.SelectedItemSource == null && nav.RouteInstruction == null)
            return;

        var nextAction = nav.NextActionLabel;
        if (nextAction != null)
            Controls.Text(nextAction, Theme.TextPrimary);
        if (nav.ImmediateRequirement is string blocker && blocker != nextAction)
            Controls.Text(blocker, Theme.TextPrimary);
        ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
        if (nav.SelectedSourceLocation is string location)
            Theme.TextWrapped(location);
        if (nav.SelectedSourceOdds is string odds)
            Theme.TextWrapped(odds);
        if (nav.SelectedSourceDetail is string detail)
            Theme.TextWrapped(detail);
        if (Preparation(nav) is string preparation)
            Theme.TextWrapped(preparation);
        ImGui.PopStyleColor();
        if (nav.SelectedSourceTiming is string timing)
            Controls.Text(timing, Theme.Warning);
        if (nav.RouteInstruction is string instruction)
            Controls.Text(instruction, Theme.TextPrimary);
        if (!string.IsNullOrEmpty(requirements?.Message))
            Controls.Text(requirements!.Message!, Theme.TextPrimary);
        DrawEncounterChoices(nav, currentScene);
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
