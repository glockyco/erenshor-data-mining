extern alias vectors;

using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.Rendering;
using AdventureGuide.State;
using ImGuiNET;
using Vector2 = vectors::System.Numerics.Vector2;

namespace AdventureGuide.UI;

/// <summary>
/// The page of the selected quest, and the pages of the items it needs.
///
/// Layout rules, for every quest:
/// - Steps stand in order at the left edge. Everything about a step lines up
///   with its text. That is the only indent, and nothing goes deeper.
/// - The current step is open. A finished one is a single line.
/// - Several ways to do a step are a flat list. An ingredient, a long list of
///   ways and another quest have their own page, with the path at the top.
/// - [NAV] stands at the right edge, so that all text starts on the left.
/// </summary>
public sealed class QuestDetailPanel
{
    internal const string CannotCompleteText =
        "This quest can't be completed in the current version of the game.";

    /// <summary>More ways than this go to a page of their own.</summary>
    private const int MaxListedWays = 5;

    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly NavigationController _nav;
    private readonly NavigationHistory _history;
    private readonly TrackerState _tracker;
    private readonly GuideConfig _config;
    private readonly Func<string, bool> _isCompleted;

    // Everything below is rebuilt when the selection or the quest and inventory
    // state changes, so that drawing a frame formats nothing.
    private DisplayCacheRevision _displayCacheRevision;
    private readonly Dictionary<QuestStep, StepDisplay> _steps = new();
    private readonly Dictionary<(SourceChoice Choice, ItemSource Source), Way> _ways = new();
    private int _currentStep;
    private readonly List<(string Label, string Value)> _headerLines = new();
    private readonly List<(string Text, bool Secondary)> _rewardLines = new();
    private readonly List<(Prerequisite Prerequisite, string Label)> _prerequisites = new();
    private bool _prerequisitesMet;
    private readonly Dictionary<QuestStep, ZoneLineAlternativeLabels> _zoneLineLabels = new();
    private readonly Dictionary<ZoneLineEntry, List<GateRequirement>> _zoneRequirements = new();
    private string? _levelZoneLine;

    // Steps that the player opened or closed. Lasts until the window closes.
    private readonly Dictionary<(string Quest, int Step), bool> _open = new();

    // The item pages opened from the quest's page, the last one on top.
    private readonly List<ItemPage> _pages = new();
    private string? _pagesOf;
    private float? _scrollTo;

    private readonly QuestDependencies _dependencies;

    /// <summary>The quest that the cached steps and ways belong to.</summary>
    private QuestEntry? _quest;

    public QuestDetailPanel(
        GuideData data,
        QuestStateTracker state,
        NavigationController nav,
        NavigationHistory history,
        TrackerState tracker,
        GuideConfig config
    )
    {
        _data = data;
        _state = state;
        _nav = nav;
        _history = history;
        _tracker = tracker;
        _config = config;
        _dependencies = new QuestDependencies(data, state);
        _isCompleted = key => _data.GetByStableKey(key) is { } quest && _state.IsCompleted(quest);
    }

    /// <summary>Forget what the player opened. Call when the window closes.</summary>
    internal void OnClosed()
    {
        _open.Clear();
        _pages.Clear();
    }

    public void Draw()
    {
        var selectedKey = _state.SelectedQuestKey;
        // A chest or a character that a script brings can change the planned way.
        int version = _nav.Planner.Revision;
        if (!_displayCacheRevision.IsCurrent(selectedKey, version))
        {
            _displayCacheRevision.Invalidate();
            Rebuild(selectedKey);
            _displayCacheRevision.Commit(selectedKey, version);
        }
        if (_pagesOf != selectedKey)
        {
            _pagesOf = selectedKey;
            _pages.Clear();
            _scrollTo = 0f;
        }
        if (_scrollTo is float scroll)
        {
            ImGui.SetScrollY(scroll);
            _scrollTo = null;
        }

        var quest = selectedKey == null ? null : _data.GetByDBName(selectedKey);
        Theme.TextEdge = 0f;
        DrawPath(quest);
        if (quest == null)
        {
            Controls.Text("Select a quest from the list.", Theme.TextSecondary);
            return;
        }

        if (_pages.Count > 0)
            DrawItemPage(quest, _pages[_pages.Count - 1]);
        else
        {
            DrawHeader(quest);
            DrawSteps(quest);
            DrawRewards();
            if (_prerequisitesMet)
                DrawPrerequisites("Finished before");
        }
        Theme.TextEdge = 0f;
    }

    // ── Path ────────────────────────────────────────────────────────

    /// <summary>Back, forward, and on an item's page the way there from the quest.</summary>
    private void DrawPath(QuestEntry? quest)
    {
        bool onItem = _pages.Count > 0;
        if (
            DrawPathButton(
                "< Back",
                onItem || _history.CanGoBack,
                onItem ? "The page before" : "The quest you looked at before"
            )
        )
        {
            if (onItem)
                ReturnTo(_pages.Count - 1);
            else if (_history.Back() is { Type: NavigationHistory.PageType.Quest } back)
                _state.SelectedQuestKey = back.Key;
        }
        ImGui.SameLine();
        if (
            DrawPathButton("Forward >", _history.CanGoForward, "The quest you came back from")
            && _history.Forward() is { Type: NavigationHistory.PageType.Quest } next
        )
            _state.SelectedQuestKey = next.Key;

        if (onItem && quest != null)
        {
            ImGui.SameLine(0f, ImGui.GetFontSize());
            if (
                Controls.LinkText(
                    "",
                    quest.DisplayName,
                    "",
                    Theme.TextSecondary,
                    "Back to the quest"
                )
            )
            {
                ReturnTo(0);
                return;
            }
            for (int i = 0; i + 1 < _pages.Count; i++)
            {
                ImGui.PushID(i);
                ImGui.SameLine();
                bool clicked = Controls.LinkText(
                    "> ",
                    _pages[i].Title,
                    "",
                    Theme.TextSecondary,
                    "Back to this item"
                );
                ImGui.PopID();
                if (!clicked)
                    continue;
                ReturnTo(i + 1);
                return;
            }
        }
        ImGui.Separator();
    }

    private static bool DrawPathButton(string label, bool enabled, string tooltip)
    {
        ImGui.PushStyleColor(ImGuiCol.Text, enabled ? Theme.TextPrimary : Theme.TextDisabled);
        bool clicked = ImGui.SmallButton(label);
        ImGui.PopStyleColor();
        if (enabled && ImGui.IsItemHovered())
            Controls.Tooltip(tooltip);
        return clicked && enabled;
    }

    private void OpenPage(ItemPage page)
    {
        page.ScrollBefore = ImGui.GetScrollY();
        _pages.Add(page);
        _scrollTo = 0f;
    }

    private void ReturnTo(int depth)
    {
        _scrollTo = _pages[depth].ScrollBefore;
        _pages.RemoveRange(depth, _pages.Count - depth);
    }

    // ── Header ──────────────────────────────────────────────────────

