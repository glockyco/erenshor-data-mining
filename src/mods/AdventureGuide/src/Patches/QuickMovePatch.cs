using System.Reflection;
using HarmonyLib;

namespace AdventureGuide.Patches;

/// <summary>
/// Observes the quick-move key. These methods empty a bag slot without the
/// inventory refresh that <see cref="InventoryPatch"/> waits for.
/// </summary>
[HarmonyPatch]
internal static class QuickMovePatch
{
    [HarmonyTargetMethods]
    private static IEnumerable<MethodBase> TargetMethods()
    {
        yield return AccessTools.Method(typeof(ItemIcon), "QuickBank");
        yield return AccessTools.Method(typeof(ItemIcon), "QuickTrade");
        yield return AccessTools.Method(typeof(ItemIcon), "QuickSmith");
    }

    [HarmonyPostfix]
    private static void Postfix(bool __result)
    {
        if (__result)
            InventoryPatch.NotifyChanged();
    }
}
