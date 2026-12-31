using AdventureGuide.Navigation;

namespace AdventureGuide.Tests;

public sealed class ArrowPlacementTests
{
    private static readonly ScreenBox Tracker = new(30, 300, 400, 600);

    [Theory]
    // Beside the left edge the only short way out is to the right.
    [InlineData(40, 400, 140, 440)]
    // Near the top of the tracker the shortest way is up.
    [InlineData(200, 290, 300, 320)]
    // Below, but still touching.
    [InlineData(200, 590, 300, 640)]
    public void A_label_leaves_the_tracker_and_stays_on_the_screen(
        float left,
        float top,
        float right,
        float bottom
    )
    {
        var box = new ScreenBox(left, top, right, bottom);
        var (x, y) = ArrowPlacement.Avoid(box, Tracker, 1920, 1080);
        var moved = box.Move(x, y);
        Assert.False(moved.Overlaps(Tracker));
        Assert.True(moved is { Left: >= 0, Top: >= 0, Right: <= 1920, Bottom: <= 1080 });
        Assert.True(x == 0 || y == 0);
    }

    [Fact]
    public void A_label_beside_the_tracker_stays_where_it_is() =>
        Assert.Equal(
            (0f, 0f),
            ArrowPlacement.Avoid(new ScreenBox(400, 400, 500, 440), Tracker, 1920, 1080)
        );

    [Fact]
    public void A_tracker_that_fills_the_screen_leaves_the_label_alone() =>
        Assert.Equal(
            (0f, 0f),
            ArrowPlacement.Avoid(
                new ScreenBox(100, 100, 200, 140),
                new ScreenBox(0, 0, 1920, 1080),
                1920,
                1080
            )
        );
}
