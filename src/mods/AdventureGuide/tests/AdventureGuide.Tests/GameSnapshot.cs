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

    public (int Active, int Completed) QuestListLengths => (Active.Count, Completed.Count);

    public void CopyActiveQuestsTo(HashSet<string> destination) => destination.UnionWith(Active);

    public void CopyCompletedQuestsTo(HashSet<string> destination) =>
        destination.UnionWith(Completed);

    public void CopyInventoryCountsTo(Dictionary<string, int> destination)
    {
        foreach (var (key, count) in Inventory)
            destination[key] = count;
    }

    public void CopyEquippedCountsTo(Dictionary<string, int> destination)
    {
        foreach (var (key, count) in Equipped)
            destination[key] = count;
    }

    public void CopyOtherWornItemsTo(HashSet<string> destination) =>
        destination.UnionWith(OtherWorn);

    public bool UpdateStandings(IReadOnlyDictionary<string, FactionStanding> standings)
    {
        bool changed = false;
        foreach (var (faction, value) in Standings)
            changed |= standings[faction].Update(value);
        return changed;
    }

    public bool ReadAccountState(string key) =>
        key == EncounterStateKeys.ReliquaryClaimed
            ? AccountClaimed
            : throw new ArgumentException(key, nameof(key));

    public string? ReadCharacterZoneState(string key) =>
        key == EncounterStateKeys.ReturnZone
            ? ReturnZone
            : throw new ArgumentException(key, nameof(key));

    public Vector3? ReadCharacterPositionState(string key) =>
        key == EncounterStateKeys.ReturnLanding
            ? ReturnLanding
            : throw new ArgumentException(key, nameof(key));
}
