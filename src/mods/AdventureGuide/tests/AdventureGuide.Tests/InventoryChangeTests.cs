using AdventureGuide.State;

namespace AdventureGuide.Tests;

[Collection("Game state")]
public sealed class InventoryChangeTests
{
    [Fact]
    public void Several_item_gains_in_one_tick_resolve_navigation_once()
    {
        var state = new QuestStateTracker(TestData.Build());
        int resolves = 0;
        // The runtime resolves navigation from this event and nowhere else for items.
        state.InventoryChanged += () => resolves++;

        for (int i = 0; i < 4; i++)
            state.OnInventoryChanged();
        Assert.Equal(0, resolves);
        state.Update();
        Assert.Equal(1, resolves);
        state.Update();
        Assert.Equal(1, resolves);
    }
}