    private void DrawHeader(QuestEntry quest)
    {
        DrawTitle(quest);
        DrawLevelZoneLine(quest);
        foreach (var line in _headerLines)
        {
            Controls.Text(line.Label, Theme.TextSecondary);
            ImGui.SameLine(0f, ImGui.GetFontSize() * 0.3f);
            Controls.Text(line.Value, Theme.TextSecondary);
        }
        if (!string.IsNullOrWhiteSpace(quest.Description))
        {
            ImGui.Spacing();
            Controls.Text(quest.Description!.Trim(), Theme.TextSecondary);
        }
        if (quest.CannotComplete)
        {
            ImGui.Spacing();
            Controls.Text(CannotCompleteText, Theme.Warning);
        }
        if (!_prerequisitesMet)
            DrawPrerequisites("Quests to finish first");
    }

    /// <summary>The quest's name, with the tracker button at the right edge.</summary>
    private void DrawTitle(QuestEntry quest)
    {
        bool tracked = _tracker.IsTracked(quest.DBName);
        if (_tracker.Enabled && (tracked || !_state.IsCompleted(quest)))
        {
            string label = tracked ? "Remove from tracker" : "Add to tracker";
            var start = ImGui.GetCursorPos();
            float width = CimguiNative.CalcTextSize(label).X + 2f * ImGui.GetStyle().FramePadding.X;
            float left = ImGui.GetWindowContentRegionMax().X - width;
            ImGui.SetCursorPos(new Vector2(left, start.Y + ImGui.GetFontSize() * 0.15f));
            if (ImGui.SmallButton(label))
            {
                if (tracked)
                    _tracker.Untrack(quest.DBName);
                else
                    _tracker.Track(quest.DBName);
            }
            ImGui.SetCursorPos(start);
            Theme.TextEdge = left - Gap;
        }
        ImGui.PushFont(OutlinedFontAtlas.Heading);
        Controls.Text(quest.DisplayName, Theme.Gold);
        ImGui.PopFont();
        Theme.TextEdge = 0f;
    }

    private void DrawLevelZoneLine(QuestEntry quest)
    {
        if (_levelZoneLine == null)
            return;

        ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
        ImGui.TextUnformatted(_levelZoneLine);

        // Show step levels without treating alternative completions as mandatory.
        if (ImGui.IsItemHovered() && quest.Steps is { Count: > 0 })
        {
            Controls.BeginTooltip();
            ImGui.TextUnformatted("Quest level: easiest complete path");
            ImGui.Separator();
            int? questLvl = quest.LevelEstimate?.Recommended;
            foreach (var step in quest.Steps)
            {
                int? stepLvl = step.LevelEstimate?.Recommended;
                string lvlStr = stepLvl.HasValue ? $"Lv {stepLvl, 2}" : "    ";
                bool isDriving = questLvl.HasValue && stepLvl == questLvl;
                string marker = isDriving ? " <" : "";
                uint tipColor = isDriving ? Theme.TextPrimary : Theme.TextSecondary;
                ImGui.PushStyleColor(ImGuiCol.Text, tipColor);
                ImGui.TextUnformatted($"  {step.Order}. {step.Description}  {lvlStr}{marker}");
                ImGui.PopStyleColor();
            }
            Controls.EndTooltip();
        }

        ImGui.PopStyleColor();
    }

    // ── Steps ───────────────────────────────────────────────────────

    private bool IsNavigationEnabled => _config.ShowArrow.Value || _config.ShowGroundPath.Value;

    private static float Gap => ImGui.GetFontSize() * 0.5f;

    /// <summary>Where the [NAV] column starts, or the right edge without one.</summary>
    private float NavLeft =>
        ImGui.GetWindowContentRegionMax().X - (IsNavigationEnabled ? Controls.NavWidth : 0f);

    private void DrawSteps(QuestEntry quest)
    {
        if (!quest.HasSteps)
        {
            if (!quest.CannotComplete)
                Controls.Text("No guide data available for this quest.", Theme.TextSecondary);
            return;
        }

        Controls.Section("Steps");
        string? previousGroup = null;
        for (int i = 0; i < quest.Steps!.Count; i++)
        {
            var step = quest.Steps[i];
            if (
                (step.OrGroup != null && step.OrGroup == previousGroup)
                || (
                    i > 0
                    && step.RequirementVariant != null
                    && quest.Steps[i - 1].RequirementVariant != null
                    && step.RequirementVariant != quest.Steps[i - 1].RequirementVariant
                )
            )
            {
                ImGui.SetCursorPosX(ImGui.GetCursorPosX() + TextLeft);
                Controls.Text("or", Theme.TextSecondary);
            }
            previousGroup = step.OrGroup;

            ImGui.PushID(step.Order);
            DrawStep(quest, step, GetStepState(quest, i));
            ImGui.PopID();
        }
    }

    private static float NumberWidth => ImGui.GetFontSize() * 1.2f;

    /// <summary>How far a step's text stands from the left edge, and all that belongs to it.</summary>
    private static float TextLeft => Controls.SymbolWidth + NumberWidth;

    private enum StepState
    {
        Completed,
        Current,
        Future,
    }

    private StepState GetStepState(QuestEntry quest, int index)
    {
        var step = quest.Steps![index];
        var display = _steps[step];

        // Items in hand or a finished quest complete a step, whichever step is current.
        if (StepCountPolicy.ShowsInventoryCount(step) && display.HasRequiredQuantity)
            return StepState.Completed;
        if (display.Quest != null && _state.IsCompleted(display.Quest))
            return StepState.Completed;
        if (index == _currentStep)
            return StepState.Current;

        // The nearest of several alternatives is current. Those listed
        // before it are still open, not done.
        bool completed =
            step.RequirementVariant != null
                ? _currentStep == quest.Steps.Count || display.HasRequiredQuantity
                : index < _currentStep
                    && (
                        step.OrGroup == null
                        || _currentStep == quest.Steps.Count
                        || step.OrGroup != quest.Steps[_currentStep].OrGroup
                    );
        return completed ? StepState.Completed : StepState.Future;
    }

