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
/// Compact always-visible quest tracker overlay rendered via Dear ImGui.
/// Shows tracked quest objectives with navigation integration, sorting,
/// and state change animations.
///
/// Owns all animation state. TrackerState is pure logical state — this
/// class subscribes to its events and manages visual effects (fade-in,
/// fade-out, completion flash, step advance highlight).
/// </summary>
public sealed class TrackerWindow
{
    private const float DefaultLeft = 40f;
    private const float DefaultWidth = 380f;
    private const float DefaultHeight = 420f;
    private const float FadeInDuration = 0.3f;
    private const float FadeOutDuration = 0.3f;
    private const float CompletionFlashDuration = 1.5f;
    private const float CompletionLingerDuration = 2.0f;
    private const float StepAdvanceDuration = 0.8f;
    private const float CompactTintRounding = 3f;
    private const float CompactPadTop = 10f;
    private const float CompactPadBottom = 6f;
    private const float CompactPadLeft = 8f;
    private const float CompactPadRight = 6f;
    private const float LineGap = 1f;

    // In lines of text. The names stand out at the left edge, and a line runs
    // between the quests, so that the start of each shows at a glance.
    private const float EntryGap = 0.4f;
    private const float EntryIndent = 0.5f;
    private const int DrawFlagsRoundCornersAll = 240;

    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly NavigationController _nav;
    private readonly TrackerState _tracker;
    private readonly GuideWindow _guide;
    private readonly GuideConfig _config;
    private bool _visible = true;
    private LayoutResetState _layoutReset;
    private DefaultWindowSize _defaultSize = new(340f, 260f);

    // Animation state — owned by this window, not TrackerState
    private readonly Dictionary<string, EntryAnimation> _animations = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    // Entries being faded out (already removed from TrackerState)
    private readonly Dictionary<string, float> _fadingOut = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    // Completed quests pending auto-untrack after flash duration
    private readonly Dictionary<string, float> _completionTimers = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    // Sorted working copy — includes both tracked and fading-out entries
    private readonly List<string> _sorted = new();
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

    // Per-quest cached step index for detecting step advances
    private readonly Dictionary<string, int> _cachedStepIndex = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    // What each row draws: resolved steps and formatted strings. Rebuilt
    // with the sorted list (state version, tracker change, sort mode, or the
    // 2 s distance refresh) instead of formatted on every frame.
    private readonly Dictionary<string, TrackerRow> _rows = new(
        System.StringComparer.OrdinalIgnoreCase
    );

    // Scratch lists for PruneAnimations, reused across frames.
    private readonly List<string> _toUntrack = new();
    private readonly List<string> _expiredFades = new();

    // When true, the tracker renders as minimal floating text (no background,
    // no title bar, no header). Driven by previous frame's hover state.
    private bool _compact = true;

    // Content bounds from last frame, used to draw fitted tint backdrop
    // before the current frame's widgets (so the rect is behind the text).
    private Vector2 _contentMin;
    private Vector2 _contentMax;

    // Height of each entry when it was last drawn. The compact tracker leaves
    // out entries that would be cut off and says how many there are.
    private readonly Dictionary<string, float> _heights = new(
        System.StringComparer.OrdinalIgnoreCase
    );
    private int _hidden;
    private int _hiddenLabelCount;
    private string _hiddenLabel = "";

    /// <summary>Whether the last frame drew the tracker, and where. The arrow keeps clear of it.</summary>
    internal ScreenBox? Bounds =>
        _drawn ? new ScreenBox(_contentMin.X, _contentMin.Y, _contentMax.X, _contentMax.Y) : null;

    private bool _drawn;

    /// <summary>Where the space beside a tracker in its default place starts.</summary>
    internal static float DefaultRight(float scale) => DefaultLeft + (DefaultWidth + 16f) * scale;

    public bool Visible => _visible;

    public void Toggle() => _visible = !_visible;

    public void Show() => _visible = true;

    public void Hide() => _visible = false;

