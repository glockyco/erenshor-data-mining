namespace AdventureGuide.State;

/// <summary>A list of the game as it was at the last look.</summary>
internal sealed class KeptList
{
    private readonly List<string> _items = new();

    public IReadOnlyList<string> Items => _items;

    /// <summary>Take over the list. Returns whether it differs from the last one.</summary>
    public bool Update(List<string>? now)
    {
        int count = now?.Count ?? 0;
        bool same = count == _items.Count;
        for (int i = 0; i < count && same; i++)
            same = string.Equals(now![i], _items[i], StringComparison.Ordinal);
        if (same)
            return false;
        _items.Clear();
        if (now != null)
            _items.AddRange(now);
        return true;
    }
}
