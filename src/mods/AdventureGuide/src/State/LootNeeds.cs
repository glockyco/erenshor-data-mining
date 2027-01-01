using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// The items that a corpse or chest can hold for the player's quests: those of
/// every quest in the journal, and those of an unfinished quest that the
/// player navigates or tracks. Some quests never enter the journal.
/// </summary>
internal sealed class LootNeeds
{
    private readonly Dictionary<string, (int Have, int Need)> _items = new(
        StringComparer.OrdinalIgnoreCase
    );
    private readonly HashSet<string> _used = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<string> _tracked = new();
    private string? _navigated;

    internal int Count => _items.Count;

    internal bool Contains(string itemName) => _items.ContainsKey(itemName);

    /// <summary>How many of the item one quest needs, and how many of those the player has.</summary>
    internal (int Have, int Need) ProgressOf(string itemName) => _items[itemName];

    /// <summary>Take over what the player follows. Returns whether that changed.</summary>
    internal bool Follow(string? navigated, IReadOnlyList<string> tracked)
    {
        bool changed = navigated != _navigated || tracked.Count != _tracked.Count;
        for (int i = 0; i < tracked.Count && !changed; i++)
            changed = tracked[i] != _tracked[i];
        if (!changed)
            return false;
        _navigated = navigated;
        _tracked.Clear();
        _tracked.AddRange(tracked);
        return true;
    }

    internal void Fill(GuideData data, QuestStateTracker state)
    {
        _items.Clear();
        _used.Clear();
        foreach (var quest in data.All)
        {
            if (!state.IsActionable(quest) && (state.IsFinished(quest) || !IsFollowed(quest)))
                continue;
            int index =
                quest.Steps == null ? -1 : StepProgress.GetCurrentStepIndex(quest, state, data);
            if (index >= 0 && index < quest.Steps!.Count)
            {
                var step = quest.Steps[index];
                if (
                    step.TargetType == "item"
                    && step.TargetKey != null
                    && step.TargetName != null
                    && step.Sources != null
                )
                {
                    int have = state.CountItem(step.TargetKey);
                    if (have < (step.Quantity ?? 1))
                    {
                        Add(step.TargetName, have, step.Quantity ?? 1);
                        ItemSourcePolicy.AddUsedItems(step.Sources, state.CountItemDelegate, _used);
                    }
                }
            }
            var missing = StepProgress.MissingRequirements(quest, state.CountItemDelegate);
            while (missing.MoveNext())
            {
                Add(missing.Current.ItemName, missing.Have, missing.Current.Quantity);
                ItemSourcePolicy.AddUsedItems(
                    missing.Current.Sources,
                    state.CountItemDelegate,
                    _used
                );
            }
        }
        foreach (string name in _used)
            Add(name, 0, 1);
    }

    // Two quests can need different amounts. One marker shows the larger.
    private void Add(string name, int have, int need)
    {
        if (!_items.TryGetValue(name, out var known) || known.Need < need)
            _items[name] = (have, need);
    }

    private bool IsFollowed(QuestEntry quest) =>
        string.Equals(quest.DBName, _navigated, StringComparison.OrdinalIgnoreCase)
        || _tracked.Contains(quest.DBName);
}
