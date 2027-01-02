namespace AdventureGuide.Tests;

/// <summary>What the guide data doesn't say about the scenes and names of the game. See scene-gates.txt.</summary>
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

    /// <summary>The name in the game of each character prefab whose key says another one.</summary>
    public static IReadOnlyDictionary<string, string> Names { get; } =
        Of("named").ToDictionary(line => line[1], line => line[2]);

    private static IEnumerable<string[]> Of(string kind) => Lines.Where(line => line[0] == kind);

    /// <summary>What the prefab is called in the game.</summary>
    public static string NameOf(string key) =>
        Names.GetValueOrDefault(key) ?? key["character:".Length..];

    /// <summary>Whether the object is switched off when the zone loads.</summary>
    public static bool IsOff(string spawnKey) => Off.Contains(spawnKey);

    /// <summary>The quest after which the spawn point begins, or null without one.</summary>
    public static string? StartOf(string spawnKey) => Starts.GetValueOrDefault(spawnKey);

    /// <summary>The quests that stop the spawn point.</summary>
    public static IEnumerable<string> StopsOf(string spawnKey) => Stops[spawnKey];
}
