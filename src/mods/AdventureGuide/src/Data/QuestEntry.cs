using Newtonsoft.Json;

namespace AdventureGuide.Data;

public sealed class QuestEntry
{
    [JsonProperty("db_name")]
    public string DBName { get; set; } = "";

    [JsonProperty("stable_key")]
    public string StableKey { get; set; } = "";

    [JsonProperty("display_name")]
    public string DisplayName { get; set; } = "";

    [JsonProperty("description")]
    public string? Description { get; set; }

    [JsonProperty("quest_type")]
    public string? QuestType { get; set; }

    [JsonProperty("zone_context")]
    public string? ZoneContext { get; set; }

    [JsonProperty("difficulty")]
    public string? Difficulty { get; set; }

    [JsonProperty("estimated_time")]
    public string? EstimatedTime { get; set; }

    [JsonProperty("tags")]
    public List<string>? Tags { get; set; }

    [JsonProperty("acquisition")]
    public List<AcquisitionSource>? Acquisition { get; set; }

    [JsonProperty("prerequisites")]
    public List<Prerequisite>? Prerequisites { get; set; }

    [JsonProperty("steps")]
    public List<QuestStep>? Steps { get; set; }

    [JsonProperty("required_items")]
    public List<RequiredItemInfo>? RequiredItems { get; set; }

    [JsonProperty("completion")]
    public List<CompletionSource>? Completion { get; set; }

    [JsonProperty("rewards")]
    public RewardInfo? Rewards { get; set; }

    [JsonProperty("chain")]
    public List<ChainLink>? Chain { get; set; }

    [JsonProperty("flags")]
    public QuestFlags? Flags { get; set; }

    [JsonProperty("level_estimate")]
    public LevelEstimate? LevelEstimate { get; set; }

    [JsonProperty("acceptance")]
    public string? Acceptance { get; set; }

    /// <summary>The current version of the game has no way to finish this quest.</summary>
    [JsonProperty("cannot_complete")]
    public bool CannotComplete { get; set; }

    /// <summary>
    /// True when the quest is classified as implicit — no acquisition NPC,
    /// becomes active when the player enters the completion zone.
    /// </summary>
    [JsonIgnore]
    public bool IsImplicit =>
        string.Equals(Acceptance, "implicit", System.StringComparison.OrdinalIgnoreCase);

    /// <summary>Whether this quest has step-by-step guide data.</summary>
    [JsonIgnore]
    public bool HasSteps => Steps is { Count: > 0 };
}

public sealed class QuestStep
{
    [JsonProperty("order")]
    public int Order { get; set; }

    [JsonProperty("action")]
    public string Action { get; set; } = "";

    [JsonProperty("description")]
    public string Description { get; set; } = "";

    [JsonProperty("target_name")]
    public string? TargetName { get; set; }

    [JsonProperty("target_type")]
    public string? TargetType { get; set; }

    [JsonProperty("target_key")]
    public string? TargetKey { get; set; }

    [JsonProperty("quantity")]
    public int? Quantity { get; set; }

    [JsonProperty("zone_name")]
    public string? ZoneName { get; set; }

    [JsonProperty("keyword")]
    public string? Keyword { get; set; }

    [JsonProperty("tips")]
    public List<string>? Tips { get; set; }

    [JsonProperty("or_group")]
    public string? OrGroup { get; set; }

    [JsonProperty("requirement_variant")]
    public string? RequirementVariant { get; set; }

    [JsonProperty("output_quality")]
    public string? OutputQuality { get; set; }

    [JsonProperty("level_estimate")]
    public LevelEstimate? LevelEstimate { get; set; }

    [JsonProperty("location")]
    public StepLocation? Location { get; set; }

    /// <summary>Where to get the item of a collect or read step.</summary>
    [JsonProperty("sources")]
    public List<ItemSource>? Sources { get; set; }

    /// <summary>One sentence for the player that the description doesn't say.</summary>
    [JsonProperty("hint")]
    public string? Hint { get; set; }

    /// <summary>Class names that the greeting works for. Null means every class.</summary>
    [JsonProperty("classes")]
    public List<string>? Classes { get; set; }

