namespace AdventureGuide.UI;

internal static class UiScalePolicy
{
    // On a small screen, such as the Steam Deck's, text at the size of the
    // screen would be too small to read.
    private const float SmallestAutomatic = 0.85f;

    public static float Normalize(float value) =>
        value == -1f || float.IsNaN(value) ? -1f : Math.Max(0.5f, Math.Min(4f, value));

    public static float Resolve(float requested, float screenHeight) =>
        requested == -1f
            ? Math.Max(SmallestAutomatic, Math.Min(4f, screenHeight / 1080f))
            : Normalize(requested);
}
