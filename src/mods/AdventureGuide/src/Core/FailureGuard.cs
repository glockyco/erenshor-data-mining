using AdventureGuide.Config;

namespace AdventureGuide.Core;

/// <summary>
/// Keeps a failure where it happened. In a patch it would cut off the game code that
/// called the patched method, such as the rest of a quest hand-in. In a tick it would
/// stop everything that comes after it, such as the arrow, the markers and the keys.
/// </summary>
internal static class FailureGuard
{
    private static readonly HashSet<string> Reported = new();

    /// <summary>
    /// Run one piece of work and log the first failure of each kind. The argument saves
    /// the memory of a lambda that captures.
    /// </summary>
    internal static void Run<T>(string work, T argument, Action<T> act)
    {
        try
        {
            act(argument);
        }
        catch (Exception error)
        {
            if (Reported.Add(work))
                AdventureGuideLog.Current.LogError($"{work} failed", error);
        }
    }

    internal static void Reset() => Reported.Clear();
}
