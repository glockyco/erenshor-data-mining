using AdventureGuide.Config;

namespace AdventureGuide.Patches;

/// <summary>
/// An exception in a postfix cuts off the game code that called the patched
/// method, such as the rest of a quest hand-in. The guide must never do that.
/// </summary>
internal static class PatchGuard
{
    private static readonly HashSet<string> Reported = new();

    /// <summary>Run the guide's reaction to a game call and log the first failure of each kind.</summary>
    internal static void Run<T>(string patch, T argument, Action<T> react)
    {
        try
        {
            react(argument);
        }
        catch (Exception error)
        {
            if (Reported.Add(patch))
                AdventureGuideLog.Current.LogError($"{patch} failed", error);
        }
    }

    internal static void Reset() => Reported.Clear();
}
