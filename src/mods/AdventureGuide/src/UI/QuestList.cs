using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.UI;

/// <summary>
/// The quests that pass the window's filter and search, in its order. It draws
/// nothing, so that the tests can compare the list with a fresh one.
/// </summary>
internal sealed class QuestList
{
    /// <summary>A zone filter that follows the player.</summary>
    public const string CurrentZoneSentinel = "\x01current";

    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly FilterState _filter;
    private readonly List<QuestEntry> _sorted = new();

    // Dirty-checking: skip re-filter/sort when nothing changed
    private int _lastFilterVersion = -1;
    private int _lastStateVersion = -1;

    public QuestList(GuideData data, QuestStateTracker state, FilterState filter)
    {
        _data = data;
        _state = state;
        _filter = filter;
    }

    /// <summary>The list, brought up to date. Ask before each frame that draws it.</summary>
    public List<QuestEntry> Current()
    {
        // Rebuild only when filter state or quest state changed
        bool filterChanged = _filter.Version != _lastFilterVersion;
        bool stateChanged = _state.Version != _lastStateVersion;
        if (filterChanged || stateChanged)
        {
            _lastFilterVersion = _filter.Version;
            _lastStateVersion = _state.Version;

            _sorted.Clear();
            var all = _data.All;
            for (int i = 0; i < all.Count; i++)
            {
                var quest = all[i];
                if (PassesFilter(quest) && PassesSearch(quest))
                    _sorted.Add(quest);
            }
            _sorted.Sort(CompareQuests);
        }
        return _sorted;
    }

    private int CompareQuests(QuestEntry a, QuestEntry b)
    {
        return _filter.SortMode switch
        {
            QuestSortMode.ByLevel => CompareLevels(a, b),
            QuestSortMode.ByZone => CompareZones(a, b),
            _ => string.Compare(a.DisplayName, b.DisplayName, StringComparison.OrdinalIgnoreCase),
        };
    }

    private static int CompareLevels(QuestEntry a, QuestEntry b)
    {
        int? la = a.LevelEstimate?.Recommended;
        int? lb = b.LevelEstimate?.Recommended;
        if (la == null && lb == null)
            return string.Compare(a.DisplayName, b.DisplayName, StringComparison.OrdinalIgnoreCase);
        if (la == null)
            return 1; // null sorts to end
        if (lb == null)
            return -1;
        int cmp = la.Value.CompareTo(lb.Value);
        return cmp != 0
            ? cmp
            : string.Compare(a.DisplayName, b.DisplayName, StringComparison.OrdinalIgnoreCase);
    }

    private static int CompareZones(QuestEntry a, QuestEntry b)
    {
        if (a.ZoneContext == null && b.ZoneContext == null)
            return string.Compare(a.DisplayName, b.DisplayName, StringComparison.OrdinalIgnoreCase);
        if (a.ZoneContext == null)
            return 1; // null sorts to end
        if (b.ZoneContext == null)
            return -1;
        int cmp = string.Compare(a.ZoneContext, b.ZoneContext, StringComparison.OrdinalIgnoreCase);
        return cmp != 0
            ? cmp
            : string.Compare(a.DisplayName, b.DisplayName, StringComparison.OrdinalIgnoreCase);
    }

    private bool PassesFilter(QuestEntry quest)
    {
        var status = _state.GetStatus(quest);
        bool statusOk = _filter.FilterMode switch
        {
            QuestFilterMode.Active => status
                is QuestRuntimeStatus.Active
                    or QuestRuntimeStatus.ImplicitlyActive,
            QuestFilterMode.Available => status == QuestRuntimeStatus.Available,
            QuestFilterMode.Completed => status == QuestRuntimeStatus.Completed,
            QuestFilterMode.All => true,
            _ => true,
        };
        if (!statusOk)
            return false;

        if (_filter.ZoneFilter != null)
        {
            string? targetZone =
                _filter.ZoneFilter == CurrentZoneSentinel
                    ? _data.GetZoneDisplayName(_state.CurrentZone)
                    : _filter.ZoneFilter;
            if (targetZone == null)
                return true;
            return string.Equals(quest.ZoneContext, targetZone, StringComparison.OrdinalIgnoreCase);
        }

        return true;
    }

    /// <summary>
    /// Search matches against quest name, zone, NPC names, and item names.
    /// </summary>
    private bool PassesSearch(QuestEntry quest)
    {
        if (string.IsNullOrEmpty(_filter.SearchText))
            return true;

        var term = _filter.SearchText;

        if (quest.DisplayName.Contains(term, StringComparison.OrdinalIgnoreCase))
            return true;

        if (
            quest.ZoneContext != null
            && quest.ZoneContext.Contains(term, StringComparison.OrdinalIgnoreCase)
        )
            return true;

        if (quest.Acquisition != null)
        {
            foreach (var acq in quest.Acquisition)
            {
                if (
                    acq.SourceName != null
                    && acq.SourceName.Contains(term, StringComparison.OrdinalIgnoreCase)
                )
                    return true;
            }
        }

        if (quest.RequiredItems != null)
        {
            foreach (var item in quest.RequiredItems)
            {
                if (item.ItemName.Contains(term, StringComparison.OrdinalIgnoreCase))
                    return true;
            }
        }

        if (quest.Steps != null)
        {
            foreach (var step in quest.Steps)
            {
                if (
                    step.TargetName != null
                    && step.TargetName.Contains(term, StringComparison.OrdinalIgnoreCase)
                )
                    return true;
            }
        }

        return false;
    }
}
