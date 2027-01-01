using System.Collections;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>
/// Takes one picture of the staged moment. Everything it changes for the picture, from the
/// camera to the stopped clock, is undone afterwards, so the next step continues normally.
/// </summary>
internal static class StagePicture
{
    /// <summary>
    /// Twice the window's size, so that text stays sharp after the crop. A mod draws its text for the
    /// window's size, so the step "screen" makes a larger window instead and sets this to 1.
    /// </summary>
    public static int Scale { get; set; } = 2;

    public static IEnumerator Take(StageStep step, Action<object> done)
    {
        using var state = new CleanupStack();
        float speed = Time.timeScale;
        state.Push(() => Time.timeScale = speed);
        StageWindows.ShowOnly(step.Windows, step.InterfaceScale, state);
        if (step.Alone)
            HideOthers(step.Names, state);
        ShowNames(step.Names, step.Ring, state);
        if (step.Camera != null)
            Place(step.Camera, state);
        // Lets the layout, the camera and the fading colors of buttons settle before everything stops.
        yield return new WaitForSecondsRealtime(0.3f);
        if (step.Pose != null)
            yield return StageFight.PoseUntil(step.Pose);
        if (step.Cast != null)
            yield return StageFight.CastUntil(step.Cast);
        Time.timeScale = 0f;
        yield return new WaitForEndOfFrame();
        // The first screenshot of a larger scale makes Unity redraw its fonts at that size, and the
        // button labels are blank in it.
        Object.Destroy(ScreenCapture.CaptureScreenshotAsTexture(Scale));
        yield return null;
        yield return new WaitForEndOfFrame();

        var places = step.Locate.ToDictionary(target => target, Locate);
        var picture = ScreenCapture.CaptureScreenshotAsTexture(Scale);
        state.Push(() => Object.Destroy(picture));
        using (var file = new FileStream(step.OutputPath, FileMode.CreateNew, FileAccess.Write))
        {
            byte[] png = picture.EncodeToPNG();
            file.Write(png, 0, png.Length);
        }
        done(
            new
            {
                screen = new[] { Screen.width, Screen.height },
                size = new[] { picture.width, picture.height },
                places,
                facts = Facts(),
            }
        );
    }

    /// <summary>What is true at this moment, for the recipe's checks.</summary>
    private static Dictionary<string, object> Facts()
    {
        var bag = GameData.PlayerInv;
        return new Dictionary<string, object>
        {
            ["scene"] = SceneManager.GetActiveScene().name,
            ["class"] = GameData.PlayerStats.CharacterClass.DisplayName,
            ["level"] = GameData.PlayerStats.Level,
            ["gold"] = bag.Gold,
            ["items"] = bag
                .StoredSlots.Where(s => s.MyItem != null && s.MyItem != bag.Empty)
                .Select(s => s.MyItem.ItemName)
                .ToArray(),
            ["worn"] = bag
                .EquipmentSlots.Append(bag.AuraSlot)
                .Where(s => s.MyItem != null && s.MyItem != bag.Empty)
                .Select(s => s.MyItem.ItemName)
                .ToArray(),
            ["quests"] = GameData.HasQuest.ToArray(),
            ["finished"] = GameData.CompletedQuests.ToArray(),
            ["target"] =
                GameData.PlayerControl.CurrentTarget == null
                    ? ""
                    : GameData.PlayerControl.CurrentTarget.transform.name,
            ["conversation"] = GameData.LocalLog.myText.text,
            ["version"] = Application.version,
        };
    }

    private static float[] Locate(string target)
    {
        string name = target.Substring(target.IndexOf(':') + 1);
        if (target.StartsWith("window:", StringComparison.Ordinal))
            return StageWindows.ScreenRect(StageWindows.Find(name));
        if (target.StartsWith("button:", StringComparison.Ordinal))
            return StageWindows.ScreenRect(StageWindows.Button(name));
        if (target == "weapons")
            return Weapons();
        return OnScreen(
            target switch
            {
                "player" => GameData.PlayerControl.gameObject,
                "target" when GameData.PlayerControl.CurrentTarget == null =>
                    throw new StageException("Nothing is targeted."),
                "target" => GameData.PlayerControl.CurrentTarget.gameObject,
                _ => StageActions
                    .Person(target.StartsWith("party:", StringComparison.Ordinal) ? target : name)
                    .gameObject,
            }
        );
    }