    public TrackerWindow(
        GuideData data,
        QuestStateTracker state,
        NavigationController nav,
        TrackerState tracker,
        GuideWindow guide,
        GuideConfig config
    )
    {
        _data = data;
        _state = state;
        _nav = nav;
        _tracker = tracker;
        _guide = guide;
        _config = config;
        _locate = quest =>
        {
            if (StepProgress.GetCurrentStep(quest, _state, _data) is not { } step)
                return StepDistance.Unknown;
            var plan = _nav.Planner.PlanInRound(quest, step);
            _plans[quest] = plan;
            return plan.Where;
        };

        // Subscribe to TrackerState events for animation triggers
        _tracker.Tracked += OnQuestTracked;
        _tracker.Untracked += OnQuestUntracked;
        _tracker.QuestCompleted += OnQuestCompleted;
        _tracker.StepAdvanced += OnQuestStepAdvanced;
    }

    public void Dispose()
    {
        _tracker.Tracked -= OnQuestTracked;
        _tracker.Untracked -= OnQuestUntracked;
        _tracker.QuestCompleted -= OnQuestCompleted;
        _tracker.StepAdvanced -= OnQuestStepAdvanced;
    }

    /// <summary>
    /// Advances completion linger and fade-out animations once per frame.
    /// Called by Plugin.Update even when the tracker is hidden or disabled.
    /// </summary>
    public void Update()
    {
        PruneAnimations();
    }

    // ── Event handlers ───────────────────────────────────────────────

    private void OnQuestTracked(string dbName)
    {
        _animations[dbName] = new EntryAnimation
        {
            AddedAt = UnityEngine.Time.realtimeSinceStartup,
        };
        _fadingOut.Remove(dbName); // cancel fade-out if re-tracked
        _visible = true; // show tracker when a quest is tracked
    }

    private void OnQuestUntracked(string dbName)
    {
        // Entry is already removed from TrackerState. Start fade-out
        // animation so it disappears gracefully when the window is visible.
        _fadingOut[dbName] = UnityEngine.Time.realtimeSinceStartup;
        _completionTimers.Remove(dbName);
    }

    private void OnQuestCompleted(string questKey)
    {
        var anim = GetOrDefaultAnim(questKey);
        anim.CompletedAt = UnityEngine.Time.realtimeSinceStartup;
        _animations[questKey] = anim;

        var quest = _data.GetByDBName(questKey);
        if (quest?.Flags is { Repeatable: true })
        {
            _completionTimers.Remove(questKey);
            _cachedStepIndex.Remove(questKey);
            return;
        }

        // Auto-untrack completed non-repeatable quests after the linger.
        _completionTimers[questKey] = UnityEngine.Time.realtimeSinceStartup;
    }

    private void OnQuestStepAdvanced(string questKey)
    {
        var anim = GetOrDefaultAnim(questKey);
        anim.StepAdvancedAt = UnityEngine.Time.realtimeSinceStartup;
        _animations[questKey] = anim;
    }

    // ── Draw ─────────────────────────────────────────────────────────

