extern alias vectors;

using AdventureGuide.Data;
using AdventureGuide.Rendering;
using AdventureGuide.State;
using ImGuiNET;
using Vector2 = vectors::System.Numerics.Vector2;

namespace AdventureGuide.UI;

/// <summary>
/// Renders the left panel: filter dropdown, search bar, and scrollable quest list.
/// </summary>
public sealed class QuestListPanel
{
    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly FilterState _filter;
    private readonly TrackerState _tracker;

    private string _searchBuf = string.Empty;
    private readonly List<QuestEntry> _sorted = new();

    // Row label and ImGui ID per quest. Both derive from static guide data,
    // so each is formatted once instead of on every frame for every row.
    private readonly Dictionary<QuestEntry, RowText> _rowText = new();

    // Dirty-checking: skip re-filter/sort when nothing changed
    private int _lastFilterVersion = -1;
    private int _lastStateVersion = -1;

    private static readonly string[] FilterNames = { "Active", "Available", "Completed", "All" };
    private int _filterIndex;

    // Zone filter: index 0 = "All Zones", 1 = "Current Zone", 2+ = sorted zone names
    private const string CurrentZoneSentinel = "\x01current";
    private readonly string[] _zoneNames;
    private int _zoneIndex;

    public QuestListPanel(
        GuideData data,
        QuestStateTracker state,
        FilterState filter,
        TrackerState tracker
    )
    {
        _data = data;
        _state = state;
        _filter = filter;
        _tracker = tracker;

        // Build sorted zone list from quest data
        var zones = new SortedSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var quest in data.All)
            if (quest.ZoneContext != null)
                zones.Add(quest.ZoneContext);
        _zoneNames = new string[zones.Count + 2];
        _zoneNames[0] = "All Zones";
        _zoneNames[1] = "Current Zone";
        int idx = 2;
        foreach (var z in zones)
            _zoneNames[idx++] = z;
    }

    public void Draw()
    {
        // Fixed header: filter + sort + zone + search (not scrollable)
        DrawFilter();
        DrawZoneFilter();
        DrawSearchBar();
        DrawSortRow();

        ImGui.Separator();

        // Scrollable quest list fills remaining height
        ImGui.BeginChild("##QuestScroll");
        int count = DrawQuestList();

        // Empty state
        if (count == 0)
        {
            ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
            if (_data.Count == 0)
                Theme.TextWrapped("No quest data loaded.");
            else if (!string.IsNullOrEmpty(_filter.SearchText))
                Theme.TextWrapped("No quests match your search.");
            else
                Theme.TextWrapped("No quests in this category.");
            ImGui.PopStyleColor();
        }

        ImGui.EndChild();
    }

    private void DrawFilter()
    {
        _filterIndex = (int)_filter.FilterMode;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.Combo("##Filter", ref _filterIndex, FilterNames, FilterNames.Length))
            _filter.FilterMode = (QuestFilterMode)_filterIndex;
        if (ImGui.IsItemHovered())
            Controls.Tooltip("Which quests to list");
    }

    private void DrawSortRow()
    {
        float gap = ImGui.GetStyle().ItemSpacing.X * 0.5f;
        ImGui.TextUnformatted("Sort:");
        ImGui.SameLine();
        DrawSortButton("Level##sort", QuestSortMode.ByLevel, "Lowest level first");
        ImGui.SameLine(0, gap);
        DrawSortButton("Name##sort", QuestSortMode.Alphabetical, "From A to Z");
        ImGui.SameLine(0, gap);
        DrawSortButton("Zone##sort", QuestSortMode.ByZone, "By zone, from A to Z");
    }

    private void DrawSortButton(string label, QuestSortMode mode, string tooltip)
    {
        if (Controls.Choice(label, _filter.SortMode == mode, tooltip))
            _filter.SortMode = mode;
    }

    private void DrawZoneFilter()
    {
        // Sync index from filter state
        _zoneIndex = 0;
        if (_filter.ZoneFilter != null)
        {
            if (_filter.ZoneFilter == CurrentZoneSentinel)
            {
                _zoneIndex = 1;
            }
            else
            {
                for (int i = 2; i < _zoneNames.Length; i++)
                    if (
                        string.Equals(
                            _zoneNames[i],
                            _filter.ZoneFilter,
                            StringComparison.OrdinalIgnoreCase
                        )
                    )
                    {
                        _zoneIndex = i;
                        break;
                    }
            }
        }

        ImGui.SetNextItemWidth(-1);
        if (ImGui.Combo("##Zone", ref _zoneIndex, _zoneNames, _zoneNames.Length))
        {
            _filter.ZoneFilter = _zoneIndex switch
            {
                0 => null,
                1 => CurrentZoneSentinel,
                _ => _zoneNames[_zoneIndex],
            };
        }
    }

    private void DrawSearchBar()
    {
        if (_searchBuf != _filter.SearchText)
            _searchBuf = _filter.SearchText;

        ImGui.SetNextItemWidth(-1);

        if (ImGui.InputTextWithHint("##QuestSearch", "Search quests...", ref _searchBuf, 256))
            _filter.SearchText = _searchBuf;
    }

    /// <summary>Draw filtered, sorted quest list. Returns count of visible quests.</summary>
    private int DrawQuestList()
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

        // Every row has the same height, so only the visible ones are drawn.
        float row = ImGui.GetTextLineHeight() + ImGui.GetStyle().ItemSpacing.Y;
        float top = ImGui.GetCursorPosY();
        int first = Math.Max(0, (int)((ImGui.GetScrollY() - top) / row));
        int last = Math.Min(_sorted.Count, first + (int)(ImGui.GetWindowHeight() / row) + 2);
        for (int i = first; i < last; i++)
        {
            ImGui.SetCursorPosY(top + i * row);
            DrawQuestEntry(_sorted[i]);
        }
        if (last < _sorted.Count)
        {
            // Give the list its full height, so that it scrolls to the end.
            ImGui.SetCursorPosY(top + _sorted.Count * row - ImGui.GetStyle().ItemSpacing.Y);
            ImGui.Dummy(new Vector2(1f, 1f));
        }

        return _sorted.Count;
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

    private void DrawQuestEntry(QuestEntry quest)
    {
        bool isSelected = string.Equals(
            quest.DBName,
            _state.SelectedQuestKey,
            StringComparison.OrdinalIgnoreCase
        );
        bool isTracked = _tracker.Enabled && _tracker.IsTracked(quest.DBName);
        bool isRepeatable = quest.Flags is { Repeatable: true };
        var status = _state.GetStatus(quest);

        float line = ImGui.GetTextLineHeight();
        float width = ImGui.GetContentRegionAvail().X;
        var start = ImGui.GetCursorScreenPos();
        var text = GetRowText(quest);
        if (
            ImGui.Selectable(
                text.Id,
                isSelected,
                ImGuiSelectableFlags.None,
                new Vector2(width, line)
            )
        )
            _state.SelectQuest(quest);
        bool hovered = ImGui.IsItemHovered();

        var list = CimguiNative.igGetWindowDrawList();
        if (isTracked)
            CimguiNative.ImDrawList_AddRectFilled(
                list,
                new CimguiNative.Vec2(start.X, start.Y),
                new CimguiNative.Vec2(start.X + line * 0.15f, start.Y + line),
                Theme.Gold,
                0f,
                0
            );
        float x = start.X + line * 0.3f;
        Controls.DrawSymbol(Symbol(status), x, start.Y);
        x += Controls.SymbolWidth;
        if (text.Level != null)
            CimguiNative.AddText(
                list,
                x + line * 1.15f - CimguiNative.CalcTextSize(text.Level).X,
                start.Y,
                Theme.TextSecondary,
                text.Level
            );
        x += line * 1.5f;

        float right = start.X + width;
        if (isRepeatable)
        {
            right -= Controls.SymbolWidth;
            Controls.DrawRepeatSymbol(right, start.Y);
        }
        CimguiNative.AddText(
            list,
            x,
            start.Y,
            Theme.GetQuestColor(_state, quest),
            text.Fit(quest.DisplayName, right - x, line)
        );

        if (!hovered)
            return;
        Controls.BeginTooltip();
        Controls.TooltipText(quest.DisplayName, Theme.Gold);
        if (quest.LevelEstimate?.Recommended is int level)
            ImGui.TextUnformatted($"Level {level}");
        if (quest.ZoneContext != null)
            ImGui.TextUnformatted(quest.ZoneContext);
        ImGui.TextUnformatted(
            status switch
            {
                QuestRuntimeStatus.Completed => "Completed",
                QuestRuntimeStatus.ImplicitlyActive => "Completable here",
                QuestRuntimeStatus.Active => "Active",
                _ => "Available",
            }
        );
        if (isRepeatable)
            ImGui.TextUnformatted("Repeatable");
        if (isTracked)
            ImGui.TextUnformatted("On your tracker");
        Controls.EndTooltip();
    }

    private static StatusSymbol Symbol(QuestRuntimeStatus status) =>
        status switch
        {
            QuestRuntimeStatus.Completed => StatusSymbol.Done,
            QuestRuntimeStatus.ImplicitlyActive => StatusSymbol.Ready,
            QuestRuntimeStatus.Active => StatusSymbol.Current,
            _ => StatusSymbol.Open,
        };

    private RowText GetRowText(QuestEntry quest)
    {
        if (!_rowText.TryGetValue(quest, out var text))
        {
            text = new RowText(quest);
            _rowText[quest] = text;
        }
        return text;
    }

    private sealed class RowText
    {
        public readonly string Id;
        public readonly string? Level;
        private string _fitted = "";
        private float _width = -1f;
        private float _line;

        public RowText(QuestEntry quest)
        {
            Id = "##" + quest.DBName;
            Level = quest.LevelEstimate?.Recommended?.ToString();
        }

        /// <summary>The name, shortened when it is wider than the row. The tooltip has it in full.</summary>
        public string Fit(string name, float width, float line)
        {
            if (width == _width && line == _line)
                return _fitted;
            _width = width;
            _line = line;
            _fitted = name;
            for (
                int length = name.Length - 1;
                length > 0 && CimguiNative.CalcTextSize(_fitted).X > width;
                length--
            )
                _fitted = name.Substring(0, length).TrimEnd() + "...";
            return _fitted;
        }
    }
}
