using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

/// <summary>
/// The separate copy of the game that <c>erenshor capture setup</c> makes. Its saves are
/// disposable, so only there may a capture create characters and change the world.
/// </summary>
internal static class CaptureCopy
{
    /// <summary>Written into the game folder by <c>isolated_game.py</c>.</summary>
    private const string Marker = "erenshor-capture.json";

    public static bool Active { get; } =
        File.Exists(Path.Combine(Application.dataPath, "..", Marker));

    /// <summary>
    /// The copy runs without a Steam client. <c>SteamManager.Awake</c> still turns
    /// <c>GameData.UsingSteam</c> on, and the menu and the graphics setup then stop at their first
    /// Steam call, which leaves the sky and the draw distance unset. The game has a complete path
    /// without Steam behind the same flag, so clear it after the menu's Awake calls and before its
    /// Start calls, which is when Unity raises sceneLoaded.
    /// </summary>
    public static void Prepare()
    {
        if (!Active)
            return;
        // Settings live in the bottle's registry, which outlasts the saves. Start from the game's
        // defaults, in the window that the launch command asked for instead of full screen.
        PlayerPrefs.DeleteAll();
        PlayerPrefs.SetInt("FS", 0);
        PlayerPrefs.SetFloat("WINDOWDIMENSIONX", LaunchSize("-screen-width"));
        PlayerPrefs.SetFloat("WINDOWDIMENSIONY", LaunchSize("-screen-height"));
        SceneManager.sceneLoaded += ClearSteam;
    }

    public static void Release() => SceneManager.sceneLoaded -= ClearSteam;

    /// <summary>The size from the command line, because Unity has not sized the window yet.</summary>
    private static int LaunchSize(string option)
    {
        string[] arguments = Environment.GetCommandLineArgs();
        return int.Parse(arguments[Array.IndexOf(arguments, option) + 1]);
    }

    private static void ClearSteam(Scene scene, LoadSceneMode mode) => GameData.UsingSteam = false;
}
