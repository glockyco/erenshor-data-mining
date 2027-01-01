extern alias vectors;

using ImGuiNET;
using Vector2 = vectors::System.Numerics.Vector2;

namespace AdventureGuide.UI;

/// <summary>
/// ImGui saves every window's size, also when the player never changed it. A
/// saved size that is still the first default grows to today's, around the
/// middle of the window. Every other size stays.
/// </summary>
internal struct DefaultWindowSize
{
    private readonly float _firstWidth;
    private readonly float _firstHeight;
    private bool _checked;

    public DefaultWindowSize(float firstWidth, float firstHeight)
    {
        _firstWidth = firstWidth;
        _firstHeight = firstHeight;
        _checked = false;
    }

    internal static bool IsFirstDefault(
        float width,
        float height,
        float firstWidth,
        float firstHeight,
        float scale
    ) =>
        // The saved size has no decimals.
        Math.Abs(width - firstWidth * scale) <= 1f
        && Math.Abs(height - firstHeight * scale) <= 1f;

    /// <summary>Call between Begin and End.</summary>
    public void Apply(Vector2 size, float scale, float leftLimit)
    {
        if (_checked)
            return;
        _checked = true;
        var saved = ImGui.GetWindowSize();
        var display = Theme.DisplaySize();
        // The automatic scale once followed small screens all the way down.
        float firstScale = Math.Max(0.5f, Math.Min(4f, display.Y / 1080f));
        if (
            !IsFirstDefault(saved.X, saved.Y, _firstWidth, _firstHeight, scale)
            && !IsFirstDefault(saved.X, saved.Y, _firstWidth, _firstHeight, firstScale)
        )
            return;
        var place = ImGui.GetWindowPos();
        ImGui.SetWindowSize(size);
        ImGui.SetWindowPos(
            new Vector2(
                Math.Max(Math.Min(place.X, leftLimit), Inside(place.X, saved.X, size.X, display.X)),
                Inside(place.Y, saved.Y, size.Y, display.Y)
            )
        );
    }

    /// <summary>Grow to both sides, but not off a screen that the window was on.</summary>
    internal static float Inside(float start, float saved, float size, float screen)
    {
        float grown = start - (size - saved) * 0.5f;
        if (start + saved <= screen)
            grown = Math.Min(grown, screen - size);
        return start >= 0f ? Math.Max(0f, grown) : grown;
    }
}
