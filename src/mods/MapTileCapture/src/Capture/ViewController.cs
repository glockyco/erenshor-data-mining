using System.Collections;
using MapTileCapture.Protocol;
using MapTileCapture.Server;
using Newtonsoft.Json;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

internal sealed class ViewController(
    CaptureWebSocketServer server,
    MonoBehaviour host,
    IModLogger logger
) : IDisposable
{
    private Coroutine? active;
    private SceneChangeOperation change = new();
    private readonly CleanupStack state = new();
    private bool cancelled;
    public bool IsBusy => active != null;

    public void Cancel() => cancelled = true;

    public void Dispose()
    {
        if (active != null)
            host.StopCoroutine(active);
        change.Dispose();
        state.Dispose();
    }

    private void Send(object message) => server.Send(JsonConvert.SerializeObject(message));

    public void Error(string error) => Send(new { type = "view_error", error });

    public void Start(string json)
    {
        try
        {
            var request = JsonConvert.DeserializeObject<CaptureViewRequest>(json);
            if (request == null)
            {
                Error("Empty request");
                return;
            }
            if (request.Problem() is string error)
            {
                Error(error);
                return;
            }
            cancelled = false;
            active = host.StartCoroutine(Run(request));
        }
        catch (JsonException ex)
        {
            Error(ex.Message);
        }
    }

    // A picture of a place shows who belongs there. SimPlayers pass through, fight and cast.
    private void RemoveSimPlayers()
    {
        foreach (var sim in UnityEngine.Object.FindObjectsOfType<SimPlayer>())
        {
            var pet = sim.GetComponent<Character>().MyCharmedNPC;
            if (pet != null)
                Deactivate(pet.gameObject);
            Deactivate(sim.gameObject);
        }
    }

    private void Deactivate(GameObject actor)
    {
        actor.SetActive(false);
        state.Push(() =>
        {
            if (actor != null)
                actor.SetActive(true);
        });
    }

    private IEnumerator Run(CaptureViewRequest request)
    {
        yield return null;
        try
        {
            if (!GameSession.InWorld)
                yield return GameSession.EnsureInWorld(logger);
            if (
                !GameSession.InWorld
                || GameData.PlayerControl == null
                || GameData.SceneChange == null
            )
            {
                Error("Could not enter the world.");
                yield break;
            }
            var player = GameData.PlayerControl.transform;
            var scene = SceneManager.GetActiveScene().name;
            var start = player.position;
            var yaw = player.eulerAngles.y;
            var sun = GameData.usingSun;
            var load = change = new SceneChangeOperation();
            yield return load.Run(
                request.Scene,
                Landscape.Point(request.Landing),
                request.Sun,
                0,
                90,
                () => false
            );
            if (!load.Loaded)
            {
                Error(load.Error ?? "Scene unavailable");
                yield break;
            }
            // Before the wait, so that the spells they have cast are gone when the first view is taken.
            RemoveSimPlayers();
            yield return new WaitForSecondsRealtime(3);
            var clock = GameData.Time;
            var hour = clock.hour;
            var minute = clock.min;
            var speed = clock.TimeScale;
            var angles = clock.SunParent.localEulerAngles;
            state.Push(() =>
            {
                clock.TimeScale = speed;
                clock.hour = hour;
                clock.min = minute;
                clock.SunParent.localEulerAngles = angles;
            });
            clock.TimeScale = 0;
            foreach (var shot in request.Views)
            {
                if (cancelled)
                    break;
                if (request.Sun && shot.Hour >= 0 && shot.Hour != clock.hour)
                {
                    clock.hour = shot.Hour;
                    clock.min = 0;
                    clock.SunParent.localEulerAngles = new Vector3(
                        angles.x,
                        angles.y,
                        109.749f - (shot.Hour - 4.75f) * 10.8f
                    );
                    yield return null;
                    yield return null;
                    GameData.Atmos.ForceColors();
                }
                // More of them arrive while the zone is loaded.
                RemoveSimPlayers();
                yield return new WaitForEndOfFrame();
                try
                {
                    if (SceneManager.GetActiveScene().name != request.Scene)
                        throw new InvalidOperationException("Scene changed during capture");
                    var result = Landscape.Render(shot);
                    Send(
                        new
                        {
                            type = "view_saved",
                            path = shot.OutputPath,
                            result,
                        }
                    );
                }
                catch (Exception ex)
                {
                    logger.LogError(ex.ToString());
                    Send(
                        new
                        {
                            type = "view_failed",
                            path = shot.OutputPath,
                            error = ex.Message,
                        }
                    );
                }
            }
            state.Dispose();
            change = new SceneChangeOperation();
            yield return change.Run(scene, start, sun, yaw, 90, () => false);
            if (!change.Loaded)
                Error(change.Error ?? "Could not return to starting scene");
            else
                Send(
                    new
                    {
                        type = "views_complete",
                        scene = request.Scene,
                        cancelled,
                    }
                );
        }
        finally
        {
            active = null;
            change.Dispose();
            state.Dispose();
        }
    }
}