    /// <summary>The character hands the item back after the turn-in.</summary>
    [JsonProperty("gives_back")]
    public bool GivesBack { get; set; }

    /// <summary>What the player gets for this set of items, when the sets of a quest pay differently.</summary>
    [JsonProperty("makes")]
    public ItemReference? Makes { get; set; }
}

/// <summary>An item by stable key and display name.</summary>
public sealed class ItemReference
{
    [JsonProperty("item_stable_key"), JsonRequired]
    public string ItemStableKey { get; set; } = "";

    [JsonProperty("item_name"), JsonRequired]
    public string ItemName { get; set; } = "";
}

public sealed class AcquisitionSource
{
    [JsonProperty("method")]
    public string Method { get; set; } = "";

    [JsonProperty("source_name")]
    public string? SourceName { get; set; }

    [JsonProperty("source_type")]
    public string? SourceType { get; set; }

    [JsonProperty("source_stable_key")]
    public string? SourceStableKey { get; set; }

    [JsonProperty("zone_name")]
    public string? ZoneName { get; set; }

    [JsonProperty("keyword")]
    public string? Keyword { get; set; }

    [JsonProperty("note")]
    public string? Note { get; set; }

    /// <summary>When this start is open. Null means always.</summary>
    [JsonProperty("condition")]
    public int? Condition { get; set; }
}

public sealed class CompletionSource
{
    [JsonProperty("method")]
    public string Method { get; set; } = "";

    [JsonProperty("source_name")]
    public string? SourceName { get; set; }

    [JsonProperty("source_type")]
    public string? SourceType { get; set; }

    [JsonProperty("source_stable_key")]
    public string? SourceStableKey { get; set; }

    [JsonProperty("zone_name")]
    public string? ZoneName { get; set; }

    [JsonProperty("keyword")]
    public string? Keyword { get; set; }

    [JsonProperty("note")]
    public string? Note { get; set; }

    /// <summary>When this ending works. Null means always.</summary>
    [JsonProperty("condition")]
    public int? Condition { get; set; }
}

/// <summary>A resolved per-place source or a path-specific ingredient requirement.</summary>
public class ItemSource
{
    [JsonProperty("type")]
    public string Type { get; set; } = "";

    [JsonProperty("name")]
    public string? Name { get; set; }

    [JsonProperty("zone")]
    public string? Zone { get; set; }

    [JsonProperty("scene")]
    public string? Scene { get; set; }

    [JsonProperty("level")]
    public int? Level { get; set; }

    [JsonProperty("level_max")]
    public int? LevelMax { get; set; }

    [JsonProperty("chance")]
    public double? Chance { get; set; }

    /// <summary>Upper end of a chance range. Chance is then the lower end.</summary>
    [JsonProperty("chance_max")]
    public double? ChanceMax { get; set; }

    /// <summary>Percent per catch in the water's daytime pool.</summary>
    [JsonProperty("day_chance")]
    public double? DayChance { get; set; }

    /// <summary>Percent per catch in the water's nighttime pool.</summary>
    [JsonProperty("night_chance")]
    public double? NightChance { get; set; }

    [JsonProperty("time_restriction")]
    public string? TimeRestriction { get; set; }

    [JsonProperty("source_key")]
    public string? SourceKey { get; set; }

    [JsonProperty("quest_key")]
    public string? QuestKey { get; set; }

    [JsonProperty("node_count")]
    public int? NodeCount { get; set; }

    [JsonProperty("spawn_count")]
    public int? SpawnCount { get; set; }

    [JsonProperty("recipe_key")]
    public string? RecipeKey { get; set; }

    [JsonProperty("instruction")]
    public string? Instruction { get; set; }

    [JsonIgnore]
    public string? ActivationInstruction { get; internal set; }

    [JsonProperty("keyword")]
    public string? Keyword { get; set; }

    [JsonProperty("condition")]
    public int? Condition { get; set; }

    [JsonProperty("children")]
    public List<ItemSource>? Children { get; set; }

    [JsonProperty("acquisition_key")]
    public string? AcquisitionKey { get; set; }

    [JsonIgnore]
    public string? LocationKey { get; set; }

    [JsonProperty("use_key")]
    public string? UseKey { get; set; }

    [JsonProperty("operation_context")]
    public int OperationContext { get; set; }

