using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// Tracks native quest state and projects completion through common encounter bindings.
/// </summary>
public sealed class QuestStateTracker
{
    private readonly IQuestGameState _gameState;
    private readonly IReadOnlyDictionary<string, FactionStanding> _standings;
    private readonly HashSet<string> _activeQuests = new(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> _completedQuests = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<ImplicitQuest> _implicitQuests = new();
    private readonly HashSet<string> _implicitlyActiveQuests = new(
        StringComparer.OrdinalIgnoreCase
    );

    // Bags and equipment slots together, as the game's own item checks count.
    private readonly Dictionary<string, int> _inventoryCache = new(
        StringComparer.OrdinalIgnoreCase
    );
    private readonly Dictionary<string, int> _equippedCache = new(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> _repeatableQuests = new(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> _otherWornItems = new(StringComparer.OrdinalIgnoreCase);
    private (int Active, int Completed) _questListLengths;
    private bool _dirty = true;
    private bool _inventoryChanged;
    private NavigationHistory? _history;
    private int _keyringCount;
    private bool _accountClaimed;
    private string? _returnZone;
    private UnityEngine.Vector3? _returnLanding;
    private int _playerLevel;

    public int Version { get; private set; }
    public string CurrentZone { get; private set; } = "";
    public string? SelectedQuestKey { get; set; }

    /// <summary>The Reliquary rooms' furniture, which decides where furnishings stand.</summary>
    public ReliquaryFurnishings Furnishings { get; }
    public GateConditions Gates { get; }

    internal TreasureHunt TreasureHunt { get; } = new();
    internal event Action<TreasureHuntChange>? TreasureHuntChanged;

    /// <summary>
    /// <see cref="CountItem"/> as a delegate created once. Converting the
    /// method group at each call allocates, and Update runs every frame.
    /// </summary>
    internal Func<string, int> CountItemDelegate { get; }

    /// <summary>Raised after the planning table's rooms change, once Version moved.</summary>
    public event Action? FurnishingsChanged;

    /// <summary>
    /// Raised by <see cref="Update"/> once for all inventory changes since the
    /// last tick. Looting or a trade changes several slots at once, and the
    /// game reports some changes twice while the bag is open.
    /// </summary>
    public event Action? InventoryChanged;

    /// <summary>A key joined or left the keyring, which can open or close door gates.</summary>
    public event Action? KeyringChanged;

    /// <summary>Supported account or character primitives changed after Version moved.</summary>
    public event Action? PrimitiveStateChanged;

    /// <summary>The game's quest lists changed without a call the patches see.</summary>
    public event Action? QuestListsChanged;

    /// <summary>
    /// Zone crossings from the current zone to a scene, with locked ways far
    /// behind open ones. The navigation supplies it, so that the step logic
    /// can prefer the nearest of several places.
    /// </summary>
    internal Func<string, int> RouteCost { get; set; } = _ => int.MaxValue;

    public QuestStateTracker(GuideData data)
        : this(data, LiveQuestGameState.Instance) { }

    internal QuestStateTracker(GuideData data, IQuestGameState gameState)
    {
        CountItemDelegate = CountItem;
        _gameState = gameState;
        _standings = data.Standings;
        Furnishings = new ReliquaryFurnishings();
        Gates = new GateConditions(data, new GameGateFacts(this));
        _keyringCount = GameData.Keyring?.Count ?? 0;
        CapturePrimitiveState();

        foreach (var quest in data.All)
        {
            if (quest.Flags is { Repeatable: true })
                _repeatableQuests.Add(quest.DBName);
            if (!quest.IsImplicit || quest.Steps is not { Count: > 0 })
                continue;
            _implicitQuests.Add(new ImplicitQuest(quest.DBName, EndingScenes(quest, data)));
        }
    }

    public void OnCharacterLoaded() => SyncFromGameData();

    public void SetHistory(NavigationHistory history) => _history = history;

    public void SelectQuest(QuestEntry quest)
    {
        if (string.Equals(quest.DBName, SelectedQuestKey, StringComparison.OrdinalIgnoreCase))
            return;
        _history?.Navigate(
            new NavigationHistory.PageRef(NavigationHistory.PageType.Quest, quest.DBName)
        );
        SelectedQuestKey = quest.DBName;
    }

    public IReadOnlyCollection<string> ActiveQuests => _activeQuests;
    public IReadOnlyCollection<string> CompletedQuests => _completedQuests;

    public QuestRuntimeStatus GetStatus(QuestEntry quest)
    {
        if (Gates.IsProjectedQuestCompleted(quest))
            return QuestRuntimeStatus.Completed;
        // A script can complete a quest and leave it in the journal's list.
        if (_completedQuests.Contains(quest.DBName))
            return QuestRuntimeStatus.Completed;
        if (_activeQuests.Contains(quest.DBName))
            return QuestRuntimeStatus.Active;
        EnsureCacheCurrent();
        return _implicitlyActiveQuests.Contains(quest.DBName)
            ? QuestRuntimeStatus.ImplicitlyActive
            : QuestRuntimeStatus.Available;
    }

    public bool IsActive(QuestEntry quest) => GetStatus(quest) == QuestRuntimeStatus.Active;

    public bool IsActionable(QuestEntry quest)
    {
        var status = GetStatus(quest);
        return status is QuestRuntimeStatus.Active or QuestRuntimeStatus.ImplicitlyActive;
    }

    public bool IsImplicitlyActive(QuestEntry quest) =>
        GetStatus(quest) == QuestRuntimeStatus.ImplicitlyActive;

    public bool IsCompleted(QuestEntry quest) => GetStatus(quest) == QuestRuntimeStatus.Completed;

    /// <summary>
    /// Whether the player completed the quest and can hand it in again. The
    /// game never puts such a quest back into the journal.
    /// </summary>
    public bool CanRepeat(QuestEntry quest) =>
        quest.Flags is { Repeatable: true } && IsCompleted(quest);

    /// <summary>
    /// Whether the game call that just finished a quest was another round of a
    /// repeatable one, which leaves the game's lists as they were.
    /// </summary>
    internal bool IsAnotherRound(string dbName) =>
        _completedQuests.Contains(dbName) && _repeatableQuests.Contains(dbName);

    /// <summary>Whether nothing is left to do in the quest, now or later.</summary>
    public bool IsFinished(QuestEntry quest) =>
        quest.Flags is not { Repeatable: true } && IsCompleted(quest);

    public bool IsGameQuestCompleted(string dbName) => _completedQuests.Contains(dbName);

    public bool IsGameQuestActive(string dbName) => _activeQuests.Contains(dbName);

    public bool ReadAccountState(string key) => _gameState.ReadAccountState(key);

    public string? ReadCharacterZoneState(string key) => _gameState.ReadCharacterZoneState(key);

    public UnityEngine.Vector3? ReadCharacterPositionState(string key) =>
        _gameState.ReadCharacterPositionState(key);

    public int PlayerLevel => _gameState.PlayerLevel;

    public int MaxLevel => _gameState.MaxLevel;

    public string? PlayerClass => _gameState.PlayerClass;

    public void SyncFromGameData()
    {
        _activeQuests.Clear();
        _completedQuests.Clear();
        _gameState.CopyActiveQuestsTo(_activeQuests);
        _gameState.CopyCompletedQuestsTo(_completedQuests);
        _questListLengths = _gameState.QuestListLengths;

        _dirty = true;
        Version++;
        if (CapturePrimitiveState())
            PrimitiveStateChanged?.Invoke();
    }

    public void OnQuestAssigned(string dbName)
    {
        _activeQuests.Add(dbName);
        _questListLengths = _gameState.QuestListLengths;
        _dirty = true;
        Version++;
    }

    public void OnQuestCompleted(string dbName)
    {
        _activeQuests.Remove(dbName);
        _completedQuests.Add(dbName);
        _questListLengths = _gameState.QuestListLengths;
        _dirty = true;
        Version++;
    }

    public void OnInventoryChanged()
    {
        _inventoryChanged = true;
        _dirty = true;
        Version++;
    }

    /// <summary>The guide has more quests than before, which the list has to show.</summary>
    public void OnQuestsAdded() => Version++;

    public void Update()
    {
        if (_gameState.QuestListLengths != _questListLengths)
        {
            SyncFromGameData();
            QuestListsChanged?.Invoke();
        }
        if (CapturePrimitiveState())
        {
            Version++;
            PrimitiveStateChanged?.Invoke();
        }
        int keyringCount = GameData.Keyring?.Count ?? 0;
        if (keyringCount != _keyringCount)
        {
            _keyringCount = keyringCount;
            Version++;
            KeyringChanged?.Invoke();
        }
        // A furnishing appears or vanishes with its room's set, which changes
        // which sources, targets and markers exist.
        if (Furnishings.Poll())
        {
            Version++;
            FurnishingsChanged?.Invoke();
        }
        var huntChange = TreasureHunt.Poll(CurrentZone);
        if (huntChange != TreasureHuntChange.None)
        {
            Version++;
            TreasureHuntChanged?.Invoke(huntChange);
        }
        if (_inventoryChanged)
        {
            _inventoryChanged = false;
            InventoryChanged?.Invoke();
        }
    }

    public void OnSceneChanged(string sceneName)
    {
        CurrentZone = sceneName;
        SyncFromGameData();
    }

    public int CountItem(string itemStableKey)
    {
        EnsureCacheCurrent();
        return _inventoryCache.TryGetValue(itemStableKey, out int count) ? count : 0;
    }

    /// <summary>How many of the item are in the equipment slots, which <see cref="CountItem"/> includes.</summary>
    public int CountEquipped(string itemStableKey)
    {
        EnsureCacheCurrent();
        return _equippedCache.TryGetValue(itemStableKey, out int count) ? count : 0;
    }

    /// <summary>Whether the player wears the item in any slot, such as a charm or a cosmetic.</summary>
    public bool IsWorn(string itemStableKey) =>
        CountEquipped(itemStableKey) > 0 || _otherWornItems.Contains(itemStableKey);

    private bool CapturePrimitiveState()
    {
        bool claimed = ReadAccountState(EncounterStateKeys.ReliquaryClaimed);
        string? zone = ReadCharacterZoneState(EncounterStateKeys.ReturnZone);
        var landing = ReadCharacterPositionState(EncounterStateKeys.ReturnLanding);
        int level = PlayerLevel;
        bool changed =
            _gameState.UpdateStandings(_standings)
            || claimed != _accountClaimed
            || level != _playerLevel
            || !string.Equals(zone, _returnZone, StringComparison.Ordinal)
            || !SamePosition(landing, _returnLanding);
        _accountClaimed = claimed;
        _returnZone = zone;
        _returnLanding = landing;
        _playerLevel = level;
        return changed;
    }

    private static bool SamePosition(UnityEngine.Vector3? left, UnityEngine.Vector3? right) =>
        left.HasValue == right.HasValue
        && (
            !left.HasValue
            || (
                left.Value.x.Equals(right!.Value.x)
                && left.Value.y.Equals(right.Value.y)
                && left.Value.z.Equals(right.Value.z)
            )
        );

    private void EnsureCacheCurrent()
    {
        if (!_dirty)
            return;
        RebuildInventoryCache();
        RebuildImplicitQuests();
    }

    private void RebuildInventoryCache()
    {
        _inventoryCache.Clear();
        _equippedCache.Clear();
        _otherWornItems.Clear();
        _dirty = false;
        _gameState.CopyInventoryCountsTo(_inventoryCache);
        _gameState.CopyEquippedCountsTo(_equippedCache);
        _gameState.CopyOtherWornItemsTo(_otherWornItems);
        foreach (var (key, count) in _equippedCache)
            _inventoryCache[key] =
                (_inventoryCache.TryGetValue(key, out int bagged) ? bagged : 0) + count;
    }

    private void RebuildImplicitQuests()
    {
        _implicitlyActiveQuests.Clear();
        foreach (var implicitQuest in _implicitQuests)
        {
            if (
                _activeQuests.Contains(implicitQuest.DBName)
                || _completedQuests.Contains(implicitQuest.DBName)
                || !implicitQuest.ActivationScenes.Contains(CurrentZone)
            )
                continue;
            _implicitlyActiveQuests.Add(implicitQuest.DBName);
        }
    }

    /// <summary>Every scene with a place that ends the quest.</summary>
    private static HashSet<string> EndingScenes(QuestEntry quest, GuideData data)
    {
        var scenes = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var last = quest.Steps![^1];
        for (int i = quest.Steps.Count - 1; i >= 0; i--)
        {
            var step = quest.Steps[i];
            if (step != last && (last.OrGroup == null || step.OrGroup != last.OrGroup))
                break;
            if (
                step.TargetType == "character"
                && step.TargetKey != null
                && data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns)
            )
                foreach (var spawn in spawns)
                    scenes.Add(spawn.Scene);
            else if (StepSceneResolver.ResolveScene(quest, step, data) is { } scene)
                scenes.Add(scene);
        }
        return scenes;
    }

    private readonly struct ImplicitQuest
    {
        public readonly string DBName;
        public readonly HashSet<string> ActivationScenes;

        public ImplicitQuest(string dbName, HashSet<string> activationScenes)
        {
            DBName = dbName;
            ActivationScenes = activationScenes;
        }
    }
}
