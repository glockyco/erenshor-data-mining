using AdventureGuide.Data;
using AdventureGuide.Navigation;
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
    private readonly List<(PositionedSource Place, string Name)> _objects = [];
    private Inventory _inventory = new();
    private readonly TreasureHunting _hunt;
    private int _deaths;

    // Every source of a faction shares its standing, so it has to go back after the test.
    private readonly Dictionary<string, bool> _newStandings;

    public string Scene { get; private set; } = "";

    /// <summary>The dead whose places are still empty.</summary>
    public List<NPC> Dead { get; } = [];
    public List<NPC> Scripted { get; } = [];
    public List<MiningNode> Nodes { get; } = [];
    public IEnumerable<SpawnPoint> Points => UnityEngine.Object.SceneObjects.OfType<SpawnPoint>();

    /// <summary>Items that quests, recipes and doors ask for.</summary>
    public string[] Mentioned { get; }

    /// <summary>
    /// A chest in every zone with a part of the items that quests need. With all of
    /// them, the arrow would always lead to the chest.
    /// </summary>
    public LootTable Chest { get; private set; } = new();

    /// <summary>Raised when a zone has loaded, before its characters appear.</summary>
    public event Action<string>? SceneLoaded;

    public TestGame(GuideData data, TestPlayer player)
    {
        _data = data;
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
        GameData.PlayerControl = new Component();
        GameData.GameCamPos = new GameObject().transform;
        GameData.GameCamPos.gameObject.Add(new Camera());
        GameData.PlayerStats = new Stats();
        GameData.Time = new GameClock();
        var manager = new GameObject();
        GameData.GM = manager.Add(new GameManager());
        _hunt = manager.Add(new TreasureHunting());
        GlobalFactionManager.AllFactions =
        [
            .. _newStandings.Select(faction => new NPCFaction { REFNAME = faction.Key }),
        ];
        Become(player, slot: 0);
        PlaceScene(player.Scene);
    }

    /// <summary>What the character selection reads from the save of a slot.</summary>
    private void Become(TestPlayer player, int slot)
    {
        GameData.CurrentCharacterSlot = new CharacterSlot { index = slot, CharName = player.Name };
        GameData.PlanningUI = new PlanningTableUI();
        GameData.PlayerInv = _inventory = new Inventory();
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
            _inventory.EquipmentSlots.Add(Icon(key, 1));
    }

    public void LogOut() => Enter("Menu");

    public void LogIn(TestPlayer player, int slot)
    {
        Become(player, slot);
        Enter(player.Scene);
    }

    public void Dispose()
    {
        ClearScene();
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
                _objects.Add((place, source.Name ?? name));
            if (source is { Type: "ingredient", ItemStableKey: not null, Name: not null })
                Read(source.Children, source.ItemStableKey, source.Name);
            else if (source is { Type: "item_use", SourceKey: not null, Name: not null })
                Read(source.Children, source.SourceKey, source.Name);
            else
                Read(source.Children, item, name);
        }
    }

    // ── Time and place ──────────────────────────────────────────────

    public static void Wait(float seconds)
    {
        Time.frameCount++;
        Time.deltaTime = seconds;
        Time.realtimeSinceStartup += seconds;
    }

    public void StandAt(Vector3 position) => GameData.PlayerControl!.transform.position = position;

    private void ClearScene()
    {
        UnityEngine.Object.SceneObjects.Clear();
        NPCTable.LiveNPCs.Clear();
        SpawnPointManager.SpawnPointsInScene.Clear();
        CorpseDataManager.AllCorpseData.Clear();
        Dead.Clear();
        Scripted.Clear();
        Nodes.Clear();
    }

    /// <summary>Load a zone, as SceneManager and the objects' Start methods do.</summary>
    public void Enter(string scene)
    {
        PlaceScene(scene);
        SceneLoaded?.Invoke(scene);
        foreach (var npc in UnityEngine.Object.FindObjectsOfType<NPC>())
            Start(npc);
        foreach (var point in Points.ToList())
            if (point.canSpawn)
                Spawn(point);
        PatchedCalls.Run(typeof(CorpseDataManager), "SpawnAllCorpses", null, []);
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
            if (spawn.Scene != scene || spawn.Activations != null)
                continue;
            var at = new Vector3(spawn.X, spawn.Y, spawn.Z);
            if (CharacterStableKey.TryParsePlaced(key, out var placed))
            {
                Create(placed.ObjectName, key, at);
                continue;
            }
            if (!points.TryGetValue(at, out var point))
            {
                points[at] = point = new GameObject { name = "Spawn" }.Add(new SpawnPoint());
                point.ID = scene + at.x + "," + at.y + "," + at.z;
                point.transform.position = at;
                point.NightSpawn = spawn.NightSpawn;
                UnityEngine.Object.SceneObjects.Add(point);
                SpawnPointManager.SpawnPointsInScene.Add(point);
            }
            point.CommonSpawns.Add(PrefabOf(key));
        }
        foreach (var (place, name) in _objects)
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
            else if (place.Kind != "planningtable")
            {
                var bag = new GameObject { name = name }.Add(new ItemBag());
                bag.transform.position = at;
                UnityEngine.Object.SceneObjects.Add(bag);
            }
        }
        var chest = new GameObject { name = "Chest" }.Add(new RotChest());
        Chest = chest.gameObject.Add(new LootTable());
        Chest.ActualDrops =
        [
            .. Mentioned.Where((_, at) => at % 5 == scene.Length % 5).Select(ItemOf),
        ];
        UnityEngine.Object.SceneObjects.Add(chest);
    }

    // ── Characters ──────────────────────────────────────────────────

    private GameObject PrefabOf(string key)
    {
        if (_prefabs.TryGetValue(key, out var prefab))
            return prefab;
        string name = CharacterStableKey.Normalize(key)["character:".Length..];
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
        return npc;
    }

    private static void Start(NPC npc)
    {
        PatchedCalls.Run(typeof(NPC), "Start", npc, [], () => npc.gameObject.name = npc.NPCName);
        if (npc.GetComponent<MiningNode>() is { } node)
            PatchedCalls.Run(typeof(MiningNode), "Start", node, []);
    }

    public void Spawn(SpawnPoint point)
    {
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
        Start(npc!);
    }

    /// <summary>A death leaves a corpse with the items, and the spawn point starts to wait.</summary>
    public void Kill(NPC npc, params string[] drops)
    {
        PatchedCalls.Run(typeof(Character), "DoDeath", npc.GetComponent<Character>(), [], () =>
        {
            npc.GetComponent<Character>()!.Alive = false;
            NPCTable.LiveNPCs.Remove(npc);
            npc.gameObject.Add(new LootTable { ActualDrops = [.. drops.Select(ItemOf)] });
            CorpseDataManager.AllCorpseData.Add(new CorpseData { MyNPC = npc });
        });
        Dead.Add(npc);
        Scripted.Remove(npc);
        if (Points.FirstOrDefault(point => point.SpawnedNPC == npc) is not { } point)
            return;
        PatchedCalls.Run(typeof(SpawnPoint), "ResetSpawnPoint", point, [], () =>
        {
            point.MyNPCAlive = false;
            // No two die at the same moment, so each waits a little longer than the last.
            point.actualSpawnDelay = 600f * 60f + ++_deaths;
        });
    }

    /// <summary>A script brings a character or chest, such as an arena fighter.</summary>
    public void Appear(string key)
    {
        var spawn = _data.CharacterSpawns[key].Find(spawn => spawn.Scene == Scene)!;
        var npc = Create(
            PrefabOf(key).name + "(Clone)",
            key,
            new Vector3(spawn.X, spawn.Y, spawn.Z)
        );
        NPCTable.LiveNPCs.Add(npc);
        Scripted.Add(npc);
        Start(npc);
    }

    /// <summary>A script takes a character away, which no patch hears of.</summary>
    public void Vanish(NPC npc)
    {
        NPCTable.LiveNPCs.Remove(npc);
        Scripted.Remove(npc);
        UnityEngine.Object.Destroy(npc.gameObject);
    }

    /// <summary>Take an item out of the chest, as the loot window does when it closes.</summary>
    public void TakeFromChest(string key)
    {
        PatchedCalls.Run(typeof(LootTable), "ReturnLoot", Chest, [], () =>
            Chest.ActualDrops.Remove(ItemOf(key))
        );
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

    private ItemIcon Icon(string key, int count) =>
        new() { MyItem = ItemOf(key), Quantity = count };

    private static string KeyOf(ItemIcon icon) => "item:" + icon.MyItem!.name;

    public IEnumerable<string> Held => _inventory.StoredSlots.Select(KeyOf);

    private void SetCount(string key, int count)
    {
        _inventory.StoredSlots.RemoveAll(slot => slot.MyItem == ItemOf(key));
        if (count > 0)
            _inventory.StoredSlots.Add(Icon(key, count));
    }

    public int CountOf(string key) =>
        _inventory.StoredSlots.Find(slot => slot.MyItem == ItemOf(key))?.Quantity ?? 0;

    public void Loot(string key, int count = 1) => SetCount(key, CountOf(key) + count);

    public void Lose(string key) => SetCount(key, 0);

    /// <summary>The player moves items to other slots, which changes no count.</summary>
    public void SortBag() => _inventory.StoredSlots.Reverse();

    /// <summary>Put an item on, or take it off when it is worn.</summary>
    public void Wear(string key)
    {
        if (_inventory.EquipmentSlots.RemoveAll(slot => KeyOf(slot) == key) == 0)
            _inventory.EquipmentSlots.Add(Icon(key, 1));
    }

    /// <summary>The same for the charm slot, which the game's item checks leave out.</summary>
    public void Charm(string key) =>
        _inventory.CharmSlot = _inventory.CharmSlot == null ? Icon(key, 1) : null;

    private static ItemIcon Slot(string name) =>
        (ItemIcon)typeof(PlanningTableUI).GetField(name)!.GetValue(GameData.PlanningUI)!;

    /// <summary>Put an item into the planning table, or empty the slot when it is there.</summary>
    public void Furnish(string slot, string key)
    {
        var icon = Slot(slot);
        icon.MyItem = icon.MyItem == ItemOf(key) ? null : ItemOf(key);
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