    /// <summary>
    /// Call from the ImGuiRenderer.OnLayout callback.
    /// Renders the tracker overlay when visible.
    /// </summary>
    public void Draw(bool inGameplay)
    {
        _drawn = false;
        if (!TrackerVisibilityPolicy.ShouldDraw(_visible, inGameplay, _tracker.Enabled))
            return;

        // Hide when a non-permanent game window overlaps us. Uses
        // previous frame's content bounds (stable — tracker isn't being
        // dragged while a game window opens). On the first frame before
        // any content has been drawn, _contentMax.Y == 0 so we skip the
        // check rather than suppress based on a zero rect.
        if (
            _contentMax.Y > _contentMin.Y
            && GameWindowOverlap.ShouldSuppressTracker(
                _contentMin.X,
                _contentMin.Y,
                _contentMax.X,
                _contentMax.Y
            )
        )
            return;

        RebuildSortedListIfNeeded();

        if (_sorted.Count == 0 && _fadingOut.Count == 0)
            return;

        var generation = _config.LayoutResetGeneration;
        var cond = _layoutReset.IsPending(generation) ? ImGuiCond.Always : ImGuiCond.FirstUseEver;
        var scale = _config.ResolvedUiScale;
        var display = Theme.DisplaySize();
        var size = new Vector2(DefaultWidth * scale, DefaultHeight * scale);
        ImGui.SetNextWindowSize(size, cond);
        ImGui.SetNextWindowPos(
            new Vector2(DefaultLeft, display.Y * 0.5f),
            cond,
            new Vector2(0f, 0.5f)
        );

        // Compact mode: transparent background and chrome, same layout.
        // Expanded mode: full window with visible title bar and header.
        // _compact is set from the previous frame's hover state.
        // All elements occupy space in both modes to prevent layout jumps.
        int extraColors = 0;
        var windowStarted = false;
        using var style = Theme.WindowStyleScope(scale);
        try
        {
            if (_compact)
            {
                // Fully transparent window — the tint backdrop is drawn
                // manually in DrawQuestList to cover only actual content.
                ImGui.PushStyleColor(ImGuiCol.WindowBg, 0u);
                ImGui.PushStyleColor(ImGuiCol.ChildBg, 0u);
                ImGui.PushStyleColor(ImGuiCol.Border, 0u);
                ImGui.PushStyleColor(ImGuiCol.TitleBg, 0u);
                ImGui.PushStyleColor(ImGuiCol.TitleBgActive, 0u);
                ImGui.PushStyleColor(ImGuiCol.TitleBgCollapsed, 0u);
                ImGui.PushStyleColor(ImGuiCol.Button, 0u);
                ImGui.PushStyleColor(ImGuiCol.FrameBg, 0u);
                // The scrollbar keeps its place, so that nothing wraps anew on hover.
                ImGui.PushStyleColor(ImGuiCol.ScrollbarBg, 0u);
                ImGui.PushStyleColor(ImGuiCol.ScrollbarGrab, 0u);
                extraColors = 10;
            }

            // Draw fitted tint backdrop using last frame's content bounds.
            // Uses the background draw list so the rect appears behind all
            // ImGui content, and is not clipped by the child scroll region.
            if (_compact && _contentMax.Y > _contentMin.Y)
            {
                float opacity = _config.TrackerBackgroundOpacity.Value;
                var bgDl = CimguiNative.igGetBackgroundDrawList_Nil();
                var min = new CimguiNative.Vec2(_contentMin.X, _contentMin.Y);
                var max = new CimguiNative.Vec2(_contentMax.X, _contentMax.Y);
                CimguiNative.ImDrawList_AddRectFilled(
                    bgDl,
                    min,
                    max,
                    Theme.WithAlpha(Theme.Panel, opacity),
                    CompactTintRounding * scale,
                    DrawFlagsRoundCornersAll
                );
                CimguiNative.ImDrawList_AddRect(
                    bgDl,
                    min,
                    max,
                    Theme.WithAlpha(Theme.BorderDim, opacity),
                    CompactTintRounding * scale,
                    DrawFlagsRoundCornersAll,
                    Math.Max(1f, scale)
                );
                if (_hidden > 0)
                    CimguiNative.AddText(
                        bgDl,
                        _contentMin.X + CompactPadLeft * scale,
                        _contentMax.Y - ImGui.GetFontSize() - CompactPadBottom * 0.5f * scale,
                        Theme.TextSecondary,
                        HiddenLabel()
                    );
            }

            var flags =
                ImGuiWindowFlags.NoCollapse
                | ImGuiWindowFlags.NoFocusOnAppearing
                | ImGuiWindowFlags.NoNav
                | ImGuiWindowFlags.NoBringToFrontOnFocus;
            if (_compact)
                flags |= ImGuiWindowFlags.NoResize | ImGuiWindowFlags.NoScrollbar;

            // ###Tracker keeps a stable window ID across modes.
            // Compact: empty display title + no ref bool = no text, no X button.
            // Expanded: "Quest Tracker" display title + ref bool = title + close.
            bool beginOpen;
            if (_compact)
                beginOpen = ImGui.Begin("###Tracker", flags);
            else
                beginOpen = ImGui.Begin("Quest Tracker###Tracker", ref _visible, flags);
            windowStarted = true;
            _layoutReset.Applied(generation);
            _defaultSize.Apply(size, scale, 0f);

            if (beginOpen)
            {
                _drawn = true;
                // Header bar always occupies space; invisible in compact mode.
                if (_compact)
                {
                    ImGui.PushStyleVar(ImGuiStyleVar.Alpha, 0f);
                    try
                    {
                        DrawHeaderBar();
                    }
                    finally
                    {
                        ImGui.PopStyleVar();
                    }
                }
                else
                {
                    DrawHeaderBar();
                }

                DrawQuestList();

                // Update compact state from this frame for next frame.
                // Hover alone drives expanded mode. For resize/drag stability,
                // also stay expanded while the mouse button is held on a focused
                // window — but not on passive focus (e.g. another window closing
                // or F6 reload transferring focus here).
                bool hovered = ImGui.IsWindowHovered(ImGuiHoveredFlags.RootAndChildWindows);
                bool activeInteraction =
                    ImGui.IsWindowFocused(ImGuiFocusedFlags.RootAndChildWindows)
                    && ImGui.IsMouseDown(ImGuiMouseButton.Left);
                _compact = !hovered && !activeInteraction;

                // Release passive focus so the next click doesn't briefly
                // flash chrome before focus moves elsewhere.
                if (_compact && ImGui.IsWindowFocused(ImGuiFocusedFlags.RootAndChildWindows))
                    ImGui.SetWindowFocus(null);
            }

            Theme.ClampWindowPosition();
        }
        finally
        {
            if (windowStarted)
                ImGui.End();
            if (extraColors > 0)
                ImGui.PopStyleColor(extraColors);
        }
    }

