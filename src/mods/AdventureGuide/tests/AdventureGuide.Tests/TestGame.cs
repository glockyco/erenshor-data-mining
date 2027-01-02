using AdventureGuide.Config;
using AdventureGuide.Core;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>A character to start with: everything that the guide can know about one.</summary>
internal sealed record TestPlayer(
    string Name,
    int Level,
    string Scene,
    string[] Active,
    string[] Completed,
    Dictionary<string, int> Bags,
    Dictionary<string, int> Worn,
    Dictionary<string, string> Table,
    bool Claimed,
    string[] Tracked
);

/// <summary>
/// The game around the guide, in the static state where the mod reads it: bags,
/// quests, keys, standings and the living characters, ore nodes and corpses of
/// one zone. Each change runs the mod's own Harmony patches, as in the game.
///
/// It follows the game's code and scenes, as the work log of the speed releases
/// lists. What it leaves out: characters never walk by themselves, a rare spawn is
/// as likely as a common one, and every item stacks.
/// </summary>
internal sealed class TestGame : IDisposable
{
    private readonly GuideData _data;
    private readonly Dictionary<string, string> _itemNames = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, string> _characterNames = new(
        StringComparer.OrdinalIgnoreCase
    );
    private readonly Dictionary<string, Item> _items = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, GameObject> _prefabs = new();
    private readonly List<(PositionedSource Place, string Name, string Item)> _objects = [];
    private Inventory _inventory = new();
    private TreasureHunting _hunt = new();
    private int _deaths;
    private CorpseData? _zoneChest;
    private readonly List<RotChest> _chests = [];

    /// <summary>The characters in the scene whose Start has not run yet.</summary>
    private readonly List<NPC> _waiting = [];
    private readonly Dictionary<ItemBag, string> _pickups = [];

    /// <summary>The characters that belong to the furniture of a room, with its slot and item.</summary>
    private readonly List<(GameObject Body, string Slot, string Item)> _furniture = [];

    // Every source of a faction shares its standing, so it has to go back after the test.
    private readonly Dictionary<string, bool> _newStandings;

    public string Scene { get; private set; } = "";

    /// <summary>The name that Unity gives for the scene, which is null before the first one.</summary>
    public string? SceneName => Scene.Length == 0 ? null : Scene;

    /// <summary>The dead whose places are still empty.</summary>
    public List<NPC> Dead { get; } = [];

    /// <summary>The bodies that still lie there.</summary>
    public List<NPC> Bodies { get; } = [];
    public List<NPC> Scripted { get; } = [];

    /// <summary>The characters that the scene itself holds, also those that are switched off.</summary>
    public List<NPC> Placed { get; } = [];
    public List<MiningNode> Nodes { get; } = [];
    public IEnumerable<SpawnPoint> Points => SpawnPointManager.SpawnPointsInScene;
    public IReadOnlyCollection<ItemBag> Pickups => _pickups.Keys;

    /// <summary>Items that quests, recipes and doors ask for.</summary>
    public string[] Mentioned { get; }

    /// <summary>
    /// A chest in every zone with a part of the items that quests need. With all of
    /// them, the arrow would always lead to the chest.
    /// </summary>
    public LootTable Chest { get; private set; } = new();

    /// <summary>Raised when a zone has loaded, before its characters appear.</summary>
    public event Action<string>? SceneLoaded;

    /// <summary>A game in the zone of the player.</summary>
    public TestGame(GuideData data, TestPlayer player)
        : this(data)
    {
        CreateManagers();
        Become(player, slot: 0);
        PlaceScene(player.Scene);
        SpawnChests();
    }

