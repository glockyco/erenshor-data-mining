using AdventureGuide.Navigation;
using AdventureGuide.State;
using HarmonyLib;

namespace AdventureGuide.Patches;

[HarmonyPatch(typeof(GameData), nameof(GameData.FinishQuest))]
internal static class QuestFinishPatch
{
    internal static QuestStateTracker? Tracker;
    internal static NavigationController? Nav;
    internal static LootScanner? Loot;
    internal static TrackerState? TrackerPins;

    [HarmonyPrefix]
    private static void Prefix(string _questName, out bool __state) =>
        __state = GameData.CompletedQuests.Contains(_questName);

    [HarmonyPostfix]
    private static void Postfix(string _questName, bool __state)
    {
        // Handing in a repeatable quest again changes no list, so the call is the only sign.
        if (
            QuestMirrorPolicy.WasAdded(__state, GameData.CompletedQuests.Contains(_questName))
            || __state && Tracker?.IsAnotherRound(_questName) == true
        )
            PatchGuard.Run(nameof(QuestFinishPatch), _questName, OnFinished);
    }

    private static void OnFinished(string questName)
    {
        Tracker?.OnQuestCompleted(questName);
        Nav?.OnQuestFinished(questName, Tracker?.CurrentZone ?? "");
        Loot?.MarkDirty();
        TrackerPins?.OnQuestCompleted(questName);
    }
}
