using AdventureGuide.Data;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.Navigation;

internal enum SourcePlaceKind
{
    /// <summary>A living character, who walks around and respawns.</summary>
    Character,

    /// <summary>An object at a fixed place, such as an ore node or a pickup.</summary>
    Position,

    /// <summary>A whole zone, such as one with water to fish in.</summary>
    Zone,
}

/// <summary>One place where an item source can be used.</summary>
internal sealed class SourcePlace
{
    public ItemSource Source { get; }

    /// <summary>The source's identity, which the source list highlights.</summary>
    public string Id { get; }
    public SourcePlaceKind Kind { get; }
    public string Scene { get; }
    public Vector3 Position { get; }

    /// <summary>The character to follow, for <see cref="SourcePlaceKind.Character"/> only.</summary>
    public string? CharacterKey { get; }
    public AdventureGuide.Data.SpawnPoint? Spawn { get; }
    public bool IsMining { get; }

    public SourcePlace(
        ItemSource source,
        string id,
        SourcePlaceKind kind,
        string scene,
        Vector3 position,
        string? characterKey = null,
        AdventureGuide.Data.SpawnPoint? spawn = null,
        bool isMining = false
    )
    {
        Source = source;
        Id = id;
        Kind = kind;
        Scene = scene;
        Position = position;
        CharacterKey = characterKey;
        Spawn = spawn;
        IsMining = isMining;
    }
}

/// <summary>
/// Every place that yields an item, and the choice between them. In the
/// player's zone all places compete and the nearest one wins later, from live
/// positions. Without one there, the guide's first reachable source decides
/// the level, and the fewest zone crossings decide between sources of that
/// level.
/// </summary>
internal sealed class SourcePlaces
{
    private readonly GuideData _data;
    private readonly GateConditions _gates;
    private readonly Func<string, int> _countItem;
    private readonly List<SourcePlace> _all = new();
    private readonly List<SourcePlace> _here = new();

    public SourcePlaces(GuideData data, GateConditions gates, Func<string, int> countItem)
    {
        _data = data;
        _gates = gates;
        _countItem = countItem;
    }

    public int Count => _all.Count;

    /// <summary>The competing places in the scene of the last <see cref="SelectHere"/>.</summary>
    public IReadOnlyList<SourcePlace> Here => _here;

    public void Clear()
    {
        _all.Clear();
        _here.Clear();
    }

    /// <summary>
    /// Read every usable place. "canUse" tells whether a spawn point is open
    /// and part of the resolved step.
    /// </summary>
    public void Collect(List<ItemSource> sources, Func<AdventureGuide.Data.SpawnPoint, bool> canUse)
    {
        Clear();
        Add(sources, canUse);
    }

    /// <summary>Use the zones of sources whose exact place the guide doesn't know.</summary>
    public void CollectZones(List<ItemSource> sources)
    {
        Clear();
        AddZones(sources);
    }

    private bool IsUsable(ItemSource source, List<ItemSource> siblings) =>
        !ItemSourcePolicy.IsRandomSource(source)
        && !ItemSourcePolicy.IsGamble(source)
        && ItemSourcePolicy.NeedsUsedItem(source, _countItem, siblings)
        && _gates.IsSourceAvailable(source);

    private bool IsContainer(ItemSource source) =>
        !ItemSourcePolicy.IsStaticCandidate(source)
        || ItemSourcePolicy.HasPendingChildren(source, _countItem);

    private void Add(List<ItemSource> sources, Func<AdventureGuide.Data.SpawnPoint, bool> canUse)
    {
        foreach (var source in sources)
        {
            if (!IsUsable(source, sources))
                continue;
            // A reward's key names the giver, so only its children have places.
            if (IsContainer(source) || !AddPlaces(source, canUse) && source.AcquisitionKey == null)
                if (source.Children != null)
                    Add(source.Children, canUse);
        }
    }

    /// <summary>Returns false when the guide knows no place for the source.</summary>
    private bool AddPlaces(ItemSource source, Func<AdventureGuide.Data.SpawnPoint, bool> canUse)
    {
        if (source.MakeSourceId() is not { } id)
            return false;
        bool isCharacter =
            source.SourceKey != null
            && _data.CharacterSpawns.TryGetValue(source.SourceKey, out var spawns)
            && spawns.Count > 0;
        if (PositionedSource.TryCreate(source, out var positioned))
        {
            var spawn = source.CanonicalSpawn;
            if (spawn != null && !canUse(spawn))
                return true;
            _all.Add(
                new SourcePlace(
                    source,
                    id,
                    positioned.IsZoneWide ? SourcePlaceKind.Zone
                        : isCharacter ? SourcePlaceKind.Character
                        : SourcePlaceKind.Position,
                    positioned.Scene,
                    positioned.IsZoneWide
                        ? default
                        : new Vector3(positioned.X, positioned.Y, positioned.Z),
                    isCharacter ? source.SourceKey : null,
                    spawn,
                    positioned.Kind == "mining"
                )
            );
            return true;
        }
        if (source.AcquisitionKey != null || !isCharacter)
            return false;
        foreach (var spawn in _data.CharacterSpawns[source.SourceKey!])
            if (canUse(spawn))
                _all.Add(
                    new SourcePlace(
                        source,
                        id,
                        SourcePlaceKind.Character,
                        spawn.Scene,
                        new Vector3(spawn.X, spawn.Y, spawn.Z),
                        source.SourceKey,
                        spawn
                    )
                );
        return true;
    }

