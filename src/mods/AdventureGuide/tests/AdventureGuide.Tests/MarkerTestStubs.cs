// What draws the markers in the scene. Their contents come from WorldMarkerSystem.
using UnityEngine;

namespace AdventureGuide.Navigation;

public static class MarkerFonts
{
    public static bool IsReady => true;
}

public sealed class MarkerPool
{
    private readonly List<MarkerInstance> _instances = [];

    public MarkerInstance Get(int index)
    {
        while (index >= _instances.Count)
            _instances.Add(new MarkerInstance());
        return _instances[index];
    }

    public void SetActiveCount(int count) { }

    public void DeactivateAll() { }

    public void Destroy() { }
}

public sealed class MarkerInstance
{
    public void Configure(
        MarkerType type,
        string? subText,
        float markerScale,
        float iconSize,
        float subTextSize,
        float iconYOffset,
        float subTextYOffset
    ) { }

    public void UpdateSubText(string? subText) { }

    public void SetPosition(Vector3 position) { }

    public void SetAlpha(float distance) { }

    public void SetActive(bool active) { }
}
