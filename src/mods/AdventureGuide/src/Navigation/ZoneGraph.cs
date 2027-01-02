using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Navigation;

/// <summary>A reachable placement's approach route and its required final entry.</summary>
public readonly struct PlacementRoute
{
    public ZoneGraph.Route? Route { get; }
    public ZoneLineEntry? EntryLine { get; }

    public PlacementRoute(ZoneGraph.Route? route, ZoneLineEntry? entryLine)
    {
        Route = route;
        EntryLine = entryLine;
    }
}

/// <summary>
/// Zone connectivity graph with shortest-path routing.
///
/// Built from zone line data, respects gate accessibility.
/// Provides BFS shortest path from any zone to any other zone,
/// first through accessible routes, then through the full graph
/// (including locked) when no accessible path exists.
/// </summary>
public sealed class ZoneGraph
{
    public readonly struct Destination
    {
        public string ZoneKey { get; }
        public string Scene { get; }
        public UnityEngine.Vector3? Landing { get; }

        public Destination(string zoneKey, string scene, UnityEngine.Vector3? landing)
        {
            ZoneKey = zoneKey;
            Scene = scene;
            Landing = landing;
        }
    }

    /// <summary>Result of a route query.</summary>
    public sealed class Route
    {
        /// <summary>Zone key of the first hop (the zone line destination to navigate to).</summary>
        public string NextHopZoneKey { get; }

        /// <summary>Whether the first hop is through a locked zone line.</summary>
        public bool IsLocked { get; }

        /// <summary>Full path as scene names (including start and end).</summary>
        public IReadOnlyList<string> Path { get; }

        public Route(string nextHopZoneKey, bool isLocked, IReadOnlyList<string> path)
        {
            NextHopZoneKey = nextHopZoneKey;
            IsLocked = isLocked;
            Path = path;
        }
    }

    /// <summary>Routes from one scene, scoped to a single requirement resolution.</summary>
    public sealed class RouteLookup
    {
        private sealed class Node
        {
            public readonly string Scene;
            public readonly Node? Parent;
            public readonly int Hops;
            public readonly string NextHopZoneKey;
            public readonly bool FirstHopLocked;
            public Route? Route;

            public Node(string scene, Node? parent, string nextHopZoneKey, bool firstHopLocked)
            {
                Scene = scene;
                Parent = parent;
                Hops = parent == null ? 0 : parent.Hops + 1;
                NextHopZoneKey = nextHopZoneKey;
                FirstHopLocked = firstHopLocked;
            }
        }

        private readonly ZoneGraph _graph;
        private readonly Func<int?, bool>? _canOpen;
        private readonly Dictionary<string, Node> _accessible = new(StringComparer.Ordinal);
        private readonly Dictionary<string, Node> _full = new(StringComparer.Ordinal);

        public string Scene { get; }

        internal RouteLookup(ZoneGraph graph, string scene, Func<int?, bool>? canOpen = null)
        {
            graph.Renew();
            _graph = graph;
            _canOpen = canOpen;
            Scene = scene;
            var root = new Node(scene, null, "", false);
            _accessible.Add(scene, root);
            _full.Add(scene, root);
            var queue = new Queue<(Node node, bool accessibleOnly)>();
            queue.Enqueue((root, true));
            queue.Enqueue((root, false));
            while (queue.Count > 0)
            {
                var (node, accessibleOnly) = queue.Dequeue();
                if (!graph._adj.TryGetValue(node.Scene, out var edges))
                    continue;
                var visited = accessibleOnly ? _accessible : _full;
                foreach (var (destination, zoneKey, accessible) in edges)
                {
                    if ((accessibleOnly && !accessible) || visited.ContainsKey(destination))
                        continue;
                    if (!accessible && !CanOpen(node.Scene, destination))
                        continue;
                    var next = new Node(
                        destination,
                        node,
                        node.Hops == 0 ? zoneKey : node.NextHopZoneKey,
                        node.Hops == 0 ? !accessible : node.FirstHopLocked
                    );
                    visited.Add(destination, next);
                    queue.Enqueue((next, accessibleOnly));
                }
            }
        }

        internal bool CanOpen(int? condition) => _canOpen == null || _canOpen(condition);

        private bool CanOpen(string from, string to)
        {
            if (_canOpen == null)
                return true;
            foreach (var condition in _graph.ConditionsForHop(from, to))
                if (_canOpen(condition))
                    return true;
            return false;
        }

        private Node? FindNode(string scene) =>
            _accessible.TryGetValue(scene, out var accessible) ? accessible
            : _full.TryGetValue(scene, out var full) ? full
            : null;

        public int HopCount(string scene) => FindNode(scene)?.Hops ?? int.MaxValue;

