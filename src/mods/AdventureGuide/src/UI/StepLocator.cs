using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.UI;

/// <summary>
/// Where a tracked quest's step takes place, chosen by the rules that the
/// navigation uses, so that the tracker names the place [NAV] leads to.
/// </summary>
internal static class StepLocator
{
    public static StepDistance Locate(
        QuestEntry quest,
        QuestStep step,
        QuestStateTracker state,
        GuideData data,
        Vector3 player
    )
    {
        // Reading works from the bags, wherever the player is.
        if (StepProgress.IsHeldNote(step, state))
            return StepDistance.Unknown;
        string here = state.CurrentZone;
        if (step.Location is { } location)
            return IsHere(location.Scene, here)
                ? new StepDistance(here, Distance(player, location.X, location.Y, location.Z))
                : StepDistance.Elsewhere(location.Scene);

        if (
            step.TargetType == "character"
            && step.TargetKey != null
            && data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns)
        )
        {
            var best = StepDistance.Unknown;
            int bestCost = int.MaxValue;
            foreach (var spawn in spawns)
            {
                if (!state.Gates.IsSpawnAvailable(spawn))
                    continue;
                if (IsHere(spawn.Scene, here))
                {
                    float meters = Distance(player, spawn.X, spawn.Y, spawn.Z);
                    if (!best.InCurrentZone || meters < best.Meters)
                        best = new StepDistance(here, meters);
                    continue;
                }
                int cost = state.RouteCost(spawn.Scene);
                if (best.InCurrentZone || best.Scene != null && cost >= bestCost)
                    continue;
                best = StepDistance.Elsewhere(spawn.Scene);
                bestCost = cost;
            }
            return best;
        }

        if (
            step.TargetType == "item"
            && ItemSourcePolicy.SourcesFor(quest, step) is { Count: > 0 } sources
        )
            return Locate(sources, state, data, player);

        return StepSceneResolver.ResolveScene(quest, step, data) is not { } scene
                ? StepDistance.Unknown
            : IsHere(scene, here) ? new StepDistance(here, float.MaxValue)
            : StepDistance.Elsewhere(scene);
    }

    private static StepDistance Locate(
        List<ItemSource> sources,
        QuestStateTracker state,
        GuideData data,
        Vector3 player
    )
    {
        string here = state.CurrentZone;
        int hour = state.Gates.Facts.Hour;
        var places = new SourcePlaces(data, state.Gates, state.CountItemDelegate);
        places.Collect(sources, state.Gates.IsSpawnAvailable);
        if (places.Count == 0)
            places.CollectZones(sources);
        places.SelectHere(here, hour, state.RouteCost);
        if (places.Here.Count == 0)
            return places.Elsewhere(state.RouteCost, hour) is { } elsewhere
                ? StepDistance.Elsewhere(elsewhere.Scene)
                : StepDistance.Unknown;

        float nearest = float.MaxValue;
        foreach (var place in places.Here)
        {
            if (place.Kind == SourcePlaceKind.Zone)
                return new StepDistance(
                    here,
                    float.MaxValue,
                    place.Source.Type == "fishing"
                        ? SourceListText.FishingStatus(place.Source, hour)
                        : null
                );
            nearest = Math.Min(
                nearest,
                Distance(player, place.Position.x, place.Position.y, place.Position.z)
            );
        }
        return new StepDistance(here, nearest);
    }

    private static bool IsHere(string scene, string here) =>
        string.Equals(scene, here, StringComparison.OrdinalIgnoreCase);

    private static float Distance(Vector3 player, float x, float y, float z) =>
        NavigationPolicy.EuclideanDistance(player.x, player.y, player.z, x, y, z);
}
