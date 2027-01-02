using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.UI;

/// <summary>
/// Which quests the tracker lists, in which order, and what each row says.
/// It draws nothing, so that the tests can compare the rows with fresh ones.
/// </summary>
internal sealed class TrackerRows
{
    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly NavigationController _nav;
    private readonly TrackerState _tracker;

    // Entries being faded out (already removed from TrackerState)
    private readonly Dictionary<string, float> _fadingOut;

    // Sorted working copy — includes both tracked and fading-out entries
    private readonly List<string> _sorted = new();
    private readonly List<(QuestEntry Quest, QuestStep Step)> _wanted = new();
    private readonly Dictionary<QuestEntry, StepPlan> _plans = new();
    private readonly Func<QuestEntry, StepDistance> _locate;
    private readonly Dictionary<string, StepDistance> _distances = new(
        System.StringComparer.OrdinalIgnoreCase
    );
    private int _lastStateVersion = -1;
    private float _lastProximitySort;
    private TrackerSortMode _lastSortMode;
    private string? _lastNavigationQuestKey;
    private int _lastNavigationStepOrder;
    private int _lastChoices;

    // Per-quest cached step index for detecting step advances of one character
    private int _character;
    private readonly Dictionary<string, int> _cachedStepIndex = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    // What each row draws: resolved steps and formatted strings. Rebuilt
    // with the sorted list (state version, tracker change, sort mode, or the
    // 2 s distance refresh) instead of formatted on every frame.
    private readonly Dictionary<string, TrackerRow> _rows = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    public TrackerRows(
        GuideData data,
        QuestStateTracker state,
        NavigationController nav,
        TrackerState tracker,
        Dictionary<string, float> fadingOut
    )
    {
        _data = data;
        _state = state;
        _nav = nav;
        _tracker = tracker;
        _fadingOut = fadingOut;
        _locate = quest =>
            _plans.TryGetValue(quest, out var plan) ? plan.Where : StepDistance.Unknown;
    }

    /// <summary>The DB names of the listed quests, in the order of the tracker.</summary>
    public IReadOnlyList<string> Sorted => _sorted;

    /// <summary>The quest that the player followed when the rows were last built.</summary>
    public string? NavigationQuestKey => _lastNavigationQuestKey;

    public TrackerRow RowOf(QuestEntry quest, string questKey)
    {
        if (!_rows.TryGetValue(questKey, out var row))
        {
            row = BuildRow(quest);
            _rows[questKey] = row;
        }
        return row;
    }

    /// <summary>Forget the step, so that another round of the quest doesn't count as an advance.</summary>
    public void ForgetStep(string questKey) => _cachedStepIndex.Remove(questKey);

    public void Forget(string questKey)
    {
        _cachedStepIndex.Remove(questKey);
        _rows.Remove(questKey);
    }

    public void SortBy(TrackerSortMode mode)
    {
        _tracker.SortMode = mode;
        _lastSortMode = mode;
        RebuildSortedList();
    }

    // ── Row cache ────────────────────────────────────────────────────

    private TrackerRow BuildRow(QuestEntry quest)
    {
        var row = new TrackerRow();
        var active = StepProgress.GetActiveStep(
            quest,
            _state,
            _data,
            _nav.OriginQuest?.DBName == quest.DBName ? _nav.OriginStep : null
        );
        row.RawStep = active.Raw;
        row.DisplayStep = active.Step;

        row.Name = quest.DisplayName;
        row.Level = quest.LevelEstimate?.Recommended is int level ? $"Level {level}" : null;
        string? travelScene = null;
        if (_distances.TryGetValue(quest.DBName, out var dist))
        {
            travelScene = dist.InCurrentZone ? null : dist.Scene;
            row.Distance =
                dist.HasDistance ? $"{dist.Meters:0} m"
                : dist.HasLabel ? dist.Label
                : null;
        }
        row.ContextId = "##ctx" + quest.DBName;
        FillStep(row, quest, active, travelScene);
        return row;
    }

