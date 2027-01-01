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
    /// <summary>More ways than this go to a page of their own.</summary>
    private const int MaxListedWays = 5;

    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly NavigationController _nav;
    private readonly NavigationHistory _history;
    private readonly TrackerState _tracker;
    private readonly GuideConfig _config;
    private readonly QuestPage _page;

    // Steps that the player opened or closed. Lasts until the window closes.
    private readonly Dictionary<(string Quest, int Step), bool> _open = new();

    // The item pages opened from the quest's page, the last one on top.
    private readonly List<ItemPage> _pages = new();
    private string? _pagesOf;
    private float? _scrollTo;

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
        _page = new QuestPage(data, state, nav);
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
        _page.Show(selectedKey);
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
            if (_page.PrerequisitesMet)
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
        foreach (var line in _page.HeaderLines)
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
            Controls.Text(StepText.CannotComplete, Theme.Warning);
        }
        if (!_page.PrerequisitesMet)
            DrawPrerequisites("Earlier quests");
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
        if (_page.LevelZoneLine is not string levelZoneLine)
            return;

        ImGui.PushStyleColor(ImGuiCol.Text, Theme.TextSecondary);
        ImGui.TextUnformatted(levelZoneLine);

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
        var display = _page[step];
        int currentStep = _page.CurrentStep;

        // Items in hand or a finished quest complete a step, whichever step is current.
        if (StepCountPolicy.ShowsInventoryCount(step) && display.HasRequiredQuantity)
            return StepState.Completed;
        if (display.Quest != null && _state.IsCompleted(display.Quest))
            return StepState.Completed;
        if (index == currentStep)
            return StepState.Current;

        // The nearest of several alternatives is current. Those listed
        // before it are still open, not done.
        bool completed =
            step.RequirementVariant != null
                ? currentStep == quest.Steps.Count || display.HasRequiredQuantity
                : index < currentStep
                    && (
                        step.OrGroup == null
                        || currentStep == quest.Steps.Count
                        || step.OrGroup != quest.Steps[currentStep].OrGroup
                    );
        return completed ? StepState.Completed : StepState.Future;
    }

    private void DrawStep(QuestEntry quest, QuestStep step, StepState state)
    {
        var display = _page[step];
        bool followed = NavigationDisplay.IsOrigin(_nav, quest, step);
        var key = (quest.DBName, step.Order);
        bool open =
            display.HasDetails
            && (
                _open.TryGetValue(key, out bool chosen)
                    ? chosen
                    : followed || state == StepState.Current
            );
        var ways = open ? ListedWays(display) : QuestPage.NoWays;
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
        QuestPage.StepDisplay display,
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

    /// <summary>The ways that an open step lists: all of a few, or the best of many.</summary>
    private IReadOnlyList<SourceChoice> ListedWays(QuestPage.StepDisplay display)
    {
        if (display.Choices.Count <= MaxListedWays)
            return display.Choices;
        if (_nav.SelectedItemSource is ItemSource selected)
            foreach (var choice in display.Choices)
                if (choice.Contains(selected))
                    return display.Only(choice);
        return display.Only(display.Best!);
    }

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
        var way = _page.GetWay(choice, choice.Primary, null);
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
            var way = _page.GetWay(choice, _page.Representative(choice, siblings), siblings);

            // Rows out of sight only keep their place. A list can have 146.
            float y = ImGui.GetCursorScreenPos().Y;
            if (way.Height > 0f && (y > bottom || y + way.Height < ImGui.GetWindowPos().Y))
            {
                ImGui.Dummy(new Vector2(1f, way.Height));
                continue;
            }

            ImGui.PushID(i);
            ImGui.BeginGroup();
            if (QuestPage.IsPart(choice))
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
        QuestPage.Way way,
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
        QuestPage.Way way,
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
    private string LedTo(QuestPage.Way way)
    {
        var selected = _nav.SelectedItemSource!;
        if (!ReferenceEquals(way.LedToSource, selected))
        {
            way.LedToSource = selected;
            way.LedTo = QuestPage.Summary(selected, null);
        }
        return way.LedTo;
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
        else if (ReferenceEquals(_page[step].Best, choice))
            // The best way may change later, for example when an enemy dies.
            _nav.NavigateTo(step, quest, _state.CurrentZone);
        else
            _nav.NavigateToSource(choice, step, quest, _state.CurrentZone);
    }

    /// <summary>All places of an enemy or a node, behind an arrow.</summary>
    private static void DrawPlaces(SourceChoice choice, QuestPage.Way way)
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
        var display = _page[page.Step];
        var sources = page.Source == null ? display.Sources : page.Source.Children;
        var choices = page.Source == null ? display.Choices : _page.PartsOf(page.Source);
        page.Count ??=
            choices.Count > 0 && QuestPage.IsPart(choices[0]) ? "What you need"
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
        var labels = _page.LabelsOf(step);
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
            var needs = _page.RequirementsOf(line);
            ImGui.PushID(i);
            DrawNeeds(needs);
            ImGui.PopID();
        }
    }

    // ── Rewards and prerequisites ───────────────────────────────────

    private void DrawRewards()
    {
        if (_page.RewardLines.Count == 0)
            return;
        Controls.Section("Rewards");
        foreach (var line in _page.RewardLines)
            Controls.Text(line.Text, line.Secondary ? Theme.TextSecondary : Theme.TextPrimary);
    }

    private void DrawPrerequisites(string heading)
    {
        var prerequisites = _page.Prerequisites;
        if (prerequisites.Count == 0)
            return;
        Controls.Section(heading);
        int? alternative = null;
        for (int i = 0; i < prerequisites.Count; i++)
        {
            var (prerequisite, label) = prerequisites[i];
            if (prerequisite.Alternative != alternative)
            {
                Controls.Text(alternative == null ? "One of these:" : "or", Theme.TextSecondary);
                alternative = prerequisite.Alternative;
            }
            bool completed = _page.IsCompleted(prerequisite.QuestKey);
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

    /// <summary>What still blocks a step or a way. A quest among it is a link.</summary>
    private void DrawNeeds(List<QuestPage.GateRequirement>? needs)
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
}
