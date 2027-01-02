using AdventureGuide.State;

namespace AdventureGuide.Tests;

public sealed class InventoryCountPolicyTests
{
    [Theory]
    [InlineData(1)]
    [InlineData(3)]
    [InlineData(15)]
    public void Equipment_counts_pieces_and_not_their_quality(int quality) =>
        Assert.Equal(1, InventoryCountPolicy.CountOf(isGeneral: false, quality));

    [Theory]
    [InlineData(0)]
    [InlineData(18)]
    public void A_stack_counts_what_is_in_it(int quantity) =>
        Assert.Equal(quantity, InventoryCountPolicy.CountOf(isGeneral: true, quantity));
}
