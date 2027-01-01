extern alias vectors;

using AdventureGuide.Data;
using AdventureGuide.State;
using ImGuiNET;
using Vector2 = vectors::System.Numerics.Vector2;

namespace AdventureGuide.UI;

/// <summary>
/// The one place for the guide's colors, sizes and shared controls. It follows
/// the game's own windows: dark navy panels, thin gold borders and white text.
/// Colors are packed uints in ImGui ABGR format. Every font in the atlas has a
/// black outline, so text needs no shadow of its own.
/// </summary>
public static class Theme
{
    // Every text color reaches at least 4.5:1 on Panel, and everything the
    // player needs next (TextPrimary, Gold) at least 7:1.

    // -- Surfaces --
    public static readonly uint Panel = Rgba(0.090f, 0.102f, 0.150f, 0.97f);
    public static readonly uint Surface = Rgba(0.118f, 0.132f, 0.188f, 1.00f);
    public static readonly uint Raised = Rgba(0.180f, 0.205f, 0.290f, 1.00f);
    public static readonly uint RaisedHovered = Rgba(0.255f, 0.300f, 0.435f, 1.00f);
    public static readonly uint RaisedPressed = Rgba(0.130f, 0.150f, 0.220f, 1.00f);
    public static readonly uint Selected = Rgba(0.220f, 0.270f, 0.420f, 1.00f);
    public static readonly uint TitleBar = Rgba(0.220f, 0.270f, 0.420f, 1.00f);

    // -- Lines --
    public static readonly uint Border = Rgba(0.640f, 0.520f, 0.240f, 1.00f);
    public static readonly uint BorderDim = Rgba(0.330f, 0.365f, 0.500f, 1.00f);

    // -- Text --
    public static readonly uint TextPrimary = Rgba(1.00f, 1.00f, 1.00f, 1.00f);
    public static readonly uint TextSecondary = Rgba(0.78f, 0.82f, 0.90f, 1.00f);
    public static readonly uint TextDisabled = Rgba(0.62f, 0.66f, 0.76f, 1.00f);

    // -- What the player follows right now --
    public static readonly uint Gold = Rgba(1.00f, 0.85f, 0.35f, 1.00f);
    public static readonly uint GoldFill = Rgba(0.340f, 0.250f, 0.050f, 1.00f);
    public static readonly uint GoldFillHovered = Rgba(0.440f, 0.330f, 0.080f, 1.00f);

    // -- Meaning. A symbol or words always say the same. --
    public static readonly uint Success = Rgba(0.55f, 0.90f, 0.55f, 1.00f);
    public static readonly uint Warning = Rgba(1.00f, 0.66f, 0.42f, 1.00f);
    public static readonly uint QuestImplicit = Rgba(0.55f, 0.90f, 0.84f, 1.00f);
    public static readonly uint QuestAvailable = Rgba(0.66f, 0.82f, 1.00f, 1.00f);

    // -- Layout --
    /// <summary>Where wrapped text ends, from the window's left. Zero is the window's edge.</summary>
    internal static float TextEdge { get; set; }

    public const float LeftPanelRatio = 0.38f;

    /// <summary>The color at an opacity from the settings.</summary>
    public static uint WithAlpha(uint color, float alpha) =>
        (color & 0x00FFFFFF) | ((uint)(alpha * 255f + 0.5f) << 24);

    private const int WindowStyleColorCount = 28;
    private const int WindowStyleVarCount = 15;

    internal readonly struct WindowStyleScopeToken : System.IDisposable
    {
        public void Dispose() => PopWindowStyle();
    }

    internal static WindowStyleScopeToken WindowStyleScope(float scale)
    {
        PushWindowStyle(scale);
        return default;
    }