    /// <summary>The game as BepInEx starts the mod, before the first scene.</summary>
    public TestGame(GuideData data)
    {
        _data = data;
        FailureGuard.Reset();
        AdventureGuideLog.Current = new StrictLog();
        _newStandings = data.Standings.ToDictionary(
            known => known.Key,
            known => known.Value.IsPeaceful
        );
        foreach (var quest in data.All)
        {
            foreach (var item in quest.RequiredItems ?? [])
                Read(item.Sources, item.ItemStableKey, item.ItemName);
            foreach (var step in quest.Steps ?? [])
                if (step is { TargetType: "item", TargetKey: not null, TargetName: not null })
                    Read(step.Sources, step.TargetKey, step.TargetName);
                else if (step is { TargetType: "character", TargetKey: not null })
                    _characterNames[step.TargetKey] = step.TargetName ?? step.Description;
        }
        foreach (var (key, item) in data.GateItems)
            Read(item.Sources, key, item.Name);
        Mentioned = [.. _itemNames.Keys.Order(StringComparer.Ordinal)];

        // The same time for each game, so that no test depends on those before it.
        Time.realtimeSinceStartup = 100f;
        DropManagers();
        GameData.Time = null!;
        GameData.CurrentCharacterSlot = null;
        GameData.HasQuest = [];
        GameData.CompletedQuests = [];
        GameData.Keyring = [];
        GameData.ReliqDest = null;
        GameData.AccountClaimedReliquary = false;
        GlobalFactionManager.AllFactions = [];
    }

    /// <summary>
    /// The character selection brings the player's body, the bags and all managers. They
    /// stay through all zones.
    /// </summary>
    private void CreateManagers()
    {
        GameData.PlayerControl = new Component();
        GameData.GameCamPos = new GameObject().transform;
        GameData.GameCamPos.gameObject.Add(new Camera());
        GameData.PlayerStats = new Stats();
        GameData.Time = new GameClock();
        GameData.PlayerInv = _inventory = new Inventory();
        GameData.PlanningUI = new PlanningTableUI();
        var manager = new GameObject();
        GameData.GM = manager.Add(new GameManager());
        _hunt = manager.Add(new TreasureHunting());
        GlobalFactionManager.AllFactions =
        [
            .. _newStandings.Select(faction => new NPCFaction { REFNAME = faction.Key }),
        ];
        GameData.CurrentCharacterSlot = null;
    }

    /// <summary>
    /// The menu destroys them. The quests and keys of the last character stay, and so do the
    /// clock's numbers.
    /// </summary>
    private static void DropManagers()
    {
        GameData.PlayerControl = null;
        GameData.GameCamPos = null;
        GameData.PlayerStats = null;
        GameData.PlayerInv = null;
        GameData.PlanningUI = null;
        GameData.GM = null;
    }

    /// <summary>What the character selection reads from the save of a slot.</summary>
    private void Become(TestPlayer player, int slot)
    {
        GameData.CurrentCharacterSlot = new CharacterSlot { index = slot, CharName = player.Name };
        GameData.PlayerInv = _inventory = new Inventory();
        _inventory.CharmSlot = EmptySlot();
        _inventory.AuraSlot = EmptySlot();
        OnCursor = null;
        GameData.PlanningUI = new PlanningTableUI();
        foreach (var field in typeof(PlanningTableUI).GetFields())
            Slot(field.Name).MyItem = _inventory.Empty;
        SpawnPointManager.AllSavePoints.Clear();
        CorpseDataManager.AllCorpseData.Clear();
        GameData.AccountClaimedReliquary = player.Claimed;
        GameData.ReliqDest = null;
        GameData.ReliqLanding = default;
        GameData.HasQuest = [.. player.Active];
        GameData.CompletedQuests = [.. player.Completed];
        GameData.Keyring = [];
        GameData.PlayerStats!.Level = player.Level;
        GameData.PlayerStats.CharacterClass = new Class { ClassName = "Druid" };
        foreach (var faction in GlobalFactionManager.AllFactions)
            faction.Value = _newStandings[faction.REFNAME] ? 1f : -1f;
        foreach (var (place, item) in player.Table)
            Slot(place).MyItem = ItemOf("item:" + item);
        foreach (var (key, count) in player.Bags)
            SetCount(key, count);
        foreach (var (key, _) in player.Worn)
            Put(_inventory.EquipmentSlots, key, 1);
    }

    public void ShowMenu()
    {
        Enter("Menu");
        DropManagers();
    }

    public void ShowCharacters()
    {
        Enter("LoadScene");
        CreateManagers();
    }

    public void Choose(TestPlayer player, int slot)
    {
        Become(player, slot);
        Enter(player.Scene);
    }

    public void LogOut() => ShowMenu();

    public void LogIn(TestPlayer player, int slot)
    {
        ShowCharacters();
        Choose(player, slot);
    }

