using System.Reflection;
using HarmonyLib;

namespace AdventureGuide.Patches;

/// <summary>
/// Observes the ways to lose an item that empty a slot without the inventory
/// refresh that <see cref="InventoryPatch"/> waits for: the quick-move key,
/// storing the bags at the bank, using up an item and listing one for sale. A call
/// that changed nothing only costs one recount on the next tick.
/// </summary>
[HarmonyPatch]
internal static class UnrefreshedItemPatch
{
    [HarmonyTargetMethods]
    private static IEnumerable<MethodBase> TargetMethods()
    {
        yield return AccessTools.Method(typeof(ItemIcon), "QuickBank");
        yield return AccessTools.Method(typeof(ItemIcon), "QuickTrade");
        yield return AccessTools.Method(typeof(ItemIcon), "QuickSmith");
        yield return AccessTools.Method(typeof(ItemIcon), nameof(ItemIcon.UseConsumable));
        yield return AccessTools.Method(typeof(GlobalBank), nameof(GlobalBank.DumpInventory));
        yield return AccessTools.Method(typeof(AuctionHouseUI), nameof(AuctionHouseUI.CommitItem));
    }

    [HarmonyPostfix]
    private static void Postfix() => InventoryPatch.NotifyChanged();
}