    // ── Header bar ───────────────────────────────────────────────────

    private void DrawHeaderBar()
    {
        ImGui.TextUnformatted("Sort:");
        ImGui.SameLine();
        DrawSortButton("Distance##tsort", TrackerSortMode.Proximity, "Nearest quest first");
        ImGui.SameLine(0, 4f * _config.ResolvedUiScale);
        DrawSortButton("Level##tsort", TrackerSortMode.Level, "Lowest level first");
        ImGui.SameLine(0, 4f * _config.ResolvedUiScale);
        DrawSortButton("Name##tsort", TrackerSortMode.Alphabetical, "From A to Z");

        ImGui.Separator();
    }

    private void DrawSortButton(string label, TrackerSortMode mode, string tooltip)
    {
        if (!Controls.Choice(label, _tracker.SortMode == mode, tooltip))
            return;
        _tracker.SortMode = mode;
        _lastSortMode = mode;
        RebuildSortedList();
    }

    private string HiddenLabel()
    {
        if (_hiddenLabelCount != _hidden)
        {
            _hiddenLabelCount = _hidden;
            _hiddenLabel = $"{_hidden} more below";
        }
        return _hiddenLabel;
    }

    // ── Quest list ───────────────────────────────────────────────────

    private void DrawQuestList()
    {
        ImGui.BeginChild("##TrackerScroll", Vector2.Zero, false);
        try
        {
            var childPos = ImGui.GetWindowPos();
            float childWidth = ImGui.GetWindowWidth();
            float visibleBottom = childPos.Y + ImGui.GetWindowHeight();
            var contentBottom = ImGui.GetCursorScreenPos();
            int hidden = 0;
            bool isFirst = true;
            float gap = EntryGap * ImGui.GetFontSize();

            for (int i = 0; i < _sorted.Count; i++)
            {
                var questKey = _sorted[i];
                var quest = _data.GetByDBName(questKey);
                float alpha = quest == null ? 0f : EntryAlpha(questKey);
                if (alpha <= 0f)
                    continue;

                if (!isFirst)
                    ImGui.SetCursorPosY(ImGui.GetCursorPosY() + gap);
                float top = ImGui.GetCursorScreenPos().Y;
                if (
                    _compact
                    && !isFirst
                    && _heights.TryGetValue(questKey, out float height)
                    && top + height > visibleBottom
                )
                {
                    // Keep its place, so that the list doesn't jump on hover.
                    ImGui.Dummy(new Vector2(1f, height));
                    hidden++;
                    continue;
                }
                if (!isFirst)
                    DrawRule(top - (gap + ImGui.GetStyle().ItemSpacing.Y) * 0.5f, alpha);
                DrawQuestEntry(quest!, questKey, alpha);
                isFirst = false;
                contentBottom = ImGui.GetCursorScreenPos();
                _heights[questKey] = contentBottom.Y - top - ImGui.GetStyle().ItemSpacing.Y;
            }
            _hidden = hidden;

            // Record bounds for next frame's backdrop with per-side padding
            // tuned so the visual gap looks even despite ImGui's internal
            // window padding and trailing item spacing.
            // Clamp bottom to visible child bounds so off-screen scrolled
            // entries don't extend the backdrop past the window edge.
            // When scrolling, use the child's visible bottom edge directly.
            float scale = _config.ResolvedUiScale;
            float bottomY =
                contentBottom.Y <= visibleBottom
                    ? contentBottom.Y + CompactPadBottom * scale
                    : visibleBottom + CompactPadBottom * scale;
            if (hidden > 0)
                bottomY += ImGui.GetFontSize();
            _contentMin = new Vector2(
                childPos.X - CompactPadLeft * scale,
                childPos.Y - CompactPadTop * scale
            );
            _contentMax = new Vector2(childPos.X + childWidth + CompactPadRight * scale, bottomY);
        }
        finally
        {
            ImGui.EndChild();
        }
    }