    private void DrawStep(QuestEntry quest, QuestStep step, StepState state)
    {
        var display = _steps[step];
        bool followed = NavigationDisplay.IsOrigin(_nav, quest, step);
        var key = (quest.DBName, step.Order);
        bool open =
            display.HasDetails
            && (
                _open.TryGetValue(key, out bool chosen)
                    ? chosen
                    : followed || state == StepState.Current
            );
        var ways = open ? ListedWays(display) : NoWays;
        bool leadsToWay = followed && AnyLeadsHere(ways);
        var guidance = followed
            ? (leadsToWay ? null : NavigationDisplay.Explain(_nav))
            : display.Detour;

        var start = ImGui.GetCursorPos();
        // The ways of an open step have their own buttons. The step's button
        // stays while the arrow leads somewhere else first, such as to a key.
        bool hasButton =
            IsNavigationEnabled
            && step.TargetKey != null
            && (state != StepState.Completed || display.Navigable || followed)
            && (!HasButtons(ways) || (followed && !leadsToWay));
        if (hasButton)
            DrawStepButton(quest, step, display, start);
        if (display.HasDetails)
        {
            ImGui.SetCursorPos(new Vector2(NavLeft - Gap - Controls.SymbolWidth, start.Y));
            if (Controls.FoldArrow("##details", open))
                _open[key] = !open;
        }

        ImGui.SetCursorPos(start);
        Theme.TextEdge = NavLeft - 2f * Gap - Controls.SymbolWidth;
        uint ink = state switch
        {
            StepState.Completed => Theme.TextSecondary,
            StepState.Current => Theme.Gold,
            _ => Theme.TextPrimary,
        };
        Controls.Symbol(
            state switch
            {
                StepState.Completed => StatusSymbol.Done,
                StepState.Current => StatusSymbol.Current,
                _ => StatusSymbol.Open,
            }
        );
        Controls.Text(display.Number, ink);

        float indent = TextLeft;
        ImGui.Indent(indent);
        ImGui.PushStyleVar(
            ImGuiStyleVar.ItemSpacing,
            new Vector2(ImGui.GetStyle().ItemSpacing.X, _config.ResolvedUiScale)
        );
        ImGui.SetCursorPos(new Vector2(start.X + TextLeft, start.Y));
        if (display.Quest == null)
            Controls.Text(display.Text, ink);
        else if (
            Controls.LinkText(display.LinkStart, display.Quest.DisplayName, display.LinkEnd, ink)
        )
            _state.SelectQuest(display.Quest);

        Theme.TextEdge = NavLeft - Gap;
        if (state != StepState.Completed)
        {
            if (display.Place != null)
                Controls.Text(display.Place, Theme.TextSecondary);
            if (
                display.InnerStep != null
                && (guidance?.Action == null || !display.InnerStep.StartsWith(guidance.Action))
            )
                // White is what the player can do now, so a step that waits for something is gray.
                Controls.Text(
                    display.InnerStep,
                    state == StepState.Current && guidance?.Action == null
                        ? Theme.TextPrimary
                        : Theme.TextSecondary
                );
        }
        var clicked =
            followed && !leadsToWay ? NavigationDisplay.DrawBelowStep(_nav, _state.CurrentZone)
            : guidance != null ? NavigationDisplay.DrawPlanned(guidance)
            : null;
        if (clicked != null)
            _state.SelectQuest(clicked);
        if (guidance == null && !followed && state != StepState.Completed)
            DrawNeeds(display.Requirements);
        if (open)
        {
            foreach (var note in display.Notes)
                Controls.Text(note, Theme.TextSecondary);
            if (guidance != null && ways.Count > 0)
            {
                // The arrow leads to something else first. Set the ways apart from it.
                ImGui.Dummy(new Vector2(1f, ImGui.GetFontSize() * 0.3f));
                Controls.Text("Ways to get it:", Theme.TextSecondary);
            }
            DrawWays(quest, step, ways, display.Sources, null, followed);
            if (
                display.Choices.Count > MaxListedWays
                && Controls.LinkText("", display.MoreWays, "", Theme.TextSecondary, "Show them all")
            )
                OpenPage(new ItemPage(step, step.TargetName ?? step.Description, null));
        }
        if (_nav.IsNavigating(quest.DBName, step.Order))
            DrawZoneLineAlternatives(step);
        ImGui.PopStyleVar();
        ImGui.Unindent(indent);
        Theme.TextEdge = 0f;
        ImGui.Dummy(new Vector2(1f, ImGui.GetFontSize() * 0.2f));
    }

    private void DrawStepButton(
        QuestEntry quest,
        QuestStep step,
        StepDisplay display,
        Vector2 start
    )
    {
        bool active = _nav.IsNavigating(quest.DBName, step.Order);
        ImGui.SetCursorPos(new Vector2(NavLeft, start.Y));
        if (
            !Controls.NavButton(
                "##nav",
                active,
                active || display.Navigable,
                active ? Controls.NavOnTooltip
                    : display.Navigable ? display.NavTooltip
                    : Controls.NavOffTooltip
            )
        )
            return;
        if (active)
            _nav.Clear();
        else
            _nav.NavigateTo(step, quest, _state.CurrentZone);
    }

    // ── Ways to get an item ─────────────────────────────────────────

    private static readonly IReadOnlyList<SourceChoice> NoWays = Array.Empty<SourceChoice>();

    /// <summary>The ways that an open step lists: all of a few, or the best of many.</summary>
    private IReadOnlyList<SourceChoice> ListedWays(StepDisplay display)
    {
        if (display.Choices.Count <= MaxListedWays)
            return display.Choices;
        if (_nav.SelectedItemSource is ItemSource selected)
            foreach (var choice in display.Choices)
                if (choice.Contains(selected))
                    return display.Only(choice);
        return display.Only(display.Best!);
    }

    private static bool IsPart(SourceChoice choice) => choice.Primary.Type == "ingredient";

    /// <summary>A single way without parts needs no button beside the step's own.</summary>
    private static bool HasButtons(IReadOnlyList<SourceChoice> ways) =>
        ways.Count > 1 || (ways.Count == 1 && ways[0].Primary.Children is { Count: > 0 });

    private bool AnyLeadsHere(IReadOnlyList<SourceChoice> ways)
    {
        foreach (var choice in ways)
            if (LeadsHere(choice))
                return true;
        return false;
    }

    /// <summary>Whether the arrow leads to this way, or to one of the parts it needs.</summary>
    private bool LeadsHere(SourceChoice choice)
    {
        if (_nav.SelectedItemSource is not ItemSource selected)
            return false;
        var way = GetWay(choice, choice.Primary, null);
        if (!ReferenceEquals(way.CheckedFor, selected))
        {
            way.CheckedFor = selected;
            way.LeadsHere = choice.Contains(selected);
            foreach (var member in choice.Members)
                way.LeadsHere |= SourceChoice.FindContaining(member.Children, selected) != null;
        }
        return way.LeadsHere;
    }

    /// <summary>
    /// Draw ways and parts as one flat list. A part is an item of its own, so
    /// its name opens its page.
    /// </summary>
    private void DrawWays(
        QuestEntry quest,
        QuestStep step,
        IReadOnlyList<SourceChoice> choices,
        List<ItemSource>? siblings,
        ItemPage? page,
        bool followed
    )
    {
        // A page of ways always has buttons. In a step, one way uses the step's.
        bool buttons = page != null || choices.Count > 1;
        float bottom = ImGui.GetWindowPos().Y + ImGui.GetWindowHeight();
        for (int i = 0; i < choices.Count; i++)
        {
            var choice = choices[i];
            var way = GetWay(choice, Representative(choice, siblings), siblings);

            // Rows out of sight only keep their place. A list can have 146.
            float y = ImGui.GetCursorScreenPos().Y;
            if (way.Height > 0f && (y > bottom || y + way.Height < ImGui.GetWindowPos().Y))
            {
                ImGui.Dummy(new Vector2(1f, way.Height));
                continue;
            }

            ImGui.PushID(i);
            ImGui.BeginGroup();
            if (IsPart(choice))
                DrawPart(quest, step, choice, way, page, followed);
            else
                DrawWay(quest, step, choice, way, page, followed, buttons);
            ImGui.EndGroup();
            ImGui.PopID();
            way.Height = ImGui.GetItemRectSize().Y;
        }
    }