    /// <summary>
    /// Push the Adventure Guide's scoped ImGui style baseline.
    /// Applied only inside the guide's private ImGui context.
    /// </summary>
    public static void PushWindowStyle(float scale)
    {
        var metrics = ThemeMetrics.For(scale);
        ImGui.PushStyleColor(ImGuiCol.Text, TextPrimary);
        ImGui.PushStyleColor(ImGuiCol.TextDisabled, TextDisabled);
        ImGui.PushStyleColor(ImGuiCol.WindowBg, Panel);
        ImGui.PushStyleColor(ImGuiCol.ChildBg, Surface);
        ImGui.PushStyleColor(ImGuiCol.PopupBg, Panel);
        ImGui.PushStyleColor(ImGuiCol.Border, BorderDim);
        ImGui.PushStyleColor(ImGuiCol.FrameBg, Raised);
        ImGui.PushStyleColor(ImGuiCol.FrameBgHovered, RaisedHovered);
        ImGui.PushStyleColor(ImGuiCol.FrameBgActive, RaisedPressed);
        ImGui.PushStyleColor(ImGuiCol.TitleBg, TitleBar);
        ImGui.PushStyleColor(ImGuiCol.TitleBgActive, TitleBar);
        ImGui.PushStyleColor(ImGuiCol.TitleBgCollapsed, TitleBar);
        ImGui.PushStyleColor(ImGuiCol.ScrollbarBg, Panel);
        ImGui.PushStyleColor(ImGuiCol.ScrollbarGrab, BorderDim);
        ImGui.PushStyleColor(ImGuiCol.ScrollbarGrabHovered, Border);
        ImGui.PushStyleColor(ImGuiCol.ScrollbarGrabActive, Gold);
        ImGui.PushStyleColor(ImGuiCol.Button, Raised);
        ImGui.PushStyleColor(ImGuiCol.ButtonHovered, RaisedHovered);
        ImGui.PushStyleColor(ImGuiCol.ButtonActive, RaisedPressed);
        ImGui.PushStyleColor(ImGuiCol.Header, Selected);
        ImGui.PushStyleColor(ImGuiCol.HeaderHovered, RaisedHovered);
        ImGui.PushStyleColor(ImGuiCol.HeaderActive, RaisedPressed);
        ImGui.PushStyleColor(ImGuiCol.Separator, BorderDim);
        ImGui.PushStyleColor(ImGuiCol.ResizeGrip, BorderDim);
        ImGui.PushStyleColor(ImGuiCol.ResizeGripHovered, Border);
        ImGui.PushStyleColor(ImGuiCol.ResizeGripActive, Gold);
        ImGui.PushStyleColor(ImGuiCol.TextSelectedBg, RaisedHovered);
        ImGui.PushStyleColor(ImGuiCol.NavHighlight, Gold);
        ImGui.PushStyleVar(ImGuiStyleVar.WindowRounding, 0f);
        ImGui.PushStyleVar(ImGuiStyleVar.ChildRounding, 0f);
        ImGui.PushStyleVar(ImGuiStyleVar.FrameRounding, 0f);
        ImGui.PushStyleVar(ImGuiStyleVar.PopupRounding, 0f);
        ImGui.PushStyleVar(ImGuiStyleVar.ScrollbarRounding, 0f);
        ImGui.PushStyleVar(ImGuiStyleVar.GrabRounding, 0f);
        ImGui.PushStyleVar(ImGuiStyleVar.ChildBorderSize, metrics.ChildBorderSize);
        ImGui.PushStyleVar(ImGuiStyleVar.WindowBorderSize, metrics.ChildBorderSize);
        ImGui.PushStyleVar(ImGuiStyleVar.PopupBorderSize, metrics.ChildBorderSize);
        ImGui.PushStyleVar(ImGuiStyleVar.FrameBorderSize, 0f);
        ImGui.PushStyleVar(
            ImGuiStyleVar.WindowPadding,
            new Vector2(metrics.WindowPadding, metrics.WindowPadding)
        );
        ImGui.PushStyleVar(
            ImGuiStyleVar.FramePadding,
            new Vector2(metrics.FramePaddingX, metrics.FramePaddingY)
        );
        ImGui.PushStyleVar(
            ImGuiStyleVar.ItemSpacing,
            new Vector2(metrics.ItemSpacingX, metrics.ItemSpacingY)
        );
        ImGui.PushStyleVar(ImGuiStyleVar.IndentSpacing, metrics.IndentSpacing);
        ImGui.PushStyleVar(ImGuiStyleVar.SelectableTextAlign, new Vector2(0f, 0f));
    }

    /// <summary>Pop the style baseline pushed by PushWindowStyle.</summary>
    public static void PopWindowStyle()
    {
        ImGui.PopStyleVar(WindowStyleVarCount);
        ImGui.PopStyleColor(WindowStyleColorCount);
    }

    /// <summary>Convert RGBA floats (0-1) to packed uint in ImGui's ABGR format.</summary>
    public static uint Rgba(float r, float g, float b, float a)
    {
        byte br = (byte)(r * 255f + 0.5f);
        byte bg = (byte)(g * 255f + 0.5f);
        byte bb = (byte)(b * 255f + 0.5f);
        byte ba = (byte)(a * 255f + 0.5f);
        return (uint)(br | (bg << 8) | (bb << 16) | (ba << 24));
    }

    /// <summary>
    /// Current display size for the native ImGui layer.
    /// Use Unity's screen size so this code does not depend on ImGuiIOPtr's ref-return vector binding.
    /// </summary>
    public static Vector2 DisplaySize() => new(UnityEngine.Screen.width, UnityEngine.Screen.height);

    /// <summary>
    /// Clamp the current ImGui window so it stays partially on screen.
    /// Call between Begin and End.
    /// </summary>
    public static void ClampWindowPosition()
    {
        const float minVisible = 40f;
        var pos = ImGui.GetWindowPos();
        var size = ImGui.GetWindowSize();
        var display = DisplaySize();

        float x = pos.X;
        float y = pos.Y;

        if (x + size.X < minVisible)
            x = minVisible - size.X;
        if (x > display.X - minVisible)
            x = display.X - minVisible;
        if (y > display.Y - minVisible)
            y = display.Y - minVisible;
        if (y < 0)
            y = 0;

        if (x != pos.X || y != pos.Y)
            ImGui.SetWindowPos(new Vector2(x, y));
    }

    // ImGui.TextWrapped is printf-style. Render data such as percentages literally.
    public static void TextWrapped(string text)
    {
        ImGui.PushTextWrapPos(TextEdge);
        try
        {
            ImGui.TextUnformatted(text);
        }
        finally
        {
            ImGui.PopTextWrapPos();
        }
    }

    /// <summary>
    /// Resolve quest status color from tracker state. Shared by QuestListPanel
    /// and TrackerWindow to keep color semantics consistent.
    /// </summary>
    public static uint GetQuestColor(QuestStateTracker state, QuestEntry quest)
    {
        return state.GetStatus(quest) switch
        {
            QuestRuntimeStatus.ImplicitlyActive => QuestImplicit,
            QuestRuntimeStatus.Active => Gold,
            QuestRuntimeStatus.Completed => Success,
            _ => QuestAvailable,
        };
    }
}
