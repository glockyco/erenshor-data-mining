namespace AdventureGuide.Navigation;

/// <summary>A rectangle on the screen in pixels from the top left.</summary>
internal readonly struct ScreenBox
{
    public readonly float Left;
    public readonly float Top;
    public readonly float Right;
    public readonly float Bottom;

    public ScreenBox(float left, float top, float right, float bottom)
    {
        Left = left;
        Top = top;
        Right = right;
        Bottom = bottom;
    }

    public ScreenBox Move(float x, float y) => new(Left + x, Top + y, Right + x, Bottom + y);

    public ScreenBox Grow(float by) => new(Left - by, Top - by, Right + by, Bottom + by);

    public ScreenBox Include(ScreenBox other) =>
        new(
            Math.Min(Left, other.Left),
            Math.Min(Top, other.Top),
            Math.Max(Right, other.Right),
            Math.Max(Bottom, other.Bottom)
        );

    public bool Contains(float x, float y) => x >= Left && x <= Right && y >= Top && y <= Bottom;

    public bool Overlaps(ScreenBox other) =>
        Left < other.Right && other.Left < Right && Top < other.Bottom && other.Top < Bottom;
}

/// <summary>Keeps the arrow and its label on the screen and off the tracker.</summary>
internal static class ArrowPlacement
{
    /// <summary>
    /// How far to move a box out of an obstacle, by the shortest way that keeps
    /// it on the screen. Zero when nothing is in the way or no way out exists.
    /// </summary>
    internal static (float X, float Y) Avoid(
        ScreenBox box,
        ScreenBox obstacle,
        float screenWidth,
        float screenHeight
    )
    {
        (float X, float Y) best = (0f, 0f);
        if (!box.Overlaps(obstacle))
            return best;
        float shortest = float.MaxValue;
        Try(obstacle.Right - box.Left, 0f);
        Try(obstacle.Left - box.Right, 0f);
        Try(0f, obstacle.Bottom - box.Top);
        Try(0f, obstacle.Top - box.Bottom);
        return best;

        void Try(float x, float y)
        {
            float length = Math.Abs(x) + Math.Abs(y);
            var moved = box.Move(x, y);
            if (
                length >= shortest
                || moved.Left < 0f
                || moved.Top < 0f
                || moved.Right > screenWidth
                || moved.Bottom > screenHeight
            )
                return;
            shortest = length;
            best = (x, y);
        }
    }
}
