using UnityEngine;

namespace AdventureGuide.Navigation;

/// <summary>
/// Bridges static spawn data (from quest-guide.json) to live game SpawnPoint
/// objects. Each scene index maps SpawnPoints by rounded position for O(1)
/// lookup and records which points the player left respawning the last time
/// they left the scene. Directly-placed NPCs (no SpawnPoint) are matched by
/// name and proximity against an NPC cache built with the index. Destroyed
/// NPCs are filtered out at lookup time through Unity's fake-null.
/// </summary>
public sealed class SpawnPointBridge
{
    /// <summary>State of a spawn for marker decisions.</summary>
    public enum SpawnState
    {
        /// <summary>The NPC the marker targets is alive.</summary>
        Alive,

        /// <summary>A different NPC from the spawn table is alive at the SpawnPoint.</summary>
        OtherAlive,

        /// <summary>The NPC died or despawned, and its respawn timer runs.</summary>
        Dead,

        /// <summary>Mining node has been mined and is regenerating.</summary>
        Mined,

        /// <summary>Night-only spawn during daytime hours.</summary>
        NightLocked,

        /// <summary>The zone load is populating the SpawnPoint; its NPC appears within seconds.</summary>
        Populating,

        /// <summary>
        /// The SpawnPoint cannot spawn: a quest gate, an encounter script, or a
        /// completed stop quest holds it. Or a script has switched off a
        /// directly-placed NPC and may bring it back at any time.
        /// </summary>
        Withheld,

        /// <summary>Directly-placed NPC that died — respawns on zone re-entry.</summary>
        DirectlyPlacedDead,
    }

    /// <summary>Result of a spawn lookup with live state.</summary>
    public readonly struct SpawnInfo
    {
        public readonly SpawnState State;
        public readonly SpawnPoint? LiveSpawnPoint;
        public readonly NPC? LiveNPC;
        public readonly MiningNode? LiveMiningNode;
        public readonly float RespawnSeconds;

        /// <summary>The character looked for at <see cref="LiveSpawnPoint"/>.</summary>
        internal readonly SpawnTarget? Target;

        internal SpawnInfo(
            SpawnState state,
            SpawnPoint? liveSP = null,
            NPC? liveNPC = null,
            MiningNode? miningNode = null,
            float respawnSeconds = 0f,
            SpawnTarget? target = null
        )
        {
            State = state;
            LiveSpawnPoint = liveSP;
            LiveNPC = liveNPC;
            LiveMiningNode = miningNode;
            RespawnSeconds = respawnSeconds;
            Target = target;
        }
    }

    // Position key: rounded to centimeter precision for exact matching.
    // Using a struct key avoids string allocation per lookup.
    private readonly struct PosKey : System.IEquatable<PosKey>
    {
        private readonly int _x,
            _y,
            _z;

        public PosKey(float x, float y, float z)
        {
            _x = Mathf.RoundToInt(x * 100f);
            _y = Mathf.RoundToInt(y * 100f);
            _z = Mathf.RoundToInt(z * 100f);
        }

        public bool Equals(PosKey other) => _x == other._x && _y == other._y && _z == other._z;

        public override bool Equals(object? obj) => obj is PosKey other && Equals(other);

        public override int GetHashCode() => (_x * 397) ^ (_y * 17) ^ _z;
    }

    private readonly Dictionary<PosKey, SpawnPoint> _index = new();
    private readonly List<SpawnPoint> _spawnPoints = new();

    // Whether each of them could spawn when last looked at.
    private readonly List<bool> _maySpawn = new();
    private int _indexedRegistrations = -1;

    // SpawnPoint IDs the game saved with a running respawn timer when the
    // player last left their scene.
    private readonly HashSet<string> _restoredRespawns = new(System.StringComparer.Ordinal);

    // SpawnPoint instance ID → name of the NPC it spawned most recently in
    // this scene visit. Filled by the SpawnNPC postfix.
    private readonly Dictionary<int, string> _lastSpawnedNames = new();

    // SpawnPoint instance ID → the only NPC name its spawn table holds, or
    // null when the table names several NPCs.
    private readonly Dictionary<int, string?> _spawnTableNames = new();

