extern alias vectors;

using AdventureGuide.Rendering;
using ImGuiNET;
using V2 = AdventureGuide.Rendering.CimguiNative.Vec2;
using Vector2 = vectors::System.Numerics.Vector2;

namespace AdventureGuide.UI;

/// <summary>A symbol that says the same as a text color, for players who can't tell the colors apart.</summary>
internal enum StatusSymbol
{
    None,
    Done,
    Current,
    Open,
    Ready,
    Warning,
}

/// <summary>Buttons, symbols and tooltips that the list, the quest page and the tracker share.</summary>
internal static class Controls
{
    private const int RoundAllCorners = 240;
    private const string NavText = "NAV";
    internal const string NavOnTooltip = "Stop showing the way";
    internal const string NavOffTooltip = "The guide knows no place for this step";

    /// <summary>Width of the column that holds a <see cref="Symbol"/> before a text.</summary>
    internal static float SymbolWidth => ImGui.GetFontSize() * 0.9f;

    private static float _navFontSize;
    private static float _navWidth;

    internal static float NavWidth
    {
        get
        {
            float line = ImGui.GetFontSize();
            if (_navFontSize != line)
            {
                _navFontSize = line;
                _navWidth = line * 1.1f + CimguiNative.CalcTextSize(NavText).X;
            }
            return _navWidth;
        }
    }

    /// <summary>
    /// The switch that shows the way to a step. It is on for one step at a time:
    /// gold with a filled arrow. Otherwise it is blue with an empty arrow.
    /// </summary>
    internal static bool NavButton(string id, bool active, bool enabled, string tooltip)
    {
        float line = ImGui.GetFontSize();
        float width = NavWidth;
        var start = ImGui.GetCursorScreenPos();
        bool clicked = ImGui.InvisibleButton(id, new Vector2(width, line)) && enabled;
        bool hovered = ImGui.IsItemHovered();
        bool lit = hovered && enabled;

        var list = CimguiNative.igGetWindowDrawList();
        var min = new V2(start.X, start.Y);
        var max = new V2(start.X + width, start.Y + line);
        uint fill =
            active ? (lit ? Theme.GoldFillHovered : Theme.GoldFill)
            : lit ? Theme.RaisedHovered
            : enabled ? Theme.Raised
            : Theme.Surface;
        uint edge = active ? Theme.Border : Theme.BorderDim;
        uint ink =
            active ? Theme.Gold
            : enabled ? Theme.TextPrimary
            : Theme.TextDisabled;
        float round = line * 0.12f;
        CimguiNative.ImDrawList_AddRectFilled(list, min, max, Faded(fill), round, RoundAllCorners);
        CimguiNative.ImDrawList_AddRect(
            list,
            min,
            max,
            Faded(edge),
            round,
            RoundAllCorners,
            Math.Max(1f, line * 0.05f)
        );

        float middle = start.Y + line * 0.5f;
        float left = start.X + line * 0.3f;
        float half = line * 0.2f;
        var top = new V2(left, middle - half);
        var tip = new V2(left + half * 1.7f, middle);
        var bottom = new V2(left, middle + half);
        if (active)
            CimguiNative.ImDrawList_AddTriangleFilled(list, top, tip, bottom, Faded(ink));
        else
            CimguiNative.ImDrawList_AddTriangle(
                list,
                top,
                tip,
                bottom,
                Faded(ink),
                Math.Max(1f, line * 0.07f)
            );
        CimguiNative.AddText(list, start.X + line * 0.85f, start.Y, Faded(ink), NavText);

        if (hovered)
            Tooltip(tooltip);
        return clicked;
    }

    /// <summary>An arrow that opens and closes what stands below it. Returns whether it was clicked.</summary>
    internal static bool FoldArrow(string id, bool open)
    {
        float line = ImGui.GetFontSize();
        var start = ImGui.GetCursorScreenPos();
        bool clicked = ImGui.InvisibleButton(id, new Vector2(SymbolWidth, line));
        bool hovered = ImGui.IsItemHovered();
        float x = start.X + line * 0.36f;
        float y = start.Y + line * 0.5f;
        float r = line * 0.2f;
        uint color = Faded(hovered ? Theme.Gold : Theme.TextSecondary);
        var list = CimguiNative.igGetWindowDrawList();
        if (open)
            CimguiNative.ImDrawList_AddTriangleFilled(
                list,
                new V2(x - r, y - r * 0.6f),
                new V2(x + r, y - r * 0.6f),
                new V2(x, y + r * 0.8f),
                color
            );
        else
            CimguiNative.ImDrawList_AddTriangleFilled(
                list,
                new V2(x - r * 0.6f, y - r),
                new V2(x + r * 0.8f, y),
                new V2(x - r * 0.6f, y + r),
                color
            );
        if (hovered)
            Tooltip(open ? "Hide the details" : "Show the details");
        return clicked;
    }

