using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.Core;

/// <summary>
/// Passes what changed in the game on to everything that rests on it, once per
/// frame and at each scene load. It needs neither Harmony nor the windows, so
/// the tests run the same order of updates as the mod.
/// </summary>
internal sealed class GuideUpdates
{
    private readonly GuideData _data;
    private readonly GuideConfig _config;
    private readonly QuestStateTracker _state;
    private readonly EntityRegistry _entities;
    private readonly SpawnTimerTracker _timers;
    private readonly MiningNodeTracker _miningTracker;
    private readonly LootScanner _lootScanner;
    private readonly GroundPickups _pickups;
    private readonly NavigationController _nav;
    private readonly WorldMarkerSystem _markers;
    private readonly TrackerState _trackerState;
    private readonly List<string> _assigned = new();
    private readonly List<string> _finished = new();
    private bool _knowsGameQuests;

    /// <summary>The tracked quests of this zone that the tracker knows to be finished.</summary>
    private readonly HashSet<string> _toldFinished = new(StringComparer.Ordinal);
    private int _toldVersion = -1;

    public GuideUpdates(
        GuideData data,
        GuideConfig config,
        QuestStateTracker state,
        EntityRegistry entities,
        SpawnTimerTracker timers,
        MiningNodeTracker miningTracker,
        LootScanner lootScanner,
        GroundPickups pickups,
        NavigationController nav,
        WorldMarkerSystem markers,
        TrackerState trackerState
    )
    {
        _data = data;
        _config = config;
        _state = state;
        _entities = entities;
        _timers = timers;
        _miningTracker = miningTracker;
        _lootScanner = lootScanner;
        _pickups = pickups;
        _nav = nav;
        _markers = markers;
        _trackerState = trackerState;
    }

    /// <summary>
    /// Look at everything that the game already has. It can be in a zone, but BepInEx starts
    /// the mod before the first scene exists, and then "scene" is null.
    /// </summary>
    public void Start(string? scene)
    {
        _state.OnSceneChanged(scene ?? GameScene.None);
        _entities.SyncFromLiveNPCs();
        _miningTracker.Rescan();
        _lootScanner.OnSceneLoaded();
        _pickups.OnSceneLoaded();
        LoadCharacterState(_state.CurrentZone);
    }

    // The game calls these in the middle of its own work, when it has changed only a
    // part of what it will change. So they wait for the next tick.
    public void OnQuestAssigned(string dbName) => _assigned.Add(_data.SpellQuest(dbName));

    public void OnQuestFinished(string dbName) => _finished.Add(_data.SpellQuest(dbName));

    /// <summary>For a quest that was done before. Only a repeatable one has another round.</summary>
    public void OnQuestFinishedAgain(string dbName)
    {
        if (_data.GetByDBName(_data.SpellQuest(dbName))?.Flags is { Repeatable: true })
            OnQuestFinished(dbName);
    }

    // Each call leaves its list first. What follows it searches and plays animations, and
    // if that throws, the same call must not throw again in every frame.
    private void TellQuestCalls()
    {
        while (TakeFirst(_assigned) is { } dbName)
            if (_trackerState is { Enabled: true, AutoTrackEnabled: true })
                _trackerState.Track(dbName);
        while (TakeFirst(_finished) is { } dbName)
        {
            _nav.OnQuestFinished(dbName);
            if (_data.GetByDBName(dbName)?.Flags is { Repeatable: true })
                _trackerState.OnQuestCompleted(dbName);
        }
    }

    // Some events write to the game's list themselves, so the state decides and not a call.
    private void TellFinishedQuests()
    {
        if (_toldVersion == _state.Version)
            return;
        // Who hears of it can take the quest off the list.
        var tracked = _trackerState.TrackedQuests;
        for (int i = tracked.Count - 1; i >= 0; i--)
        {
            string dbName = tracked[i];
            if (
                _data.GetByDBName(dbName) is { } quest
                && _state.IsFinished(quest)
                && _toldFinished.Add(dbName)
            )
                _trackerState.OnQuestCompleted(dbName);
        }
        _toldVersion = _state.Version;
    }

