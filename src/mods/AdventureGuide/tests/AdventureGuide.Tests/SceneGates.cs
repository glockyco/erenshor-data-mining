namespace AdventureGuide.Tests;

/// <summary>What the scenes of the game hold back at first. See scene-gates.txt.</summary>
internal static class SceneGates
{
    private static readonly string[][] Lines =
    [
        .. File.ReadLines(Path.Combine(AppContext.BaseDirectory, "scene-gates.txt"))
            .Where(line => !line.StartsWith('#'))
            .Select(line => line.Split('|')),
    ];

    private static readonly HashSet<string> Off = [.. Of("off").Select(line => line[1])];
    private static readonly Dictionary<string, string> Starts = Of("starts")
        .ToDictionary(line => line[1], line => line[2]);
    private static readonly ILookup<string, string> Stops = Of("stops")
        .ToLookup(line => line[1], line => line[2]);

    private static IEnumerable<string[]> Of(string kind) => Lines.Where(line => line[0] == kind);

    /// <summary>Whether the object is switched off when the zone loads.</summary>
    public static bool IsOff(string spawnKey) => Off.Contains(spawnKey);

    /// <summary>The quest after which the spawn point begins, or null without one.</summary>
    public static string? StartOf(string spawnKey) => Starts.GetValueOrDefault(spawnKey);

    /// <summary>The quests that stop the spawn point.</summary>
    public static IEnumerable<string> StopsOf(string spawnKey) => Stops[spawnKey];
}