    [JsonProperty("item_stable_key")]
    public string? ItemStableKey { get; set; }

    [JsonProperty("quantity")]
    public double? Quantity { get; set; }

    [JsonProperty("output_quality")]
    public string? OutputQuality { get; set; }

    /// <summary>The faction whose standing decides whether the enemy attacks the player.</summary>
    [JsonProperty("faction")]
    public string? FactionKey { get; set; }

    [JsonIgnore]
    public FactionStanding? Standing { get; internal set; }

    /// <summary>Whether the dropping character is a chest. Its level says nothing about a fight.</summary>
    [JsonIgnore]
    public bool IsChest { get; internal set; }

    /// <summary>Whether the source is a character that leaves the player alone now.</summary>
    [JsonIgnore]
    public bool IsPeaceful => Standing is { IsPeaceful: true };

    /// <summary>
    /// The factions that think less of the player after the kill of a character
    /// who starts out peaceful. Null when the kill costs no standing.
    /// </summary>
    [JsonProperty("standing_loss")]
    public List<string>? StandingLoss { get; set; }

    /// <summary>Whether the kill is the last way to the item.</summary>
    [JsonIgnore]
    public bool Friendly => IsPeaceful || StandingLoss is { Count: > 0 };

    /// <summary>What a vendor asks for one, in gold.</summary>
    [JsonProperty("price")]
    public int? Price { get; set; }

    /// <summary>
    /// The set of items that a quest reward needs, as
    /// <see cref="QuestStep.RequirementVariant"/>. Null when every set pays it.
    /// </summary>
    [JsonProperty("variant_key")]
    public string? VariantKey { get; set; }

    /// <summary>Fuels for a recipe. Any one of them is enough.</summary>
    [JsonProperty("fuel")]
    public List<ItemReference>? Fuel { get; set; }

    [JsonProperty("x")]
    public float? X { get; set; }

    [JsonProperty("y")]
    public float? Y { get; set; }

    [JsonProperty("z")]
    public float? Z { get; set; }

    [JsonProperty("entry_zone_line_keys")]
    public List<string>? EntryZoneLineKeys { get; set; }

    [JsonIgnore]
    internal SourceFact? CanonicalFact { get; set; }

    /// <summary>Progression rank of this acquisition, when the progression build reaches it.</summary>
    [JsonProperty("rank")]
    public SourceRank? Rank { get; set; }

    [JsonIgnore]
    internal SourceLocation? CanonicalLocation { get; set; }

    [JsonIgnore]
    internal ItemUseFact? CanonicalUse { get; set; }

    private string? _canonicalSourceId;

    /// <summary>
    /// The public source and place, or the public use, that this entry presents. Built on first
    /// use, because the guide resolves thousands of per-place entries at startup and most are
    /// never asked for their identity.
    /// </summary>
    [JsonIgnore]
    internal string? CanonicalSourceId
    {
        get =>
            _canonicalSourceId ??=
                CanonicalFact != null ? AcquisitionKey + "|" + (LocationKey ?? "")
                : CanonicalUse != null ? UseKey
                : null;
        set => _canonicalSourceId = value;
    }

    /// <summary>The same source without its identity and its places, which each list has for itself.</summary>
    internal ItemSource Copy()
    {
        var copy = (ItemSource)MemberwiseClone();
        copy._canonicalSourceId = null;
        copy.FirstPlace = null;
        copy.PlaceIndex = 0;
        copy.AlikePlaces = null;
        copy.IsRepeatedPlace = false;
        return copy;
    }

    [JsonIgnore]
    internal SpawnPoint? CanonicalSpawn => CanonicalLocation?.Spawn;

    /// <summary>
    /// The first place of the same source, and where this one comes after it. Null for a
    /// source that the guide lists without its places.
    /// </summary>
    [JsonIgnore]
    internal ItemSource? FirstPlace { get; private set; }

    [JsonIgnore]
    internal int PlaceIndex { get; private set; }

    /// <summary>
    /// All places of one kind, see <see cref="SourceLocation.IsAlike"/>, in the guide's
    /// order. Only the first of them has the list, and null means that it is the only one.
    /// </summary>
    [JsonIgnore]
    internal List<ItemSource>? AlikePlaces { get; private set; }