    /// <summary>
    /// Run what is meant to fail. Returns how often the mod reported it. Everywhere else
    /// a failure that the mod catches fails the test.
    /// </summary>
    public int Failures(Action run)
    {
        var strict = AdventureGuideLog.Current;
        var log = new CountingLogger();
        AdventureGuideLog.Current = log;
        run();
        AdventureGuideLog.Current = strict;
        FailureGuard.Reset();
        return log.Errors;
    }

    private sealed class StrictLog : IModLogger
    {
        public void LogDebug(string message) { }

        public void LogInfo(string message) { }

        public void LogWarning(string message) { }

        public void LogError(string message) => throw new InvalidOperationException(message);

        public void LogError(string message, Exception exception) =>
            throw new InvalidOperationException(message, exception);
    }

    public void Dispose()
    {
        FailureGuard.Reset();
        AdventureGuideLog.Reset();
        ClearScene();
        SpawnPointManager.AllSavePoints.Clear();
        CorpseDataManager.AllCorpseData.Clear();
        GameData.PlanningUI = null;
        GameData.PlayerInv = null;
        GameData.CurrentCharacterSlot = null;
        GameData.AccountClaimedReliquary = false;
        GameData.ReliqDest = null;
        GameData.ReliqLanding = default;
        GameData.HasQuest = null;
        GameData.CompletedQuests = null;
        GameData.Keyring = null;
        GameData.PlayerControl = null;
        GameData.GameCamPos = null;
        GameData.PlayerStats = null;
        GameData.GM = null;
        GameData.Time = new GameClock();
        GlobalFactionManager.AllFactions = [];
        foreach (var (faction, peaceful) in _newStandings)
            _data.Standings[faction].Update(peaceful ? 1f : -1f);
    }

    private void Read(List<ItemSource>? sources, string item, string name)
    {
        _itemNames[item] = name;
        foreach (var source in sources ?? [])
        {
            if (source.SourceKey != null && source.Name != null)
                _characterNames[source.SourceKey] = source.Name;
            if (PositionedSource.TryCreate(source, out var place) && !place.IsZoneWide)
                _objects.Add((place, source.Name ?? name, item));
            if (source is { Type: "ingredient", ItemStableKey: not null, Name: not null })
                Read(source.Children, source.ItemStableKey, source.Name);
            else if (source is { Type: "item_use", SourceKey: not null, Name: not null })
                Read(source.Children, source.SourceKey, source.Name);
            else
                Read(source.Children, item, name);
        }
    }

    // ── Time and place ──────────────────────────────────────────────

    /// <summary>A frame of the game, which plays before the mod's.</summary>
    public void Wait(float seconds)
    {
        Time.frameCount++;
        Time.deltaTime = seconds;
        Time.realtimeSinceStartup += seconds;
        StartWaiting();
        var points = SpawnPointManager.SpawnPointsInScene;
        for (int i = 0; i < points.Count; i++)
            Update(points[i], seconds);
        for (int i = Bodies.Count - 1; i >= 0; i--)
            if ((Bodies[i].rotTimer -= 60f * seconds) <= 0f)
            {
                UnityEngine.Object.Destroy(Bodies[i].gameObject);
                Bodies.RemoveAt(i);
            }
        for (int i = _chests.Count - 1; i >= 0; i--)
            if ((_chests[i].rotTimer -= 50f * seconds) <= 0f)
            {
                UnityEngine.Object.Destroy(_chests[i].gameObject);
                _chests.RemoveAt(i);
            }
    }

