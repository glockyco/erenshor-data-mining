using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// Reads the quests that come first. Those without an alternative number are
/// all needed. Those with the same number belong together, and one such set
/// is enough.
/// </summary>
internal static class PrerequisitePolicy
{
    internal static bool AllMet(
        IReadOnlyList<Prerequisite> prerequisites,
        Func<string, bool> isCompleted
    )
    {
        foreach (var entry in prerequisites)
            if (entry.Alternative == null && !isCompleted(entry.QuestKey))
                return false;
        return AlternativeMet(prerequisites, isCompleted);
    }

    /// <summary>
    /// "Requires X" for the first missing quest, or null. A quest that is
    /// needed only for its item is left out, because the steps show the item.
    /// </summary>
    internal static (string Label, string QuestKey)? Blocking(
        IReadOnlyList<Prerequisite> prerequisites,
        Func<string, bool> isCompleted
    )
    {
        foreach (var entry in prerequisites)
            if (entry.Alternative == null && entry.Item == null && !isCompleted(entry.QuestKey))
                return ("Requires " + entry.QuestName, entry.QuestKey);
        if (AlternativeMet(prerequisites, isCompleted))
            return null;

        // Each alternative contributes the quest that the player would do next.
        var names = new List<string>();
        string? first = null;
        int? named = null;
        foreach (var entry in prerequisites)
        {
            if (
                entry.Alternative == null
                || entry.Alternative == named
                || isCompleted(entry.QuestKey)
            )
                continue;
            if (entry.Item != null)
                return null;
            named = entry.Alternative;
            first ??= entry.QuestKey;
            if (!names.Contains(entry.QuestName))
                names.Add(entry.QuestName);
        }
        return ("Requires " + string.Join(" or ", names), first!);
    }

    private static bool AlternativeMet(
        IReadOnlyList<Prerequisite> prerequisites,
        Func<string, bool> isCompleted
    )
    {
        int? current = null;
        bool complete = false;
        foreach (var entry in prerequisites)
        {
            if (entry.Alternative == null)
                continue;
            if (entry.Alternative != current)
            {
                if (complete)
                    return true;
                current = entry.Alternative;
                complete = true;
            }
            complete &= isCompleted(entry.QuestKey);
        }
        return current == null || complete;
    }
}
