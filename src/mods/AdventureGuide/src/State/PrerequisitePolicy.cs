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
    /// "Requires X" for the first missing quest, or null. Of several
    /// alternatives it names the one with the fewest quests left. A quest that
    /// is needed only for its item is left out, because the steps show the item.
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

        // The alternatives with the fewest quests left, each as one phrase.
        var names = new List<string>();
        string? key = null;
        int fewest = int.MaxValue;
        for (int i = 0; i < prerequisites.Count; )
        {
            int? alternative = prerequisites[i].Alternative;
            string? next = null;
            string label = "";
            int missing = 0;
            for (; i < prerequisites.Count && prerequisites[i].Alternative == alternative; i++)
            {
                var entry = prerequisites[i];
                if (alternative == null || isCompleted(entry.QuestKey))
                    continue;
                missing++;
                if (entry.Item != null)
                    continue;
                label = next == null ? entry.QuestName : label + " and " + entry.QuestName;
                next ??= entry.QuestKey;
            }
            if (alternative == null)
                continue;
            // The steps already lead through an alternative that needs only items.
            if (next == null)
                return null;
            if (missing < fewest)
            {
                names.Clear();
                key = next;
                fewest = missing;
            }
            if (missing == fewest && !names.Contains(label))
                names.Add(label);
        }
        return ("Requires " + string.Join(" or ", names), key!);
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