    /// <summary>SpawnPoint.Update of the game.</summary>
    private void Update(SpawnPoint point, float seconds)
    {
        if (!point.gameObject.activeInHierarchy)
            return;
        int hour = GameData.Time.GetHour();
        if (point.actualSpawnDelay > 0f)
        {
            if (point.canSpawn)
                point.actualSpawnDelay -= 60f * seconds * GameData.GM!.SpawnTimeMod;
            else if (point.SpawnUponQuestComplete is { } start && IsDone(start))
                point.canSpawn = true;
        }
        if (point.actualSpawnDelay <= 0f)
        {
            if (point.StopIfQuestComplete.Exists(IsDone))
            {
                point.actualSpawnDelay = 1f;
                point.canSpawn = false;
                return;
            }
            if (
                (point.SpawnedNPC == null || !point.SpawnedNPC.GetComponent<Character>()!.Alive)
                && point.canSpawn
                && (!point.NightSpawn || hour > 22 || hour < 4)
            )
                Spawn(point);
        }
        // Night spawns leave by day, and nobody calls that a death.
        if (point.NightSpawn && hour > 6 && hour < 23 && point.SpawnedNPC != null)
        {
            NPCTable.LiveNPCs.Remove(point.SpawnedNPC);
            Bodies.Remove(point.SpawnedNPC);
            UnityEngine.Object.Destroy(point.SpawnedNPC.gameObject);
            Reset(point);
        }
    }

    private static bool IsDone(Quest quest) => GameData.CompletedQuests!.Contains(quest.DBName);

    public void StandAt(Vector3 position) => GameData.PlayerControl!.transform.position = position;

    private void ClearScene()
    {
        UnityEngine.Object.SceneObjects.Clear();
        NPCTable.LiveNPCs.Clear();
        SpawnPointManager.SpawnPointsInScene.Clear();
        Dead.Clear();
        Bodies.Clear();
        Scripted.Clear();
        Placed.Clear();
        Nodes.Clear();
        _waiting.Clear();
        _pickups.Clear();
        _chests.Clear();
        _furniture.Clear();
    }

    /// <summary>
    /// Load a zone, as SceneChange and the objects' Start methods do. The spawn
    /// points bring their characters one or two seconds later.
    /// </summary>
    public void Enter(string scene)
    {
        Leave();
        PlaceScene(scene);
        SceneLoaded?.Invoke(scene);
        StartWaiting();
        foreach (var point in UnityEngine.Object.FindObjectsOfType<SpawnPoint>())
            Start(point);
        if (_hunt.TreasureZone == scene && scene.Length > 0)
            _hunt.TreasureLoc = new Vector3(scene.Length, 0f, 1f);
        PatchedCalls.Run(typeof(CorpseDataManager), "SpawnAllCorpses", null, [], SpawnChests);
    }

    private void Leave()
    {
        // A body that is gone took its loot with it. The others come back as chests.
        CorpseDataManager.AllCorpseData.RemoveAll(data => data.zone == Scene && data.MyNPC == null);
        foreach (var body in Bodies)
            UnityEngine.Object.Destroy(body.gameObject);
        foreach (var point in Points)
        {
            var saved = SpawnPointManager.AllSavePoints.Find(saved => saved.Identifier == point.ID);
            if (saved == null)
                SpawnPointManager.AllSavePoints.Add(saved = new() { Identifier = point.ID });
            saved.RespawnTimer = point.actualSpawnDelay;
            saved.LastSeen = Time.realtimeSinceStartup;
        }
        _hunt.TreasureLoc = default;
    }

    /// <summary>Put everything into the zone without telling the mod, which hasn't started yet.</summary>
    private void PlaceScene(string scene)
    {
        ClearScene();
        Scene = scene;
        var points = new Dictionary<Vector3, SpawnPoint>();
        foreach (var (key, spawns) in _data.CharacterSpawns)
        foreach (var spawn in spawns)
        {
            // Scripts create these, or the player does by walking up to them.
            if (spawn.Scene != scene || spawn.IsBroughtByScript)
                continue;
            var at = new Vector3(spawn.X, spawn.Y, spawn.Z);
            if (spawn.IsDirectlyPlaced)
                Place(key, spawn, at);
            else
            {
                if (!points.TryGetValue(at, out var point))
                    points[at] = point = CreatePoint(spawn, at);
                point.CommonSpawns.Add(PrefabOf(key));
            }
        }
        foreach (var (place, name, item) in _objects)
        {
            if (place.Scene != scene)
                continue;
            var at = new Vector3(place.X, place.Y, place.Z);
            if (place.Kind == "mining")
            {
                if (Nodes.Exists(node => node.transform.position == at))
                    continue;
                var node = Create("Mineral", "", at).gameObject.Add(new MiningNode());
                node.GetComponent<NPC>()!.NPCName = name;
                UnityEngine.Object.SceneObjects.Add(node);
                Nodes.Add(node);
            }
            else if (
                place.Kind != "planningtable"
                && !_pickups.Keys.Any(known => known.transform.position == at)
            )
            {
                var bag = new GameObject { name = name }.Add(new ItemBag());
                bag.transform.position = at;
                UnityEngine.Object.SceneObjects.Add(bag);
                _pickups[bag] = item;
            }
        }
        if (_zoneChest != null)
            CorpseDataManager.AllCorpseData.Remove(_zoneChest);
        if (GameScene.IsZone(scene))
            CorpseDataManager.AllCorpseData.Add(
                _zoneChest = new CorpseData
                {
                    zone = scene,
                    Loot =
                    [
                        .. Mentioned.Where((_, at) => at % 5 == scene.Length % 5).Select(ItemOf),
                    ],
                }
            );
    }

