using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// Decides which step of a quest the player does next. The tracker, the quest
/// page, the markers and the navigation all ask here, so they always agree.
/// Pure function of quest data and tracker state, without any UI.
/// </summary>
public static class StepProgress
{
    /// <summary>The step to do now, or null when none is left.</summary>
    public static QuestStep? GetCurrentStep(
        QuestEntry quest,
        QuestStateTracker state,
        GuideData data,
        string? variant = null
    )
    {
        int index = GetCurrentStepIndex(quest, state, data, variant);
        return quest.Steps != null && index < quest.Steps.Count ? quest.Steps[index] : null;
    }

    /// <summary>
    /// Index of the first step that is not done, or Steps.Count when nothing is
    /// left. Only items in hand and finished quests can be verified, so any
    /// other step stays current until the quest ends.
    ///
    /// A quest that has begun skips its start. So does one whose giver offers
    /// nothing now or not to this class, because handing over the items works
    /// without accepting the quest. Of several alternatives, the item set with
    /// the fewest missing items and the ending with the shortest way lead. A
    /// variant names the set to follow when only that one gives what is needed.
    /// </summary>
    public static int GetCurrentStepIndex(
        QuestEntry quest,
        QuestStateTracker state,
        GuideData data,
        string? variant = null
    )
    {
        if (quest.Steps == null || quest.Steps.Count == 0)
            return 0;
        if (state.IsFinished(quest))
            return quest.Steps.Count;

        var steps = quest.Steps;
        bool begun = HasBegun(quest, state);
        // The steps of a quest without an ending only start it.
        if (quest.CannotComplete && begun)
            return steps.Count;

        for (int i = 0; i < steps.Count; )
        {
            int end = i + 1;
            if (steps[i].RequirementVariant != null)
            {
                while (end < steps.Count && steps[end].RequirementVariant != null)
                    end++;
                int missing = MissingInVariants(quest, steps, i, end, variant, state, data);
                if (missing >= 0)
                    return missing;
            }
            else if (steps[i].OrGroup is { } group)
            {
                while (
                    end < steps.Count
                    && string.Equals(steps[end].OrGroup, group, StringComparison.Ordinal)
                )
                    end++;
                if (!IsAnyDone(quest, steps, i, end, begun, state, data))
                    return ShortestAlternative(quest, steps, i, end, state, data);
            }
            else if (
                !IsStepComplete(quest, steps[i], state, data)
                // Only the first step can be the start. A later talk to the giver is another one.
                && !(
                    i == 0
                    && IsAcquisitionStep(quest, steps[i])
                    && (begun || !QuestStarts.IsOffered(quest, steps[i], state, data))
                )
            )
                return i;
            i = end;
        }

        // Everything that can be verified is done, so the last step is left.
        return steps.Count - 1;
    }

    /// <summary>
    /// Whether a step the player picked is still worth following. It is not
    /// once it is done or the quest has moved past it. Alternatives of the
    /// current step stay open, whichever comes first in the list.
    /// </summary>
    internal static bool IsStillToDo(
        QuestEntry quest,
        int index,
        int current,
        QuestStateTracker state,
        GuideData data
    )
    {
        var step = quest.Steps![index];
        if (IsStepComplete(quest, step, state, data))
            return false;
        if (index >= current)
            return true;
        if (current >= quest.Steps.Count)
            return false;
        var now = quest.Steps[current];
        return step.OrGroup != null && step.OrGroup == now.OrGroup
            || step.RequirementVariant != null && now.RequirementVariant != null;
    }

    /// <summary>
    /// Whether the start is behind the player: the quest is in the journal, or
    /// it was completed before and its hand-in works again without accepting.
    /// </summary>
    private static bool HasBegun(QuestEntry quest, QuestStateTracker state) =>
        state.IsActionable(quest) || state.CanRepeat(quest);

    private static bool IsAnyDone(
        QuestEntry quest,
        List<QuestStep> steps,
        int start,
        int end,
        bool begun,
        QuestStateTracker state,
        GuideData data
    )
    {
        // A closed start is no way in, but it doesn't make an open one done.
        bool allClosed = true;
        for (int i = start; i < end; i++)
        {
            bool acquisition = IsAcquisitionStep(quest, steps[i]);
            if (acquisition && begun || IsStepComplete(quest, steps[i], state, data))
                return true;
            allClosed &= acquisition && !QuestStarts.IsOffered(quest, steps[i], state, data);
        }
        return allClosed;
    }

