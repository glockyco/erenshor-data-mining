using AdventureGuide.Config;
using AdventureGuide.Rendering;
using AdventureGuide.UI;
using UnityEngine;
using V2 = AdventureGuide.Rendering.CimguiNative.Vec2;

namespace AdventureGuide.Navigation;

/// <summary>
/// Renders a screen-space directional arrow pointing toward the navigation
/// target using ImGui's foreground draw list via raw cimgui P/Invoke.
///
/// Draws during the ImGui layout pass — no separate GL pipeline, no
/// Camera.onPostRender, no GUI.Label. Everything goes through ImGui's
/// existing CommandBuffer rendering path.
///
/// When target is off-screen: arrow at screen edge pointing toward it.
/// When target is on-screen: diamond marker at target position.
/// Distance and name rendered as text via DrawList.AddText.
/// </summary>
public sealed class ArrowRenderer
{
    // Sizes at a UI scale of 1.
    private const float ArrowSize = 20f;
    private const float EdgeMargin = 40f;
    private const float MarkerSize = 8f;
    private const float OutlineThickness = 1.5f;
    private const float LabelGap = 6f;
    private const float LabelPadX = 7f;
    private const float LabelPadY = 3f;
    private const int RoundAllCorners = 240;
    private const float ArrivalDistance = 15f;

    private static readonly uint ColorOutline = Theme.Rgba(0.02f, 0.02f, 0.05f, 1.00f);
    private static readonly uint ColorLabel = Theme.WithAlpha(Theme.Panel, 0.70f);

    private readonly NavigationController _nav;
    private readonly GuideConfig _config;
    private readonly TrackerWindow _tracker;
    private bool _enabled = true;

    // Cached label lines — each line centered independently for multi-line text
    private string[] _cachedLines = System.Array.Empty<string>();
    private CimguiNative.Vec2[] _cachedLineSizes = System.Array.Empty<CimguiNative.Vec2>();
    private float _labelWidth;
    private float _labelHeight;
    private float _cachedFontSize;
    private int _cachedDistInt = -1;
    private string? _cachedTargetName;

    public bool Enabled
    {
        get => _enabled;
        set => _enabled = value;
    }

    public ArrowRenderer(NavigationController nav, GuideConfig config, TrackerWindow tracker)
    {
        _nav = nav;
        _config = config;
        _tracker = tracker;
    }

    /// <summary>Use the same active-view policy as world-marker billboards.</summary>
    internal static Camera? GetProjectionCamera()
    {
        var pc = GameData.PlayerControl;
        var selected = BillboardUpdatePolicy.Select(
            pc != null,
            pc != null && pc.FPV != null && pc.FPV.gameObject.activeSelf,
            pc != null && pc.DroneMode
        );
        return selected switch
        {
            BillboardUpdateTarget.FirstPersonCamera => pc!.FPV,
            BillboardUpdateTarget.DroneCamera => pc!.DroneCam != null
                ? pc.DroneCam.GetComponentInChildren<Camera>()
                : null,
            BillboardUpdateTarget.GameCamera => CameraCache.Get(),
            _ => null,
        };
    }

    /// <summary>
    /// Call during the ImGui layout pass (OnLayout callback).
    /// Draws the navigation arrow on the foreground draw list.
    /// </summary>
    public void Draw()
    {
        if (!_enabled || _nav.Target == null || _nav.Distance < ArrivalDistance)
            return;

        var drawList = CimguiNative.igGetBackgroundDrawList_Nil();
        if (drawList == System.IntPtr.Zero)
            return;

        var cam = GetProjectionCamera();
        if (cam == null)
            return;

        var effectiveTarget = _nav.ZoneLineWaypoint ?? _nav.Target;
        var screenPos = cam.WorldToScreenPoint(
            effectiveTarget.Position + Vector3.up * NavigationDisplay.GroundOffset
        );
        bool isBehind = screenPos.z < 0;
        float scale = _config.ResolvedUiScale;
        float arrowSize = ArrowSize * scale;
        float edge = EdgeMargin * scale;
        float sw = Screen.width;
        float sh = Screen.height;

        // Flip if behind camera
        if (isBehind)
        {
            screenPos.x = sw - screenPos.x;
            screenPos.y = sh - screenPos.y;
        }

        // ImGui uses top-down Y (0 = top of screen)
        float imguiY = sh - screenPos.y;

        bool onScreen =
            !isBehind
            && screenPos.x > edge
            && screenPos.x < sw - edge
            && imguiY > edge
            && imguiY < sh - edge;

        // Rebuild label only when the visible distance, target name or font changes
        int distInt = Mathf.RoundToInt(_nav.Distance);
        float fontSize = ImGuiNET.ImGui.GetFontSize();
        if (
            distInt != _cachedDistInt
            || effectiveTarget.DisplayName != _cachedTargetName
            || fontSize != _cachedFontSize
        )
        {
            _cachedFontSize = fontSize;
            _cachedDistInt = distInt;
            _cachedTargetName = effectiveTarget.DisplayName;

            // Split into lines; distance goes on the first line
            var rawLines = effectiveTarget.DisplayName.Split('\n');
            rawLines[0] = $"{rawLines[0]} ({distInt} m)";
            _cachedLines = rawLines;
            _cachedLineSizes = new CimguiNative.Vec2[rawLines.Length];
            _labelWidth = 0f;
            _labelHeight = 0f;
            for (int i = 0; i < rawLines.Length; i++)
            {
                _cachedLineSizes[i] = CimguiNative.CalcTextSize(rawLines[i]);
                _labelWidth = Math.Max(_labelWidth, _cachedLineSizes[i].X);
                _labelHeight += _cachedLineSizes[i].Y;
            }
        }

        float x = screenPos.x;
        float y = imguiY;
        float dirX = 0f;
        float dirY = 0f;
        float gap = LabelGap * scale;
        var tracker = _tracker.Bounds?.Grow(gap);
        bool asMarker = onScreen && tracker?.Contains(x, y) != true;
        if (!onScreen)
        {
            // Clamp to screen edge
            float centerX = sw * 0.5f;
            float centerY = sh * 0.5f;
            dirX = x - centerX;
            dirY = y - centerY;
            float length = Mathf.Sqrt(dirX * dirX + dirY * dirY);
            if (length < 0.01f)
            {
                dirX = 0f;
                dirY = -1f;
                length = 1f;
            }
            dirX /= length;
            dirY /= length;

            // Margin accounts for arrow size so tip stays on screen
            float margin = edge + arrowSize;
            float halfW = centerX - margin;
            float halfH = centerY - margin;
            float t = Mathf.Min(
                dirX != 0f ? Mathf.Abs(halfW / dirX) : float.MaxValue,
                dirY != 0f ? Mathf.Abs(halfH / dirY) : float.MaxValue
            );
            x = centerX + dirX * t;
            y = centerY + dirY * t;
        }

        float reach = asMarker ? MarkerSize * scale : arrowSize;
        var label = LabelBox(x, y, reach, scale, sw, sh);
        if (tracker is { } obstacle)
        {
            // A marker stays on its target and only its label gives way.
            var box = asMarker
                ? label
                : label.Include(new ScreenBox(x - reach, y - reach, x + reach, y + reach));
            var (moveX, moveY) = ArrowPlacement.Avoid(box, obstacle, sw, sh);
            label = label.Move(moveX, moveY);
            if (!asMarker)
            {
                x += moveX;
                y += moveY;
            }
            if (!asMarker && onScreen)
            {
                // The tracker covers the target, so point at it from beside.
                dirX = screenPos.x - x;
                dirY = imguiY - y;
                float length = Mathf.Max(0.01f, Mathf.Sqrt(dirX * dirX + dirY * dirY));
                dirX /= length;
                dirY /= length;
            }
        }

        if (asMarker)
            DrawDiamond(drawList, x, y, reach, OutlineThickness * scale);
        else
            DrawArrow(drawList, x, y, dirX, dirY, arrowSize, OutlineThickness * scale);
        DrawLabel(drawList, label, scale);
    }

