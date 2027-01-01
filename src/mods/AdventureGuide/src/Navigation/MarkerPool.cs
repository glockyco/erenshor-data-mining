using TMPro;
using UnityEngine;

namespace AdventureGuide.Navigation;

/// <summary>
/// Manages a pool of reusable billboard marker GameObjects. Each marker
/// uses two TextMeshPro (world-space 3D) components: a Font Awesome icon
/// glyph and a sub-text label. SDF rendering provides anti-aliased
/// edges with a dark outline for contrast, and depth occlusion via the
/// standard Distance Field shader.
/// </summary>
public sealed class MarkerPool
{
    private const int InitialCapacity = 32;

    private readonly GameObject _root;
    private readonly List<MarkerInstance> _pool;
    private int _activeCount;

    /// <summary>Number of currently active markers.</summary>
    public int ActiveCount => _activeCount;

    public MarkerPool()
    {
        _root = new GameObject("AdventureGuide_WorldMarkers");
        UnityEngine.Object.DontDestroyOnLoad(_root);
        _root.hideFlags = HideFlags.HideAndDontSave;

        _pool = new List<MarkerInstance>(InitialCapacity);
        _activeCount = 0;

        for (int i = 0; i < InitialCapacity; i++)
            CreateInstance();
    }

    /// <summary>
    /// Get or create a marker instance at the given index.
    /// </summary>
    public MarkerInstance Get(int index)
    {
        while (index >= _pool.Count)
            CreateInstance();
        return _pool[index];
    }

    /// <summary>Set the number of active markers. Deactivates extras.</summary>
    public void SetActiveCount(int count)
    {
        for (int i = count; i < _activeCount; i++)
            _pool[i].SetActive(false);
        _activeCount = count;
    }

    /// <summary>Deactivate all markers.</summary>
    public void DeactivateAll()
    {
        for (int i = 0; i < _activeCount; i++)
            _pool[i].SetActive(false);
        _activeCount = 0;
    }

    /// <summary>Destroy all pooled objects.</summary>
    public void Destroy()
    {
        UnityEngine.Object.Destroy(_root);
        _pool.Clear();
        _activeCount = 0;
    }

    private void CreateInstance()
    {
        var obj = new GameObject($"Marker_{_pool.Count}");
        obj.transform.SetParent(_root.transform);
        // Billboard via AG's own MarkerBillboard so both children rotate
        // together. Root uses POSITIVE scale (LookAt breaks with negative
        // scale). Each TMP child gets localScale (-1,1,1) to correct the text
        // mirroring that LookAt introduces. We do not borrow the game's
        // NamePlate: its Start() dereferences a TextMeshPro this root lacks.
        obj.transform.localScale = Vector3.one;
        obj.AddComponent<MarkerBillboard>();
        // Icon: Font Awesome glyph via TextMeshPro SDF
        var iconObj = new GameObject("Icon");
        iconObj.transform.SetParent(obj.transform);
        iconObj.transform.localPosition = Vector3.zero;
        var icon = iconObj.AddComponent<TextMeshPro>();
        icon.alignment = TextAlignmentOptions.Center;
        icon.enableWordWrapping = false;
        icon.overflowMode = TextOverflowModes.Overflow;
        icon.richText = false;
        // Font assigned during Configure, not here — fonts may not be
        // ready yet when the pool pre-creates markers.
        iconObj.transform.localScale = new Vector3(-1f, 1f, 1f);

        // Sub-text: label below icon
        var subObj = new GameObject("SubText");
        subObj.transform.SetParent(obj.transform);
        var sub = subObj.AddComponent<TextMeshPro>();
        sub.alignment = TextAlignmentOptions.Top;
        sub.enableWordWrapping = true;
        sub.overflowMode = TextOverflowModes.Truncate;
        sub.richText = false;
        sub.color = MarkerInstance.SubTextColor;
        // Font assigned during Configure.
        subObj.transform.localScale = new Vector3(-1f, 1f, 1f);

        // Both TMP components use RectTransform — set reasonable size
        var iconRect = icon.rectTransform;
        iconRect.sizeDelta = new Vector2(4f, 4f);
        var subRect = sub.rectTransform;
        subRect.sizeDelta = new Vector2(8f, 3f);

        obj.SetActive(false);

        _pool.Add(new MarkerInstance(obj, icon, sub));
    }
}

/// <summary>
/// A single marker instance with TextMeshPro icon and sub-text.
/// </summary>
public sealed class MarkerInstance
{
    // ── Face colors ─────────────────────────────────────────────
    private static readonly Color Gold = new(1.0f, 0.85f, 0.3f, 1f);
    private static readonly Color Blue = new(0.4f, 0.65f, 1.0f, 1f);
    private static readonly Color Orange = new(1.0f, 0.6f, 0.25f, 1f);
    private static readonly Color Grey = new(0.78f, 0.80f, 0.85f, 1f);
    private static readonly Color MutedRed = new(0.95f, 0.50f, 0.45f, 1f);
    private static readonly Color PaleBlue = new(0.70f, 0.76f, 1.0f, 1f);