    // (SpawnPoint instance ID, character stable key) → that character as the
    // point spawns it, or null when its spawn table has no such prefab.
    private readonly Dictionary<(int SpawnPoint, string StableKey), SpawnTarget?> _targets = new();

    // NPC instance ID → stable key of its prefab, or null when unknown.
    private readonly Dictionary<int, string?> _prefabKeys = new();

    // SpawnPoint instance ID → the boss and elite tiers its common or rare
    // spawn table holds.
    private readonly Dictionary<int, SpawnTiers> _spawnTiers = new();

    // Directly-placed NPC cache: trimmed lowercase NPCName and scene object
    // name → NPC references. Built per Rebuild from FindObjectsOfType and
    // extended by NPCs that start later (scene objects switched on by events).
    // Each keeps where it stood then, because a body that is gone can't say it.
    private readonly Dictionary<string, List<(NPC Npc, Vector3 Place)>> _npcByName = new();

    // Placed NPCs that a script has switched off, among those asked for.
    private readonly List<NPC> _switchedOff = new();

    /// <summary>Live SpawnPoints of the indexed scene.</summary>
    public IReadOnlyList<SpawnPoint> SpawnPoints => _spawnPoints;

    /// <summary>
    /// True when SpawnPoints registered with SpawnPointManager since the last
    /// index. Registration happens in SpawnPoint.Start, which also restores
    /// the point's saved respawn timer; encounter areas that switch on later
    /// register their points only then. SceneChange clears the list before the
    /// next scene loads, so a shrinking list is not a change.
    /// </summary>
    public bool HasNewRegistrations =>
        (SpawnPointManager.SpawnPointsInScene?.Count ?? 0) > _indexedRegistrations;

    /// <summary>
    /// Forget the previous scene. Call from the scene-load callback, before the
    /// new scene spawns its first NPC.
    /// </summary>
    public void OnSceneLoaded()
    {
        _index.Clear();
        _spawnPoints.Clear();
        _maySpawn.Clear();
        _restoredRespawns.Clear();
        _lastSpawnedNames.Clear();
        _spawnTableNames.Clear();
        _spawnTiers.Clear();
        _targets.Clear();
        _prefabKeys.Clear();
        _npcByName.Clear();
        _switchedOff.Clear();
        _indexedRegistrations = 0;
    }

    /// <summary>Remember which NPC a SpawnPoint produced. Call from the SpawnNPC postfix.</summary>
    public void RecordSpawn(SpawnPoint spawnPoint)
    {
        var npc = spawnPoint.SpawnedNPC;
        if (npc != null && !string.IsNullOrWhiteSpace(npc.NPCName))
            _lastSpawnedNames[spawnPoint.GetInstanceID()] = npc.NPCName.Trim();
    }

    /// <summary>
    /// Rebuild the index and the directly-placed NPC cache from the current
    /// scene. Call on scene change, before marker rebuild.
    /// </summary>
    public void Rebuild()
    {
        _index.Clear();
        _spawnPoints.Clear();
        _maySpawn.Clear();
        _spawnTableNames.Clear();
        _spawnTiers.Clear();
        _targets.Clear();

        // A SpawnPoint registers with SpawnPointManager only in its Start.
        // Index the active components directly, so the index holds every point
        // whether or not Start has run yet; before Start a point reads as
        // still populating, and is never mistaken for a directly-placed NPC.
        foreach (var sp in UnityEngine.Object.FindObjectsOfType<SpawnPoint>())
            AddToIndex(sp);
        _indexedRegistrations = 0;
        IndexNewRegistrations();

        // SceneChange saves every SpawnPoint's timer when the player leaves a
        // scene, and SpawnPoint.Start restores a positive one on return. A
        // positive saved timer means the NPC was dead or despawned then.
        _restoredRespawns.Clear();
        var saved = SpawnPointManager.AllSavePoints;
        if (saved != null)
        {
            foreach (var entry in saved)
            {
                if (entry != null && entry.RespawnTimer > 0f && entry.Identifier != null)
                    _restoredRespawns.Add(entry.Identifier);
            }
        }

        _npcByName.Clear();
        // One FindObjectsOfType call per scene load, reused for all GetState calls.
        // It also finds the ones that are switched off, which are not dead.
        foreach (var npc in UnityEngine.Object.FindObjectsOfType<NPC>(true))
            AddDirectlyPlacedCandidate(npc);
    }