    /// <summary>How far an entry has faded in or out. Zero when it isn't drawn.</summary>
    private float EntryAlpha(string questKey)
    {
        float now = UnityEngine.Time.realtimeSinceStartup;
        bool navigationOrigin = questKey == _lastNavigationQuestKey;
        if (!navigationOrigin && _fadingOut.TryGetValue(questKey, out float fadeStart))
            return UnityEngine.Mathf.Clamp01(1f - (now - fadeStart) / FadeOutDuration);
        if (!navigationOrigin && !_tracker.IsTracked(questKey))
            return 0f;
        float addedAt = GetOrDefaultAnim(questKey).AddedAt;
        // The first frame shows a little, because zero means that nothing is there.
        return addedAt > 0
            ? UnityEngine.Mathf.Clamp((now - addedAt) / FadeInDuration, 0.01f, 1f)
            : 1f;
    }

    /// <summary>A thin line between two quests.</summary>
    private static void DrawRule(float y, float alpha)
    {
        float left = ImGui.GetCursorScreenPos().X;
        float thickness = Math.Max(1f, (float)Math.Round(ImGui.GetFontSize() * 0.05f));
        CimguiNative.ImDrawList_AddRectFilled(
            CimguiNative.igGetWindowDrawList(),
            new CimguiNative.Vec2(left, (float)Math.Round(y)),
            new CimguiNative.Vec2(
                left + ImGui.GetContentRegionAvail().X,
                (float)Math.Round(y) + thickness
            ),
            Theme.WithAlpha(Theme.BorderDim, alpha),
            0f,
            0
        );
    }

    private void DrawQuestEntry(QuestEntry quest, string questKey, float entryAlpha)
    {
        var anim = GetOrDefaultAnim(questKey);
        float now = UnityEngine.Time.realtimeSinceStartup;

        ImGui.PushID(questKey);

        if (entryAlpha < 1f)
            ImGui.PushStyleVar(ImGuiStyleVar.Alpha, entryAlpha);

        // Flash the name for a moment: green when the quest is done, gold when
        // the next step starts.
        uint? flash = null;
        if (anim.CompletedAt > 0 && now - anim.CompletedAt < CompletionFlashDuration)
            flash = Theme.Success;
        else if (anim.StepAdvancedAt > 0 && now - anim.StepAdvancedAt < StepAdvanceDuration)
            flash = Theme.TextPrimary;

        if (!_rows.TryGetValue(questKey, out var row))
        {
            row = BuildRow(quest);
            _rows[questKey] = row;
        }

        // Lines of one quest stand closer together than the quests.
        ImGui.PushStyleVar(
            ImGuiStyleVar.ItemSpacing,
            new Vector2(ImGui.GetStyle().ItemSpacing.X, LineGap * _config.ResolvedUiScale)
        );
        ImGui.BeginGroup();
        bool onButton = DrawNameLine(quest, row, flash);
        float indent = EntryIndent * ImGui.GetFontSize();
        ImGui.Indent(indent);
        QuestEntry? clicked;
        if (_nav.OriginQuest?.DBName == quest.DBName && NavigationDisplay.HasGuidance(_nav))
            clicked = NavigationDisplay.DrawNextAction(
                _nav,
                _state.CurrentZone,
                row.Details.Count > 0 ? row.Details[0] : row.StepLine,
                row.Count,
                row.Travels
            );
        else if (row.IsWarning)
        {
            clicked = null;
            Controls.Text(row.StepLine, Theme.Warning);
        }
        else
            clicked = NavigationDisplay.DrawWords(row.StepLine, row.Purpose, null, false, row.Task);
        if (clicked != null)
        {
            _state.SelectQuest(clicked);
            _guide.Show();
        }
        // The player follows this quest, so what helps with the step stays in view.
        if (_nav.OriginQuest?.DBName == quest.DBName)
            for (int i = 1; i < row.Details.Count; i++)
                Controls.Text(row.Details[i], Theme.TextSecondary);
        ImGui.Unindent(indent);
        // The entry keeps the usual room below it, which its height counts on.
        ImGui.PopStyleVar();
        ImGui.EndGroup();
        if (!onButton && ImGui.IsItemHovered())
            DrawEntryTooltip(quest, row);

        // Right-click context menu
        if (ImGui.BeginPopupContextItem(row.ContextId))
        {
            if (_tracker.IsTracked(quest.DBName) && ImGui.Selectable("Untrack"))
                _tracker.Untrack(quest.DBName);
            if (ImGui.Selectable("Open in Guide"))
            {
                _state.SelectQuest(quest);
                _guide.Show();
            }
            ImGui.EndPopup();
        }

        if (entryAlpha < 1f)
            ImGui.PopStyleVar();

        ImGui.PopID();
    }

