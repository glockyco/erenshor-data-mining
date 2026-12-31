using AdventureGuide.Navigation;

namespace AdventureGuide.Data;

/// <summary>
/// Resolves the scene where a quest step takes place.
/// Shared by the tracker, the requirement resolver and QuestStateTracker
/// (completion zone for implicit quest activation).
/// </summary>
public static class StepSceneResolver
{
    /// <summary>
    /// Resolve the scene name for a specific quest step.
    /// Tries the step zone, target spawn location, then item source location.
    /// Returns null when the scene cannot be determined. Sources failing
    /// <paramref name="isSourceAvailable"/> are skipped.
    /// </summary>
    public static string? ResolveScene(
        QuestEntry quest,
        QuestStep step,
        GuideData data,
        Func<ItemSource, bool>? isSourceAvailable = null,
        Func<string, int>? countItem = null
    )
    {
        if (step.Location != null)
            return step.Location.Scene;

        // Try resolving zone_name to scene
        if (step.TargetType != "item" && step.ZoneName != null)
        {
            var scene = data.GetSceneName(step.ZoneName);
            if (scene != null)
                return scene;
        }

        // Check character target spawns — use the first matching scene
        if (
            step.TargetKey != null
            && data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns)
        )
        {
            if (spawns.Count > 0)
                return spawns[0].Scene;
        }

        var sources = ItemSourcePolicy.SourcesFor(quest, step);
        var source =
            step.TargetType == "item" && sources != null
                ? FindFirstLeafSource(sources, isSourceAvailable, countItem)
                : null;
        if (source?.AcquisitionKey != null)
            return source.CanonicalLocation?.Scene;
        var sourceKey = source?.SourceKey;
        if (sourceKey != null)
        {
            if (PositionedSource.TryParse(sourceKey, out var positioned))
                return positioned.Scene;

            if (
                data.CharacterSpawns.TryGetValue(sourceKey, out var srcSpawns)
                && srcSpawns.Count > 0
            )
                return srcSpawns[0].Scene;
        }

        return step.ZoneName == null ? null : data.GetSceneName(step.ZoneName);
    }

    private static ItemSource? FindFirstLeafSource(
        List<ItemSource> sources,
        Func<ItemSource, bool>? isSourceAvailable,
        Func<string, int>? countItem
    )
    {
        foreach (var src in sources)
        {
            if (
                ItemSourcePolicy.IsRandomSource(src)
                || ItemSourcePolicy.IsGamble(src)
                || !ItemSourcePolicy.NeedsUsedItem(src, countItem, sources)
            )
                continue;
            if (isSourceAvailable != null && !isSourceAvailable(src))
                continue;

            // Container keys describe a reward or used item, not a spawn.
            if (
                !ItemSourcePolicy.IsStaticCandidate(src)
                || ItemSourcePolicy.HasPendingChildren(src, countItem)
            )
            {
                var childKey =
                    src.Children == null
                        ? null
                        : FindFirstLeafSource(src.Children, isSourceAvailable, countItem);
                if (childKey != null)
                    return childKey;
                continue;
            }

            if (src.AcquisitionKey != null)
            {
                if (src.CanonicalLocation?.Scene != null)
                    return src;
                continue;
            }
            if (src.SourceKey != null || src.Scene != null)
                return src;

            if (src.Children != null)
            {
                var childKey = FindFirstLeafSource(src.Children, isSourceAvailable, countItem);
                if (childKey != null)
                    return childKey;
            }
        }
        return null;
    }
}
