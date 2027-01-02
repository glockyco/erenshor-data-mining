using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// What the game says about the player's quests, items and character, as it was at
/// the last tick. <see cref="Update"/> reads everything at once and compares it, so
/// nobody has to know what a change affects, and nobody sees half of one. Only the
/// hour is read live.
/// </summary>
public sealed class QuestStateTracker
{
    private readonly GuideData _data;
    private readonly IQuestGameState _gameState;
    private readonly IReadOnlyDictionary<string, FactionStanding> _standings;
    private readonly HashSet<string> _activeQuests = new(StringComparer.Ordinal);
    private readonly HashSet<string> _completedQuests = new(StringComparer.Ordinal);
    private readonly List<ImplicitQuest> _implicitQuests = new();
    private readonly HashSet<string> _implicitlyActiveQuests = new(StringComparer.Ordinal);

    private readonly HeldItems _items = new();
    private readonly KeptList _keyring = new();
    private NavigationHistory? _history;
    private bool _accountClaimed;
    private string? _returnZone;
    private UnityEngine.Vector3? _returnLanding;
    private int _playerLevel;
    private string? _playerClass;

    /// <summary>
    /// Whether the last look got through. The game creates its objects one by one, and an
    /// update can change them, so a look can throw after it has taken over a part. Nobody
    /// hears of that part, so the next look that gets through counts as a change.
    /// </summary>
    private bool _isWhole;

    /// <summary>Moves once in each tick in which anything changed that an answer can rest on.</summary>
    public int Version { get; private set; }
    public string CurrentZone { get; private set; } = "";
    public string? SelectedQuestKey { get; set; }

    /// <summary>The Reliquary rooms' furniture, which decides where furnishings stand.</summary>
    public ReliquaryFurnishings Furnishings { get; }
    public GateConditions Gates { get; }

    internal TreasureHunt TreasureHunt { get; }

    /// <summary>
    /// <see cref="CountItem"/> as a delegate created once. Converting the
    /// method group at each call allocates, and Update runs every frame.
    /// </summary>
    internal Func<string, int> CountItemDelegate { get; }

    /// <summary>
    /// Zone crossings from the current zone to a scene, with locked ways far
    /// behind open ones. The navigation supplies it, so that the step logic
    /// can prefer the nearest of several places.
    /// </summary>
    internal Func<string, int> RouteCost { get; set; } = _ => int.MaxValue;

    public QuestStateTracker(GuideData data)
        : this(data, new LiveQuestGameState()) { }

    internal QuestStateTracker(GuideData data, IQuestGameState gameState)
    {
        CountItemDelegate = CountItem;
        _data = data;
        _gameState = gameState;
        TreasureHunt = new TreasureHunt(data);
        _standings = data.Standings;
        Furnishings = new ReliquaryFurnishings();
        Gates = new GateConditions(data, new GameGateFacts(this));
        foreach (var quest in data.All)
        {
            if (!quest.IsImplicit || quest.Steps is not { Count: > 0 })
                continue;
            _implicitQuests.Add(new ImplicitQuest(quest.DBName, EndingScenes(quest, data)));
        }
        Read();
        _isWhole = true;
    }

    public void SetHistory(NavigationHistory history) => _history = history;