    private void DrawWay(
        QuestEntry quest,
        QuestStep step,
        SourceChoice choice,
        Way way,
        ItemPage? page,
        bool followed,
        bool button
    )
    {
        var start = ImGui.GetCursorPos();
        float edge = Theme.TextEdge;
        bool leadsHere = followed && LeadsHere(choice);
        // The parts of a recipe have buttons of their own.
        bool showsParts = page == null && way.Parts.Count > 0;
        if (button && !showsParts && way.Navigable && IsNavigationEnabled)
            DrawWayButton(quest, step, choice, leadsHere, start);

        if (way.Side != null)
        {
            float width = CimguiNative.CalcTextSize(way.Side).X;
            ImGui.SetCursorPos(new Vector2(edge - width, start.Y));
            Controls.Text(way.Side, Theme.TextSecondary);
            Theme.TextEdge = edge - width - Gap;
        }
        ImGui.SetCursorPos(start);
        if (way.Reward != null)
        {
            if (Controls.LinkText("Reward of ", way.Reward.DisplayName, "", Theme.TextPrimary))
                _state.SelectQuest(way.Reward);
        }
        else if (page != null && way.Parts.Count > 0)
        {
            if (
                Controls.LinkText(
                    "",
                    way.Action,
                    "",
                    Theme.TextPrimary,
                    "Show what you need for it"
                )
            )
                OpenPage(new ItemPage(step, way.Action, way.Source));
        }
        else
            Controls.Text(way.Action, Theme.TextPrimary);
        Theme.TextEdge = edge;

        foreach (var fact in way.Facts)
            Controls.Text(fact, Theme.TextSecondary);
        if (leadsHere && _nav.SelectedSourceTiming is string timing)
            Controls.Text(timing, Theme.Warning);
        DrawNeeds(way.Needs);
        if (way.Places != null)
            DrawPlaces(choice, way);
        if (showsParts)
            DrawWays(quest, step, way.Parts, way.Source.Children, NoPage, followed);
        if (way.Fuel != null)
            Controls.Text(way.Fuel, Theme.TextSecondary);
        ImGui.Dummy(new Vector2(1f, ImGui.GetFontSize() * 0.2f));
    }

    private void DrawPart(
        QuestEntry quest,
        QuestStep step,
        SourceChoice choice,
        Way way,
        ItemPage? page,
        bool followed
    )
    {
        var start = ImGui.GetCursorPos();
        bool leadsHere = followed && LeadsHere(choice);
        if (way.IsNeeded && way.Navigable && IsNavigationEnabled)
            DrawWayButton(quest, step, choice, leadsHere, start);

        ImGui.SetCursorPos(start);
        Controls.Symbol(
            !way.IsNeeded ? StatusSymbol.Done
            : leadsHere ? StatusSymbol.Current
            : StatusSymbol.Open
        );
        ImGui.BeginGroup();
        if (!way.IsNeeded)
            Controls.Text(way.Action, Theme.TextSecondary);
        else if (way.Parts.Count == 0)
            Controls.Text(way.Action, Theme.TextPrimary);
        else if (
            Controls.LinkText("", way.Action, "", Theme.TextPrimary, "Show every way to get it")
        )
            OpenPage(new ItemPage(step, way.Source.Name ?? way.Action, way.Source));
        for (int i = 0; i < way.Facts.Count; i++)
            Controls.Text(i == 0 && leadsHere ? LedTo(way) : way.Facts[i], Theme.TextSecondary);
        ImGui.EndGroup();
        ImGui.Dummy(new Vector2(1f, ImGui.GetFontSize() * 0.2f));
    }

    /// <summary>The way to a part that the arrow leads to, which may not be the best one.</summary>
    private string LedTo(Way way)
    {
        var selected = _nav.SelectedItemSource!;
        if (!ReferenceEquals(way.LedToSource, selected))
        {
            way.LedToSource = selected;
            way.LedTo = Summary(selected, null);
        }
        return way.LedTo;
    }

    /// <summary>A way on one line, such as "Defeat Lost Soul (45%), Island Tomb, enemy level 4".</summary>
    private static string Summary(ItemSource source, QuestEntry? reward)
    {
        string line =
            reward != null ? $"Reward of {reward.DisplayName}" : SourceListText.Name(source);
        if (SourceListText.Side(source) is string side)
            line += $" ({side})";
        if (SourceListText.Place(source) is string place)
            line += $", {place}";
        return source.IsPeaceful ? line + ", not hostile" : line;
    }

    private void DrawWayButton(
        QuestEntry quest,
        QuestStep step,
        SourceChoice choice,
        bool active,
        Vector2 start
    )
    {
        ImGui.SetCursorPos(new Vector2(NavLeft, start.Y));
        if (
            !Controls.NavButton(
                "##way",
                active,
                true,
                active ? Controls.NavOnTooltip : "Show the way there"
            )
        )
            return;
        if (active)
            _nav.Clear();
        else if (ReferenceEquals(_steps[step].Best, choice))
            // The best way may change later, for example when an enemy dies.
            _nav.NavigateTo(step, quest, _state.CurrentZone);
        else
            _nav.NavigateToSource(choice, step, quest, _state.CurrentZone);
    }

    /// <summary>All places of an enemy or a node, behind an arrow.</summary>
    private static void DrawPlaces(SourceChoice choice, Way way)
    {
        ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
        bool open = ImGui.TreeNodeEx(way.Places!, ImGuiTreeNodeFlags.NoTreePushOnOpen);
        if (open)
            foreach (var place in way.PlaceLines)
                Theme.TextWrapped(place);
        ImGui.PopStyleColor();
    }

    // ── Item page ───────────────────────────────────────────────────

    private void DrawItemPage(QuestEntry quest, ItemPage page)
    {
        var display = _steps[page.Step];
        var sources = page.Source == null ? display.Sources : page.Source.Children;
        var choices = page.Source == null ? display.Choices : PartsOf(page.Source);
        page.Count ??=
            choices.Count > 0 && IsPart(choices[0]) ? "What you need"
            : choices.Count == 1 ? "1 way to get it"
            : $"{choices.Count} ways to get it";

        ImGui.PushFont(OutlinedFontAtlas.Heading);
        Controls.Text(page.Title, Theme.Gold);
        ImGui.PopFont();
        Controls.Text(page.Count, Theme.TextSecondary);
        ImGui.Separator();
        ImGui.Spacing();
        Theme.TextEdge = NavLeft - Gap;
        ImGui.PushStyleVar(
            ImGuiStyleVar.ItemSpacing,
            new Vector2(ImGui.GetStyle().ItemSpacing.X, _config.ResolvedUiScale)
        );
        DrawWays(
            quest,
            page.Step,
            choices,
            sources,
            page,
            NavigationDisplay.IsOrigin(_nav, quest, page.Step)
        );
        ImGui.PopStyleVar();
    }

    private IReadOnlyList<SourceChoice> PartsOf(ItemSource source)
    {
        if (source.Children == null)
            return NoWays;
        if (!_parts.TryGetValue(source, out var parts))
        {
            parts = OpenWays(
                ItemSourcePolicy.PresentationSources(source.Children),
                source.Children
            );
            _parts.Add(source, parts);
        }
        return parts;
    }

    private readonly Dictionary<ItemSource, IReadOnlyList<SourceChoice>> _parts = new();

    /// <summary>Marks a list that isn't a step's own, so that its rows have buttons.</summary>
    private static readonly ItemPage NoPage = new(new QuestStep(), "", null);

    private sealed class ItemPage
    {
        public readonly QuestStep Step;
        public readonly string Title;

        /// <summary>The part or way whose inputs the page lists. Null for the step's own ways.</summary>
        public readonly ItemSource? Source;
        public string? Count;
        public float ScrollBefore;

