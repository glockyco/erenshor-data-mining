using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// Which starts of a quest are open. A giver who hands over an item starts
/// nothing while the player carries that item, so a start can close and open
/// again. Prerequisites never decide this: a giver can offer a quest long
/// before the player can finish it.
/// </summary>
internal static class QuestStarts
{
    /// <summary>Whether this start's character offers the quest right now.</summary>
    internal static bool ShowsGiver(
        QuestEntry quest,
        AcquisitionSource start,
        QuestStateTracker state
    )
    {
        if (start.SourceType != "character" || start.SourceStableKey == null)
            return false;
        return (state.GetStatus(quest) == QuestRuntimeStatus.Available || state.CanRepeat(quest))
            && state.Gates.IsAvailable(start.Condition);
    }

    /// <summary>
    /// Whether the talk that starts the quest works right now: the start is
    /// open, and the giver greets the player's class and hasn't left for good.
    /// </summary>
    internal static bool IsOffered(
        QuestEntry quest,
        QuestStep step,
        QuestStateTracker state,
        GuideData data
    ) =>
        !IsClosed(quest, step, state.Gates)
        && !IsForOtherClass(step, state)
        && (
            step.TargetType != "character"
            || step.TargetKey == null
            || !data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns)
            || spawns.Count == 0
            || spawns.Exists(spawn => state.Gates.CanBecomeAvailable(spawn.Condition))
        );

    internal static bool IsForOtherClass(QuestStep step, QuestStateTracker state) =>
        step.Classes is { Count: > 0 } classes
        && state.PlayerClass is { } playerClass
        && !classes.Contains(playerClass);

    /// <summary>Whether the step starts the quest through a start that is closed.</summary>
    internal static bool IsClosed(QuestEntry quest, QuestStep step, GateConditions gates)
    {
        var condition = ConditionOf(quest, step);
        return condition.HasValue && !gates.IsAvailable(condition);
    }

    internal static bool AnyOpen(QuestEntry quest, GateConditions gates)
    {
        if (quest.Acquisition == null)
            return false;
        foreach (var start in quest.Acquisition)
            if (gates.IsAvailable(start.Condition))
                return true;
        return false;
    }

    /// <summary>
    /// Whether the step's talk finishes nothing right now. An NPC who hands
    /// over an item finishes nothing while the player carries that item.
    /// </summary>
    internal static bool IsEndingClosed(QuestEntry quest, QuestStep step, GateConditions gates)
    {
        var condition = EndingConditionOf(quest, step);
        return condition.HasValue && !gates.IsAvailable(condition);
    }

    /// <summary>The condition of the start that a step describes. One giver can have several.</summary>
    internal static int? ConditionOf(QuestEntry quest, QuestStep step)
    {
        if (step.Action != "talk" || step.TargetKey == null || quest.Acquisition == null)
            return null;
        foreach (var start in quest.Acquisition)
            if (
                start.Condition.HasValue
                && start.SourceStableKey == step.TargetKey
                && start.Keyword == step.Keyword
            )
                return start.Condition;
        return null;
    }

    /// <summary>The condition of the ending that a step describes.</summary>
    internal static int? EndingConditionOf(QuestEntry quest, QuestStep step)
    {
        if (step.Action != "talk" || step.TargetKey == null || quest.Completion == null)
            return null;
        foreach (var ending in quest.Completion)
            if (ending.Condition.HasValue && ending.SourceStableKey == step.TargetKey)
                return ending.Condition;
        return null;
    }
}
