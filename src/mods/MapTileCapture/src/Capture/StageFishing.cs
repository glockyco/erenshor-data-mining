using System.Collections;
using UnityEngine;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>Fishing from the shore, up to the bobber on the water.</summary>
internal static class StageFishing
{
    /// <summary>
    /// Stand on the shore nearest to a place in the water, seen in one direction, and face that
    /// place. A shore is too uneven to name its point in a recipe.
    /// </summary>
    public static void StandAtShore(Vector3 inWater, float bearing)
    {
        var toShore = Quaternion.Euler(0, bearing, 0) * Vector3.forward;
        for (float distance = 0; distance <= 150f; distance += 0.5f)
        {
            var place = inWater + toShore * distance;
            if (
                !Physics.Raycast(
                    place + Vector3.up * 10f,
                    Vector3.down,
                    out var ground,
                    60f,
                    Physics.DefaultRaycastLayers,
                    QueryTriggerInteraction.Ignore
                ) || IsUnderWater(ground.point + Vector3.up * 0.2f)
            )
                continue;
            StageActions.Place(ground.point + Vector3.up * 0.1f, Quaternion.LookRotation(-toShore));
            return;
        }
        throw new StageException("There is no shore within 150 metres in that direction.");
    }

    /// <summary>What a right-click on the pole does, until the bobber is in the water.</summary>
    public static IEnumerator Cast()
    {
        var player = GameData.PlayerControl;
        if (player.Swimming)
            throw new StageException("The character swims and can't fish.");
        player.GetComponent<UseSkill>().MyFishing.StartFishing();
        yield return StageCharacter.Until(
            () => Object.FindObjectOfType<Bobber>() is { } bobber && bobber.HitWater(),
            10f,
            "the bobber to reach the water"
        );
        yield return new WaitForSecondsRealtime(0.5f);
    }

    private static bool IsUnderWater(Vector3 point) =>
        Physics
            .OverlapSphere(point, 0.05f, ~0, QueryTriggerInteraction.Collide)
            .Any(c => c.GetComponent<Water>() != null);
}