        /// <summary>See <see cref="ZoneGraph.RouteCost"/>.</summary>
        internal int Cost(string scene) =>
            _accessible.TryGetValue(scene, out var accessible) ? accessible.Hops
            : _full.TryGetValue(scene, out var full) ? LockedCost + full.Hops
            : int.MaxValue;

        public Route? FindRoute(string scene)
        {
            var node = FindNode(scene);
            if (node == null || node.Hops == 0)
                return null;
            if (node.Route != null)
                return node.Route;
            var path = new string[node.Hops + 1];
            for (Node? current = node; current != null; current = current.Parent)
                path[current.Hops] = current.Scene;
            node.Route = new Route(node.NextHopZoneKey, node.FirstHopLocked, path);
            return node.Route;
        }

        public PlacementRoute? GetPlacementRoute(AdventureGuide.Data.SpawnPoint spawn) =>
            _graph.GetPlacementRoute(spawn, Scene, this);
    }

    public RouteLookup BuildRouteLookup(string scene) => new(this, scene);

    /// <summary>Routes that leave out locked ways which "canOpen" rules out.</summary>
    internal RouteLookup BuildRouteLookup(string scene, Func<int?, bool> canOpen) =>
        new(this, scene, canOpen);

    // Each question about routes starts here, so that nobody has to rebuild them in
    // time and nobody sees old ones.
    private void Renew()
    {
        if (_version != null && _version() != _builtFor)
            Rebuild();
    }

    private RouteLookup? _sharedRoutes;

    /// <summary>
    /// The routes of every search for which no way waits for one of its own quests, see
    /// <see cref="IsHeldBy"/>. They last until the state changes.
    /// </summary>
    internal RouteLookup SharedRoutes(string scene)
    {
        Renew();
        if (_sharedRoutes?.Scene != scene)
            _sharedRoutes = new RouteLookup(this, scene, _gates.CanBecomeAvailable);
        return _sharedRoutes!;
    }

    /// <summary>Whether a way between two zones asks for the quest to be done.</summary>
    internal bool IsHeldBy(string dbName) => _holdingQuests.Contains(dbName);

    /// <summary>Added to the cost of a route that needs something first.</summary>
    internal const int LockedCost = 1000;

    private RouteLookup? _currentRoutes;

    /// <summary>
    /// Zone crossings from one scene to another. A locked route costs more than
    /// any open one, and no route costs int.MaxValue.
    /// </summary>
    internal int RouteCost(string from, string to)
    {
        Renew();
        if (!string.Equals(_currentRoutes?.Scene, from, StringComparison.Ordinal))
            _currentRoutes = new RouteLookup(this, from);
        return _currentRoutes!.Cost(to);
    }

    internal string? SceneOf(string? zoneKey) =>
        zoneKey != null && _zoneKeyToScene.TryGetValue(zoneKey, out var scene) ? scene : null;

    /// <summary>Whether the player can leave the scene right now.</summary>
    internal bool HasOpenExit(string scene)
    {
        Renew();
        return _adj.TryGetValue(scene, out var edges) && edges.Exists(edge => edge.accessible);
    }

    /// <summary>The item that takes the player to the zone, or null when none does.</summary>
    internal ItemRoute? FindItemRoute(string scene, string destinationZoneKey)
    {
        foreach (var route in _data.ItemRoutes)
            if (
                string.Equals(route.Scene, scene, StringComparison.Ordinal)
                && string.Equals(
                    route.DestinationZoneKey,
                    destinationZoneKey,
                    StringComparison.Ordinal
                )
            )
                return route;
        return null;
    }

    private readonly GuideData _data;
    private readonly GateConditions _gates;

    // scene -> set of (dest_scene, dest_zone_key, accessible)
    private readonly Dictionary<
        string,
        List<(string destScene, string destZoneKey, bool accessible)>
    > _adj = new();

    // scene -> what each single way out of it requires, closed ones included
    private readonly Dictionary<string, List<(string destScene, int? condition)>> _ways = new(
        StringComparer.Ordinal
    );

    // zone_key -> scene name
    private readonly Dictionary<string, string> _zoneKeyToScene = new(StringComparer.Ordinal);

    private readonly HashSet<string> _holdingQuests = new(StringComparer.Ordinal);
    private readonly Func<int>? _version;
    private int _builtFor;

    /// <summary>
    /// "version" changes with everything that can open or close a way. Without it,
    /// as in tests of the graph alone, the caller rebuilds.
    /// </summary>
    public ZoneGraph(GuideData data, GateConditions gates, Func<int>? version = null)
    {
        _data = data;
        _gates = gates;
        _version = version;

        foreach (var kvp in data.ZoneLookup)
            _zoneKeyToScene[kvp.Value.StableKey] = kvp.Key;
        foreach (
            int? condition in data
                .ZoneLines.Select(line => line.Condition)
                .Concat(data.ItemRoutes.Select(route => route.Condition))
        )
            if (condition is { } index)
                foreach (var atom in data.Conditions[index].SelectMany(group => group))
                    if (atom.Kind == GateAtomKind.QuestDone)
                        _holdingQuests.Add(atom.Ref);

        Rebuild();
    }

