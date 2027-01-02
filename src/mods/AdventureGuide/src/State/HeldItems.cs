namespace AdventureGuide.State;

/// <summary>
/// The items in the bags and in the slots that the player wears, as they were at
/// the last tick. It remembers which items anybody asked for. Only those can
/// change an answer, so all others come and go without a word.
/// </summary>
internal sealed class HeldItems
{
    private sealed class Entry
    {
        public (int Count, int Equipped, bool Worn) Now;
        public (int Count, int Equipped, bool Worn) Before;
        public bool Asked;
    }

    private readonly Dictionary<string, Entry> _entries = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Bags and equipment slots together, as the game's own item checks count.</summary>
    public int Count(string itemKey) => Ask(itemKey).Now.Count;

    /// <summary>How many of them are in the equipment slots.</summary>
    public int CountEquipped(string itemKey) => Ask(itemKey).Now.Equipped;

    /// <summary>Whether the player wears the item in any slot, such as a charm or a cosmetic.</summary>
    public bool IsWorn(string itemKey) => Ask(itemKey).Now.Worn;

    private Entry Ask(string itemKey)
    {
        var entry = EntryOf(itemKey);
        entry.Asked = true;
        return entry;
    }

    private Entry EntryOf(string itemKey)
    {
        if (!_entries.TryGetValue(itemKey, out var entry))
            _entries[itemKey] = entry = new Entry();
        return entry;
    }

    /// <summary>Start a new count. Add everything that the player holds now, then end it.</summary>
    public void BeginCount()
    {
        foreach (var entry in _entries.Values)
        {
            entry.Before = entry.Now;
            entry.Now = default;
        }
    }

    public void AddBagged(string itemKey, int count) => EntryOf(itemKey).Now.Count += count;

    public void AddEquipped(string itemKey, int count)
    {
        var entry = EntryOf(itemKey);
        entry.Now.Count += count;
        entry.Now.Equipped += count;
        entry.Now.Worn |= count > 0;
    }

    public void AddWornElsewhere(string itemKey) => EntryOf(itemKey).Now.Worn = true;

    /// <summary>Returns whether the count of an item changed that somebody asked for.</summary>
    public bool EndCount()
    {
        foreach (var entry in _entries.Values)
            if (entry.Asked && entry.Now != entry.Before)
                return true;
        return false;
    }
}