    /// <summary>
    /// Whether another place stands for this one in a search. Whoever counts places or
    /// shows them has to look at this one too.
    /// </summary>
    [JsonIgnore]
    internal bool IsRepeatedPlace { get; private set; }

    /// <summary>Put the places of one source into kinds.</summary>
    internal static void SortIntoKinds(IReadOnlyList<ItemSource> places)
    {
        var kinds = new List<ItemSource>();
        for (int i = 0; i < places.Count; i++)
        {
            var place = places[i];
            place.FirstPlace = places[0];
            place.PlaceIndex = i;
            var kind = place.CanonicalLocation is { } here
                ? kinds.Find(kind => kind.CanonicalLocation!.IsAlike(here))
                : null;
            if (kind != null)
            {
                (kind.AlikePlaces ??= new() { kind }).Add(place);
                place.IsRepeatedPlace = true;
            }
            else if (place.CanonicalLocation != null)
                kinds.Add(place);
        }
    }

    internal void ApplyPresentation(ItemSource source)
    {
        Type = source.Type;
        Name = source.Name;
        Level = source.Level;
        LevelMax = source.LevelMax;
        Chance = source.Chance;
        ChanceMax = source.ChanceMax;
        DayChance = source.DayChance;
        NightChance = source.NightChance;
        TimeRestriction = source.TimeRestriction;
        SourceKey = source.SourceKey;
        QuestKey = source.QuestKey;
        NodeCount = source.NodeCount;
        SpawnCount = source.SpawnCount;
        RecipeKey = source.RecipeKey;
        Instruction = source.Instruction;
        Keyword = source.Keyword;
        Condition = source.Condition;
        ItemStableKey = source.ItemStableKey;
        OperationContext = source.OperationContext;
        Quantity = source.Quantity;
        OutputQuality = source.OutputQuality;
        FactionKey = source.FactionKey;
        Standing = source.Standing;
        IsChest = source.IsChest;
        StandingLoss = source.StandingLoss;
        Price = source.Price;
        VariantKey = source.VariantKey;
        Fuel = source.Fuel;
    }

    /// <summary>Identity for fixed sources and the active treasure dig site.</summary>
    public string? MakeSourceId() =>
        Type == "treasure_chest" ? "treasure:dig-site"
        : CanonicalSourceId != null ? CanonicalSourceId
        : !ItemSourcePolicy.IsStaticCandidate(this) ? null
        : SourceKey ?? (Scene != null ? $"{Type}:{Scene}" : null);
}

public sealed class RequiredItemInfo
{
    [JsonProperty("item_name")]
    public string ItemName { get; set; } = "";

    [JsonProperty("item_stable_key")]
    public string ItemStableKey { get; set; } = "";

    [JsonProperty("quantity")]
    public int Quantity { get; set; } = 1;

    [JsonProperty("or_group")]
    public string? OrGroup { get; set; }

    [JsonProperty("use_keys")]
    public List<string>? UseKeys { get; set; }

    [JsonProperty("use_key")]
    private string? LegacyUseKey
    {
        set => throw new InvalidDataException("Native required items must provide use_keys");
    }

    [JsonProperty("variant_key")]
    public string? VariantKey { get; set; }

    [JsonProperty("output_quality")]
    public string? OutputQuality { get; set; }

    [JsonProperty("sources")]
    public List<ItemSource>? Sources { get; set; }
}

/// <summary>
/// Structured prerequisite with stable key for O(1) lookup and navigation.
/// </summary>
public sealed class Prerequisite
{
    [JsonProperty("type")]
    public string Type { get; set; } = "quest";

    [JsonProperty("quest_key")]
    public string QuestKey { get; set; } = "";

    [JsonProperty("quest_name")]
    public string QuestName { get; set; } = "";

    /// <summary>Set when the earlier quest is needed only for this item.</summary>
    [JsonProperty("item")]
    public string? Item { get; set; }

    /// <summary>
    /// Null when the quest is always needed. Quests with the same number form
    /// one alternative, and one alternative is enough.
    /// </summary>
    [JsonProperty("alternative")]
    public int? Alternative { get; set; }
}