        public ItemPage(QuestStep step, string title, ItemSource? source)
        {
            Step = step;
            Title = title;
            Source = source;
        }
    }

    // ── Zone connections ────────────────────────────────────────────

    private void DrawZoneLineAlternatives(QuestStep step)
    {
        var alternatives = _nav.GetAlternativeZoneLines(_state.CurrentZone);
        if (alternatives.Count <= 1)
            return;
        if (!_zoneLineLabels.TryGetValue(step, out var labels))
        {
            labels = new ZoneLineAlternativeLabels(step.Order);
            _zoneLineLabels.Add(step, labels);
        }
        ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
        bool open = ImGui.TreeNodeEx(
            labels.Header(alternatives.Count),
            ImGuiTreeNodeFlags.NoTreePushOnOpen
        );
        ImGui.PopStyleColor();
        if (!open)
            return;
        for (int i = 0; i < alternatives.Count; i++)
        {
            var (line, distance, isActive, isAccessible) = alternatives[i];
            var destination = _nav.GetZoneLineDestinationDisplay(line);
            if (destination == null)
                continue;
            var row = labels.Row(i, destination, distance);
            if (isAccessible)
            {
                ImGui.PushStyleColor(ImGuiCol.Text, isActive ? Theme.Gold : Theme.TextSecondary);
                if (ImGui.Selectable(row.Selectable))
                    _nav.PinZoneLine(line);
                ImGui.PopStyleColor();
                if (ImGui.IsItemHovered())
                    Controls.Tooltip(row.Tooltip);
                continue;
            }
            Controls.Text(row.Text, Theme.TextDisabled);
            if (!_zoneRequirements.TryGetValue(line, out var needs))
            {
                needs = CacheGateRequirements(_state.Gates.Explain(line.Condition));
                _zoneRequirements.Add(line, needs);
            }
            ImGui.PushID(i);
            DrawNeeds(needs);
            ImGui.PopID();
        }
    }

    // ── Rewards and prerequisites ───────────────────────────────────

    private void DrawRewards()
    {
        if (_rewardLines.Count == 0)
            return;
        Controls.Section("Rewards");
        foreach (var line in _rewardLines)
            Controls.Text(line.Text, line.Secondary ? Theme.TextSecondary : Theme.TextPrimary);
    }

    private void DrawPrerequisites(string heading)
    {
        if (_prerequisites.Count == 0)
            return;
        Controls.Section(heading);
        int? alternative = null;
        for (int i = 0; i < _prerequisites.Count; i++)
        {
            var (prerequisite, label) = _prerequisites[i];
            if (prerequisite.Alternative != alternative)
            {
                Controls.Text(alternative == null ? "One of these:" : "or", Theme.TextSecondary);
                alternative = prerequisite.Alternative;
            }
            bool completed = _isCompleted(prerequisite.QuestKey);
            ImGui.PushID(i);
            Controls.Symbol(completed ? StatusSymbol.Done : StatusSymbol.Open);
            if (
                Controls.LinkText("", label, "", completed ? Theme.TextSecondary : Theme.Warning)
                && _data.GetByStableKey(prerequisite.QuestKey) is { } target
            )
                _state.SelectQuest(target);
            ImGui.PopID();
        }
    }

    /// <summary>
    /// Collect quest stable keys that are already visible in the step tree:
    /// complete_quest step targets and quest_reward item sources.
    /// Called once per display-cache rebuild, not during frame rendering.
    /// </summary>
    private static HashSet<string> CollectStepTreeQuestKeys(QuestEntry quest)
    {
        var keys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        if (quest.Steps != null)
        {
            foreach (var step in quest.Steps)
            {
                if (step.Action == "complete_quest" && step.TargetKey != null)
                    keys.Add(step.TargetKey);
                if (step.Sources != null)
                    CollectQuestRewardKeys(step.Sources, keys);
            }
        }
        if (quest.RequiredItems != null)
        {
            foreach (var ri in quest.RequiredItems)
            {
                if (ri.Sources != null)
                    CollectQuestRewardKeys(ri.Sources, keys);
            }
        }
        return keys;
    }

    private static void CollectQuestRewardKeys(List<ItemSource> sources, HashSet<string> keys)
    {
        foreach (var src in sources)
        {
            if (src.Type == "quest_reward" && src.QuestKey != null)
                keys.Add(src.QuestKey);
            if (src.Children != null)
                CollectQuestRewardKeys(src.Children, keys);
        }
    }

    // ── What the page shows ─────────────────────────────────────────

    private sealed class StepDisplay
    {
        public string Number = "";
        public string Text = "";
        public string? Place;

        /// <summary>The quest that the step completes. Its name in the text is a link.</summary>
        public QuestEntry? Quest;
        public string LinkStart = "";
        public string LinkEnd = "";

        /// <summary>What to do now in that quest.</summary>
        public string? InnerStep;
        public List<string> Notes = null!;
        public string NavTooltip = "";
        public List<GateRequirement>? Requirements;

        /// <summary>What comes now when that isn't the step itself. Only the current step has it.</summary>
        public Guidance? Detour;
        public bool HasRequiredQuantity;
        public bool Navigable;
        public List<ItemSource>? Sources;
        public IReadOnlyList<SourceChoice> Choices = NoWays;
        public SourceChoice? Best;
        public string MoreWays = "";
        public bool HasDetails;
        private SourceChoice[]? _only;

        /// <summary>A list with one way, reused so that drawing allocates nothing.</summary>
        public IReadOnlyList<SourceChoice> Only(SourceChoice choice)
        {
            _only ??= new SourceChoice[1];
            _only[0] = choice;
            return _only;
        }
    }

    private sealed class Way
    {
        public ItemSource Source = null!;
        public string Action = "";

        /// <summary>The chance or the price, at the right edge.</summary>
        public string? Side;
        public readonly List<string> Facts = new();
        public string? Fuel;
        public List<GateRequirement> Needs = new();
        public QuestEntry? Reward;
        public IReadOnlyList<SourceChoice> Parts = NoWays;
        public bool Navigable;
        public bool IsNeeded;
        public string? Places;
        public readonly List<string> PlaceLines = new();
        public ItemSource? CheckedFor;
        public bool LeadsHere;
        public ItemSource? LedToSource;
        public string LedTo = "";
        public float Height;
    }

    private sealed class GateRequirement
    {
        public string Text = "";
        public QuestEntry? Quest;

        /// <summary>Whether [NAV] leads to it by itself, so that it is no task for the player.</summary>
        public bool IsLedTo;
    }

    private List<GateRequirement> CacheGateRequirements(IReadOnlyList<GateAtom> atoms)
    {
        var requirements = new List<GateRequirement>(atoms.Count);
        foreach (var atom in atoms)
            requirements.Add(RequirementOf(atom));
        return requirements;
    }

    private GateRequirement RequirementOf(GateAtom atom) =>
        new()
        {
            Text = _state.Gates.Describe(atom),
            Quest = atom.Kind is GateAtomKind.QuestDone or GateAtomKind.QuestNotDone
                ? _data.GetByDBName(atom.Ref)
                : null,
            IsLedTo = NavigationResolutionPolicy.LeadsTo(atom, _data),
        };