    /// <summary>
    /// Add an NPC that started after the last Rebuild: scene objects that an
    /// event switches on start only then.
    /// </summary>
    public void OnNpcStarted(NPC npc) => AddDirectlyPlacedCandidate(npc);

    private void AddDirectlyPlacedCandidate(NPC npc)
    {
        if (npc == null || string.IsNullOrEmpty(npc.NPCName))
            return;
        AddByName(npc.NPCName, npc);
        // Before NPC.Start the object still has its scene name; afterwards
        // NpcOrigins remembers it.
        var placedName = NpcOrigins.PlacedName(npc)
            ?? (NpcOrigins.PrefabNameOf(npc.gameObject.name) == null ? npc.gameObject.name : null);
        if (
            placedName != null
            && !string.Equals(
                placedName.Trim(),
                npc.NPCName.Trim(),
                System.StringComparison.OrdinalIgnoreCase
            )
        )
            AddByName(placedName, npc);
    }

    private void AddByName(string name, NPC npc)
    {
        var nameKey = name.Trim().ToLowerInvariant();
        if (!_npcByName.TryGetValue(nameKey, out var list))
        {
            list = new List<(NPC, Vector3)>();
            _npcByName[nameKey] = list;
        }
        if (!list.Exists(known => known.Npc == npc))
            list.Add((npc, npc.transform.position));
    }

    /// <summary>Index SpawnPoints that registered since the last call.</summary>
    public void IndexNewRegistrations()
    {
        var registered = SpawnPointManager.SpawnPointsInScene;
        if (registered == null)
        {
            _indexedRegistrations = 0;
            return;
        }
        // SceneChange clears the list; start over when it shrank.
        if (registered.Count < _indexedRegistrations)
            _indexedRegistrations = 0;
        for (int i = _indexedRegistrations; i < registered.Count; i++)
            AddToIndex(registered[i]);
        _indexedRegistrations = registered.Count;
    }

    private void AddToIndex(SpawnPoint sp)
    {
        if (sp == null)
            return;
        var pos = sp.transform.position;
        // First SpawnPoint at a position wins (collisions not expected)
        if (!_index.TryAdd(new PosKey(pos.x, pos.y, pos.z), sp))
            return;
        _spawnPoints.Add(sp);
        _maySpawn.Add(MaySpawn(sp));
    }

    // The game switches canSpawn of a point back and forth when one quest brings
    // its character and another that ends it is done as well.
    private static bool MaySpawn(SpawnPoint sp) => sp.canSpawn && !IsStopQuestCompleted(sp);

    /// <summary>
    /// Whether a script has stopped a spawn point or let it spawn again since the
    /// last call, as FernallaFightEvent does for its fight. Nothing reports that.
    /// </summary>
    public bool ObservePermissions()
    {
        bool changed = false;
        for (int i = 0; i < _spawnPoints.Count; i++)
        {
            bool maySpawn = MaySpawn(_spawnPoints[i]);
            if (_maySpawn[i] == maySpawn)
                continue;
            _maySpawn[i] = maySpawn;
            changed = true;
        }
        return changed;
    }