    /// <summary>Resolve a physical line without substituting serialized data for missing saved state.</summary>
    public Destination? ResolveDestination(ZoneLineEntry line)
    {
        if (_data.ZoneLineDestinationContexts.TryGetValue(line.StableKey, out var context))
        {
            var scene = _gates.Facts.ReadCharacterZoneState(context.DestinationStateKey);
            var landing = _gates.Facts.ReadCharacterPositionState(context.LandingStateKey);
            if (
                string.IsNullOrWhiteSpace(scene)
                || !_data.ZoneLookup.TryGetValue(scene!, out var zone)
                || string.IsNullOrWhiteSpace(zone.StableKey)
                || !landing.HasValue
                || !IsFinite(landing.Value.x)
                || !IsFinite(landing.Value.y)
                || !IsFinite(landing.Value.z)
            )
                return null;
            return new Destination(zone.StableKey, _zoneKeyToScene[zone.StableKey], landing);
        }
        if (!_zoneKeyToScene.TryGetValue(line.DestinationZoneKey, out var destinationScene))
            return null;
        UnityEngine.Vector3? staticLanding =
            line.LandingX.HasValue && line.LandingY.HasValue && line.LandingZ.HasValue
                ? new UnityEngine.Vector3(
                    line.LandingX.Value,
                    line.LandingY.Value,
                    line.LandingZ.Value
                )
                : null;
        return new Destination(line.DestinationZoneKey, destinationScene, staticLanding);
    }

    private static bool IsFinite(float value) => !float.IsNaN(value) && !float.IsInfinity(value);

    /// <summary>
    /// Read which zone lines and item routes are open now. It refills the lists in
    /// place, so that a change of the state allocates no new graph.
    /// </summary>
    public void Rebuild()
    {
        _builtFor = _version?.Invoke() ?? 0;
        _currentRoutes = _sharedRoutes = null;
        foreach (var existing in _adj.Values)
            existing.Clear();
        foreach (var existing in _ways.Values)
            existing.Clear();

        var zoneLines = _data.ZoneLines;
        for (int line = 0; line < zoneLines.Count; line++)
        {
            var zl = zoneLines[line];
            var destination = ResolveDestination(zl);
            if (!destination.HasValue)
                continue;
            AddWay(zl.Scene, destination.Value.Scene, zl.Condition);
            if (!_gates.CanBecomeAvailable(zl.Condition))
                continue;

            AddEdge(
                zl.Scene,
                destination.Value.Scene,
                destination.Value.ZoneKey,
                IsZoneLineAccessible(zl)
            );
        }
        foreach (var route in _data.ItemRoutes)
            if (_zoneKeyToScene.TryGetValue(route.DestinationZoneKey, out var destination))
            {
                AddWay(route.Scene, destination, route.Condition);
                AddEdge(
                    route.Scene,
                    destination,
                    route.DestinationZoneKey,
                    _gates.IsAvailable(route.Condition)
                );
            }
    }

    private void AddWay(string scene, string destScene, int? condition)
    {
        if (!_ways.TryGetValue(scene, out var ways))
        {
            ways = new List<(string, int?)>();
            _ways[scene] = ways;
        }
        ways.Add((destScene, condition));
    }

    private void AddEdge(string scene, string destScene, string destZoneKey, bool accessible)
    {
        if (!_adj.TryGetValue(scene, out var edges))
        {
            edges = new List<(string, string, bool)>();
            _adj[scene] = edges;
        }

        // Several zone lines can lead to one zone. One open line opens the way.
        for (int i = 0; i < edges.Count; i++)
        {
            if (!string.Equals(edges[i].destScene, destScene, StringComparison.Ordinal))
                continue;
            if (accessible && !edges[i].accessible)
                edges[i] = (destScene, destZoneKey, true);
            return;
        }
        edges.Add((destScene, destZoneKey, accessible));
    }

    /// <summary>
    /// Find the best route from currentScene to targetScene.
    /// Returns null if no route exists even through locked zone lines.
    /// </summary>
    public Route? FindRoute(string currentScene, string targetScene)
    {
        Renew();
        if (string.Equals(currentScene, targetScene, StringComparison.Ordinal))
            return null; // same zone, no routing needed

        // 1. Try accessible-only path
        var accessiblePath = BFS(currentScene, targetScene, accessibleOnly: true);
        if (accessiblePath != null)
        {
            var nextScene = accessiblePath[1];
            var nextZoneKey = FindZoneKeyForEdge(currentScene, nextScene, accessibleOnly: true);
            return new Route(nextZoneKey!, isLocked: false, accessiblePath);
        }

        // 2. Fall back to full graph (including locked)
        var fullPath = BFS(currentScene, targetScene, accessibleOnly: false);
        if (fullPath != null)
        {
            var nextScene = fullPath[1];
            var nextZoneKey = FindZoneKeyForEdge(currentScene, nextScene, accessibleOnly: false);
            // The first hop is locked if there's no accessible edge to it
            bool firstHopLocked = !HasAccessibleEdge(currentScene, nextScene);
            return new Route(nextZoneKey!, isLocked: firstHopLocked, fullPath);
        }

        return null;
    }