    /// <summary>What still blocks a step or a way. A quest among it is a link.</summary>
    private void DrawNeeds(List<GateRequirement>? needs)
    {
        if (needs == null)
            return;
        for (int i = 0; i < needs.Count; i++)
        {
            var need = needs[i];
            uint color = need.IsLedTo ? Theme.TextSecondary : Theme.Warning;
            if (need.Quest == null)
            {
                Controls.Text(need.Text, color);
                continue;
            }
            ImGui.PushID(i);
            if (Controls.LinkText("", need.Text, "", color))
                _state.SelectQuest(need.Quest);
            ImGui.PopID();
        }
    }

    private void Rebuild(string? questKey)
    {
        _steps.Clear();
        _ways.Clear();
        _parts.Clear();
        _representatives.Clear();
        _zoneLineLabels.Clear();
        _zoneRequirements.Clear();
        _headerLines.Clear();
        _rewardLines.Clear();
        _prerequisites.Clear();
        _levelZoneLine = null;
        _prerequisitesMet = true;

        var quest = _quest = questKey == null ? null : _data.GetByDBName(questKey);
        if (quest == null)
            return;

        CacheHeader(quest);
        CacheRewards(quest.Rewards);
        if (quest.Prerequisites != null)
        {
            _prerequisitesMet =
                _state.IsFinished(quest)
                || PrerequisitePolicy.AllMet(quest.Prerequisites, _isCompleted);
            var inSteps = CollectStepTreeQuestKeys(quest);
            foreach (var prerequisite in quest.Prerequisites)
            {
                // An alternative stays, or the others would look required.
                if (prerequisite.Alternative == null && inSteps.Contains(prerequisite.QuestKey))
                    continue;
                _prerequisites.Add(
                    (
                        prerequisite,
                        PrerequisitePolicy.Label(
                            prerequisite,
                            _prerequisites.Count == 0 ? null : _prerequisites[^1].Prerequisite
                        )
                    )
                );
            }
        }
        _currentStep = StepProgress.GetCurrentStepIndex(quest, _state, _data);
        if (quest.Steps != null)
            foreach (var step in quest.Steps)
                _steps.Add(step, CacheStep(quest, step));
    }

    private void CacheHeader(QuestEntry quest)
    {
        int? level = quest.LevelEstimate?.Recommended;
        string? zone = quest.ZoneContext;
        bool repeatable = quest.Flags is { Repeatable: true };
        if (level != null || zone != null || repeatable)
        {
            string meta = level != null ? $"Level {level}" : "";
            if (zone != null)
            {
                if (meta.Length > 0)
                    meta += "  \u00b7  ";
                meta += zone;
            }
            if (repeatable)
            {
                if (meta.Length > 0)
                    meta += "  \u00b7  ";
                meta += "Repeatable";
            }
            if (_state.IsCompleted(quest))
                meta += "  \u00b7  Completed";
            _levelZoneLine = meta;
        }

        if (quest.Acquisition != null)
        {
            foreach (var acq in quest.Acquisition)
            {
                string? line = acq.Method switch
                {
                    "dialog" when acq.SourceName != null => $"Given by: {acq.SourceName}",
                    "item_read" when acq.SourceName != null => $"Read: {acq.SourceName}",
                    "zone_entry" when acq.SourceName != null => $"Enter: {acq.SourceName}",
                    "quest_chain" when acq.SourceName != null => $"Chain from: {acq.SourceName}",
                    _ => acq.SourceName != null ? $"From: {acq.SourceName}" : null,
                };
                if (line == null)
                    continue;
                if (acq.ZoneName != null && acq.Method == "dialog")
                    line += $" ({acq.ZoneName})";
                // A giver with two lines still is one giver.
                AddHeaderLine(quest, line, acq.SourceName);
            }
        }

        if (quest.Completion != null)
        {
            foreach (var comp in quest.Completion)
            {
                string? line = comp.Method switch
                {
                    "item_turnin" or "dialog" when comp.SourceName != null =>
                        $"Turn in to: {comp.SourceName}",
                    "zone" or "scripted" when comp.SourceName != null =>
                        $"Complete at: {comp.SourceName}",
                    _ when comp.SourceName != null => $"Complete: {comp.SourceName}",
                    _ => null,
                };
                if (line == null)
                    continue;
                if (comp.ZoneName != null && comp.Method is "item_turnin" or "dialog")
                    line += $" ({comp.ZoneName})";
                AddHeaderLine(quest, line, comp.SourceName);
            }
        }
    }

    /// <summary>
    /// Split "Given by: Fredrick" so that the page can show the label. A step
    /// that names the same person or place already says it.
    /// </summary>
    private void AddHeaderLine(QuestEntry quest, string line, string? name)
    {
        if (quest.Steps != null)
            foreach (var step in quest.Steps)
                if (
                    name != null
                    && (
                        string.Equals(step.TargetName, name, StringComparison.OrdinalIgnoreCase)
                        || step.Description.Contains(name, StringComparison.OrdinalIgnoreCase)
                    )
                )
                    return;
        if (string.Equals(name, quest.ZoneContext, StringComparison.OrdinalIgnoreCase))
            return;
        int end = line.IndexOf(": ", StringComparison.Ordinal) + 1;
        var parts = (line.Substring(0, end), line.Substring(end).TrimStart());
        if (!_headerLines.Contains(parts))
            _headerLines.Add(parts);
    }

    private void CacheRewards(RewardInfo? r)
    {
        if (r == null)
            return;
        if (r.XP > 0)
            _rewardLines.Add(($"{r.XP} XP", false));
        if (r.Gold > 0)
            _rewardLines.Add(($"{r.Gold} Gold", false));
        if (r.Items is { Count: > 0 })
            _rewardLines.Add(
                (string.Join(" or ", r.Items.ConvertAll(item => item.ItemName)), false)
            );
        else if (r.ItemName != null)
            _rewardLines.Add((r.ItemName, false));

        // Vendor item unlock
        if (r.VendorUnlock != null)
            _rewardLines.Add(
                ($"Unlocks {r.VendorUnlock.ItemName} at {r.VendorUnlock.VendorName}", false)
            );

        // Zone line unlocks
        if (r.UnlockedZoneLines != null)
        {
            foreach (var zl in r.UnlockedZoneLines)
            {
                string text = $"Opens path from {zl.FromZone} to {zl.ToZone}";
                if (zl.CoRequirements is { Count: > 0 })
                    text += $" (also requires {string.Join(", ", zl.CoRequirements)})";
                _rewardLines.Add((text, false));
            }
        }

        // Character spawn unlocks
        if (r.UnlockedCharacters != null)
        {
            foreach (var ch in r.UnlockedCharacters)
            {
                string text =
                    ch.Zone != null ? $"Enables {ch.Name} in {ch.Zone}" : $"Enables {ch.Name}";
                if (ch.CoRequirements is { Count: > 0 })
                    text += $" (also requires {string.Join(", ", ch.CoRequirements)})";
                _rewardLines.Add((text, false));
            }
        }

        // Next quest in chain
        if (r.NextQuestName != null)
            _rewardLines.Add(($"Next quest: {r.NextQuestName}", true));
        if (r.FactionEffects != null)
        {
            foreach (var fe in r.FactionEffects)
            {
                string sign = fe.Amount >= 0 ? "+" : "";
                _rewardLines.Add(($"{fe.FactionName}: {sign}{fe.Amount}", false));
            }
        }
        if (r.AlsoCompletes is { Count: > 0 })
            _rewardLines.Add(($"Also completes: {string.Join(", ", r.AlsoCompletes)}", true));
    }