    // ── NAV button ───────────────────────────────────────────────────

    /// <summary>Returns whether the mouse is on the button, which has its own tooltip.</summary>
    private bool DrawNavButton(QuestEntry quest, TrackerRow row)
    {
        var rawStep = row.RawStep;
        bool navigable = row.DisplayStep?.TargetKey != null;
        bool isActive = rawStep != null && _nav.IsNavigating(quest.DBName, rawStep.Order);
        if (
            Controls.NavButton(
                "##nav",
                isActive,
                navigable || isActive,
                isActive ? Controls.NavOnTooltip
                    : navigable ? "Show the way to the current step"
                    : Controls.NavOffTooltip
            )
        )
        {
            if (isActive)
                _nav.Clear();
            else
                // Pass raw step + original quest. NavigateTo captures the
                // origin identity and resolves sub-quests internally.
                _nav.NavigateTo(rawStep!, quest, _state.CurrentZone);
        }
        return ImGui.IsItemHovered();
    }

    // ── Quest name and distance ──────────────────────────────────────

    /// <summary>
    /// The name, then the distance and [NAV] at the right edge. The name wraps
    /// in front of them, so that no part of it is cut off. Returns whether the
    /// mouse is on the button.
    /// </summary>
    private bool DrawNameLine(QuestEntry quest, TrackerRow row, uint? flash)
    {
        float fontSize = ImGui.GetFontSize();
        var start = ImGui.GetCursorPos();
        var screen = ImGui.GetCursorScreenPos();
        float right = start.X + ImGui.GetContentRegionAvail().X;
        bool onButton = false;
        if (_config.ShowArrow.Value || _config.ShowGroundPath.Value)
        {
            right -= Controls.NavWidth;
            ImGui.SetCursorPos(new Vector2(right, start.Y));
            onButton = DrawNavButton(quest, row);
            right -= fontSize * 0.5f;
        }
        if (row.Distance != null)
        {
            if (row.FontSize != fontSize)
            {
                row.FontSize = fontSize;
                row.DistanceWidth = CimguiNative.CalcTextSize(row.Distance).X;
            }
            right -= row.DistanceWidth;
            CimguiNative.AddText(
                CimguiNative.igGetWindowDrawList(),
                screen.X + right - start.X,
                screen.Y,
                CimguiNative.igGetColorU32_U32(Theme.TextPrimary),
                row.Distance
            );
            right -= fontSize * 0.5f;
        }

        ImGui.SetCursorPos(start);
        ImGui.PushStyleColor(ImGuiCol.Text, flash ?? Theme.GetQuestColor(_state, quest));
        ImGui.PushTextWrapPos(right);
        ImGui.PushFont(OutlinedFontAtlas.Name);
        ImGui.TextUnformatted(row.Name);
        ImGui.PopFont();
        ImGui.PopTextWrapPos();
        ImGui.PopStyleColor();
        if (!ImGui.IsItemHovered())
            return onButton;
        var min = ImGui.GetItemRectMin();
        var max = ImGui.GetItemRectMax();
        CimguiNative.ImDrawList_AddLine(
            CimguiNative.igGetWindowDrawList(),
            new CimguiNative.Vec2(min.X, max.Y),
            new CimguiNative.Vec2(max.X, max.Y),
            Theme.Gold,
            1f
        );
        if (ImGui.IsMouseClicked(ImGuiMouseButton.Left))
        {
            _state.SelectQuest(quest);
            _guide.Show();
        }
        return onButton;
    }

    // ── Details on hover ─────────────────────────────────────────────

