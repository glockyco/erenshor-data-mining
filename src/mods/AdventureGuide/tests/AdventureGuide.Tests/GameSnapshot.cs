using AdventureGuide.Data;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>The game's state as the tests set it.</summary>
internal sealed class GameSnapshot : IQuestGameState
{
    public HashSet<string> Active { get; } = new(StringComparer.OrdinalIgnoreCase);
    public HashSet<string> Completed { get; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, int> Inventory { get; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, int> Equipped { get; } = new(StringComparer.OrdinalIgnoreCase);
    public HashSet<string> OtherWorn { get; } = new(StringComparer.OrdinalIgnoreCase);
    public bool AccountClaimed { get; set; }

    /// <summary>Standings that differ from a new character's, by faction.</summary>
    public Dictionary<string, float> Standings { get; } = [];
    public string? ReturnZone { get; set; }
    public Vector3? ReturnLanding { get; set; }
    public int PlayerLevel { get; set; } = 1;
    public int MaxLevel => 35;
    public string? PlayerClass { get; set; }

    public bool ReliquaryClaimed => AccountClaimed;

    public bool ReadQuests(HashSet<string> active, HashSet<string> completed, bool everything)
    {
        if (!everything && active.SetEquals(Active) && completed.SetEquals(Completed))
            return false;
        active.Clear();
        active.UnionWith(Active);
        completed.Clear();
        completed.UnionWith(Completed);
        return true;
    }

    public bool ReadItems(HeldItems items, bool everything)
    {
        items.BeginCount();
        foreach (var (key, count) in Inventory)
            items.AddBagged(key, count);
        foreach (var (key, count) in Equipped)
            items.AddEquipped(key, count);
        foreach (string key in OtherWorn)
            items.AddWornElsewhere(key);
        return items.EndCount();
    }

    public bool UpdateStandings(IReadOnlyDictionary<string, FactionStanding> standings)
    {
        bool changed = false;
        foreach (var (faction, value) in Standings)
            changed |= standings[faction].Update(value);
        return changed;
    }
}