    private static string? TakeFirst(List<string> calls)
    {
        if (calls.Count == 0)
            return null;
        string first = calls[0];
        calls.RemoveAt(0);
        return first;
    }

    /// <summary>
    /// Call each frame, before the ground path, the markers and the windows. Each part
    /// rests on what the others left in the last frame, so one that fails costs only itself.
    /// </summary>
    public void Tick()
    {
        FailureGuard.Run("Adding the game's quests", this, updates => updates.AddGameQuests());
        FailureGuard.Run("Looking at the game", this, updates => updates.LookAtGame());
        FailureGuard.Run("Telling quest calls", this, updates => updates.TellQuestCalls());
        FailureGuard.Run("Telling finished quests", this, updates => updates.TellFinishedQuests());
        FailureGuard.Run("Looking for loot", this, updates => updates.LookForLoot());
        FailureGuard.Run("Leading the arrow", this, updates => updates.LeadArrow());
        FailureGuard.Run("Saving choices", this, updates => updates.SaveChoices());
    }

    private void AddGameQuests()
    {
        // The game loads its quests some time after the mod has started.
        if (_knowsGameQuests || _data.MergeUnknownQuests() is not (>= 0 and var added))
            return;
        _knowsGameQuests = true;
        if (added > 0)
            _state.OnQuestsAdded();
    }

    private void LookAtGame()
    {
        _state.Update();
        // Only this look knows of it. After one that failed, the last change is an old one.
        if (_state.TreasureHunt.Change != TreasureHuntChange.None)
            _nav.OnTreasureHuntChanged(_state.TreasureHunt.Change);
    }

    private void LookForLoot() =>
        _lootScanner.Update(_data, _state, _nav.OriginQuest?.DBName, _trackerState.TrackedQuests);

    private void LeadArrow() => _nav.Update(_state.CurrentZone);

    /// <summary>
    /// Each of them writes a file, so it takes a frame of its own. A change of the
    /// character, the menu and the end of the mod save at once.
    /// </summary>
    private void SaveChoices()
    {
        if (_nav.Planner.IsBusy)
            return;
        if (_nav.HasUnsavedChoice)
            _nav.SavePerCharacter();
        else if (_trackerState.HasUnsavedList)
            _trackerState.PersistTracked();
        else
            return;
        _nav.Planner.Occupy();
    }

    /// <summary>
    /// A zone or the menu has loaded. Its parts are kept apart as in <see cref="Tick"/>,
    /// so that the guide knows its zone and its character whatever else fails.
    /// </summary>
    public void OnSceneLoaded(string scene)
    {
        // They belong to the character that is leaving.
        FailureGuard.Run("Telling quest calls", this, updates => updates.TellQuestCalls());
        if (!GameScene.IsZone(scene))
        {
            FailureGuard.Run("Leaving the arrow", _nav, nav => nav.SuspendForMenu());
            FailureGuard.Run("Leaving the tracker", _trackerState, list => list.SuspendForMenu());
            _config.SuspendCharacter();
        }
        FailureGuard.Run("Looking through the zone", this, updates => updates.ForgetScene());
        FailureGuard.Run("Looking at the game", (_state, scene), at =>
            at._state.OnSceneChanged(at.scene)
        );
        FailureGuard.Run("Loading the character", (this, scene), at =>
            at.Item1.LoadCharacterState(at.scene)
        );
    }

    private void ForgetScene()
    {
        _toldFinished.Clear();
        _markers.OnSceneLoaded();
        _entities.Clear();
        _timers.Clear();
        _miningTracker.Rescan();
        _lootScanner.OnSceneLoaded();
        _pickups.OnSceneLoaded();
    }

    private void LoadCharacterState(string scene)
    {
        if (!GameScene.IsZone(scene))
            return;
        var slot = GameData.CurrentCharacterSlot;
        if (slot == null || string.IsNullOrEmpty(slot.CharName))
            return;
        _config.PrepareCharacter(slot.index, slot.CharName);
        _trackerState.OnCharacterLoaded(_data);
        _trackerState.PruneCompleted(_state, _data);
        _nav.LoadPerCharacter(_config, _state.CurrentZone);
    }
}