    // ── Sub-text defaults ──────────────────────────────────────────────────
    internal static readonly Color SubTextColor = new(1f, 1f, 1f, 1f);

    // The game's font is larger at the same size than the Roboto that the
    // setting was made for.
    private const float SubTextScale = 0.8f;

    // ── Distance fade ───────────────────────────────────────────
    // Icon fades 100-150m. Sub-text fades earlier: 60-80m.
    private const float IconFadeStart = 100f;
    private const float IconFadeEnd = 150f;

    // ── Glyph + color lookup ────────────────────────────────────
    // Every marker type uses the configured IconSize. Glyphs are stored as
    // strings so Configure does not format one per marker.
    private static readonly (string glyph, Color color)[] TypeVisuals =
    {
        (MarkerFonts.CircleQuestion.ToString(), Gold), // TurnInReady
        (MarkerFonts.CircleQuestion.ToString(), Blue), // TurnInRepeatReady
        (MarkerFonts.CircleDot.ToString(), Orange), // Objective
        (MarkerFonts.Star.ToString(), Gold), // QuestGiver
        (MarkerFonts.Star.ToString(), Blue), // QuestGiverRepeat
        (MarkerFonts.CircleQuestion.ToString(), Grey), // TurnInPending
        (MarkerFonts.Clock.ToString(), MutedRed), // DeadSpawn
        (MarkerFonts.Moon.ToString(), PaleBlue), // NightSpawn
        (MarkerFonts.Clock.ToString(), Grey), // ZoneReentry
    };

    public readonly GameObject Root;
    private readonly TextMeshPro _icon;
    private readonly TextMeshPro _subText;

    private Color _baseIconColor;

    // Alphas last applied by SetAlpha; it runs every frame, and most markers
    // sit at a constant alpha (fully visible nearby, invisible far away).
    private float _iconAlpha = -1f;
    private float _subTextAlpha = -1f;

    public MarkerInstance(GameObject root, TextMeshPro icon, TextMeshPro subText)
    {
        Root = root;
        _icon = icon;
        _subText = subText;
    }

    /// <summary>Configure the marker's visual appearance for a given type.</summary>
    public void Configure(
        MarkerType type,
        string? subText,
        float markerScale,
        float iconSize,
        float subTextSize,
        float iconYOffset,
        float subTextYOffset
    )
    {
        int idx = (int)type;
        var (glyph, color) = TypeVisuals[idx];

        Root.transform.localScale = Vector3.one * markerScale;

        // Assign fonts every Configure — fonts load lazily and may not
        // have been ready when the marker was first created.
        if (MarkerFonts.IconFont != null)
            _icon.font = MarkerFonts.IconFont;
        if (MarkerFonts.SubTextFont != null)
            _subText.font = MarkerFonts.SubTextFont;

        _icon.text = glyph;
        _icon.fontSize = iconSize;
        _icon.color = color;
        _baseIconColor = color;
        _iconAlpha = -1f;
        _icon.transform.localPosition = new Vector3(0f, iconYOffset, 0f);

        _subText.fontSize = subTextSize * SubTextScale;
        _subText.transform.localPosition = new Vector3(0f, subTextYOffset, 0f);

        if (!string.IsNullOrEmpty(subText))
        {
            _subText.text = subText;
            _subText.gameObject.SetActive(true);
        }
        else
        {
            _subText.text = "";
            _subText.gameObject.SetActive(false);
        }
    }

    /// <summary>Update only the sub-text without re-configuring the full marker.</summary>
    public void UpdateSubText(string? subText)
    {
        if (!string.IsNullOrEmpty(subText))
        {
            _subText.text = subText;
            _subText.gameObject.SetActive(true);
        }
        else
        {
            _subText.text = "";
            _subText.gameObject.SetActive(false);
        }
    }

    /// <summary>Set the world position of the marker.</summary>
    public void SetPosition(Vector3 position)
    {
        Root.transform.position = position;
    }

    /// <summary>
    /// Apply distance-based fade. Icon fades 100-150m, sub-text fades
    /// 60-80m. Beyond fade end, both are invisible.
    /// </summary>
    public void SetAlpha(float distance)
    {
        float iconAlpha = ComputeFade(distance, IconFadeStart, IconFadeEnd);
        float subAlpha = MarkerFadePolicy.SubTextAlpha(distance);

        if (iconAlpha != _iconAlpha)
        {
            var c = _baseIconColor;
            c.a = iconAlpha;
            _icon.color = c;
            _iconAlpha = iconAlpha;
        }

        if (_subText.gameObject.activeSelf && subAlpha != _subTextAlpha)
        {
            var sc = SubTextColor;
            sc.a = subAlpha;
            _subText.color = sc;
            _subTextAlpha = subAlpha;
        }
    }

    public void SetActive(bool active) => Root.SetActive(active);

    private static float ComputeFade(float distance, float fadeStart, float fadeEnd)
    {
        if (distance > fadeEnd)
            return 0f;
        if (distance > fadeStart)
            return 1f - (distance - fadeStart) / (fadeEnd - fadeStart);
        return 1f;
    }
}