    // No resources to dispose — DrawList is owned by ImGui
    public void Dispose() { }

    /// <summary>The label below the arrow, or above it at the bottom of the screen.</summary>
    private ScreenBox LabelBox(float x, float y, float reach, float scale, float sw, float sh)
    {
        float width = _labelWidth + 2f * LabelPadX * scale;
        float height = _labelHeight + 2f * LabelPadY * scale;
        float gap = LabelGap * scale;
        float left = Math.Max(gap, Math.Min(sw - gap - width, x - width * 0.5f));
        float top = y + reach + gap;
        if (top + height > sh - gap)
            top = y - reach - gap - height;
        return new ScreenBox(left, top, left + width, top + height);
    }

    private void DrawLabel(System.IntPtr dl, ScreenBox box, float scale)
    {
        CimguiNative.ImDrawList_AddRectFilled(
            dl,
            new V2(box.Left, box.Top),
            new V2(box.Right, box.Bottom),
            ColorLabel,
            3f * scale,
            RoundAllCorners
        );
        float middle = (box.Left + box.Right) * 0.5f;
        float y = box.Top + LabelPadY * scale;
        for (int i = 0; i < _cachedLines.Length; i++)
        {
            CimguiNative.AddText(
                dl,
                Mathf.Round(middle - _cachedLineSizes[i].X * 0.5f),
                Mathf.Round(y),
                i == 0 ? Theme.TextPrimary : Theme.TextSecondary,
                _cachedLines[i]
            );
            y += _cachedLineSizes[i].Y;
        }
    }

    // ── Drawing primitives ─────────────────────────────────────────

    private static void DrawArrow(
        System.IntPtr dl,
        float x,
        float y,
        float dirX,
        float dirY,
        float size,
        float outline
    )
    {
        // Triangle: tip extends in direction, base is behind
        float tipX = x + dirX * size;
        float tipY = y + dirY * size;

        float perpX = -dirY * size * 0.55f;
        float perpY = dirX * size * 0.55f;

        float baseX = x - dirX * size * 0.4f;
        float baseY = y - dirY * size * 0.4f;

        var tip = new V2(tipX, tipY);
        var left = new V2(baseX + perpX, baseY + perpY);
        var right = new V2(baseX - perpX, baseY - perpY);

        CimguiNative.ImDrawList_AddTriangleFilled(dl, tip, left, right, Theme.Gold);
        CimguiNative.ImDrawList_AddTriangle(dl, tip, left, right, ColorOutline, outline);
    }

    private static void DrawDiamond(System.IntPtr dl, float x, float y, float size, float outline)
    {
        var top = new V2(x, y - size);
        var right = new V2(x + size, y);
        var bottom = new V2(x, y + size);
        var left = new V2(x - size, y);

        CimguiNative.ImDrawList_AddQuadFilled(dl, top, right, bottom, left, Theme.Gold);
        // Outline via four lines for clean anti-aliased edges
        CimguiNative.ImDrawList_AddLine(dl, top, right, ColorOutline, outline);
        CimguiNative.ImDrawList_AddLine(dl, right, bottom, ColorOutline, outline);
        CimguiNative.ImDrawList_AddLine(dl, bottom, left, ColorOutline, outline);
        CimguiNative.ImDrawList_AddLine(dl, left, top, ColorOutline, outline);
    }
}
