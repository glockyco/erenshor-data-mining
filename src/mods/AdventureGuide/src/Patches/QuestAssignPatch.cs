using AdventureGuide.Core;
using HarmonyLib;

namespace AdventureGuide.Patches;

/// <summary>
/// Notes which quests the game hands out, so that the tracker can follow them. The
/// journal itself is read in each tick. The game ignores the call for a quest that
/// the player has or had.
/// </summary>
[HarmonyPatch(typeof(GameData), nameof(GameData.AssignQuest))]
internal static class QuestAssignPatch
{
    internal static GuideUpdates? Updates;

    [HarmonyPrefix]
    private static void Prefix(string _questName, out bool __state) =>
        __state = GameData.HasQuest.Contains(_questName);

    [HarmonyPostfix]
    private static void Postfix(string _questName, bool __state)
    {
        if (!__state && GameData.HasQuest.Contains(_questName))
            Updates?.OnQuestAssigned(_questName);
    }
}