    /// <summary>
    /// The rectangle that a body covers on the screen in its present pose. The bounds of a skinned
    /// mesh hold every pose, so they are larger and can still miss a raised arm.
    /// </summary>
    private static float[] OnScreen(GameObject body)
    {
        var camera = MainCamera();
        var points = new List<Vector3>();
        var pose = new Mesh();
        foreach (
            var skin in body.GetComponentsInChildren<SkinnedMeshRenderer>()
                .Where(r => r.enabled && r.sharedMesh != null)
        )
        {
            skin.BakeMesh(pose, true);
            foreach (var point in pose.vertices)
                points.Add(camera.WorldToScreenPoint(skin.transform.TransformPoint(point)));
        }
        Object.Destroy(pose);
        return Around(points, body.name);
    }

    /// <summary>The rectangle that everything in the player's hands covers on the screen.</summary>
    private static float[] Weapons()
    {
        var camera = MainCamera();
        var body = GameData.PlayerControl.Myself.GetMyAnim();
        var points = new List<Vector3>();
        foreach (var hand in new[] { HumanBodyBones.LeftHand, HumanBodyBones.RightHand })
        foreach (
            var part in body.GetBoneTransform(hand)
                .GetComponentsInChildren<MeshFilter>()
                .Where(m => m.sharedMesh != null && m.GetComponent<Renderer>() is { enabled: true })
        )
        foreach (int x in new[] { -1, 1 })
        foreach (int y in new[] { -1, 1 })
        foreach (int z in new[] { -1, 1 })
        {
            var box = part.sharedMesh.bounds;
            var corner = box.center + Vector3.Scale(box.extents, new Vector3(x, y, z));
            points.Add(camera.WorldToScreenPoint(part.transform.TransformPoint(corner)));
        }
        return Around(points, "What the player holds");
    }

    private static float[] Around(List<Vector3> points, string what)
    {
        if (points.Count == 0 || points.Any(p => p.z <= 0))
            throw new StageException($"{what} is not in front of the camera.");
        float left = points.Min(p => p.x);
        float top = Screen.height - points.Max(p => p.y);
        return new[]
        {
            left,
            top,
            points.Max(p => p.x) - left,
            Screen.height - points.Min(p => p.y) - top,
        };
    }

    private static Camera MainCamera() => GameObject.Find("MainCam").GetComponent<Camera>();

    private static void Place(StageCamera view, CleanupStack state)
    {
        foreach (var control in Object.FindObjectsOfType<CameraController>().Where(c => c.enabled))
        {
            control.enabled = false;
            state.Push(() => control.enabled = true);
        }
        var camera = MainCamera();
        foreach (var part in camera.GetComponents<MonoBehaviour>())
            if (part.enabled && part.GetType().Name == "CinemachineBrain")
            {
                part.enabled = false;
                state.Push(() => part.enabled = true);
            }
        var transform = camera.transform;
        var (position, rotation, fov) = (
            transform.position,
            transform.rotation,
            camera.fieldOfView
        );
        state.Push(() =>
        {
            transform.SetPositionAndRotation(position, rotation);
            camera.fieldOfView = fov;
        });
        var player = GameData.PlayerControl.transform;
        var eye =
            player.position
            + player.forward * view.Forward
            + player.right * view.Side
            + Vector3.up * view.Up;
        var look =
            player.position
            + player.forward * view.LookForward
            + player.right * view.LookSide
            + Vector3.up * view.LookUp;
        transform.SetPositionAndRotation(eye, Quaternion.LookRotation(look - eye));
        camera.fieldOfView = view.Fov;
    }

    /// <summary>Hide until the picture is taken. The game may remove the object in between.</summary>
    private static void Hide(Renderer part, CleanupStack state)
    {
        part.enabled = false;
        state.Push(() =>
        {
            if (part != null)
                part.enabled = true;
        });
    }

    private static void HideOthers(string[] names, CleanupStack state)
    {
        foreach (var npc in Object.FindObjectsOfType<NPC>())
        {
            if (
                names.Contains(npc.transform.name)
                || npc == GameData.PlayerControl.Myself.MyCharmedNPC
            )
                continue;
            foreach (var part in npc.GetComponentsInChildren<Renderer>().Where(r => r.enabled))
            {
                Hide(part, state);
            }
        }
    }

    /// <summary>Show the name plates of these people only, and the ring around the target only on request.</summary>
    private static void ShowNames(string[] names, bool showRing, CleanupStack state)
    {
        foreach (var plate in Object.FindObjectsOfType<NamePlate>())
        {
            var owner = plate.GetComponentInParent<Character>();
            if (owner != null && names.Contains(owner.transform.name))
                continue;
            foreach (var part in plate.GetComponentsInChildren<Renderer>().Where(r => r.enabled))
            {
                Hide(part, state);
            }
        }
        var ring = GameData.PlayerControl.CurrentTarget?.TargetRing;
        if (!showRing && ring != null && ring.activeSelf)
        {
            ring.SetActive(false);
            state.Push(() => ring.SetActive(true));
        }
    }
}