    private void DrawEntryTooltip(QuestEntry quest, TrackerRow row)
    {
        Controls.BeginTooltip();
        Controls.TooltipText(row.Name, Theme.Gold);
        if (row.Level != null)
            Controls.TooltipText(row.Level, Theme.TextSecondary);
        foreach (string detail in row.Details)
            Controls.TooltipText(
                detail,
                ReferenceEquals(detail, row.WhatFor) ? Theme.TextSecondary : Theme.TextPrimary
            );
        if (row.Task != null)
            Controls.TooltipText(row.Task, Theme.Warning);
        if (_nav.OriginQuest?.DBName == quest.DBName)
        {
            if (_nav.SelectedSourceLocation is string location)
                Controls.TooltipText(location, Theme.TextSecondary);
            if (_nav.SelectedSourceOdds is string odds)
                Controls.TooltipText(odds, Theme.TextSecondary);
            if (
                _nav.SelectedItemSource is { } source
                && SourceListText.Detail(source) is string detail
            )
                Controls.TooltipText(detail, Theme.TextSecondary);
        }
        Controls.TooltipText(
            "Click the name to open the quest. Right-click for more.",
            Theme.TextSecondary
        );
        Controls.EndTooltip();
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
                : quest.CannotComplete ? QuestDetailPanel.CannotCompleteText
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

    // ── Animation management ─────────────────────────────────────────

    /// <summary>
    /// Clean up expired animations and handle completion→untrack lifecycle.
    /// </summary>
    private void PruneAnimations()
    {
        if (_completionTimers.Count == 0 && _fadingOut.Count == 0)
            return;

        float now = UnityEngine.Time.realtimeSinceStartup;

        // Auto-untrack completed quests after the flash duration
        _toUntrack.Clear();
        foreach (var (dbName, startTime) in _completionTimers)
        {
            if (now - startTime > CompletionLingerDuration)
                _toUntrack.Add(dbName);
        }
        foreach (var dbName in _toUntrack)
        {
            _completionTimers.Remove(dbName);
            _tracker.Untrack(dbName); // fires OnQuestUntracked → starts fade-out
        }

        // Remove expired fade-out entries
        _expiredFades.Clear();
        foreach (var (dbName, startTime) in _fadingOut)
        {
            if (now - startTime > FadeOutDuration)
                _expiredFades.Add(dbName);
        }
        foreach (var dbName in _expiredFades)
        {
            _fadingOut.Remove(dbName);
            _animations.Remove(dbName);
            _cachedStepIndex.Remove(dbName);
            _rows.Remove(dbName);
            _heights.Remove(dbName);
        }
    }

    // ── Sort management ──────────────────────────────────────────────

    private void RebuildSortedListIfNeeded()
    {
        bool trackerDirty = _tracker.IsDirty;
        bool stateDirty = _state.Version != _lastStateVersion;
        bool sortModeChanged = _tracker.SortMode != _lastSortMode;
        string? navigationQuest = _nav.OriginQuest?.DBName;
        int navigationStep = _nav.OriginStep?.Order ?? 0;
        bool navigationChanged =
            navigationQuest != _lastNavigationQuestKey
            || navigationStep != _lastNavigationStepOrder;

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
        _lastProximitySort = UnityEngine.Time.realtimeSinceStartup;

        // Compute distances once — used by proximity sort and by
        // DrawQuestNameAndLevel to display distance for same-zone quests.
        if (GameData.PlayerControl != null)
        {
            _plans.Clear();
            _nav.Planner.BeginRound();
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

    // ── Step advance detection ───────────────────────────────────────

    /// <summary>
    /// Step progress derives from quest and inventory state, which bumps the
    /// state version, so checking on every sorted-list rebuild catches each
    /// advance on the frame it happens.
    /// </summary>
    private void DetectStepAdvances()
    {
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

    // ── Helpers ──────────────────────────────────────────────────────

    private EntryAnimation GetOrDefaultAnim(string dbName) =>
        _animations.TryGetValue(dbName, out var anim) ? anim : default;

    // ── Animation data ───────────────────────────────────────────────

    private struct EntryAnimation
    {
        public float AddedAt;
        public float CompletedAt;
        public float StepAdvancedAt;
    }

    /// <summary>What one tracker row draws, built by <see cref="BuildRow"/>.</summary>
    private sealed class TrackerRow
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
}