    private StepDisplay CacheStep(QuestEntry quest, QuestStep step)
    {
        var display = new StepDisplay
        {
            Number = step.Order.ToString(),
            Text = step.Description,
            NavTooltip = $"Show the way to {step.TargetName ?? "this step"}",
            Notes = StepText.Notes(quest, step, _state),
        };

        // Collect steps: have/need counts change only with the state version.
        if (StepCountPolicy.ShowsInventoryCount(step))
        {
            int have = _state.CountItem(step.TargetKey!);
            display.Text += $" ({have}/{step.Quantity})";
            display.HasRequiredQuantity = have >= step.Quantity!.Value;
        }
        else if (step.Action == "event")
            display.Place = step.TargetName;
        else if (
            step.Action is not "collect" and not "obtain" and not "read"
            && step.LevelEstimate?.Factors is { Count: > 0 } factors
            && !string.Equals(factors[0].Name, step.TargetName, StringComparison.OrdinalIgnoreCase)
        )
            display.Place = factors[0].Name;
        if (
            step.Action is "kill"
            && step.LevelEstimate?.Recommended is int level
            && level != quest.LevelEstimate?.Recommended
        )
            display.Text += $" (level {level})";

        var sources = ItemSourcePolicy.SourcesFor(quest, step);
        if (step.TargetType == "item" && sources != null)
        {
            foreach (var source in sources)
            {
                if (HasNavigableSource(source))
                {
                    display.Navigable = true;
                    break;
                }
            }
        }
        else if (step.TargetType == "character")
        {
            display.Navigable =
                step.TargetKey != null
                && _data.CharacterSpawns.ContainsKey(step.TargetKey)
                && _state.Gates.IsCharacterAvailable(step.TargetKey);
            if (step.TargetKey != null)
                display.Requirements = CacheGateRequirements(
                    _state.Gates.ExplainCharacter(step.TargetKey)
                );
        }
        if (!_state.IsFinished(quest))
        {
            var closed = _state.Gates.Explain(
                (
                    _state.IsActionable(quest) || _state.CanRepeat(quest)
                        ? null
                        : QuestStarts.ConditionOf(quest, step)
                ) ?? QuestStarts.EndingConditionOf(quest, step)
            );
            if (closed.Count > 0)
                (display.Requirements ??= new()).AddRange(CacheGateRequirements(closed));
        }
        if (step.TargetType == "zone")
            display.Navigable = step.ZoneName != null || step.TargetKey != null;

        if (
            (step.Action is "collect" or "obtain" or "read")
            && step.TargetName != null
            && sources is { Count: > 0 }
        )
        {
            display.Sources = sources;
            display.Choices = OpenWays(SourceChoice.ForSources(sources), sources);
            display.Best = PlannedWay(quest, step, display.Choices)
                ?? BestWay(display.Choices, sources);
            display.Choices = StartingWith(display.Choices, display.Best!);
            display.MoreWays =
                display.Choices.Count == 2
                    ? "1 more way"
                    : $"{display.Choices.Count - 1} more ways";
            display.Navigable |= GetWay(
                display.Best!,
                Representative(display.Best!, sources),
                sources
            ).Navigable;
        }

        if (step.Action == "complete_quest" && step.TargetKey != null)
        {
            var target = _data.GetByStableKey(step.TargetKey);
            int start =
                target == null
                    ? -1
                    : display.Text.IndexOf(target.DisplayName, StringComparison.Ordinal);
            if (start >= 0)
            {
                display.Quest = target;
                display.LinkStart = display.Text.Substring(0, start);
                display.LinkEnd = display.Text.Substring(start + target!.DisplayName.Length);
                var inner = StepProgress.GetActiveStep(target, _state, _data);
                if (inner.Step != null && !_state.IsCompleted(target))
                    display.InnerStep = StepText.Line(inner.Quest, inner.Step, _state);
            }
        }
        display.HasDetails = display.Choices.Count > 0 || display.Notes.Count > 0;
        if (quest.Steps!.IndexOf(step) == _currentStep && !_state.IsFinished(quest))
        {
            var plan = _nav.Planner.Plan(quest, step);
            var guidance = _nav.Explain(plan.Requirements, plan.Source, quest, step);
            if (guidance.IsDetour)
                display.Detour = guidance;
        }
        return display;
    }

    /// <summary>
    /// The ways worth reading, in the order in which the player can take them
    /// on. Ways that open only after the quest itself are left out.
    /// </summary>
    private IReadOnlyList<SourceChoice> OpenWays(
        IReadOnlyList<SourceChoice> choices,
        List<ItemSource> sources
    ) =>
        choices.Count == 0 || IsPart(choices[0])
            ? choices
            : ItemSourcePolicy.InReadingOrder(
                _dependencies.WithoutWaiting(choices, _quest!),
                sources,
                _state.Gates.Facts
            );

    /// <summary>The way that [NAV] would take, or null when the plan leads to none of them directly.</summary>
    private SourceChoice? PlannedWay(
        QuestEntry quest,
        QuestStep step,
        IReadOnlyList<SourceChoice> choices
    )
    {
        // Only the current step is worth planning on every change.
        if (choices.Count < 2 || quest.Steps!.IndexOf(step) != _currentStep)
            return null;
        var plan = _nav.Planner.Plan(quest, step);
        if (!plan.Requirements.CanNavigate)
            return null;
        foreach (var choice in choices)
            if (
                plan.Source != null
                    ? choice.Contains(plan.Source)
                        || SourceChoice.FindContaining(choice.Primary.Children, plan.Source) != null
                    : plan.Requirements.Quest == quest && IsLikelyAtRandom(choice)
            )
                return choice;
        return null;
    }

    private bool IsLikelyAtRandom(SourceChoice choice) =>
        ItemSourcePolicy.IsRandomSource(choice.Primary)
        && !ItemSourcePolicy.IsUnlikely(choice.Primary)
        && IsSourceAvailable(choice.Primary);

    private static IReadOnlyList<SourceChoice> StartingWith(
        IReadOnlyList<SourceChoice> choices,
        SourceChoice first
    )
    {
        if (ReferenceEquals(choices[0], first))
            return choices;
        var ordered = new List<SourceChoice>(choices.Count) { first };
        foreach (var choice in choices)
            if (!ReferenceEquals(choice, first))
                ordered.Add(choice);
        return ordered;
    }

    /// <summary>The first way that the arrow can lead to or that is likely, or else the first that is open.</summary>
    private SourceChoice? BestWay(IReadOnlyList<SourceChoice> choices, List<ItemSource>? siblings)
    {
        foreach (var choice in choices)
        {
            if (IsLikelyAtRandom(choice))
                return choice;
            foreach (var member in choice.Members)
                if (HasNavigableSource(member, siblings))
                    return choice;
        }
        foreach (var choice in choices)
        foreach (var member in choice.Members)
            if (IsSourceAvailable(member))
                return choice;
        return choices.Count > 0 ? choices[0] : null;
    }

