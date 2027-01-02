namespace AdventureGuide.State;

internal static class InventoryCountPolicy
{
    // Quantity is a stack count for General items, but a quality tier for gear.
    internal static int CountOf(bool isGeneral, int quantity) => isGeneral ? quantity : 1;
}
