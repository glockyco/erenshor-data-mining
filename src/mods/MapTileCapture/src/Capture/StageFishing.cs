using System.Collections;
using UnityEngine;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>Fishing from the shore, up to the bobber on the water.</summary>
internal static class StageFishing
{
    private const float Reach = 150f;

    /// <summary>
    /// Stand on the shore nearest to a place, with the shore in one direction from the water, and
    /// face the water. A shore is too uneven to name its point in a recipe. The place's height is
    /// that of the water.
    /// </summary>
    public static void StandAtShore(Vector3 near, float bearing)
    {
        var toWater = Quaternion.LookRotation(Quaternion.Euler(0, bearing, 0) * Vector3.back);
        for (float distance = 0; distance <= Reach; distance += 2f)
        {
            int places = Mathf.Max(1, Mathf.CeilToInt(distance * 2f));
            for (int i = 0; i < places; i++)
            {
                var place =
                    near + Quaternion.Euler(0, 360f * i / places, 0) * Vector3.forward * distance;
                if (
                    DryGround(place) is not { } ground
                    || !ReachesWater(ground, toWater, 10f)
                    || !ReachesWater(ground, toWater, 8f)
                )
                    continue;
                StageActions.Place(ground + Vector3.up * 0.1f, toWater);
                return;
            }
        }
        throw new StageException($"There is no shore to fish from within {Reach:0} metres.");
    }

    /// <summary>Flat ground up to five metres above the water, with room to stand and look around.</summary>
    private static Vector3? DryGround(Vector3 place)
    {
        if (
            !Physics.Raycast(
                place + Vector3.up * 6f,
                Vector3.down,
                out var ground,
                7f,
                Physics.DefaultRaycastLayers,
                QueryTriggerInteraction.Ignore
            )
            || ground.normal.y < 0.85f
            || IsUnderWater(ground.point + Vector3.up * 0.2f)
            || IsSolid(ground.point + Vector3.up * 2.5f, 2f)
        )
            return null;
        return ground.point;
    }

    /// <summary>
    /// Follow the bobber as the game throws it, 20 degrees up. It starts at 10 metres per second,
    /// and the shore is checked for a slower one too, because some throws fall short.
    /// </summary>
    private static bool ReachesWater(Vector3 ground, Quaternion facing, float start)
    {
        const float step = 0.05f;
        var bobber = ground + facing * new Vector3(0, 2f, 1f);
        var speed = facing * Quaternion.Euler(-20f, 0, 0) * Vector3.forward * start;
        for (float time = 0; time < 2.5f; time += step)
        {
            var next = bobber + speed * step;
            if (
                Physics.Linecast(
                    bobber,
                    next,
                    Physics.DefaultRaycastLayers,
                    QueryTriggerInteraction.Ignore
                )
            )
                return false;
            if (IsUnderWater(next))
                return true;
            bobber = next;
            speed += Physics.gravity * step;
        }
        return false;
    }

    /// <summary>What a right-click on the pole does, until the bobber is in the water.</summary>
    public static IEnumerator Cast()
    {
        var player = GameData.PlayerControl;
        // After a move out of the water, swimming ends once the character sinks to the ground.
        yield return StageCharacter.Until(
            () => player.Surfaced && !player.Swimming,
            10f,
            "the character to stand on the shore"
        );
        player.GetComponent<UseSkill>().MyFishing.StartFishing();
        yield return StageCharacter.Until(
            () => Object.FindObjectOfType<Bobber>() is { } bobber && bobber.HitWater(),
            10f,
            "the bobber to reach the water"
        );
        yield return new WaitForSecondsRealtime(0.5f);
    }

    private static bool IsSolid(Vector3 point, float radius) =>
        Physics.CheckSphere(
            point,
            radius,
            Physics.DefaultRaycastLayers,
            QueryTriggerInteraction.Ignore
        );

    private static bool IsUnderWater(Vector3 point) =>
        Physics
            .OverlapSphere(point, 0.05f, ~0, QueryTriggerInteraction.Collide)
            .Any(c => c.GetComponent<Water>() != null);
}
