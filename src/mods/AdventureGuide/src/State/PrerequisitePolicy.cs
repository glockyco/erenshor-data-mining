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

    /// <summary>One line of the list. The quests of one alternative are joined by "and".</summary>
    internal static string Label(Prerequisite entry, Prerequisite? previous) =>
        (entry.Alternative != null && entry.Alternative == previous?.Alternative ? "and " : "")
        + (entry.Item != null ? $"{entry.QuestName} ({entry.Item})" : entry.QuestName);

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
