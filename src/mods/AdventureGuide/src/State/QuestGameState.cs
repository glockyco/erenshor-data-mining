using AdventureGuide.Data;
using UnityEngine;

namespace AdventureGuide.State;

/// <summary>
/// Narrow read boundary between quest logic and the game's static state.
/// Production reads GameData; tests provide deterministic snapshots without
/// loading Unity engine singletons. Only <see cref="QuestStateTracker"/> reads
/// it, once in each tick.
/// </summary>
internal interface IQuestGameState
{
    /// <summary>
    /// Fill in the quests of the journal and the completed ones. Returns whether
    /// they differ from the last call. "everything" fills them in even if they don't,
    /// because the last call may have stopped halfway.
    /// </summary>
    bool ReadQuests(HashSet<string> active, HashSet<string> completed, bool everything);

    /// <summary>
    /// Count what the player holds and wears. Returns whether an item changed
    /// that somebody asked for. "everything" counts also when no slot changed.
    /// </summary>
    bool ReadItems(HeldItems items, bool everything);

    /// <summary>Returns whether a faction began or ceased to attack the player.</summary>
    bool UpdateStandings(IReadOnlyDictionary<string, FactionStanding> standings);

    /// <summary>Whether any character of the account has claimed the Reliquary.</summary>
    bool ReliquaryClaimed { get; }

    /// <summary>Where the way out of the Reliquary leads.</summary>
    string? ReturnZone { get; }

    Vector3? ReturnLanding { get; }

    int PlayerLevel { get; }

    /// <summary>The level at which the game's levels end. It never changes.</summary>
    int MaxLevel { get; }

    /// <summary>The class as the game's data names it, such as "Duelist" for a Windblade.</summary>
    string? PlayerClass { get; }
}

/// <summary>
/// Reads the game. Scripts write to quest lists and slots without a call that a
/// patch could observe, so it compares each entry with the last look. That only
/// compares references and numbers, and runs in every frame.
/// </summary>
internal sealed class LiveQuestGameState : IQuestGameState
{
    private readonly KeptList _active = new();
    private readonly KeptList _completed = new();
    private readonly KeptSlots _bags = new();
    private readonly KeptSlots _equipment = new();
    private readonly KeptSlots _cosmetics = new();
    private readonly KeptSlots _aura = new();
    private readonly KeptSlots _charm = new();

    // Spelling out a key allocates, and a recount needs the key of every slot.
    private readonly Dictionary<Item, string> _keys = new();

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

    public bool ReliquaryClaimed => GameData.AccountClaimedReliquary;

    public string? ReturnZone => GameData.ReliqDest;

    public Vector3? ReturnLanding => GameData.ReliqLanding;

    public bool UpdateStandings(IReadOnlyDictionary<string, FactionStanding> standings)
    {
        bool changed = false;
        var factions = GlobalFactionManager.AllFactions;
        for (int i = 0; i < factions.Count; i++)
            if (standings.TryGetValue(factions[i].REFNAME, out var standing))
                changed |= standing.Update(factions[i].Value);
        return changed;
    }

    public bool ReadQuests(HashSet<string> active, HashSet<string> completed, bool everything)
    {
        bool changed = _active.Update(GameData.HasQuest);
        changed |= _completed.Update(GameData.CompletedQuests);
        if (!changed && !everything)
            return false;
        active.Clear();
        active.UnionWith(_active.Items);
        completed.Clear();
        completed.UnionWith(_completed.Items);
        return true;
    }

    public bool ReadItems(HeldItems items, bool everything)
    {
        var inventory = GameData.PlayerInv;
        bool exists = inventory != null;
        bool changed = _bags.Update(exists ? inventory!.StoredSlots : null);
        changed |= _equipment.Update(exists ? inventory!.EquipmentSlots : null);
        changed |= _cosmetics.Update(exists ? inventory!.CosmeticSlots : null);
        changed |= _aura.Update(exists ? inventory!.AuraSlot : null);
        changed |= _charm.Update(exists ? inventory!.CharmSlot : null);
        if (!changed && !everything)
            return false;

        items.BeginCount();
        foreach (var (item, quantity) in _bags.Slots)
            if (KeyOf(item) is { } key)
                items.AddBagged(key, InventoryCountPolicy.CountOf(IsStackable(item!), quantity));
        foreach (var (item, quantity) in _equipment.Slots)
            if (KeyOf(item) is { } key)
                items.AddEquipped(key, InventoryCountPolicy.CountOf(IsStackable(item!), quantity));
        AddWornElsewhere(items, _cosmetics);
        AddWornElsewhere(items, _aura);
        AddWornElsewhere(items, _charm);
        return items.EndCount();
    }

    private void AddWornElsewhere(HeldItems items, KeptSlots slots)
    {
        foreach (var (item, _) in slots.Slots)
            if (KeyOf(item) is { } key)
                items.AddWornElsewhere(key);
    }

    private static bool IsStackable(Item item) => item.RequiredSlot == Item.SlotType.General;

    private string? KeyOf(Item? item)
    {
        if (item == null || item == GameData.PlayerInv!.Empty)
            return null;
        if (!_keys.TryGetValue(item, out string key))
            _keys[item] = key = "item:" + item.name.Trim().ToLowerInvariant();
        return key;
    }

    /// <summary>The items and amounts of some slots at the last look.</summary>
    private sealed class KeptSlots
    {
        public readonly List<(Item? Item, int Quantity)> Slots = new();

        /// <summary>Returns whether a slot holds something else than before.</summary>
        public bool Update(List<ItemIcon>? slots)
        {
            bool changed = Resize(slots?.Count ?? 0);
            for (int i = 0; i < Slots.Count; i++)
                changed |= Update(i, slots![i]);
            return changed;
        }

        public bool Update(ItemIcon? slot) => Resize(1) | Update(0, slot);

        private bool Update(int at, ItemIcon? slot)
        {
            var item = slot is null ? null : slot.MyItem;
            int quantity = slot is null ? 0 : slot.Quantity;
            var kept = Slots[at];
            if (ReferenceEquals(item, kept.Item) && quantity == kept.Quantity)
                return false;
            Slots[at] = (item, quantity);
            return true;
        }

        private bool Resize(int count)
        {
            if (Slots.Count == count)
                return false;
            Slots.Clear();
            for (int i = 0; i < count; i++)
                Slots.Add(default);
            return true;
        }
    }
}
