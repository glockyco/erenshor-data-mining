using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.UI;

/// <summary>
/// Computes per-quest distances and sorts tracked quest runtime keys.
/// Distances are computed once per cycle and reused for both sorting
/// and display — avoiding redundant spawn lookups in sort comparators.
/// </summary>
internal static class TrackerSorter
{
    /// <summary>
    /// Compute distance from the player to each quest's current step target.
    /// </summary>
    public static void ComputeDistances(
        IReadOnlyList<string> quests,
        GuideData data,
        QuestStateTracker state,
        NavigationTarget? navigationTarget,
        float navigationDistance,
        Vector3 playerPos,
        Dictionary<string, StepDistance> output
    )
    {
        output.Clear();
        string currentScene = state.CurrentZone;

        for (int i = 0; i < quests.Count; i++)
        {
            var questKey = quests[i];
            var quest = data.GetByDBName(questKey);
            if (quest == null)
            {
                output[questKey] = StepDistance.Unknown;
                continue;
            }

            // When actively navigating this quest, use live nav distance.
            if (
                navigationTarget != null
                && (
                    string.Equals(
                        navigationTarget.OriginQuestKey,
                        questKey,
                        System.StringComparison.OrdinalIgnoreCase
                    )
                    || string.Equals(
                        navigationTarget.QuestKey,
                        questKey,
                        System.StringComparison.OrdinalIgnoreCase
                    )
                )
            )
            {
                // Zone targets (fishing) have no position to measure to.
                output[questKey] = navigationTarget.IsCrossZone(currentScene)
                    ? StepDistance.Elsewhere(navigationTarget.Scene)
                    : new StepDistance(
                        currentScene,
                        navigationTarget.TargetKind == NavigationTarget.Kind.Zone
                            ? float.MaxValue
                            : navigationDistance
                    );
                continue;
            }

            var active = StepProgress.GetActiveStep(quest, state, data);
            output[questKey] =
                active.Step == null
                    ? StepDistance.Unknown
                    : StepLocator.Locate(active.Quest, active.Step, state, data, playerPos);
        }
    }

    /// <summary>
    /// Sort <paramref name="quests"/> in place. Proximity mode uses
    /// precomputed <paramref name="distances"/>; other modes ignore it.
    /// </summary>
    public static void Sort(
        List<string> quests,
        TrackerSortMode mode,
        GuideData data,
        IReadOnlyDictionary<string, StepDistance>? distances
    )
    {
        switch (mode)
        {
            case TrackerSortMode.Proximity when distances != null:
                SortByProximity(quests, data, distances);
                break;
            case TrackerSortMode.Level:
                SortByLevel(quests, data);
                break;
            default: // Alphabetical, or Proximity without position data
                SortAlphabetical(quests, data);
                break;
        }
    }

    // ── Proximity ────────────────────────────────────────────────────

    private static void SortByProximity(
        List<string> quests,
        GuideData data,
        IReadOnlyDictionary<string, StepDistance> distances
    )
    {
        quests.Sort(
            (a, b) =>
            {
                var da = distances.TryGetValue(a, out var va) ? va : StepDistance.Unknown;
                var db = distances.TryGetValue(b, out var vb) ? vb : StepDistance.Unknown;

                // Current-zone quests come first
                if (da.InCurrentZone != db.InCurrentZone)
                    return da.InCurrentZone ? -1 : 1;

                // Within same zone group, sort by distance.
                // No-position entries (e.g. fishing) sort as closest (0m).
                if (da.InCurrentZone)
                {
                    float ma = da.HasDistance ? da.Meters : 0f;
                    float mb = db.HasDistance ? db.Meters : 0f;
                    int cmp = ma.CompareTo(mb);
                    if (cmp != 0)
                        return cmp;
                }

                // Fallback: alphabetical
                var qa = data.GetByDBName(a);
                var qb = data.GetByDBName(b);
                return string.Compare(
                    qa?.DisplayName,
                    qb?.DisplayName,
                    System.StringComparison.OrdinalIgnoreCase
                );
            }
        );
    }

    // ── Level ────────────────────────────────────────────────────────

    private static void SortByLevel(List<string> quests, GuideData data)
    {
        quests.Sort(
            (a, b) =>
            {
                var qa = data.GetByDBName(a);
                var qb = data.GetByDBName(b);
                int la = qa?.LevelEstimate?.Recommended ?? int.MaxValue;
                int lb = qb?.LevelEstimate?.Recommended ?? int.MaxValue;
                int cmp = la.CompareTo(lb);
                if (cmp != 0)
                    return cmp;
                return string.Compare(
                    qa?.DisplayName,
                    qb?.DisplayName,
                    System.StringComparison.OrdinalIgnoreCase
                );
            }
        );
    }

    // ── Alphabetical ─────────────────────────────────────────────────

    private static void SortAlphabetical(List<string> quests, GuideData data)
    {
        quests.Sort(
            (a, b) =>
            {
                var qa = data.GetByDBName(a);
                var qb = data.GetByDBName(b);
                return string.Compare(
                    qa?.DisplayName ?? a,
                    qb?.DisplayName ?? b,
                    System.StringComparison.OrdinalIgnoreCase
                );
            }
        );
    }
}