    /// <summary>
    /// Look up the live state for a static spawn at the given position.
    /// Returns the spawn state and live SpawnPoint reference (if found).
    /// </summary>
    public SpawnInfo GetState(float x, float y, float z, string stableKey, string expectedNPCName)
    {
        var key = new PosKey(x, y, z);

        if (_index.TryGetValue(key, out var sp))
            return ClassifySpawnPoint(sp, ResolveTarget(sp, stableKey, expectedNPCName));

        // No SpawnPoint at this position — directly-placed NPC.
        // Search active NPCs by name + proximity since directly-placed NPCs
        // often aren't in NPCTable.LiveNPCs and can drift from placed position.
        // The scene object name in the key identifies the NPC even when the
        // guide's display name differs from its NPCName.
        bool switchedOff = false;
        bool died = false;
        var npc = (
            Data.CharacterStableKey.TryParsePlaced(stableKey, out var placedKey)
                ? FindDirectlyPlacedNPC(x, y, z, placedKey.ObjectName, ref switchedOff, ref died)
                : null
        ) ?? FindDirectlyPlacedNPC(x, y, z, expectedNPCName, ref switchedOff, ref died);
        // A twin that waits for its quest doesn't bring back the one that died.
        if (npc == null && switchedOff && !died)
            return new SpawnInfo(SpawnState.Withheld);
        if (npc != null)
        {
            // Mining nodes stay "alive" when mined — the NPC persists with
            // renderer and Character component disabled. Check MiningNode
            // component for the real state.
            var miningNode = npc.GetComponent<MiningNode>();
            if (miningNode != null)
            {
                if (IsMiningNodeMined(miningNode))
                {
                    float seconds = GetMiningNodeRespawnSeconds(miningNode);
                    return new SpawnInfo(
                        SpawnState.Mined,
                        liveNPC: npc,
                        miningNode: miningNode,
                        respawnSeconds: seconds
                    );
                }
                return new SpawnInfo(SpawnState.Alive, liveNPC: npc, miningNode: miningNode);
            }

            return new SpawnInfo(SpawnState.Alive, liveNPC: npc);
        }

        return new SpawnInfo(SpawnState.DirectlyPlacedDead);
    }

    /// <summary>
    /// Respawn phase of a live SpawnPoint. No target accepts any
    /// living NPC from the spawn table.
    /// </summary>
    internal SpawnPointPhase GetPhase(SpawnPoint sp, SpawnTarget? target)
    {
        bool anyAlive = sp.MyNPCAlive && sp.SpawnedNPC != null;
        bool targetAlive = anyAlive && (target is not { } wanted || IsTargetAlive(sp, wanted));
        var facts = new SpawnPointFacts(
            anyAlive,
            targetAlive,
            sp.canSpawn,
            IsStopQuestCompleted(sp),
            sp.NightSpawn,
            GameData.Time.GetHour(),
            HasRespawnHistory(sp)
        );
        return SpawnPointPolicy.Classify(facts);
    }

    /// <summary>
    /// True once the SpawnPoint spawned during this visit, or when the player
    /// left it respawning on their previous visit. Until then, an empty point
    /// is still being populated by the zone load.
    /// </summary>
    public bool HasRespawnHistory(SpawnPoint sp) =>
        sp.SpawnIteration > 0
        || (!sp.SpawnPointIgnoresPastData && sp.ID != null && _restoredRespawns.Contains(sp.ID));

    /// <summary>
    /// Name for a respawn marker without a quest target: the NPC the point
    /// last spawned this visit, else the only name its spawn table holds,
    /// else null.
    /// </summary>
    public string? GetRespawnLabel(SpawnPoint sp)
    {
        int id = sp.GetInstanceID();
        if (_lastSpawnedNames.TryGetValue(id, out var last))
            return last;
        if (!_spawnTableNames.TryGetValue(id, out var tableName))
        {
            tableName = FindOnlySpawnName(sp);
            _spawnTableNames[id] = tableName;
        }
        return tableName;
    }

    /// <summary>The boss and elite tiers the point's common or rare spawn table holds.</summary>
    internal SpawnTiers SpawnTiersOf(SpawnPoint sp, Data.GuideData data)
    {
        int id = sp.GetInstanceID();
        if (!_spawnTiers.TryGetValue(id, out var tiers))
        {
            tiers = TableTiers(sp.CommonSpawns, data) | TableTiers(sp.RareSpawns, data);
            _spawnTiers[id] = tiers;
        }
        return tiers;
    }

