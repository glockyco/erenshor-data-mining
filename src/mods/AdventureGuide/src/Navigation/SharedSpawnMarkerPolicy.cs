namespace AdventureGuide.Navigation;

internal static class SharedSpawnMarkerPolicy
{
    internal static int? AbsencePointId(MarkerType type, int? spawnPointId) =>
        type == MarkerType.DeadSpawn || type == MarkerType.NightSpawn ? spawnPointId : null;
}

/// <summary>The names on one marker. Different kinds of a creature can share a name.</summary>
internal sealed class SharedSpawnMarkerNames
{
    private readonly List<string> _names = new();

    internal SharedSpawnMarkerNames(string displayName) => Add(displayName);

    internal void Add(string displayName)
    {
        if (!_names.Contains(displayName))
            _names.Add(displayName);
    }

    internal string DisplayName => string.Join(" / ", _names);
}
