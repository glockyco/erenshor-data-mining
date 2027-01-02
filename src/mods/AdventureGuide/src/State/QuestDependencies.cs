using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// Finds ways to an item that only open after the quest which needs the item,
/// such as buying back an arena fee that the vendor sells once the fee was
/// handed in. What is open now never waits, so a way comes back after the quest
/// was completed once. Where the guide can't tell, a way counts as open.
/// </summary>
internal sealed class QuestDependencies
{
    private readonly GuideData _data;
    private readonly QuestStateTracker _state;

    // Requirements on the way to the current one, and how many are before each. A circle
    // that doesn't lead through the quest itself proves nothing about the quest.
    private readonly Dictionary<string, int> _path = new(StringComparer.Ordinal);

    // What is known about requirements, for the one question that is asked now. The ways of
    // a step share most of theirs.
    private readonly Dictionary<string, bool> _settled = new(StringComparer.Ordinal);

    /// <summary>The first requirement on the path that a later one led back to.</summary>
    private int _circle = NoCircle;
    private const int NoCircle = int.MaxValue;

    public QuestDependencies(GuideData data, QuestStateTracker state)
    {
        _data = data;
        _state = state;
    }

    /// <summary>
    /// The choices without those that wait for the quest. All of them when each
    /// waits, because an empty list would say that no way exists.
    /// </summary>
    public IReadOnlyList<SourceChoice> WithoutWaiting(
        IReadOnlyList<SourceChoice> choices,
        QuestEntry quest
    )
    {
        _settled.Clear();
        _path.Clear();
        List<SourceChoice>? open = null;
        for (int i = 0; i < choices.Count; i++)
        {
            bool waits = true;
            foreach (var member in choices[i].Members)
                if (!member.IsRepeatedPlace && !Waits(member, quest))
                {
                    waits = false;
                    break;
                }
            if (waits && open == null)
            {
                open = new List<SourceChoice>(choices.Count);
                for (int j = 0; j < i; j++)
                    open.Add(choices[j]);
            }
            else if (!waits)
                open?.Add(choices[i]);
        }
        return open is { Count: > 0 } ? open : choices;
    }

    /// <summary>Whether the way opens only after the quest is completed.</summary>
    private bool Waits(ItemSource way, QuestEntry quest)
    {
        if (way.Children == null && way.QuestKey == null && _state.Gates.IsSourceAvailable(way))
            return false;
        if (WaitsAt(way.Condition, quest))
            return true;
        foreach (var gate in _state.Gates.SourceRequirements(way))
            if (WaitsAt(gate, quest))
                return true;
        if (way.AcquisitionKey != null)
        {
            if (WaitsAt(way.CanonicalSpawn?.Condition, quest))
                return true;
        }
        else if (
            way.SourceKey != null
            && _data.CharacterSpawns.TryGetValue(way.SourceKey, out var spawns)
            && spawns.Count > 0
            && spawns.TrueForAll(spawn => WaitsAt(spawn.Condition, quest))
        )
            return true;

        if (way.Type == "quest_reward")
            return way.QuestKey != null
                && _data.GetByStableKey(way.QuestKey) is { } reward
                && Needs(reward, quest);
        if (way.Children is not { Count: > 0 } children)
            return false;
        // A recipe needs every ingredient. Anything else needs one of its ways.
        if (children[0].Type == "ingredient")
            return children.Exists(part =>
                ItemSourcePolicy.NeedsUsedItem(part, _state.CountItemDelegate, children)
                && AllWait(part.Children, quest)
            );
        return ItemSourcePolicy.NeedsUsedItem(way, _state.CountItemDelegate)
            && AllWait(children, quest);
    }

    private bool AllWait(List<ItemSource>? ways, QuestEntry quest) =>
        ways is { Count: > 0 } && ways.TrueForAll(way => way.IsRepeatedPlace || Waits(way, quest));

    private bool WaitsAt(int? condition, QuestEntry quest) =>
        condition is int index && WaitsAt(_data.Conditions[index], quest);

    private bool WaitsAt(List<List<GateAtom>> groups, QuestEntry quest)
    {
        foreach (var group in groups)
            if (!group.Exists(atom => !_state.Gates.Holds(atom) && Needs(atom, quest)))
                return false;
        return groups.Count > 0;
    }

    private bool Needs(GateAtom atom, QuestEntry quest)
    {
        switch (atom.Kind)
        {
            case GateAtomKind.QuestDone:
                return _data.GetByDBName(atom.Ref) is { } other && Needs(other, quest);
            case GateAtomKind.ItemHeld:
            case GateAtomKind.ItemWorn:
            case GateAtomKind.KeyHeld:
            case GateAtomKind.RoomFurnished:
            case GateAtomKind.PlanningSlotItem:
                return _data.GateItems.TryGetValue(atom.Ref, out var item)
                    && Settle(atom.Ref, () => AllWait(item.Sources, quest));
            default:
                return false;
        }
    }

    /// <summary>Whether the other quest can only be completed after this one.</summary>
    private bool Needs(QuestEntry other, QuestEntry quest)
    {
        if (ReferenceEquals(other, quest))
            return !_state.IsCompleted(quest);
        return !_state.IsCompleted(other) && Settle(other.DBName, () => StepsNeed(other, quest));
    }

    private bool StepsNeed(QuestEntry other, QuestEntry quest) =>
        other.Prerequisites?.Exists(first =>
            first.Alternative == null
            && first.Item == null
            && _data.GetByStableKey(first.QuestKey) is { } entry
            && Needs(entry, quest)
        ) == true
        || other.Steps?.Exists(step =>
            step.OrGroup == null
            // Of several item sets, one is enough.
            && !other.Steps.Exists(set =>
                set.RequirementVariant != null
                && step.RequirementVariant != null
                && set.RequirementVariant != step.RequirementVariant
            )
            && (
                step.Action == "complete_quest"
                    ? step.TargetKey != null
                        && _data.GetByStableKey(step.TargetKey) is { } inner
                        && Needs(inner, quest)
                    : step.TargetType == "item"
                        && step.TargetKey != null
                        && _state.CountItem(step.TargetKey) < (step.Quantity ?? 1)
                        && AllWait(ItemSourcePolicy.SourcesFor(other, step), quest)
            )
        ) == true;

    /// <summary>
    /// Answer once for each requirement. One that leads back to a requirement before it gets
    /// a "no" that holds only on this path, because the other one isn't answered yet. From
    /// another way it can be a "yes". A "yes" holds everywhere.
    /// </summary>
    private bool Settle(string requirement, Func<bool> needs)
    {
        if (_settled.TryGetValue(requirement, out bool known))
            return known;
        if (_path.TryGetValue(requirement, out int earlier))
        {
            _circle = Math.Min(_circle, earlier);
            return false;
        }
        int depth = _path.Count;
        int outer = _circle;
        _circle = NoCircle;
        _path.Add(requirement, depth);
        bool answer = needs();
        _path.Remove(requirement);
        if (answer || _circle >= depth)
            _settled.Add(requirement, answer);
        else
            outer = Math.Min(outer, _circle);
        _circle = outer;
        return answer;
    }
}