    private void Place(string key, Data.SpawnPoint spawn, Vector3 at)
    {
        // Characters in the furniture of a room carry its item in the key.
        string name = CharacterStableKey.TryParsePlaced(key, out var placed)
            ? placed.ObjectName
            : key["character:".Length..].Split("@item:")[0];
        var npc = Create(name, key, at);
        Placed.Add(npc);
        var body = npc.gameObject;
        body.activeInHierarchy = !SceneGates.IsOff(spawn.StableKey);
        if (
            spawn.Condition is { } condition
            && _data
                .Conditions[condition]
                .SelectMany(group => group)
                .FirstOrDefault(atom => atom.Kind == GateAtomKind.RoomFurnished)
                is { } room
        )
        {
            _furniture.Add((body, room.Slot!, room.Ref));
            body.activeInHierarchy = IsFurnished(room.Slot!, room.Ref);
        }
    }

    private SpawnPoint CreatePoint(Data.SpawnPoint spawn, Vector3 at)
    {
        var point = new GameObject { name = "Spawn" }.Add(new SpawnPoint());
        point.ID = Scene + at.x + "," + at.y + "," + at.z;
        point.transform.position = at;
        point.NightSpawn = spawn.NightSpawn;
        Quest? Known(string key) =>
            _data.GetByStableKey(key) is { } quest ? new Quest { DBName = quest.DBName } : null;
        if (SceneGates.StartOf(spawn.StableKey) is { } start)
            point.SpawnUponQuestComplete = Known(start);
        point.StopIfQuestComplete.AddRange(
            SceneGates.StopsOf(spawn.StableKey).Select(Known).OfType<Quest>()
        );
        point.gameObject.activeInHierarchy = !SceneGates.IsOff(spawn.StableKey);
        if (
            spawn.Condition is { } condition
            && _data
                .Conditions[condition]
                .SelectMany(group => group)
                .FirstOrDefault(atom => atom.Kind == GateAtomKind.RoomFurnished)
                is { } room
        )
        {
            _furniture.Add((point.gameObject, room.Slot!, room.Ref));
            point.gameObject.activeInHierarchy = IsFurnished(room.Slot!, room.Ref);
        }
        UnityEngine.Object.SceneObjects.Add(point);
        return point;
    }

    private static bool IsFurnished(string slot, string item) =>
        Slot(slot).MyItem is { } there && "item:" + there.name == item;

    /// <summary>CorpseDataManager.SpawnAllCorpses. Each chest holds what a body held.</summary>
    private void SpawnChests()
    {
        foreach (var data in CorpseDataManager.AllCorpseData)
        {
            if (data.zone != Scene)
                continue;
            var chest = new GameObject { name = "Chest" }.Add(new RotChest());
            chest.transform.position = data.pos;
            var loot = chest.gameObject.Add(new LootTable { ActualDrops = [.. data.Loot] });
            UnityEngine.Object.SceneObjects.Add(chest);
            _chests.Add(chest);
            if (data == _zoneChest)
                Chest = loot;
        }
    }

    // ── Characters ──────────────────────────────────────────────────

    private GameObject PrefabOf(string key)
    {
        if (_prefabs.TryGetValue(key, out var prefab))
            return prefab;
        string name = SceneGates.NameOf(CharacterStableKey.Normalize(key));
        prefab = new GameObject { name = name };
        prefab.Add(new NPC { NPCName = _characterNames.GetValueOrDefault(key, name) });
        return _prefabs[key] = prefab;
    }

