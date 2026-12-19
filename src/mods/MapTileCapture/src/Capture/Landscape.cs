using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.AI;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>Use the actual game camera and its post-processing. All mutations are scoped to a render.</summary>
internal static class Landscape
{
    internal static Vector3 Point(float[] p) => new(p[0], p[1], p[2]);

    private static float[] Coordinates(Vector3 p) => new[] { p.x, p.y, p.z };

    // Walk backwards along the route, so the lens looks into the room from its approach.
    private static Vector3 Approach(
        Vector3 origin,
        Vector3 target,
        float distance,
        out string method
    )
    {
        method = "direct";
        if (distance == 0)
            return origin;
        var path = new NavMeshPath();
        if (
            NavMesh.SamplePosition(origin, out var from, 12, NavMesh.AllAreas)
            && NavMesh.SamplePosition(target, out var to, 12, NavMesh.AllAreas)
            && NavMesh.CalculatePath(from.position, to.position, NavMesh.AllAreas, path)
            && path.status == NavMeshPathStatus.PathComplete
        )
        {
            var corners = path.corners;
            method = "path";
            for (int i = corners.Length - 1; i > 0; i--)
            {
                var length = Vector3.Distance(corners[i], corners[i - 1]);
                if (distance <= length)
                    return Vector3.MoveTowards(corners[i], corners[i - 1], distance);
                distance -= length;
            }
            return from.position;
        }
        method = "straight";
        return Vector3.MoveTowards(target, origin, distance);
    }

    private static void Hide(CleanupStack state, Renderer renderer)
    {
        if (!renderer.enabled)
            return;
        renderer.enabled = false;
        state.Push(() => renderer.enabled = true);
    }

    internal static object Render(ViewSpec view)
    {
        var camera = GameObject.Find("MainCam").GetComponent<Camera>();
        var target = Point(view.Target);
        var eye =
            Approach(Point(view.Origin), target, view.Approach, out var method)
            + Vector3.up * view.Height;
        var direction = target - eye;
        if (direction.sqrMagnitude < .01f)
            throw new InvalidOperationException("Camera coincides with target.");
        var blocked = Physics.Raycast(
            eye,
            direction.normalized,
            out var hit,
            direction.magnitude,
            Physics.DefaultRaycastLayers,
            QueryTriggerInteraction.Ignore
        );
        using var state = new CleanupStack();
        foreach (var canvas in Object.FindObjectsOfType<Canvas>())
        {
            if (!canvas.enabled)
                continue;
            canvas.enabled = false;
            state.Push(() => canvas.enabled = true);
        }
        foreach (var label in Object.FindObjectsOfType<TMPro.TextMeshPro>())
            if (label.renderer != null)
                Hide(state, label.renderer);
        foreach (var renderer in GameData.PlayerControl.GetComponentsInChildren<Renderer>())
            Hide(state, renderer);
        if (view.HideActors)
            foreach (var npc in Object.FindObjectsOfType<NPC>())
            foreach (var renderer in npc.GetComponentsInChildren<Renderer>())
                Hide(state, renderer);

        var transform = camera.transform;
        var pos = transform.position;
        var rot = transform.rotation;
        var fov = camera.fieldOfView;
        var aspect = camera.aspect;
        var far = camera.farClipPlane;
        var near = camera.nearClipPlane;
        var shadows = QualitySettings.shadowDistance;
        var lod = QualitySettings.lodBias;
        var occlusion = camera.useOcclusionCulling;
        var previous = camera.targetTexture;
        var active = RenderTexture.active;
        var height = view.Width * 9 / 16;
        var rt = RenderTexture.GetTemporary(view.Width, height, 24, RenderTextureFormat.ARGB32);
        state.Push(() => RenderTexture.ReleaseTemporary(rt));
        state.Push(() =>
        {
            RenderTexture.active = active;
            camera.targetTexture = previous;
            transform.SetPositionAndRotation(pos, rot);
            camera.fieldOfView = fov;
            camera.aspect = aspect;
            camera.farClipPlane = far;
            camera.nearClipPlane = near;
            QualitySettings.shadowDistance = shadows;
            QualitySettings.lodBias = lod;
            camera.useOcclusionCulling = occlusion;
        });
        camera.targetTexture = rt;
        camera.useOcclusionCulling = false;
        camera.aspect = 16f / 9;
        // Set the landscape frustum explicitly. Offline sessions can start with a one-unit draw distance.
        camera.farClipPlane = 3000;
        camera.nearClipPlane = .15f;
        QualitySettings.lodBias = Mathf.Max(3, lod);
        QualitySettings.shadowDistance = Mathf.Max(150, shadows);
        camera.fieldOfView = view.Fov;
        transform.SetPositionAndRotation(eye, Quaternion.LookRotation(direction));
        // A short-range photographic fill for subjects beyond the scene's point lights.
        // Destroy is deferred, so also deactivate before the next view can render.
        if (view.FillLight > 0)
        {
            var lamp = new GameObject("Encounter camera fill");
            state.Push(() =>
            {
                lamp.SetActive(false);
                Object.Destroy(lamp);
            });
            lamp.transform.position = eye;
            var light = lamp.AddComponent<Light>();
            light.type = LightType.Point;
            light.range = Mathf.Clamp(direction.magnitude * 2.5f, 4f, 40f);
            light.intensity = view.FillLight;
            light.renderMode = LightRenderMode.ForcePixel;
        }
        camera.Render();
        RenderTexture.active = rt;
        var pixels = new Texture2D(view.Width, height, TextureFormat.RGB24, false);
        state.Push(() => Object.Destroy(pixels));
        pixels.ReadPixels(new Rect(0, 0, view.Width, height), 0, 0);
        pixels.Apply();
        using var file = new FileStream(view.OutputPath, FileMode.CreateNew, FileAccess.Write);
        var bytes = pixels.EncodeToPNG();
        file.Write(bytes, 0, bytes.Length);
        return new
        {
            fillLight = view.FillLight,
            far,
            mask = camera.cullingMask,
            fog = RenderSettings.fogEndDistance,
            eye = Coordinates(eye),
            method,
            clearance = blocked ? hit.distance : direction.magnitude,
            distance = direction.magnitude,
            hour = GameData.Time.hour,
            rain = GameData.Atmos.isRaining,
            version = Application.version,
        };
    }
}
