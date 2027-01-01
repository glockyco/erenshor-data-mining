using AdventureGuide.UI;

namespace AdventureGuide.Tests;

public sealed class ThemeMetricsTests
{
    [Theory]
    [InlineData(0.5f)]
    [InlineData(1f)]
    [InlineData(2f)]
    [InlineData(4f)]
    public void Window_metrics_scale_with_fonts(float scale)
    {
        var m = ThemeMetrics.For(scale);
        Assert.Equal(6f * scale, m.FramePaddingX);
        Assert.Equal(3f * scale, m.FramePaddingY);
        Assert.Equal(8f * scale, m.ItemSpacingX);
        Assert.Equal(5f * scale, m.ItemSpacingY);
        Assert.Equal(16f * scale, m.IndentSpacing);
        Assert.Equal(8f * scale, m.WindowPadding);
        Assert.Equal(Math.Max(1f, scale), m.ChildBorderSize);
    }
}