    private void FillStep(
        TrackerRow row,
        QuestEntry quest,
        StepProgress.ActiveStep active,
        string? travelScene
    )
    {
        if (active.Step is not { } step)
        {
            bool completed = _state.IsCompleted(quest);
            row.IsWarning = !completed && quest.CannotComplete;
            row.StepLine =
                completed ? "Completed"
                : quest.CannotComplete ? StepText.CannotComplete
                : "No guide data available.";
            return;
        }

        string line = StepText.Line(active.Quest, step, _state);
        row.Details.Add(line);
        if (StepCountPolicy.ShowsInventoryCount(step))
            row.Count = $"({_state.CountItem(step.TargetKey!)}/{step.Quantity!.Value})";
        row.Details.AddRange(StepText.Notes(active.Quest, step, _state));
        // Travel steps already say where to go.
        row.Travels = travelScene != null && step.Action != "travel";
        row.StepLine = line;
        // The followed quest shows what the arrow really does.
        if (_nav.OriginQuest?.DBName != quest.DBName && _plans.TryGetValue(quest, out var plan))
            FillPlan(row, quest, active.Raw!, plan);
    }

    /// <summary>What a quest needs now that the player tracks without following it.</summary>
    private void FillPlan(TrackerRow row, QuestEntry quest, QuestStep step, StepPlan plan)
    {
        var guidance = _nav.Explain(plan.Requirements, plan.Source, quest, step);
        row.Task = guidance.Task;
        row.Purpose = guidance.Purpose;
        if (guidance.Action != null)
        {
            row.StepLine = guidance.WithCount(row.Count);
            row.Details.Add(row.StepLine);
            row.WhatFor = guidance.Purpose?.Text;
            if (row.WhatFor != null)
                row.Details.Add(row.WhatFor);
        }
        if (guidance.IsPeaceful)
            row.Details.Add(SourceListText.NotHostile);
        if (guidance.Notice != null)
            row.Details.Add(guidance.Notice);
        // Travel steps already say where to go.
        if (
            plan.Where.InCurrentZone
            || plan.Where.Scene is not string scene
            || plan.Requirements.Step.Action == "travel"
        )
            return;
        string travel = $"Travel to {_data.GetZoneDisplayName(scene)}";
        row.Purpose = guidance.PurposeOf(travel);
        row.StepLine = row.Purpose == null ? travel + "." : travel;
    }

    // ── Sort management ──────────────────────────────────────────────

    /// <summary>Bring the rows up to date. Call before each frame that draws them.</summary>
    public void RebuildIfNeeded()
    {
        bool trackerDirty = _tracker.IsDirty;
        bool stateDirty = _state.Version != _lastStateVersion;
        bool sortModeChanged = _tracker.SortMode != _lastSortMode;
        string? navigationQuest = _nav.OriginQuest?.DBName;
        int navigationStep = _nav.OriginStep?.Order ?? 0;
        bool navigationChanged =
            navigationQuest != _lastNavigationQuestKey
            || navigationStep != _lastNavigationStepOrder
            || _nav.Choices != _lastChoices;

        // Distances are displayed in all sort modes, so refresh
        // periodically to keep them current as the player moves.
        // After a change, one quest at a time catches up with its new plan.
        bool distancesStale =
            UnityEngine.Time.realtimeSinceStartup - _lastProximitySort
            > (_nav.Planner.IsBehind ? 0.1f : 2f);

        if (trackerDirty || stateDirty || sortModeChanged || distancesStale || navigationChanged)
        {
            if (stateDirty)
                _lastStateVersion = _state.Version;
            _lastNavigationQuestKey = navigationQuest;
            _lastNavigationStepOrder = navigationStep;
            _lastChoices = _nav.Choices;
            RebuildSortedList();
        }
    }