    /// <summary>
    /// Text with an underlined quest name that opens the quest. If the line is
    /// too long, the name starts a new one. Returns whether the name was clicked.
    /// </summary>
    internal static bool LinkText(
        string before,
        string name,
        string after,
        uint color,
        string tooltip = "Open this quest"
    )
    {
        float room =
            (Theme.TextEdge > 0f ? Theme.TextEdge : ImGui.GetWindowContentRegionMax().X)
            - ImGui.GetCursorPosX();
        float lead = CimguiNative.CalcTextSize(before).X;
        float link = CimguiNative.CalcTextSize(name).X;
        bool fits = lead + link + CimguiNative.CalcTextSize(after).X <= room;

        ImGui.BeginGroup();
        ImGui.PushStyleColor(ImGuiCol.Text, color);
        if (before.Length > 0)
        {
            ImGui.TextUnformatted(before);
            if (fits)
                ImGui.SameLine(0f, 0f);
        }
        Theme.TextWrapped(name);
        ImGui.PopStyleColor();
        bool hovered = ImGui.IsItemHovered();
        var min = ImGui.GetItemRectMin();
        var max = ImGui.GetItemRectMax();
        CimguiNative.ImDrawList_AddLine(
            CimguiNative.igGetWindowDrawList(),
            new V2(min.X, max.Y - 1f),
            new V2(max.X, max.Y - 1f),
            Faded(hovered ? Theme.Gold : color),
            Math.Max(1f, ImGui.GetFontSize() * 0.05f)
        );
        bool clicked = hovered && ImGui.IsMouseClicked(ImGuiMouseButton.Left);
        if (hovered)
            Tooltip(tooltip);
        if (fits && after.Length > 0)
        {
            ImGui.SameLine(0f, 0f);
            Text(after, color);
        }
        ImGui.EndGroup();
        return clicked;
    }

    /// <summary>One of several choices, such as a sort order. The chosen one is underlined in gold.</summary>
    internal static bool Choice(string label, bool chosen, string tooltip)
    {
        ImGui.PushStyleColor(ImGuiCol.Text, chosen ? Theme.Gold : Theme.TextPrimary);
        ImGui.PushStyleColor(ImGuiCol.Button, Theme.Raised);
        bool clicked = ImGui.SmallButton(label);
        ImGui.PopStyleColor(2);
        if (chosen)
        {
            var min = ImGui.GetItemRectMin();
            var max = ImGui.GetItemRectMax();
            CimguiNative.ImDrawList_AddRectFilled(
                CimguiNative.igGetWindowDrawList(),
                new V2(min.X, max.Y - Math.Max(1f, ImGui.GetFontSize() * 0.1f)),
                new V2(max.X, max.Y),
                Faded(Theme.Gold),
                0f,
                0
            );
        }
        if (ImGui.IsItemHovered())
            Tooltip(tooltip);
        return clicked;
    }

    /// <summary>Draw a symbol in its column. The next item starts behind the column.</summary>
    internal static void Symbol(StatusSymbol symbol)
    {
        var start = ImGui.GetCursorScreenPos();
        DrawSymbol(symbol, start.X, start.Y);
        ImGui.Dummy(new Vector2(SymbolWidth, ImGui.GetFontSize()));
        ImGui.SameLine(0f, 0f);
    }

