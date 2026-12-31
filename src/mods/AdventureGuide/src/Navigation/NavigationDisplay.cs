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

    internal static void DrawRequirements(NavigationController nav, string currentScene)
    {
        var requirements = nav.Requirements;
        if (requirements == null && nav.SelectedItemSource == null && nav.RouteInstruction == null)
            return;

        ImGui.PushID("navigation-requirements");
        var nextAction = nav.NextActionLabel;
        if (
            nav.ImmediateRequirement is string blocker
            && !string.Equals(blocker, nextAction, StringComparison.Ordinal)
        )
        {
            ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
            Theme.TextWrapped(blocker);
            ImGui.PopStyleColor();
        }
        if (nextAction != null)
            Theme.TextWrapped(nextAction);
        ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
        if (nav.SelectedSourceLocation is string location)
            Theme.TextWrapped(location);
        if (nav.SelectedSourceOdds is string odds)
            Theme.TextWrapped(odds);
        if (nav.SelectedSourceDetail is string detail)
            Theme.TextWrapped(detail);
        if (
            nav.SelectedItemSource is { Type: "drop" } preparedSource
            && UI.SourceListText.Preparation(preparedSource) is string preparation
            && requirements?.Activation == null
        )
            Theme.TextWrapped(preparation);
        if (nav.SelectedSourceTiming is string timing)
            Theme.TextWrapped(timing);
        if (nav.RouteInstruction is string instruction)
            Theme.TextWrapped(instruction);
        if (!string.IsNullOrEmpty(requirements?.Message))
            Theme.TextWrapped(requirements!.Message!);
        ImGui.PopStyleColor();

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
            if (selected)
                ImGui.PushStyleColor(ImGuiCol.Button, Theme.QuestActive);
            if (ImGui.SmallButton("[NAV]"))
                nav.NavigateToRequirementCharacter(atom.Ref, link.Label, currentScene);
            ImGui.PopID();
            if (selected)
                ImGui.PopStyleColor();
            ImGui.SameLine();
            Theme.TextWrapped(link.Label);
        }
        ImGui.PopID();
    }
}
