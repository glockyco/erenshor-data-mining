namespace AdventureGuide.State;

/// <summary>
/// The scenes that are no zone. The game begins with no scene at all, where BepInEx starts
/// the mod, then shows the menu, and then the character selection in "LoadScene". Nothing
/// of a character can be trusted there.
/// </summary>
internal static class GameScene
{
    /// <summary>The guide's zone while there is no scene. Unity gives such a scene no name.</summary>
    public const string None = "";

    public static bool IsZone(string scene) => scene is not (None or "Menu" or "LoadScene");
}
