using AdventureGuide.Core;
using HarmonyLib;

namespace AdventureGuide.Patches;

/// <summary>
/// Notes which quests were handed in. Handing in a repeatable quest again changes no
/// list of the game, so the call is the only sign.
/// </summary>
[HarmonyPatch(typeof(GameData), nameof(GameData.FinishQuest))]
internal static class QuestFinishPatch
{
    internal static GuideUpdates? Updates;

    [HarmonyPrefix]
    private static void Prefix(string _questName, out bool __state) =>
        __state = GameData.CompletedQuests.Contains(_questName);

    [HarmonyPostfix]
    private static void Postfix(string _questName, bool __state)
    {
        if (__state)
            Updates?.OnQuestFinishedAgain(_questName);
        else if (GameData.CompletedQuests.Contains(_questName))
            Updates?.OnQuestFinished(_questName);
    }
}