    /// <summary>
    /// The first missing item of the set with the fewest missing items, or -1
    /// when one set is complete.
    /// </summary>
    private static int MissingInVariants(
        QuestEntry quest,
        List<QuestStep> steps,
        int start,
        int end,
        string? wanted,
        QuestStateTracker state,
        GuideData data
    )
    {
        bool offersWanted = false;
        for (int i = start; i < end && !offersWanted; i++)
            offersWanted = wanted != null && steps[i].RequirementVariant == wanted;

        int best = -1;
        int fewest = int.MaxValue;
        for (int i = start; i < end; )
        {
            string set = steps[i].RequirementVariant!;
            int first = -1;
            int missing = 0;
            for (; i < end && steps[i].RequirementVariant == set; i++)
            {
                if (IsStepComplete(quest, steps[i], state, data))
                    continue;
                missing++;
                if (first < 0)
                    first = i;
            }
            if (offersWanted && set != wanted)
                continue;
            if (missing == 0)
                return -1;
            if (missing < fewest)
            {
                best = first;
                fewest = missing;
            }
        }
        return best;
    }

    /// <summary>The open alternative with the fewest zone crossings. Earlier ones win ties.</summary>
    private static int ShortestAlternative(
        QuestEntry quest,
        List<QuestStep> steps,
        int start,
        int end,
        QuestStateTracker state,
        GuideData data
    )
    {
        int best = -1;
        int bestCost = int.MaxValue;
        for (int i = start; i < end; i++)
        {
            var step = steps[i];
            // A note in the bags is nearer than any place.
            if (IsHeldNote(step, state))
                return i;
            if (
                IsAcquisitionStep(quest, step) && !QuestStarts.IsOffered(quest, step, state, data)
                || QuestStarts.IsEndingClosed(quest, step, state.Gates)
            )
                continue;
            int cost = RouteCost(step, state, data);
            if (best >= 0 && cost >= bestCost)
                continue;
            best = i;
            bestCost = cost;
        }
        return best < 0 ? end - 1 : best;
    }

    /// <summary>Whether the step only has to read an item that the player holds.</summary>
    internal static bool IsHeldNote(QuestStep step, QuestStateTracker state) =>
        step.Action == "read" && step.TargetKey != null && state.CountItem(step.TargetKey) > 0;