    private NPC Create(string objectName, string key, Vector3 at)
    {
        var body = new GameObject
        {
            name = objectName,
            scene = new() { name = Scene },
        };
        body.transform.position = at;
        body.Add(new Character());
        var npc = body.Add(
            new NPC { NPCName = _characterNames.GetValueOrDefault(key, objectName) }
        );
        UnityEngine.Object.SceneObjects.Add(npc);
        _waiting.Add(npc);
        return npc;
    }

    /// <summary>Unity calls Start once, in the first frame in which the object is switched on.</summary>
    private void StartWaiting()
    {
        for (int i = _waiting.Count - 1; i >= 0; i--)
        {
            var npc = _waiting[i];
            if (npc != null && !npc.gameObject.activeInHierarchy)
                continue;
            _waiting.RemoveAt(i);
            if (npc != null)
                Start(npc);
        }
    }

    /// <summary>A script switches an object of the scene on or off.</summary>
    public void Switch(GameObject target, bool on)
    {
        target.activeInHierarchy = on;
        StartWaiting();
        if (on && target.GetComponent<SpawnPoint>() is { } point && !Points.Contains(point))
            Start(point);
    }

    /// <summary>SpawnPoint.Start of the game.</summary>
    private static void Start(SpawnPoint point)
    {
        SpawnPointManager.SpawnPointsInScene.Add(point);
        var saved = SpawnPointManager.AllSavePoints.Find(saved => saved.Identifier == point.ID);
        if (saved is { RespawnTimer: > 0f })
            point.actualSpawnDelay =
                saved.RespawnTimer - (Time.realtimeSinceStartup - saved.LastSeen) * 60f;
        // The game draws a number from 60 to 100.
        point.actualSpawnDelay += 60f + Math.Abs(point.transform.position.x) % 40f;
        if (point.SpawnUponQuestComplete is { } start && !IsDone(start))
        {
            point.canSpawn = false;
            point.actualSpawnDelay = 1f;
        }
    }

    private static void Start(NPC npc)
    {
        PatchedCalls.Run(typeof(NPC), "Start", npc, [], () => npc.gameObject.name = npc.NPCName);
        if (npc.GetComponent<MiningNode>() is { } node)
            PatchedCalls.Run(typeof(MiningNode), "Start", node, []);
    }

    /// <summary>Let the spawn point bring its next character now.</summary>
    public void Spawn(SpawnPoint point)
    {
        if (point.CommonSpawns.Count == 0)
            return;
        NPC? npc = null;
        PatchedCalls.Run(typeof(SpawnPoint), "SpawnNPC", point, [], () =>
        {
            // Points with the same table start with different characters.
            int at = point.SpawnIteration + (int)Math.Abs(point.transform.position.x);
            var prefab = point.CommonSpawns[at % point.CommonSpawns.Count];
            npc = Create(prefab.name + "(Clone)", "", point.transform.position);
            npc.NPCName = prefab.GetComponent<NPC>()!.NPCName;
            npc.InitNewNPC(point);
            if (point.SpawnedNPC != null)
                Dead.Remove(point.SpawnedNPC);
            point.SpawnedNPC = npc;
            point.MyNPCAlive = true;
            point.SpawnIteration++;
            NPCTable.LiveNPCs.Add(npc);
        });
        StartWaiting();
    }

    /// <summary>
    /// Character.DoDeath of the game. A corpse with items stays, and the spawn point
    /// starts to wait before the call ends.
    /// </summary>
    public void Kill(NPC npc, params string[] drops)
    {
        PatchedCalls.Run(typeof(Character), "DoDeath", npc.GetComponent<Character>(), [], () =>
        {
            npc.GetComponent<Character>()!.Alive = false;
            NPCTable.LiveNPCs.Remove(npc);
            if (Points.FirstOrDefault(point => point.SpawnedNPC == npc) is { } point)
            {
                point.MyNPCAlive = false;
                Dead.Add(npc);
                Reset(point);
            }
            var loot = npc.gameObject.Add(
                new LootTable { ActualDrops = [.. drops.Select(ItemOf)] }
            );
            if (drops.Length > 0)
                CorpseDataManager.AllCorpseData.Add(
                    new CorpseData
                    {
                        MyNPC = npc,
                        zone = Scene,
                        pos = npc.transform.position,
                        Loot = [.. loot.ActualDrops],
                    }
                );
        });
        Bodies.Add(npc);
        Scripted.Remove(npc);
    }