    private static SpawnTiers TableTiers(List<GameObject>? spawns, Data.GuideData data)
    {
        var tiers = SpawnTiers.None;
        if (spawns == null)
            return tiers;
        foreach (var prefab in spawns)
        {
            if (prefab != null)
                tiers |= data.EncounterTierOf(Data.CharacterStableKey.FromObjectName(prefab.name));
        }
        return tiers;
    }

    /// <summary>
    /// Whether the character a marker waits for is alive at the SpawnPoint,
    /// and not another kind of enemy from its spawn table.
    /// </summary>
    internal bool IsTargetAlive(SpawnPoint sp, in SpawnTarget target)
    {
        var npc = sp.SpawnedNPC;
        return sp.MyNPCAlive
            && npc != null
            && SpawnPointPolicy.IsTarget(PrefabKeyOf(npc), npc.NPCName, target);
    }

    /// <summary>Stable key of the prefab an NPC was cloned from. Markers ask every frame.</summary>
    private string? PrefabKeyOf(NPC npc)
    {
        int id = npc.GetInstanceID();
        if (!_prefabKeys.TryGetValue(id, out var key))
        {
            var prefab = NpcOrigins.PrefabName(npc);
            key = prefab == null ? null : Data.CharacterStableKey.FromObjectName(prefab);
            _prefabKeys[id] = key;
        }
        return key;
    }

    /// <summary>
    /// What a character looks like at a SpawnPoint. Guide data names
    /// characters by display name, which can differ from the NPCName the game
    /// gives the spawned NPC ("Gloopa (Quarter)" spawns as "Gloopa"), so both
    /// come from the prefab in the point's spawn table whose stable key
    /// matches. Falls back to the display name when no prefab matches.
    /// </summary>
    private SpawnTarget ResolveTarget(SpawnPoint sp, string stableKey, string displayName)
    {
        var key = (sp.GetInstanceID(), stableKey);
        if (!_targets.TryGetValue(key, out var target))
        {
            var normalized = Data.CharacterStableKey.Normalize(stableKey);
            var name = FindPrefabNpcName(sp.CommonSpawns, normalized)
                ?? FindPrefabNpcName(sp.RareSpawns, normalized);
            target = name == null ? null : new SpawnTarget(normalized, name);
            _targets[key] = target;
        }
        return target ?? new SpawnTarget(null, displayName);
    }

    /// <summary>
    /// NPCName of the prefab whose stable key, derived like the export
    /// pipeline and EntityRegistry do, equals <paramref name="stableKey"/>.
    /// </summary>
    private static string? FindPrefabNpcName(List<GameObject>? spawns, string stableKey)
    {
        if (spawns == null)
            return null;
        foreach (var prefab in spawns)
        {
            if (prefab == null)
                continue;
            var prefabKey = Data.CharacterStableKey.FromObjectName(prefab.name);
            if (!string.Equals(prefabKey, stableKey, System.StringComparison.OrdinalIgnoreCase))
                continue;
            var npc = prefab.GetComponent<NPC>();
            if (npc != null && !string.IsNullOrWhiteSpace(npc.NPCName))
                return npc.NPCName;
        }
        return null;
    }

    /// <summary>
    /// Real seconds until the SpawnPoint may spawn again. SpawnPoint.Update
    /// subtracts 60 × SpawnTimeMod ticks per second while it can spawn.
    /// </summary>
    public static float GetRespawnSeconds(SpawnPoint sp)
    {
        float tickRate = 60f * (GameData.GM != null ? GameData.GM.SpawnTimeMod : 1f);
        return tickRate > 0f ? sp.actualSpawnDelay / tickRate : 0f;
    }

    private SpawnInfo ClassifySpawnPoint(SpawnPoint sp, in SpawnTarget target)
    {
        return GetPhase(sp, target) switch
        {
            SpawnPointPhase.TargetAlive => new SpawnInfo(
                SpawnState.Alive,
                sp,
                sp.SpawnedNPC,
                target: target
            ),
            SpawnPointPhase.OtherAlive => new SpawnInfo(SpawnState.OtherAlive, sp, target: target),
            SpawnPointPhase.Withheld => new SpawnInfo(SpawnState.Withheld, sp, target: target),
            SpawnPointPhase.NightLocked => new SpawnInfo(
                SpawnState.NightLocked,
                sp,
                target: target
            ),
            SpawnPointPhase.Populating => new SpawnInfo(SpawnState.Populating, sp, target: target),
            _ => new SpawnInfo(
                SpawnState.Dead,
                sp,
                respawnSeconds: GetRespawnSeconds(sp),
                target: target
            ),
        };
    }