    public void SelectQuest(QuestEntry quest)
    {
        if (string.Equals(quest.DBName, SelectedQuestKey, StringComparison.Ordinal))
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

    /// <summary>Whether nothing is left to do in the quest, now or later.</summary>
    public bool IsFinished(QuestEntry quest) =>
        quest.Flags is not { Repeatable: true } && IsCompleted(quest);

    public bool IsGameQuestCompleted(string dbName) => _completedQuests.Contains(dbName);

    public bool IsGameQuestActive(string dbName) => _activeQuests.Contains(dbName);

    public bool IsOnKeyring(string gameId) => _keyring.Items.Contains(gameId);

    public bool ReadAccountState(string key) =>
        key == EncounterStateKeys.ReliquaryClaimed
            ? _accountClaimed
            : throw new ArgumentException($"Unknown account state {key}", nameof(key));

    public string? ReadCharacterZoneState(string key) =>
        key == EncounterStateKeys.ReturnZone
            ? _returnZone is { } zone
                ? _data.SpellScene(zone)
                : null
            : throw new ArgumentException($"Unknown character zone state {key}", nameof(key));

    public UnityEngine.Vector3? ReadCharacterPositionState(string key) =>
        key == EncounterStateKeys.ReturnLanding
            ? _returnLanding
            : throw new ArgumentException($"Unknown character position state {key}", nameof(key));

    public int PlayerLevel => _playerLevel;

    public int MaxLevel => _gameState.MaxLevel;

    public string? PlayerClass => _playerClass;

    /// <summary>The guide has more quests than before, which the list has to show.</summary>
    public void OnQuestsAdded()
    {
        Respell(_activeQuests);
        Respell(_completedQuests);
        Version++;
    }

    /// <summary>Read the game. Call once in each frame before anything asks.</summary>
    public void Update()
    {
        bool changed = !_isWhole;
        _isWhole = false;
        changed |= Read(everything: changed);
        changed |= TreasureHunt.Poll(CurrentZone);
        _isWhole = true;
        if (changed)
            Version++;
    }

    /// <summary>
    /// A zone has loaded. That counts as a change even when it is the same zone again,
    /// because everything in it is new.
    /// </summary>
    public void OnSceneChanged(string sceneName)
    {
        CurrentZone = _data.SpellScene(sceneName);
        // First, because the zone is new even if the look at the rest fails.
        Version++;
        bool missed = !_isWhole;
        _isWhole = false;
        Read(everything: missed);
        RebuildImplicitQuests();
        _isWhole = true;
    }

    private bool Read(bool everything = false)
    {
        bool changed = _gameState.ReadQuests(_activeQuests, _completedQuests, everything);
        if (changed)
        {
            Respell(_activeQuests);
            Respell(_completedQuests);
            RebuildImplicitQuests();
        }
        changed |= _gameState.ReadItems(_items, everything);
        changed |= _keyring.Update(GameData.Keyring);
        // A furnishing appears or vanishes with its room's set, which changes
        // which sources, targets and markers exist.
        changed |= Furnishings.Poll();
        changed |= ReadCharacter();
        return changed;
    }

    /// <summary>Give the quests that the game spells differently the guide's names.</summary>
    private void Respell(HashSet<string> quests)
    {
        List<string>? others = null;
        foreach (string name in quests)
            if (_data.SpellQuest(name) != name)
                (others ??= new()).Add(name);
        if (others == null)
            return;
        foreach (string name in others)
        {
            quests.Remove(name);
            quests.Add(_data.SpellQuest(name));
        }
    }

    public int CountItem(string itemStableKey) => _items.Count(itemStableKey);

    /// <summary>How many of the item are in the equipment slots, which <see cref="CountItem"/> includes.</summary>
    public int CountEquipped(string itemStableKey) => _items.CountEquipped(itemStableKey);

    /// <summary>Whether the player wears the item in any slot, such as a charm or a cosmetic.</summary>
    public bool IsWorn(string itemStableKey) => _items.IsWorn(itemStableKey);

    private bool ReadCharacter()
    {
        bool claimed = _gameState.ReliquaryClaimed;
        string? zone = _gameState.ReturnZone;
        var landing = _gameState.ReturnLanding;
        int level = _gameState.PlayerLevel;
        string? playerClass = _gameState.PlayerClass;
        bool changed =
            _gameState.UpdateStandings(_standings)
            || claimed != _accountClaimed
            || level != _playerLevel
            || playerClass != _playerClass
            || !string.Equals(zone, _returnZone, StringComparison.Ordinal)
            || !SamePosition(landing, _returnLanding);
        _accountClaimed = claimed;
        _returnZone = zone;
        _returnLanding = landing;
        _playerLevel = level;
        _playerClass = playerClass;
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
        var scenes = new HashSet<string>(StringComparer.Ordinal);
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
