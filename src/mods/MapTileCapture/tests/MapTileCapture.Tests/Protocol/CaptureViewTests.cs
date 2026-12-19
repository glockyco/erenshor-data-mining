using MapTileCapture.Protocol;
using Xunit;

namespace MapTileCapture.Tests.Protocol;

public class CaptureViewTests
{
    [Fact]
    public void RejectsInvalidGeometryAndOutputCollisions()
    {
        var shot = new ViewSpec
        {
            Origin = [1, 2, 3],
            Target = [2, 3, 4],
            OutputPath = "a.png",
            Width = 3840,
        };
        var request = new CaptureViewRequest
        {
            Scene = "Azure",
            Landing = [1, 2, 3],
            Views = [shot],
        };
        Assert.Null(request.Problem());
        request.Views = [shot, shot];
        Assert.NotNull(request.Problem());
        request.Views = [shot];
        Assert.Equal(0f, shot.FillLight);
        shot.FillLight = 2;
        Assert.Null(request.Problem());
        foreach (var invalid in new[] { -1f, 2.1f, float.NaN, float.PositiveInfinity })
        {
            shot.FillLight = invalid;
            Assert.NotNull(request.Problem());
        }
        shot.FillLight = 0;
        shot.Fov = float.NaN;
        Assert.NotNull(request.Problem());
        shot.Fov = 50;
        shot.Target = shot.Origin;
        Assert.NotNull(request.Problem());
        shot.Target = [0, float.PositiveInfinity, 0];
        Assert.NotNull(request.Problem());
    }
}
