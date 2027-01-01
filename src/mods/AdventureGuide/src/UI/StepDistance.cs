namespace AdventureGuide.UI;

/// <summary>
/// Where a tracked quest's current step takes place: the zone, and within the
/// player's zone the distance or a label such as "Fishing".
/// </summary>
public readonly struct StepDistance
{
    /// <summary>Whether the current step's target is in the player's zone.</summary>
    public readonly bool InCurrentZone;

    /// <summary>The scene of the target, or null when the guide knows none.</summary>
    public readonly string? Scene;

    /// <summary>
    /// Distance in meters to the target. Only meaningful when
    /// <see cref="HasDistance"/> is true.
    /// </summary>
    public readonly float Meters;

    /// <summary>Shown in parentheses instead of a meter value.</summary>
    public readonly string? Label;

    /// <summary>Whether a displayable distance is available.</summary>
    public bool HasDistance => InCurrentZone && Meters < float.MaxValue;

    /// <summary>Whether to show a label instead of distance.</summary>
    public bool HasLabel => Label != null;

    public static StepDistance Unknown => default;

    /// <summary>A target in the player's zone.</summary>
    public StepDistance(string scene, float meters, string? label = null)
        : this(true, scene, meters, label) { }

    private StepDistance(bool inCurrentZone, string? scene, float meters, string? label)
    {
        InCurrentZone = inCurrentZone;
        Scene = scene;
        Meters = meters;
        Label = label;
    }

    /// <summary>A target in another zone.</summary>
    public static StepDistance Elsewhere(string scene) => new(false, scene, float.MaxValue, null);
}
