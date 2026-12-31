extern alias vectors;

using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using ImGuiNET;
using Vector2 = vectors::System.Numerics.Vector2;

namespace AdventureGuide.UI;

/// <summary>
/// Main AdventureGuide window rendered via Dear ImGui.
/// Orchestrates QuestListPanel and QuestDetailPanel.
/// </summary>
public sealed class GuideWindow
{
    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly FilterState _filter = new();
    private readonly QuestListPanel _listPanel;
    private readonly QuestDetailPanel _detailPanel;
    private readonly NavigationHistory _history;
    private readonly GuideConfig _config;

    private bool _visible;
    private LayoutResetState _layoutReset;
    private DefaultWindowSize _defaultSize = new(780f, 530f);

    public bool Visible => _visible;

    public FilterState Filter => _filter;

    public GuideWindow(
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
        _history = history;
        _config = config;
        _listPanel = new QuestListPanel(data, state, _filter, tracker);
        _detailPanel = new QuestDetailPanel(data, state, nav, tracker, config);
    }

    public void Toggle() => _visible = !_visible;

    public void Show() => _visible = true;

    public void Hide() => _visible = false;

    /// <summary>
    /// Renders the full guide window when visible.
    /// Called from the native adapter's ImGui draw callback.
    /// </summary>
    public void Draw()
    {
        if (!_visible)
            return;

        var generation = _config.LayoutResetGeneration;
        var cond = _layoutReset.IsPending(generation) ? ImGuiCond.Always : ImGuiCond.FirstUseEver;
        var scale = _config.ResolvedUiScale;
        var display = Theme.DisplaySize();
        var size = new Vector2(900f * scale, 620f * scale);
        ImGui.SetNextWindowSize(size, cond);
        ImGui.SetNextWindowPos(
            new Vector2(display.X * 0.5f, display.Y * 0.5f),
            cond,
            new Vector2(0.5f, 0.5f)
        );

        using var style = Theme.WindowStyleScope(scale);
        var windowStarted = false;
        try
        {
            var beginOpen = ImGui.Begin(
                "Adventure Guide",
                ref _visible,
                ImGuiWindowFlags.NoCollapse
            );
            windowStarted = true;
            _layoutReset.Applied(generation);
            _defaultSize.Apply(size, scale);
            if (beginOpen)
                DrawPanels();

            Theme.ClampWindowPosition();
        }
        finally
        {
            if (windowStarted)
                ImGui.End();
        }
    }

    private void DrawPanels()
    {
        var contentRegion = ImGui.GetContentRegionAvail();
        float leftWidth = contentRegion.X * Theme.LeftPanelRatio;

        // Left panel: quest list
        ImGui.BeginChild("##LeftPanel", new Vector2(leftWidth, 0), true);
        try
        {
            _listPanel.Draw();
        }
        finally
        {
            ImGui.EndChild();
        }

        ImGui.SameLine();

        // Right panel: quest detail
        ImGui.BeginChild("##RightPanel", Vector2.Zero, true);
        try
        {
            DrawHistoryButtons();
            _detailPanel.Draw();
        }
        finally
        {
            ImGui.EndChild();
        }
    }

    private void DrawHistoryButtons()
    {
        DrawHistoryButton("< Back", _history.CanGoBack, "The quest you looked at before", false);
        ImGui.SameLine();
        DrawHistoryButton("Forward >", _history.CanGoForward, "The quest you came back from", true);
        ImGui.Separator();
    }

    private void DrawHistoryButton(string label, bool enabled, string tooltip, bool forward)
    {
        ImGui.PushStyleColor(ImGuiCol.Text, enabled ? Theme.TextPrimary : Theme.TextDisabled);
        bool clicked = ImGui.SmallButton(label);
        ImGui.PopStyleColor();
        if (enabled && ImGui.IsItemHovered())
            Controls.Tooltip(tooltip);
        if (!clicked || !enabled)
            return;
        var page = forward ? _history.Forward() : _history.Back();
        if (page is { Type: NavigationHistory.PageType.Quest } quest)
            _state.SelectedQuestKey = quest.Key;
    }
}