    /// <summary>The place to name for a way: where the arrow leads, or else the best one.</summary>
    private ItemSource Representative(SourceChoice choice, List<ItemSource>? siblings)
    {
        if (_nav.SelectedItemSource is ItemSource selected && choice.Contains(selected))
            return selected;
        if (choice.Members.Count == 1)
            return choice.Primary;
        if (_representatives.TryGetValue(choice, out var known))
            return known;
        ItemSource? open = null;
        foreach (var member in choice.Members)
        {
            if (HasNavigableSource(member, siblings))
            {
                open = member;
                break;
            }
            if (open == null && IsSourceAvailable(member))
                open = member;
        }
        return _representatives[choice] = open ?? choice.Primary;
    }

    private readonly Dictionary<SourceChoice, ItemSource> _representatives = new();

    /// <summary>What a row shows. Formatted when it is first in sight, then kept until the state changes.</summary>
    private Way GetWay(SourceChoice choice, ItemSource src, List<ItemSource>? siblings)
    {
        if (_ways.TryGetValue((choice, src), out var way))
            return way;
        way = new Way
        {
            Source = src,
            IsNeeded = ItemSourcePolicy.NeedsUsedItem(src, _state.CountItemDelegate, siblings),
            Parts = PartsOf(src),
        };
        _ways.Add((choice, src), way);
        foreach (var member in choice.Members)
            way.Navigable |= CanChooseSource(member, siblings);

        if (src.Type == "ingredient")
        {
            double count = ItemSourcePolicy.RequiredInputQuantity(src, siblings);
            way.Action = count > 1 ? $"{src.Name} x{count:0.##}" : src.Name ?? "";
            if (!way.IsNeeded)
                way.Facts.Add("In your bag");
            else if (BestWay(way.Parts, src.Children) is { } best)
            {
                var first = GetWay(best, Representative(best, src.Children), src.Children);
                way.Facts.Add(Summary(first.Source, first.Reward));
                if (way.Parts.Count > 1)
                    way.Facts.Add(
                        way.Parts.Count == 2 ? "1 more way" : $"{way.Parts.Count - 1} more ways"
                    );
            }
            return way;
        }

        way.Action = SourceListText.Name(src);
        bool isTreasure = src.Type == "treasure_chest";
        way.Side = isTreasure ? SourceListText.TreasureOdds(choice) : SourceListText.Side(src);
        if (src.Type == "quest_reward" && src.QuestKey != null)
        {
            way.Reward = _data.GetByStableKey(src.QuestKey);
            if (way.Reward != null && !_state.IsCompleted(way.Reward))
            {
                var inner = StepProgress.GetActiveStep(way.Reward, _state, _data);
                if (inner.Step != null)
                    way.Facts.Add(StepText.Line(inner.Quest, inner.Step, _state));
            }
            // The reward's quest has its own page with everything it needs.
            way.Parts = NoWays;
        }
        // The map names one of many zones, which are behind the arrow.
        if (!isTreasure && SourceListText.Place(src) is string where)
            way.Facts.Add(where);
        if (src.Type == "fishing" && SourceListText.OptionOdds(src) is string odds)
            way.Facts.Add(odds);
        if (SourceListText.Remarks(src) is string remarks)
            way.Facts.Add(remarks);
        if (
            src.Type != "vendor"
            && SourceListText.Preparation(src) is string instruction
            && !SourceListText.RepeatsAction(src, instruction)
        )
            way.Facts.Add(instruction);
        if (src.Fuel is { Count: > 0 } fuel)
            way.Fuel = $"Fuel: {string.Join(" or ", fuel.ConvertAll(item => item.ItemName))}";
        if (choice.Locations.Count > 1)
        {
            way.Places = $"{choice.Locations.Count} places";
            foreach (var location in choice.Locations)
            {
                var spot = location.Primary;
                string line = SourceListText.Place(spot) ?? SourceListText.Name(spot);
                if (spot.X is float x && spot.Y is float y && spot.Z is float z)
                    line += $" ({x:0}, {y:0}, {z:0})";
                if (!isTreasure && SourceListText.Side(spot) is string side && side != way.Side)
                    line += $", {side}";
                way.PlaceLines.Add(line);
            }
        }

        way.Needs = CacheGateRequirements(_state.Gates.Explain(src.Condition));
        if (src.AcquisitionKey != null)
            way.Needs.AddRange(
                CacheGateRequirements(_state.Gates.Explain(src.CanonicalSpawn?.Condition))
            );
        else if (src.SourceKey != null)
            way.Needs.AddRange(CacheGateRequirements(_state.Gates.ExplainCharacter(src.SourceKey)));
        foreach (var family in _state.Gates.SourceRequirements(src))
        {
            List<GateAtom>? best = null;
            int missing = int.MaxValue;
            foreach (var group in family)
            {
                int count = 0;
                foreach (var atom in group)
                    if (!_state.Gates.Holds(atom))
                        count++;
                if (count < missing)
                {
                    best = group;
                    missing = count;
                }
            }
            if (best == null || missing == 0)
                continue;
            foreach (var atom in best)
            {
                if (_state.Gates.Holds(atom))
                    continue;
                var need = RequirementOf(atom);
                if (!way.Needs.Exists(requirement => requirement.Text == need.Text))
                    way.Needs.Add(need);
            }
        }
        return way;
    }

    // ── Helpers ──────────────────────────────────────────────────────

    private bool IsSourceAvailable(ItemSource source) => _state.Gates.IsSourceAvailable(source);

    private bool CanChooseSource(ItemSource source, List<ItemSource>? inputSiblings = null)
    {
        if (source.Type == "treasure_chest")
            return _state.TreasureHunt.State.Active;
        if (ItemSourcePolicy.IsRandomSource(source))
            return false;
        if (
            ItemSourcePolicy.IsStaticCandidate(source)
            && (
                source.Scene != null
                || (source.SourceKey != null && _data.CharacterSpawns.ContainsKey(source.SourceKey))
            )
        )
            return true;
        if (source.Type == "quest_reward" && source.QuestKey != null)
            return _data.GetByStableKey(source.QuestKey)?.HasSteps == true;
        if (
            source.Children != null
            && ItemSourcePolicy.NeedsUsedItem(source, _state.CountItemDelegate, inputSiblings)
        )
        {
            foreach (var child in source.Children)
            {
                if (CanChooseSource(child, source.Children))
                    return true;
            }
        }
        return false;
    }

    private bool HasNavigableSource(ItemSource s, List<ItemSource>? inputSiblings = null)
    {
        if (!IsSourceAvailable(s))
            return false;
        if (s.Type == "treasure_chest")
            return _state.TreasureHunt.State.Active;
        if (
            ItemSourcePolicy.IsRandomSource(s)
            || !ItemSourcePolicy.NeedsUsedItem(s, _state.CountItemDelegate, inputSiblings)
        )
            return false;
        if (ItemSourcePolicy.IsStaticCandidate(s) && s.Scene != null)
            return true;
        if (
            ItemSourcePolicy.IsStaticCandidate(s)
            && s.SourceKey != null
            && _data.CharacterSpawns.TryGetValue(s.SourceKey, out var spawns)
            && spawns.Count > 0
        )
            return true;
        if (s.Children != null)
        {
            foreach (var child in s.Children)
            {
                if (HasNavigableSource(child, s.Children))
                    return true;
            }
        }
        return false;
    }
}