    /// <summary>Route to a placement through its cheapest usable entry, preserving entry order on ties.</summary>
    public PlacementRoute? GetPlacementRoute(AdventureGuide.Data.SpawnPoint spawn, string scene) =>
        GetPlacementRoute(spawn, scene, null);

    private PlacementRoute? GetPlacementRoute(
        AdventureGuide.Data.SpawnPoint spawn,
        string scene,
        RouteLookup? routes
    )
    {
        if (string.Equals(scene, spawn.Scene, StringComparison.Ordinal))
            return new PlacementRoute(null, null);
        if (spawn.Entries == null)
        {
            var route =
                routes == null ? FindRoute(scene, spawn.Scene) : routes.FindRoute(spawn.Scene);
            return route == null ? null : new PlacementRoute(route, null);
        }

        ZoneLineEntry? bestEntry = null;
        Route? bestRoute = null;
        int bestHops = int.MaxValue;
        foreach (int index in spawn.Entries)
        {
            var entry = _data.ZoneLines[index];
            var destination = ResolveDestination(entry);
            if (
                !destination.HasValue
                || !string.Equals(destination.Value.Scene, spawn.Scene, StringComparison.Ordinal)
            )
                continue;
            if (
                !_gates.CanBecomeAvailable(entry.Condition)
                || routes?.CanOpen(entry.Condition) == false
            )
                continue;
            bool sameScene = string.Equals(scene, entry.Scene, StringComparison.Ordinal);
            var route = routes == null && !sameScene ? FindRoute(scene, entry.Scene) : null;
            int hops = sameScene
                ? 0
                : routes?.HopCount(entry.Scene)
                    ?? (route == null ? int.MaxValue : route.Path.Count - 1);
            if (hops < bestHops)
            {
                bestEntry = entry;
                bestRoute = route;
                bestHops = hops;
            }
        }
        if (bestEntry == null)
            return null;
        var approach = routes == null ? bestRoute : routes.FindRoute(bestEntry.Scene);
        return new PlacementRoute(approach, bestEntry);
    }

    /// <summary>What each way from one scene to the next requires, preserving guide order.</summary>
    internal IEnumerable<int?> ConditionsForHop(string fromScene, string toScene)
    {
        if (!_ways.TryGetValue(fromScene, out var ways))
            yield break;
        foreach (var (destination, condition) in ways)
            if (string.Equals(destination, toScene, StringComparison.Ordinal))
                yield return condition;
    }

    private List<string>? BFS(string start, string goal, bool accessibleOnly)
    {
        var queue = new Queue<(string scene, List<string> path)>();
        var visited = new HashSet<string>(StringComparer.Ordinal);

        queue.Enqueue((start, new List<string> { start }));
        visited.Add(start);

        while (queue.Count > 0)
        {
            var (current, path) = queue.Dequeue();

            if (!_adj.TryGetValue(current, out var edges))
                continue;

            foreach (var (destScene, _, accessible) in edges)
            {
                if (accessibleOnly && !accessible)
                    continue;
                if (visited.Contains(destScene))
                    continue;

                var newPath = new List<string>(path) { destScene };

                if (string.Equals(destScene, goal, StringComparison.Ordinal))
                    return newPath;

                visited.Add(destScene);
                queue.Enqueue((destScene, newPath));
            }
        }

        return null;
    }

    private string? FindZoneKeyForEdge(string fromScene, string toScene, bool accessibleOnly)
    {
        if (!_adj.TryGetValue(fromScene, out var edges))
            return null;

        foreach (var (destScene, destZoneKey, accessible) in edges)
        {
            if (string.Equals(destScene, toScene, StringComparison.Ordinal))
            {
                if (!accessibleOnly || accessible)
                    return destZoneKey;
            }
        }
        return null;
    }

    private bool HasAccessibleEdge(string fromScene, string toScene)
    {
        if (!_adj.TryGetValue(fromScene, out var edges))
            return false;

        foreach (var (destScene, _, accessible) in edges)
        {
            if (accessible && string.Equals(destScene, toScene, StringComparison.Ordinal))
                return true;
        }
        return false;
    }

    private bool IsZoneLineAccessible(ZoneLineEntry zl) => _gates.IsAvailable(zl.Condition);
}
