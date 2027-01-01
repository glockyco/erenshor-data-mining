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
internal sealed class GuideUpdates : IDisposable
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
    private bool _refreshingSceneState;
    private bool _knowsGameQuests;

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
        _state.FurnishingsChanged += OnFurnishingsChanged;
        _state.InventoryChanged += OnInventoryChanged;
        _state.KeyringChanged += OnKeyringChanged;
        _state.QuestListsChanged += OnQuestListsChanged;
        _state.PrimitiveStateChanged += OnPrimitiveStateChanged;
        _state.TreasureHuntChanged += OnTreasureHuntChanged;
    }

    public void Dispose()
    {
        _state.FurnishingsChanged -= OnFurnishingsChanged;
        _state.InventoryChanged -= OnInventoryChanged;
        _state.KeyringChanged -= OnKeyringChanged;
        _state.QuestListsChanged -= OnQuestListsChanged;
        _state.PrimitiveStateChanged -= OnPrimitiveStateChanged;
        _state.TreasureHuntChanged -= OnTreasureHuntChanged;
    }

    /// <summary>Call each frame, before the ground path, the markers and the windows.</summary>
    public void Tick()
    {
        string currentZone = _state.CurrentZone;
        // The game loads its quests some time after the mod has started.
        if (!_knowsGameQuests && _data.MergeUnknownQuests() is >= 0 and var added)
        {
            _knowsGameQuests = true;
            if (added > 0)
                _state.OnQuestsAdded();
        }
        _state.Update();
        _lootScanner.Update(_data, _state, _nav.OriginQuest?.DBName, _trackerState.TrackedQuests);
        _nav.Update(currentZone);
    }

    public void OnSceneLoaded(string scene)
    {
        _markers.OnSceneLoaded();
        _entities.Clear();
        _timers.Clear();
        _miningTracker.Rescan();
        _lootScanner.OnSceneLoaded();
        _pickups.OnSceneLoaded();
        _refreshingSceneState = true;
        try
        {
            _state.OnSceneChanged(scene);
            LoadCharacterState(scene);
        }
        finally
        {
            _refreshingSceneState = false;
        }
        _nav.OnGameStateChanged(scene);
    }

    public void LoadCharacterState(string scene)
    {
        if (scene == "Menu" || scene == "LoadScene")
            return;
        var slot = GameData.CurrentCharacterSlot;
        if (slot == null || string.IsNullOrEmpty(slot.CharName))
            return;
        _config.PrepareCharacter(slot.index, slot.CharName);
        _trackerState.OnCharacterLoaded();
        _state.OnCharacterLoaded();
        _trackerState.PruneCompleted(_state, _data);
        _nav.LoadPerCharacter(_config, scene);
    }

    private void OnFurnishingsChanged() => _nav.OnFurnishingsChanged(_state.CurrentZone);

    private void OnInventoryChanged() => _nav.OnGameStateChanged(_state.CurrentZone);

    private void OnKeyringChanged() => _nav.OnGameStateChanged(_state.CurrentZone);

    private void OnQuestListsChanged()
    {
        _nav.OnGameStateChanged(_state.CurrentZone);
        _lootScanner.MarkDirty();
    }

    private void OnPrimitiveStateChanged()
    {
        // Scene loading already rebuilds navigation after character state is loaded.
        if (!_refreshingSceneState)
            _nav.OnGameStateChanged(_state.CurrentZone);
    }

    private void OnTreasureHuntChanged(TreasureHuntChange change) =>
        _nav.OnTreasureHuntChanged(change);
}
