using AdventureGuide.Data;
using UnityEngine;

namespace AdventureGuide.State;

/// <summary>
/// Narrow read boundary between quest logic and the game's static state.
/// Production reads GameData; tests provide deterministic snapshots without
/// loading Unity engine singletons.
/// </summary>
internal interface IQuestGameState
{
    /// <summary>
    /// Entries in the game's active and completed lists. Some scripts write to
    /// the lists directly, and a changed length is the only trace they leave.
    /// </summary>
    (int Active, int Completed) QuestListLengths { get; }

    void CopyActiveQuestsTo(HashSet<string> destination);

    void CopyCompletedQuestsTo(HashSet<string> destination);

    /// <summary>Items in the bags.</summary>
    void CopyInventoryCountsTo(Dictionary<string, int> destination);

    /// <summary>
    /// Items in the equipment slots. The game's item checks count them like
    /// items in the bags (Inventory.HasItem).
    /// </summary>
    void CopyEquippedCountsTo(Dictionary<string, int> destination);

    /// <summary>Items in the aura, charm and cosmetic slots, which those checks leave out.</summary>
    void CopyOtherWornItemsTo(HashSet<string> destination);

    /// <summary>Returns whether a faction began or ceased to attack the player.</summary>
    bool UpdateStandings(IReadOnlyDictionary<string, FactionStanding> standings);

    bool ReadAccountState(string key);

    string? ReadCharacterZoneState(string key);

    Vector3? ReadCharacterPositionState(string key);

    int PlayerLevel { get; }

    /// <summary>The level at which the game's levels end.</summary>
    int MaxLevel { get; }

    /// <summary>The class as the game's data names it, such as "Duelist" for a Windblade.</summary>
    string? PlayerClass { get; }
}

internal sealed class LiveQuestGameState : IQuestGameState
{
    public static readonly LiveQuestGameState Instance = new();

    private LiveQuestGameState() { }

    public int PlayerLevel => GameData.PlayerStats != null ? GameData.PlayerStats.Level : 0;

    // Stats.EarnedXP has the same limit for the player, but only inside its code.
    public int MaxLevel => OutOfZoneProgression.MaxLevel;

    public string? PlayerClass
    {
        get
        {
            var stats = GameData.PlayerStats;
            return stats != null && stats.CharacterClass != null
                ? stats.CharacterClass.ClassName
                : null;
        }
    }

    public (int Active, int Completed) QuestListLengths =>
        (GameData.HasQuest?.Count ?? 0, GameData.CompletedQuests?.Count ?? 0);

    public bool UpdateStandings(IReadOnlyDictionary<string, FactionStanding> standings)
    {
        bool changed = false;
        var factions = GlobalFactionManager.AllFactions;
        for (int i = 0; i < factions.Count; i++)
            if (standings.TryGetValue(factions[i].REFNAME, out var standing))
                changed |= standing.Update(factions[i].Value);
        return changed;
    }

    public bool ReadAccountState(string key) =>
        key switch
        {
            EncounterStateKeys.ReliquaryClaimed => GameData.AccountClaimedReliquary,
            _ => throw new ArgumentException($"Unknown account state {key}", nameof(key)),
        };

    public string? ReadCharacterZoneState(string key) =>
        key switch
        {
            EncounterStateKeys.ReturnZone => GameData.ReliqDest,
            _ => throw new ArgumentException($"Unknown character zone state {key}", nameof(key)),
        };

    public Vector3? ReadCharacterPositionState(string key) =>
        key switch
        {
            EncounterStateKeys.ReturnLanding => GameData.ReliqLanding,
            _ => throw new ArgumentException(
                $"Unknown character position state {key}",
                nameof(key)
            ),
        };

    public void CopyActiveQuestsTo(HashSet<string> destination)
    {
        if (GameData.HasQuest == null)
            return;
        foreach (var quest in GameData.HasQuest)
            destination.Add(quest);
    }

    public void CopyCompletedQuestsTo(HashSet<string> destination)
    {
        if (GameData.CompletedQuests == null)
            return;
        foreach (var quest in GameData.CompletedQuests)
            destination.Add(quest);
    }

    public void CopyInventoryCountsTo(Dictionary<string, int> destination)
    {
        if (GameData.PlayerInv != null)
            AddCounts(GameData.PlayerInv.StoredSlots, destination);
    }

    public void CopyEquippedCountsTo(Dictionary<string, int> destination)
    {
        if (GameData.PlayerInv != null)
            AddCounts(GameData.PlayerInv.EquipmentSlots, destination);
    }

    public void CopyOtherWornItemsTo(HashSet<string> destination)
    {
        var inventory = GameData.PlayerInv;
        if (inventory == null)
            return;
        Add(inventory.AuraSlot);
        Add(inventory.CharmSlot);
        if (inventory.CosmeticSlots != null)
            foreach (var slot in inventory.CosmeticSlots)
                Add(slot);

        void Add(ItemIcon? slot)
        {
            if (ItemIn(slot) is { } item)
                destination.Add(KeyOf(item));
        }
    }

    private static void AddCounts(
        IReadOnlyList<ItemIcon>? slots,
        Dictionary<string, int> destination
    )
    {
        if (slots == null)
            return;
        for (int i = 0; i < slots.Count; i++)
            if (ItemIn(slots[i]) is { } item)
                InventoryCountPolicy.Add(
                    destination,
                    KeyOf(item),
                    item.RequiredSlot == Item.SlotType.General,
                    slots[i].Quantity
                );
    }

    private static Item? ItemIn(ItemIcon? slot) =>
        slot?.MyItem == null || slot.MyItem == GameData.PlayerInv!.Empty ? null : slot.MyItem;

    private static string KeyOf(Item item) => "item:" + item.name.Trim().ToLowerInvariant();
}