    /// <summary>
    /// SpawnPoint.Update stops a point for good once any of its
    /// StopIfQuestComplete quests is completed and its timer runs out.
    /// </summary>
    private static bool IsStopQuestCompleted(SpawnPoint sp)
    {
        var quests = sp.StopIfQuestComplete;
        if (quests == null || quests.Count == 0 || GameData.CompletedQuests == null)
            return false;
        foreach (var quest in quests)
        {
            if (quest != null && GameData.CompletedQuests.Contains(quest.DBName))
                return true;
        }
        return false;
    }

    private static string? FindOnlySpawnName(SpawnPoint sp)
    {
        string? only = null;
        if (!CollectOnlySpawnName(sp.CommonSpawns, ref only))
            return null;
        if (!CollectOnlySpawnName(sp.RareSpawns, ref only))
            return null;
        return only;
    }

    /// <summary>Returns false as soon as a second distinct NPC name appears.</summary>
    private static bool CollectOnlySpawnName(List<GameObject>? spawns, ref string? only)
    {
        if (spawns == null)
            return true;
        foreach (var prefab in spawns)
        {
            if (prefab == null)
                continue;
            var npc = prefab.GetComponent<NPC>();
            if (npc == null || string.IsNullOrWhiteSpace(npc.NPCName))
                continue;
            var name = npc.NPCName.Trim();
            if (only == null)
                only = name;
            else if (!string.Equals(only, name, System.StringComparison.OrdinalIgnoreCase))
                return false;
        }
        return true;
    }

    /// <summary>
    /// Find a live NPC matching the expected name within proximity of the
    /// static spawn position. Uses the name cache built during Rebuild.
    /// Destroyed NPCs (Unity-null) and bodies count as died. An ore node stays,
    /// because it has its own state.
    /// </summary>
    private NPC? FindDirectlyPlacedNPC(
        float x,
        float y,
        float z,
        string expectedName,
        ref bool switchedOff,
        ref bool died
    )
    {
        if (!_npcByName.TryGetValue(expectedName.Trim().ToLowerInvariant(), out var candidates))
            return null;

        var target = new Vector3(x, y, z);
        foreach (var (npc, place) in candidates)
        {
            // Unity fake-null: destroyed since Rebuild
            bool isGone = npc == null;
            var position = isGone ? place : npc!.transform.position;
            if (!DirectPlacementPolicy.IsSamePlacement((position - target).sqrMagnitude))
                continue;
            if (isGone || npc!.GetComponent<MiningNode>() == null && !IsAlive(npc))
            {
                died = true;
                continue;
            }
            if (npc.gameObject.activeInHierarchy)
                return npc;
            switchedOff = true;
            if (!_switchedOff.Contains(npc))
                _switchedOff.Add(npc);
        }
        return null;
    }

    /// <summary>Whether a script has switched a character on again that was off when asked for.</summary>
    public bool HasReturned()
    {
        for (int i = 0; i < _switchedOff.Count; i++)
        {
            if (_switchedOff[i] != null && !_switchedOff[i].gameObject.activeInHierarchy)
                continue;
            _switchedOff.RemoveAt(i);
            return true;
        }
        return false;
    }

    private static bool IsAlive(NPC npc)
    {
        var character = npc.GetComponent<Character>();
        return character == null || character.Alive;
    }

    // ── Mining node helpers ─────────────────────────────────────────
    // Canonical mining state logic lives in MiningNodeTracker.

    public static bool IsMiningNodeMined(MiningNode node) => MiningNodeTracker.IsMined(node);

    public static float GetMiningNodeRespawnSeconds(MiningNode node) =>
        MiningNodeTracker.GetRemainingSeconds(node) ?? 0f;
}