    private static int RouteCost(QuestStep step, QuestStateTracker state, GuideData data)
    {
        if (step.TargetKey == null)
            return int.MaxValue;
        if (step.TargetType == "character")
        {
            int best = int.MaxValue;
            if (data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns))
                foreach (var spawn in spawns)
                    if (state.Gates.IsSpawnAvailable(spawn))
                        best = Math.Min(best, state.RouteCost(spawn.Scene));
                    // Someone who appears later still beats someone who never does.
                    else if (state.Gates.CanBecomeAvailable(spawn.Condition))
                        best = Math.Min(best, int.MaxValue - 1);
            return best;
        }
        if (step.TargetType == "zone")
            foreach (var zone in data.ZoneLookup)
                if (
                    string.Equals(
                        zone.Value.StableKey,
                        step.TargetKey,
                        StringComparison.OrdinalIgnoreCase
                    )
                )
                    return state.RouteCost(zone.Key);
        return int.MaxValue;
    }

    internal static bool IsStepComplete(
        QuestEntry quest,
        QuestStep step,
        QuestStateTracker state,
        GuideData data
    )
    {
        if (step.TargetKey == null)
            return false;
        if (step.Action == "collect" && step.Quantity.HasValue)
            return state.CountItem(step.TargetKey) >= step.Quantity.Value;
        if (step.Action != "complete_quest")
            return false;
        // The other quest ends this one only while this one is in the journal.
        // While this one is still open, that hand-in is therefore still to do.
        if (quest.Completion != null)
            foreach (var ending in quest.Completion)
                if (ending.Method == "chain" && ending.SourceStableKey == step.TargetKey)
                    return false;
        var target = data.GetByStableKey(step.TargetKey);
        return target != null && state.IsCompleted(target);
    }

    internal static bool HasRequiredItems(QuestEntry quest, Func<string, int> countItem)
    {
        if (quest.RequiredItems is not { Count: > 0 })
            return false;
        var missing = MissingRequirements(quest, countItem);
        return !missing.MoveNext();
    }

    internal static MissingRequirementEnumerator MissingRequirements(
        QuestEntry quest,
        Func<string, int> countItem
    ) => new(quest.RequiredItems, countItem);

    // Scan-local projection. A complete native bundle suppresses every native
    // alternative, but never suppresses independent AND or authored OR requirements.
    internal struct MissingRequirementEnumerator
    {
        private readonly List<RequiredItemInfo>? _items;
        private readonly Func<string, int> _countItem;
        private readonly bool _nativeSatisfied;
        private int _index;

        internal MissingRequirementEnumerator(
            List<RequiredItemInfo>? items,
            Func<string, int> countItem
        )
        {
            _items = items;
            _countItem = countItem;
            _nativeSatisfied = false;
            _index = -1;
            Current = null!;
            Have = 0;
            if (items == null)
                return;
            for (int i = 0; i < items.Count; i++)
            {
                string? variant = items[i].VariantKey;
                if (variant == null)
                    continue;
                bool seen = false;
                for (int previous = 0; previous < i; previous++)
                    if (items[previous].VariantKey == variant)
                    {
                        seen = true;
                        break;
                    }
                if (seen)
                    continue;
                bool complete = true;
                for (int member = i; member < items.Count; member++)
                    if (
                        items[member].VariantKey == variant
                        && countItem(items[member].ItemStableKey) < items[member].Quantity
                    )
                    {
                        complete = false;
                        break;
                    }
                if (complete)
                {
                    _nativeSatisfied = true;
                    break;
                }
            }
        }

        public MissingRequirementEnumerator GetEnumerator() => this;

        public RequiredItemInfo Current { get; private set; }
        public int Have { get; private set; }

        public bool MoveNext()
        {
            if (_items == null)
                return false;
            while (++_index < _items.Count)
            {
                var item = _items[_index];
                if (item.VariantKey != null && _nativeSatisfied)
                    continue;
                int have = _countItem(item.ItemStableKey);
                if (have >= item.Quantity)
                    continue;
                if (item.VariantKey == null && item.OrGroup != null)
                {
                    bool satisfied = false;
                    foreach (var alternative in _items)
                        if (
                            alternative.VariantKey == null
                            && alternative.OrGroup == item.OrGroup
                            && _countItem(alternative.ItemStableKey) >= alternative.Quantity
                        )
                        {
                            satisfied = true;
                            break;
                        }
                    if (satisfied)
                        continue;
                }
                Current = item;
                Have = have;
                return true;
            }
            return false;
        }
    }

    /// <summary>
    /// Returns true when step 0 represents the quest acquisition action
    /// itself (talk to quest giver, read trigger item, enter trigger zone).
    /// </summary>
    public static bool IsAcquisitionStep(QuestEntry quest, QuestStep step)
    {
        if (quest.Acquisition == null || quest.Acquisition.Count == 0)
            return false;

        foreach (var acq in quest.Acquisition)
        {
            if (
                step.Action == "talk"
                && acq.Method == "dialog"
                && string.Equals(
                    step.TargetName,
                    acq.SourceName,
                    StringComparison.OrdinalIgnoreCase
                )
            )
                return true;

            if (
                step.Action == "read"
                && acq.Method == "item_read"
                && string.Equals(
                    step.TargetName,
                    acq.SourceName,
                    StringComparison.OrdinalIgnoreCase
                )
            )
                return true;

            if (step.Action == "travel" && acq.Method == "zone_entry")
                return true;
        }

        return false;
    }

    /// <summary>
    /// The current step as the player has to do it now. Raw belongs to the
    /// quest itself, Step to Quest, which is another quest when the current step
    /// needs one first.
    /// </summary>
    public readonly struct ActiveStep
    {
        public readonly QuestStep? Raw;
        public readonly QuestStep? Step;
        public readonly QuestEntry Quest;

        public ActiveStep(QuestStep? raw, QuestStep? step, QuestEntry quest)
        {
            Raw = raw;
            Step = step;
            Quest = quest;
        }
    }

    /// <summary>The current step, or the one the player chose instead of it.</summary>
    public static ActiveStep GetActiveStep(
        QuestEntry quest,
        QuestStateTracker state,
        GuideData data,
        QuestStep? chosen = null
    )
    {
        var raw = chosen ?? GetCurrentStep(quest, state, data);
        if (raw == null)
            return new ActiveStep(null, null, quest);
        var (step, owner) = ResolveActiveStep(raw, quest, state, data);
        return new ActiveStep(raw, step, owner);
    }

    /// <summary>
    /// Follow a step into the quest it needs first: the target of a
    /// complete_quest step, or the quest whose reward is the first way to a
    /// needed item. Stops before a quest it already passed.
    /// </summary>
    public static (QuestStep Step, QuestEntry Quest) ResolveActiveStep(
        QuestStep step,
        QuestEntry quest,
        QuestStateTracker state,
        GuideData data
    )
    {
        const int maxDepth = 8;
        List<QuestEntry>? passed = null;
        while (passed == null || passed.Count < maxDepth)
        {
            QuestEntry? next = null;
            string? variant = null;
            if (step.Action == "complete_quest" && step.TargetKey != null)
                next = data.GetByStableKey(step.TargetKey);
            else if (
                (step.Action is "collect" or "obtain" or "read")
                && !IsHeldNote(step, state)
                && ItemSourcePolicy.FirstRewardWay(
                    ItemSourcePolicy.SourcesFor(quest, step),
                    state,
                    data
                )
                    is { } reward
            )
            {
                next = data.GetByStableKey(reward.QuestKey!);
                variant = reward.VariantKey;
            }
            if (next == null || next == quest || passed?.Contains(next) == true)
                return (step, quest);
            if (GetCurrentStep(next, state, data, variant) is not { } nextStep)
                return (step, quest);
            (passed ??= new List<QuestEntry>()).Add(quest);
            step = nextStep;
            quest = next;
        }
        return (step, quest);
    }

    /// <summary>
    /// The quest to follow in place of a needed one that starts with a note the
    /// player still has to find. Its giver sends the player after that note, so
    /// without it nothing says what the search is for. The game itself doesn't
    /// ask for the giver. Null when no open quest is about the note.
    /// </summary>
    internal static QuestEntry? QuestThatAsksFor(
        QuestEntry needed,
        QuestStep step,
        QuestStateTracker state,
        GuideData data
    )
    {
        if (
            step.Action != "read"
            || IsHeldNote(step, state)
            || HasBegun(needed, state)
            || !IsAcquisitionStep(needed, step)
        )
            return null;
        foreach (var quest in data.All)
            if (
                quest != needed
                && quest.Completion != null
                && quest.Completion.Exists(ending =>
                    ending.Method == "read" && ending.SourceStableKey == step.TargetKey
                )
                && !state.IsFinished(quest)
                && (HasBegun(quest, state) || IsStartOpen(quest, state, data))
            )
                return quest;
        return null;
    }

    /// <summary>Whether a giver offers the quest now and the way there is open.</summary>
    private static bool IsStartOpen(QuestEntry quest, QuestStateTracker state, GuideData data) =>
        quest.Steps != null
        && quest.Steps.Exists(step =>
            IsAcquisitionStep(quest, step)
            && QuestStarts.IsOffered(quest, step, state, data)
            && RouteCost(step, state, data) < Navigation.ZoneGraph.LockedCost
        );

    /// <summary>
    /// The step that brings a quest forward which something else needs. A quest
    /// that has not begun leads to an open start, even when its steps don't
    /// list one.
    /// </summary>
    internal static QuestStep? GetRequirementStep(
        QuestEntry quest,
        QuestStateTracker state,
        GuideData data,
        Func<QuestEntry, QuestStep?> buildStart,
        string? variant = null
    )
    {
        if (state.IsFinished(quest))
            return null;
        if (!HasBegun(quest, state) && quest.Acquisition is { Count: > 0 })
        {
            if (quest.Steps != null)
                foreach (var step in quest.Steps)
                    if (
                        IsAcquisitionStep(quest, step)
                        && QuestStarts.IsOffered(quest, step, state, data)
                    )
                        return step;
            if (QuestStarts.AnyOpen(quest, state.Gates) && buildStart(quest) is { } start)
                return start;
        }
        return GetCurrentStep(quest, state, data, variant);
    }

    /// <summary>What a step does and to what, so that a saved step is found again after an update.</summary>
    internal static string Identity(QuestStep step) => step.Action + " " + step.TargetKey;

    /// <summary>
    /// The step that was saved, or null when the quest no longer has it. An
    /// update can move a step, so its number only decides between equal steps.
    /// Version 2026.1231.1 saved the number alone.
    /// </summary>
    internal static QuestStep? FindSaved(QuestEntry quest, int order, string identity)
    {
        if (quest.Steps == null || order <= 0)
            return null;
        string? wanted = identity.Length > 0 ? identity : LegacySteps.Identity(quest, order);
        QuestStep? found = null;
        foreach (var step in quest.Steps)
            if (
                wanted == null
                    ? step.Order == order
                    : Identity(step) == wanted
                        && (
                            found == null
                            || Math.Abs(step.Order - order) < Math.Abs(found.Order - order)
                        )
            )
                found = step;
        return found;
    }
}