    private void Reset(SpawnPoint point) =>
        PatchedCalls.Run(typeof(SpawnPoint), "ResetSpawnPoint", point, [], () =>
            // No two die at the same moment, so each waits a little longer than the last.
            point.actualSpawnDelay = 600f * 60f + ++_deaths
        );

    /// <summary>SimPlayerTracking.SpawnMeInGame. The clone has its own name before it starts.</summary>
    public NPC ArriveSimPlayer(string name, Vector3 at)
    {
        var npc = Create(name + "(Clone)", "", at);
        npc.gameObject.Add(new SimPlayer());
        npc.gameObject.name = npc.NPCName = name;
        StartWaiting();
        return npc;
    }

    /// <summary>
    /// A script creates a character or chest, such as an arena fighter. The game keeps
    /// these out of its table of living characters.
    /// </summary>
    public NPC Appear(string key)
    {
        var spawn = _data
            .CharacterSpawns[key]
            .Find(spawn => spawn.Scene == Scene && spawn.IsBroughtByScript)!;
        var npc = Create(
            PrefabOf(key).name + "(Clone)",
            key,
            new Vector3(spawn.X, spawn.Y, spawn.Z)
        );
        Scripted.Add(npc);
        StartWaiting();
        return npc;
    }

    /// <summary>A script takes a character away, which no patch hears of.</summary>
    public void Vanish(NPC npc)
    {
        Scripted.Remove(npc);
        UnityEngine.Object.Destroy(npc.gameObject);
    }

    /// <summary>Take an item out of a body or chest, as the loot window does when it closes.</summary>
    public void Take(LootTable from, string key)
    {
        PatchedCalls.Run(typeof(LootTable), "ReturnLoot", from, [], () =>
            from.ActualDrops.Remove(ItemOf(key))
        );
        foreach (var data in CorpseDataManager.AllCorpseData)
            if (data.MyNPC != null && data.MyNPC.GetComponent<LootTable>() == from)
                data.Loot = [.. from.ActualDrops];
        if (from.ActualDrops.Count > 0)
            return;
        // What is empty rots away at once.
        if (from.GetComponent<NPC>() is { } body)
            body.rotTimer = 5f;
        if (from.GetComponent<RotChest>() is { } chest)
            chest.rotTimer = 1f;
    }

    // ── Items ───────────────────────────────────────────────────────

    private Item ItemOf(string key)
    {
        if (!_items.TryGetValue(key, out var item))
            _items[key] = item = new Item
            {
                name = key["item:".Length..],
                ItemName = _itemNames.GetValueOrDefault(key, key),
            };
        return item;
    }

    private ItemIcon EmptySlot() => new() { MyItem = _inventory.Empty, Quantity = 1 };

    private static string KeyOf(ItemIcon icon) => "item:" + icon.MyItem!.name;

    public IEnumerable<string> Held =>
        _inventory.StoredSlots.Where(slot => slot.MyItem != _inventory.Empty).Select(KeyOf);

    /// <summary>The item that the player moves with the mouse. It is in no slot then.</summary>
    public (string Key, int Count)? OnCursor { get; private set; }

    /// <summary>
    /// The slots never move or vanish, and an empty one holds the item "Empty". A
    /// real bag has fewer than this one can need.
    /// </summary>
    private void Put(List<ItemIcon> slots, string key, int count)
    {
        var slot = slots.Find(slot => slot.MyItem == ItemOf(key))
            ?? slots.Find(slot => slot.MyItem == _inventory.Empty);
        if (slot == null)
            slots.Add(slot = EmptySlot());
        (slot.MyItem, slot.Quantity) = count > 0 ? (ItemOf(key), count) : (_inventory.Empty, 1);
    }

    private void SetCount(string key, int count) => Put(_inventory.StoredSlots, key, count);