    private void AddZones(List<ItemSource> sources)
    {
        foreach (var source in sources)
        {
            if (!IsUsable(source, sources))
                continue;
            if (
                !IsContainer(source)
                && ItemSourcePolicy.SceneOf(source) is { } scene
                && source.MakeSourceId() is { } id
                && _data.ZoneLookup.ContainsKey(scene)
            )
                _all.Add(new SourcePlace(source, id, SourcePlaceKind.Zone, scene, default));
            else if (source.Children != null)
                AddZones(source.Children);
        }
    }

    /// <summary>
    /// Pick the places in this scene that compete. A friendly character
    /// competes only when no other place is left anywhere, and an enemy far above
    /// the player's level only when no easier place is open. Fishing works anywhere
    /// along the water, so it needs no walk and beats every other source. When
    /// its fish bites only later in the day, it still beats sources of a higher
    /// level, because waiting is safer than a fight.
    /// </summary>
    public void SelectHere(string scene, int hour, Func<string, int> routeCost)
    {
        _here.Clear();
        SourcePlace? water = null;
        bool waits = false;
        foreach (var place in _all)
        {
            if (!string.Equals(place.Scene, scene, StringComparison.OrdinalIgnoreCase))
                continue;
            if (place.Kind == SourcePlaceKind.Zone)
            {
                bool placeWaits = ItemSourcePolicy.WaitsForHour(place.Source, hour);
                if (water == null || waits && !placeWaits)
                {
                    water = place;
                    waits = placeWaits;
                }
                continue;
            }
            _here.Add(place);
        }
        if (_here.Exists(IsFriendly))
            foreach (var place in _all)
                if (!place.Source.Friendly && routeCost(place.Scene) < int.MaxValue)
                {
                    _here.RemoveAll(IsFriendly);
                    break;
                }
        if (_here.Count > 0)
            LeaveOutFarAbove(routeCost);
        if (water == null)
            return;
        if (
            waits
            && water.Source.Level is { } level
            && _here.Exists(place => !place.Source.Friendly && !(place.Source.Level > level))
        )
            return;
        _here.Clear();
        _here.Add(water);
    }

    /// <summary>
    /// Near enemies far above the player's level don't compete with a way that
    /// the player can take on, even one in another zone.
    /// </summary>
    private void LeaveOutFarAbove(Func<string, int> routeCost)
    {
        int reach = ItemSourcePolicy.Reach(
            _all.ConvertAll(place => place.Source),
            _gates.Facts.PlayerLevel
        );
        if (!_here.Exists(place => place.Source.Level > reach))
            return;
        foreach (var place in _all)
            if (
                !(place.Source.Level > reach)
                && !place.Source.Friendly
                && routeCost(place.Scene) < ZoneGraph.LockedCost
            )
            {
                _here.RemoveAll(here => here.Source.Level > reach);
                return;
            }
    }

    private static readonly Predicate<SourcePlace> IsFriendly = place => place.Source.Friendly;

    /// <summary>
    /// The place to travel to when none is in the player's zone, or null when
    /// nothing is known. "routeCost" counts zone crossings as
    /// <see cref="ZoneGraph.RouteCost"/> does.
    /// </summary>
    public SourcePlace? Elsewhere(Func<string, int> routeCost, int hour)
    {
        SourcePlace? first = null;
        int firstClass = int.MaxValue;
        foreach (var place in _all)
        {
            int access = Access(place, routeCost);
            if (access < firstClass)
            {
                first = place;
                firstClass = access;
            }
        }
        if (first == null)
            return null;
        var best = first;
        bool bestWaits = ItemSourcePolicy.WaitsForHour(best.Source, hour);
        int bestCost = routeCost(best.Scene);
        foreach (var place in _all)
        {
            if (place.Source.Level != first.Source.Level || Access(place, routeCost) != firstClass)
                continue;
            bool waits = ItemSourcePolicy.WaitsForHour(place.Source, hour);
            int cost = routeCost(place.Scene);
            if (waits != bestWaits ? !waits : cost < bestCost)
            {
                best = place;
                bestWaits = waits;
                bestCost = cost;
            }
        }
        return best;
    }

    /// <summary>Open before locked, then friendly characters, and unreachable places last.</summary>
    private static int Access(SourcePlace place, Func<string, int> routeCost)
    {
        int cost = routeCost(place.Scene);
        if (cost == int.MaxValue)
            return 4;
        int access = cost < ZoneGraph.LockedCost ? 0 : 1;
        return place.Source.Friendly ? access + 2 : access;
    }
}