public sealed class LevelEstimate
{
    [JsonProperty("recommended")]
    public int? Recommended { get; set; }

    [JsonProperty("factors")]
    public List<LevelFactor>? Factors { get; set; }
}

public sealed class LevelFactor
{
    [JsonProperty("source")]
    public string Source { get; set; } = "";

    [JsonProperty("name")]
    public string? Name { get; set; }

    [JsonProperty("level")]
    public int Level { get; set; }
}

public sealed class RewardInfo
{
    [JsonProperty("xp")]
    public int XP { get; set; }

    [JsonProperty("gold")]
    public int Gold { get; set; }

    [JsonProperty("item_name")]
    public string? ItemName { get; set; }

    /// <summary>The items of a quest whose sets pay differently.</summary>
    [JsonProperty("items")]
    public List<ItemReference>? Items { get; set; }

    [JsonProperty("next_quest_name")]
    public string? NextQuestName { get; set; }

    [JsonProperty("next_quest_stable_key")]
    public string? NextQuestStableKey { get; set; }

    [JsonProperty("also_completes")]
    public List<string>? AlsoCompletes { get; set; }

    [JsonProperty("vendor_unlock")]
    public VendorUnlockInfo? VendorUnlock { get; set; }

    [JsonProperty("unlocked_zone_lines")]
    public List<UnlockedZoneLine>? UnlockedZoneLines { get; set; }

    [JsonProperty("unlocked_characters")]
    public List<UnlockedCharacter>? UnlockedCharacters { get; set; }

    [JsonProperty("achievements")]
    public List<string>? Achievements { get; set; }

    [JsonProperty("faction_effects")]
    public List<FactionEffect>? FactionEffects { get; set; }
}

public sealed class VendorUnlockInfo
{
    [JsonProperty("item_name")]
    public string ItemName { get; set; } = "";

    [JsonProperty("vendor_name")]
    public string VendorName { get; set; } = "";
}

public sealed class UnlockedZoneLine
{
    [JsonProperty("from_zone")]
    public string FromZone { get; set; } = "";

    [JsonProperty("to_zone")]
    public string ToZone { get; set; } = "";

    [JsonProperty("co_requirements")]
    public List<string>? CoRequirements { get; set; }
}

public sealed class UnlockedCharacter
{
    [JsonProperty("name")]
    public string Name { get; set; } = "";

    [JsonProperty("zone")]
    public string? Zone { get; set; }

    [JsonProperty("co_requirements")]
    public List<string>? CoRequirements { get; set; }
}

public sealed class FactionEffect
{
    [JsonProperty("faction_name")]
    public string FactionName { get; set; } = "";

    [JsonProperty("amount")]
    public int Amount { get; set; }
}

public sealed class ChainLink
{
    [JsonProperty("quest_name")]
    public string QuestName { get; set; } = "";

    [JsonProperty("quest_stable_key")]
    public string QuestStableKey { get; set; } = "";

    [JsonProperty("relationship")]
    public string Relationship { get; set; } = "";
}

public sealed class StepLocation
{
    [JsonProperty("stable_key")]
    public string StableKey { get; set; } = "";

    [JsonProperty("display_name")]
    public string DisplayName { get; set; } = "";

    [JsonProperty("scene")]
    public string Scene { get; set; } = "";

    [JsonProperty("x")]
    public float X { get; set; }

    [JsonProperty("y")]
    public float Y { get; set; }

    [JsonProperty("z")]
    public float Z { get; set; }
}

public sealed class QuestFlags
{
    [JsonProperty("repeatable")]
    public bool Repeatable { get; set; }

    [JsonProperty("disabled")]
    public bool Disabled { get; set; }

    [JsonProperty("disabled_text")]
    public string? DisabledText { get; set; }

    [JsonProperty("kill_turn_in_holder")]
    public bool KillTurnInHolder { get; set; }

    [JsonProperty("destroy_turn_in_holder")]
    public bool DestroyTurnInHolder { get; set; }

    [JsonProperty("drop_invuln_on_holder")]
    public bool DropInvulnOnHolder { get; set; }

    [JsonProperty("once_per_spawn_instance")]
    public bool OncePerSpawnInstance { get; set; }
}