    public int CountOf(string key) =>
        _inventory.StoredSlots.Find(slot => slot.MyItem == ItemOf(key))?.Quantity ?? 0;

    public void Loot(string key, int count = 1) => SetCount(key, CountOf(key) + count);

    public void Lose(string key) => SetCount(key, 0);

    /// <summary>Take an item from the bag onto the cursor, or put it back into the bag.</summary>
    public void Move(string key)
    {
        if (OnCursor is { } held)
        {
            OnCursor = null;
            Loot(held.Key, held.Count);
            return;
        }
        OnCursor = (key, CountOf(key));
        Lose(key);
    }

    /// <summary>ItemBag.PickUp of the game puts the item on the cursor.</summary>
    public void PickUp(ItemBag bag)
    {
        if (OnCursor != null)
            return;
        OnCursor = (_pickups[bag], 1);
        _pickups.Remove(bag);
        UnityEngine.Object.Destroy(bag.gameObject);
    }

    /// <summary>The player moves items to other slots, which changes no count.</summary>
    public void SortBag()
    {
        var slots = _inventory.StoredSlots;
        for (int i = 0; i < slots.Count / 2; i++)
        {
            var (a, b) = (slots[i], slots[^(i + 1)]);
            (a.MyItem, a.Quantity, b.MyItem, b.Quantity) = (
                b.MyItem,
                b.Quantity,
                a.MyItem,
                a.Quantity
            );
        }
    }

    /// <summary>Put an item on, or take it off when it is worn.</summary>
    public void Wear(string key) =>
        Put(
            _inventory.EquipmentSlots,
            key,
            _inventory.EquipmentSlots.Exists(slot => slot.MyItem == ItemOf(key)) ? 0 : 1
        );

    /// <summary>The same for the charm slot, which the game's item checks leave out.</summary>
    public void Charm(string key) =>
        _inventory.CharmSlot!.MyItem =
            _inventory.CharmSlot.MyItem == _inventory.Empty ? ItemOf(key) : _inventory.Empty;

    private static ItemIcon Slot(string name) =>
        (ItemIcon)typeof(PlanningTableUI).GetField(name)!.GetValue(GameData.PlanningUI)!;

    /// <summary>Put an item into the planning table, or empty the slot when it is there.</summary>
    public void Furnish(string slot, string key)
    {
        var icon = Slot(slot);
        icon.MyItem = icon.MyItem == ItemOf(key) ? _inventory.Empty : ItemOf(key);
        // PlanningTable.ExecuteBuild
        foreach (var (body, room, item) in _furniture)
            if (room == slot)
                Switch(body, IsFurnished(room, item));
    }

    // ── Quests and the rest of the character ────────────────────────

    public void Accept(string dbName) =>
        PatchedCalls.Run(typeof(GameData), "AssignQuest", null, [dbName], () =>
        {
            if (!GameData.HasQuest!.Contains(dbName) && !GameData.CompletedQuests!.Contains(dbName))
                GameData.HasQuest.Add(dbName);
        });

    /// <summary>Hand a quest in. The game can hand out the next one before the call ends.</summary>
    public void Finish(string dbName) =>
        PatchedCalls.Run(typeof(GameData), "FinishQuest", null, [dbName], () =>
        {
            if (GameData.CompletedQuests!.Contains(dbName))
                return;
            FinishByScript(dbName);
            if (
                _data.GetByDBName(dbName)?.Rewards?.NextQuestStableKey is { } key
                && _data.GetByStableKey(key) is { } next
            )
                Accept(next.DBName);
        });

    /// <summary>GameData.CloseQuestline and some events write to the lists themselves.</summary>
    public void FinishByScript(string dbName)
    {
        GameData.HasQuest!.Remove(dbName);
        if (!GameData.CompletedQuests!.Contains(dbName))
            GameData.CompletedQuests.Add(dbName);
    }

    public void SetStanding(string faction, float value) =>
        GlobalFactionManager.AllFactions.Find(known => known.REFNAME == faction)!.Value = value;

    /// <summary>An empty scene ends the hunt. Without a position, only its zone is known.</summary>
    public void Hunt(string scene, Vector3 position = default)
    {
        _hunt.TreasureZone = scene;
        _hunt.TreasureLoc = position;
    }
}