    private void RebuildSortedList()
    {
        _sorted.Clear();
        _sorted.AddRange(_tracker.TrackedQuests);
        if (_lastNavigationQuestKey != null && !_sorted.Contains(_lastNavigationQuestKey))
            _sorted.Add(_lastNavigationQuestKey);

        // Append fading-out entries at their last position so they
        // fade in place rather than jumping to the bottom
        foreach (var dbName in _fadingOut.Keys)
        {
            if (!_sorted.Contains(dbName))
                _sorted.Add(dbName);
        }
        _lastSortMode = _tracker.SortMode;
        bool isBusy = _nav.Planner.IsBusy;

        // Compute distances once — used by proximity sort and by
        // DrawQuestNameAndLevel to display distance for same-zone quests.
        if (GameData.PlayerControl != null)
        {
            PlanRows();
            TrackerSorter.ComputeDistances(
                _sorted,
                _data,
                _state.CurrentZone,
                _locate,
                _nav.Target,
                _nav.Distance,
                _distances
            );
        }
        else
        {
            _distances.Clear();
        }

        // A busy frame gave no row its turn, so the next one tries again. Changes that come
        // faster than the rows would otherwise push the turn away each time.
        if (!isBusy || !_nav.Planner.IsBehind)
            _lastProximitySort = UnityEngine.Time.realtimeSinceStartup;

        TrackerSorter.Sort(
            _sorted,
            _tracker.SortMode,
            _data,
            _distances.Count > 0 ? _distances : null
        );

        // What the player follows comes first, whatever the order of the rest.
        if (_lastNavigationQuestKey != null && _sorted.Remove(_lastNavigationQuestKey))
            _sorted.Insert(0, _lastNavigationQuestKey);

        DetectStepAdvances();

        // Distances and state just changed; rebuild what every row draws.
        _rows.Clear();
        foreach (var questKey in _sorted)
        {
            var quest = _data.GetByDBName(questKey);
            if (quest != null)
                _rows[questKey] = BuildRow(quest);
        }
    }

    private void PlanRows()
    {
        _wanted.Clear();
        foreach (string questKey in _sorted)
            if (
                !TrackerSorter.IsMeasuredByTheArrow(questKey, _nav.Target)
                && _data.GetByDBName(questKey) is { } quest
                && StepProgress.GetCurrentStep(quest, _state, _data) is { } step
            )
                _wanted.Add((quest, step));
        _plans.Clear();
        _nav.Planner.PlanRound(_wanted, _plans);
    }

    // ── Step advance detection ───────────────────────────────────────

    /// <summary>
    /// Step progress derives from quest and inventory state, which bumps the
    /// state version, so checking on every sorted-list rebuild catches each
    /// advance on the frame it happens.
    /// </summary>
    private void DetectStepAdvances()
    {
        if (_character != _tracker.LoadedCharacters)
        {
            _character = _tracker.LoadedCharacters;
            _cachedStepIndex.Clear();
        }
        foreach (var questKey in _tracker.TrackedQuests)
        {
            var quest = _data.GetByDBName(questKey);
            if (quest?.Steps == null)
                continue;

            int idx = StepProgress.GetCurrentStepIndex(quest, _state, _data);
            // Losing an item or starting another round leads back to an earlier step.
            if (_cachedStepIndex.TryGetValue(questKey, out int prev) && idx > prev)
                _tracker.OnStepAdvanced(questKey);
            _cachedStepIndex[questKey] = idx;
        }
    }
}

/// <summary>What one tracker row draws, built by <see cref="TrackerRows"/>.</summary>
internal sealed class TrackerRow
{
    public QuestStep? RawStep;
    public QuestStep? DisplayStep;
    public string Name = "";
    public string? Level;
    public string? Distance;
    public float DistanceWidth;
    public float FontSize;
    public string ContextId = "";

    /// <summary>What to do now, or where to travel first.</summary>
    public string StepLine = "";
    public bool Travels;

    /// <summary>How many of the step's item the player has, such as "(0/1)".</summary>
    public string? Count;
    public bool IsWarning;

    /// <summary>The step and everything that helps with it, for the tooltip.</summary>
    public readonly List<string> Details = new();

    /// <summary>The detail that says what the action is for, or null.</summary>
    public string? WhatFor;

    /// <summary>What the step line is for.</summary>
    public Purpose? Purpose;

    /// <summary>What the player has to do alone before the guide can lead on.</summary>
    public string? Task;
}