    /// <summary>Draw a symbol into the line of text that starts at this point of the screen.</summary>
    internal static void DrawSymbol(StatusSymbol symbol, float x, float y)
    {
        if (symbol == StatusSymbol.None)
            return;
        float line = ImGui.GetFontSize();
        var list = CimguiNative.igGetWindowDrawList();
        float cx = x + line * 0.32f;
        float cy = y + line * 0.5f;
        float r = line * 0.21f;
        float thin = Math.Max(1f, line * 0.08f);
        switch (symbol)
        {
            case StatusSymbol.Done:
                uint green = Faded(Theme.Success);
                float bold = Math.Max(1.5f, line * 0.11f);
                var corner = new V2(cx - r * 0.25f, cy + r * 0.85f);
                CimguiNative.ImDrawList_AddLine(
                    list,
                    new V2(cx - r * 1.1f, cy),
                    corner,
                    green,
                    bold
                );
                CimguiNative.ImDrawList_AddLine(
                    list,
                    corner,
                    new V2(cx + r * 1.2f, cy - r * 0.95f),
                    green,
                    bold
                );
                break;
            case StatusSymbol.Current:
                Diamond(list, cx, cy, r * 1.15f, Faded(Theme.Gold));
                break;
            case StatusSymbol.Ready:
                CimguiNative.ImDrawList_AddCircle(
                    list,
                    new V2(cx, cy),
                    r,
                    Faded(Theme.QuestImplicit),
                    12,
                    thin
                );
                CimguiNative.ImDrawList_AddCircleFilled(
                    list,
                    new V2(cx, cy),
                    r * 0.45f,
                    Faded(Theme.QuestImplicit),
                    8
                );
                break;
            case StatusSymbol.Open:
                CimguiNative.ImDrawList_AddCircle(
                    list,
                    new V2(cx, cy),
                    r,
                    Faded(Theme.TextSecondary),
                    12,
                    thin
                );
                break;
            case StatusSymbol.Warning:
                CimguiNative.AddText(list, cx - line * 0.1f, y, Faded(Theme.Warning), "!");
                break;
        }
    }

    private static void Diamond(IntPtr list, float x, float y, float r, uint color) =>
        CimguiNative.ImDrawList_AddQuadFilled(
            list,
            new V2(x, y - r),
            new V2(x + r, y),
            new V2(x, y + r),
            new V2(x - r, y),
            color
        );

    /// <summary>An open ring with an arrowhead: the quest can be done again.</summary>
    internal static void DrawRepeatSymbol(float x, float y)
    {
        float line = ImGui.GetFontSize();
        float r = line * 0.22f;
        float cx = x + line * 0.32f;
        float cy = y + line * 0.5f;
        uint color = Faded(Theme.TextSecondary);
        var list = CimguiNative.igGetWindowDrawList();
        CimguiNative.ImDrawList_PathArcTo(list, new V2(cx, cy), r, 0.3f, 5.2f, 14);
        CimguiNative.ImDrawList_PathStroke(list, color, 0, Math.Max(1f, line * 0.08f));
        float ax = cx + r * 0.55f;
        float ay = cy - r * 0.85f;
        float a = line * 0.15f;
        CimguiNative.ImDrawList_AddTriangleFilled(
            list,
            new V2(ax - a * 0.4f, ay - a),
            new V2(ax + a, ay + a * 0.5f),
            new V2(ax - a * 0.7f, ay + a * 0.8f),
            color
        );
    }

    /// <summary>A heading with a line below it, set off from the part above.</summary>
    internal static void Section(string label)
    {
        ImGui.Dummy(new Vector2(1f, ImGui.GetFontSize() * 0.3f));
        ImGui.TextUnformatted(label);
        ImGui.Separator();
        ImGui.Spacing();
    }

    internal static void Tooltip(string text)
    {
        BeginTooltip();
        ImGui.TextUnformatted(text);
        EndTooltip();
    }

    /// <summary>Open a tooltip whose text wraps instead of running across the screen.</summary>
    internal static void BeginTooltip()
    {
        ImGui.BeginTooltip();
        ImGui.PushTextWrapPos(ImGui.GetFontSize() * 18f);
    }

    internal static void EndTooltip()
    {
        ImGui.PopTextWrapPos();
        ImGui.EndTooltip();
    }

    internal static void TooltipText(string text, uint color)
    {
        ImGui.PushStyleColor(ImGuiCol.Text, color);
        ImGui.TextUnformatted(text);
        ImGui.PopStyleColor();
    }

    /// <summary>Text in one color that wraps at the edge of the window.</summary>
    internal static void Text(string text, uint color)
    {
        ImGui.PushStyleColor(ImGuiCol.Text, color);
        Theme.TextWrapped(text);
        ImGui.PopStyleColor();
    }

    /// <summary>Apply the opacity that the current style gives its widgets.</summary>
    private static uint Faded(uint color) => CimguiNative.igGetColorU32_U32(color);
}
