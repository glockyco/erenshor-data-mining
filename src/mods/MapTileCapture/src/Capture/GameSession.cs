using System.Collections;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

/// <summary>
/// Steps that bring the player into the world and move them between scenes,
/// shared by the zone and portrait captures.
/// </summary>
internal static class GameSession
{
    /// <summary>
    /// MainCam lives in DontDestroyOnLoad after login. Its absence means the
    /// game is still on the main menu or the character select screen.
    /// </summary>
    public static bool InWorld => GameObject.Find("MainCam") != null;

    private static readonly CharacterSpec Photographer = new()
    {
        Name = "Photographer",
        Class = "Arcanist",
    };

    /// <summary>
    /// Creates a character when the game is still on its menu. The caller checks
    /// <see cref="InWorld"/> to learn whether that succeeded.
    /// </summary>
    public static IEnumerator EnsureInWorld(IModLogger logger)
    {
        if (InWorld)
            yield break;
        string? failure = null;
        var create = StageController.Guarded(StageCharacter.Create(Photographer), e => failure = e);
        while (failure == null && create.MoveNext())
            yield return create.Current;
        if (failure != null)
            logger.LogError($"Could not enter the world: {failure}");
    }
}

/// <summary>
/// Moves the player to a scene through <c>GameData.SceneChange.ChangeScene</c>
/// and waits until Unity reports the scene loaded. ChangeScene sets
/// <c>GameData.usingSun</c>, enables or disables the Sun light, and calls
/// <c>AtmosphereColors.ForceColors()</c> for outdoor zones, all before the new
/// scene loads, so <c>ZoneAnnounce.Start()</c> sees the correct state.
///
/// Unity does not run the <c>finally</c> blocks of a stopped coroutine, so the
/// owner disposes the operation when it stops early. Disposing removes the
/// scene-loaded handler.
/// </summary>
internal sealed class SceneChangeOperation : IDisposable
{
    private UnityEngine.Events.UnityAction<Scene, LoadSceneMode>? _handler;

    public bool Loaded { get; private set; }
    public bool Cancelled { get; private set; }
    public string? Error { get; private set; }

    public IEnumerator Run(
        string sceneName,
        Vector3 landing,
        bool usingSun,
        float yRotation,
        float timeoutSecs,
        Func<bool> cancelled
    )
    {
        if (GameData.SceneChange == null)
        {
            Error =
                "GameData.SceneChange is null — player must be fully in-world before capturing.";
            yield break;
        }

        bool sceneLoaded = false;
        _handler = (scene, mode) =>
        {
            if (scene.name == sceneName)
                sceneLoaded = true;
        };
        SceneManager.sceneLoaded += _handler;
        GameData.SceneChange.ChangeScene(sceneName, landing, usingSun, yRotation);

        float elapsed = 0f;
        while (!sceneLoaded)
        {
            if (cancelled())
            {
                Cancelled = true;
                Dispose();
                yield break;
            }

            elapsed += Time.unscaledDeltaTime;
            if (elapsed > timeoutSecs)
            {
                Error = $"Scene load timed out after {timeoutSecs}s";
                Dispose();
                yield break;
            }

            yield return null;
        }
        Loaded = true;
        Dispose();
    }

    public void Dispose()
    {
        if (_handler == null)
            return;

        SceneManager.sceneLoaded -= _handler;
        _handler = null;
    }
}
