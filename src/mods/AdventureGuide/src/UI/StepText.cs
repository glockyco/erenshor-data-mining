using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.UI;

/// <summary>What the tracker and the quest page say about a step.</summary>
internal static class StepText
{
    public const string CannotComplete =
        "This quest can't be completed in the current version of the game.";

    /// <summary>The step with its progress, and why its talk does nothing right now.</summary>
    public static string Line(QuestEntry quest, QuestStep step, QuestStateTracker state)
    {
        if (StepCountPolicy.ShowsInventoryCount(step))
            return $"{step.Description} ({state.CountItem(step.TargetKey!)}/{step.Quantity!.Value})";
        if (!QuestStarts.IsEndingClosed(quest, step, state.Gates))
            return step.Description;
        var reason = state.Gates.Explain(QuestStarts.EndingConditionOf(quest, step))[0];
        return $"{step.Description} {state.Gates.Describe(reason)}.";
    }

    /// <summary>What else helps with the step, one sentence per entry.</summary>
    public static List<string> Notes(QuestEntry quest, QuestStep step, QuestStateTracker state)
    {
        var notes = new List<string>();
        if (step.Hint != null)
            notes.Add(step.Hint);
        if (QuestStarts.IsForOtherClass(step, state))
            notes.Add("Your class doesn't need this talk.");
        if (step.Makes != null)
            notes.Add($"Makes {step.Makes.ItemName}.");
        if (step.Action == "collect" && step.TargetKey != null)
            AddWorn(notes, step.TargetKey, step.TargetName, step.Quantity ?? 1, state);
        else if (step.Action == "turn_in" && quest.RequiredItems != null)
            foreach (var item in quest.RequiredItems)
                AddWorn(notes, item.ItemStableKey, item.ItemName, item.Quantity, state);
        if (step.GivesBack)
            notes.Add("You get the item back.");
        return notes;
    }

    /// <summary>Worn items count, but the player looks for them in the bags.</summary>
    private static void AddWorn(
        List<string> notes,
        string key,
        string? name,
        int quantity,
        QuestStateTracker state
    )
    {
        int worn = state.CountEquipped(key);
        int held = state.CountItem(key);
        if (worn == 0 || held < quantity || held - worn >= quantity)
            return;
        string note = $"You're wearing the {name}.";
        if (!notes.Contains(note))
            notes.Add(note);
    }
}
