using System.Globalization;
using AdventureGuide.Data;

namespace AdventureGuide.UI;

/// <summary>Source text is formatted when presentation caches change, not during drawing.</summary>
internal static class SourceListText
{
    public static string? Preparation(ItemSource source) =>
        source.ActivationInstruction ?? source.Instruction;

    public static bool RepeatsPreparation(string preparation, string? guidance) =>
        guidance != null
        && guidance.StartsWith(preparation, StringComparison.Ordinal)
        && (guidance.Length == preparation.Length || guidance[preparation.Length] == '\n');

    public static string Action(
        ItemSource source,
        string? itemName = null,
        double? inputQuantity = null
    )
    {
        string action = ActionText(source, itemName, inputQuantity);
        return source.Type != "fishing" && OptionOdds(source) is string odds
            ? $"{action} ({odds})"
            : action;
    }

    public static bool RepeatsAction(ItemSource source, string instruction)
    {
        string action = ActionText(source);
        return string.Equals(instruction, action, StringComparison.Ordinal)
            || (
                instruction.Length == action.Length + 1
                && instruction[instruction.Length - 1] == '.'
                && instruction.StartsWith(action, StringComparison.Ordinal)
            );
    }

    private static string ActionText(
        ItemSource source,
        string? itemName = null,
        double? inputQuantity = null
    ) =>
        source.Type switch
        {
            "drop" => source.IsChest ? $"Open {source.Name}" : $"Defeat {source.Name}",
            "world_drop" or "common_world_item" => source.Name ?? "World drops",
            "fishing_bonus" => $"Fishing: {source.Name}",
            "treasure_chest" => "Open a treasure map chest",
            "vendor" => $"Buy from {source.Name}",
            "dialog_give" => source.Keyword is { Length: > 0 }
                ? $"Say \"{source.Keyword}\" to {source.Name}"
                : $"Talk to {source.Name}",
            "fishing" => itemName == null ? "Fish" : $"Fish for {itemName}",
            "mining" => itemName == null ? "Mine" : $"Mine {itemName}",
            "pickup" => source.Name == null ? "Find in the world" : $"Find {source.Name}",
            "crafting" => $"Craft using {source.Name}",
            "quest_reward" => $"Quest reward: {source.Name}",
            "ingredient" => $"Ingredient: {source.Name}"
                + (
                    (inputQuantity ?? source.Quantity ?? source.NodeCount) is double qty && qty > 1
                        ? $" x{qty.ToString("0.##", CultureInfo.InvariantCulture)}"
                        : ""
                ),
            "item_use" => $"Use {source.Name}",
            _ => source.Name ?? source.Type,
        };

    /// <summary>What to do for the item, without its chance.</summary>
    public static string Name(ItemSource source) => ActionText(source);

    /// <summary>
    /// The whole action on one line, such as "Defeat A Young Wolf for Wolf Meat".
    /// </summary>
    public static string Goal(ItemSource source, string item) =>
        source.Type switch
        {
            "vendor" => $"Buy {item} from {source.Name}",
            "fishing" or "mining" => ActionText(source, item),
            "crafting" => $"Craft {item}",
            "pickup" => $"Find {item}",
            "quest_reward" => $"Finish {source.Name} for {item}",
            _ => $"{ActionText(source)} for {item}",
        };

    /// <summary>The action for an item that the line below names, so it names the item only where it must.</summary>
    public static string Obtain(ItemSource source, string item) =>
        source.Type is "drop" or "dialog_give" ? ActionText(source) : Goal(source, item);

    /// <summary>How to start a quest whose giver is not among its steps: a character or a zone.</summary>
    public static string Start(ItemSource source) =>
        source.Type != "pickup" ? ActionText(source)
        : source.SourceKey?.StartsWith("character:", StringComparison.Ordinal) == true
            ? $"Talk to {source.Name}"
        : $"Travel to {source.Zone ?? source.Name}";

    /// <summary>The chance or the price: what a player compares first between ways.</summary>
    public static string? Side(ItemSource source) =>
        source.Type == "fishing" ? null
        : source.Price is int price && price > 0
            ? $"{price.ToString("N0", CultureInfo.InvariantCulture)} gold"
        : source.Chance is double chance
        && chance >= 1
        && (source.ChanceMax ?? chance) == chance
        && source.Type != "treasure_chest"
            ? chance.ToString("0", CultureInfo.InvariantCulture) + "%"
        : OptionOdds(source);

    /// <summary>
    /// The zone, and how strong the enemy or how high the area is. A character
    /// that leaves the player alone is no enemy.
    /// </summary>
    public static string? Place(ItemSource source)
    {
        string? zone = source.Zone ?? source.Scene;
        if (RoomSlot(source) is string slot)
            zone = zone == null ? $"Room {slot}" : $"{zone}, room {slot}";
        if (
            ItemSourcePolicy.IsRandomSource(source)
            || source.IsChest
            || source.Level is not int level
        )
            return zone;
        string? text =
            source.Type == "drop" ? (source.IsPeaceful ? $"level {level}" : $"enemy level {level}")
            : source.Type is "fishing" or "mining" ? $"area level {level}"
            : null;
        return text == null ? zone
            : zone == null ? text
            : $"{zone}, {text}";
    }

    public static string? Location(ItemSource source)
    {
        string? zone = source.Zone ?? source.Scene;
        string? level = AreaLabel(source);
        string? location =
            zone == null ? level
            : level == null ? zone
            : $"{zone} · {level}";
        string? slot = RoomSlot(source);
        return slot == null ? location
            : location == null ? $"Room {slot}"
            : $"{location} · Room {slot}";
    }

    /// <summary>
    /// What the player should know before choosing the source: its price, the
    /// fuel for a recipe, what a kill costs and how rarely the enemy appears.
    /// </summary>
    public static string? Detail(ItemSource source)
    {
        string? text = null;
        if (source.Price is int price && price > 0)
            text = $"Costs {price.ToString("N0", CultureInfo.InvariantCulture)} gold.";
        if (source.Fuel is { Count: > 0 } fuel)
            text =
                (text == null ? "" : text + " ")
                + $"Needs fuel: {string.Join(" or ", fuel.ConvertAll(item => item.ItemName))}.";
        return Remarks(source) is not string remarks ? text
            : text == null ? remarks
            : text + " " + remarks;
    }

    public const string NotHostile = "Not hostile.";

    /// <summary>What a kill costs and how rarely the enemy appears.</summary>
    public static string? Remarks(ItemSource source)
    {
        string? text = null;
        if (source.IsPeaceful)
            Add(NotHostile);
        if (source.StandingLoss is { Count: > 0 } factions)
            Add($"Killing them lowers your standing with {Join(factions)}.");
        if (source.CanonicalSpawn?.SpawnChance is { } chance)
            Add($"Appears here {Percent(chance)} of the time.");
        return text;

        void Add(string sentence) => text = text == null ? sentence : text + " " + sentence;
    }

    private static string Join(List<string> factions)
    {
        var names = factions.ConvertAll(name =>
            name.StartsWith("The ", StringComparison.Ordinal) ? "the " + name.Substring(4) : name
        );
        int last = names.Count - 1;
        return last == 0
            ? names[0]
            : string.Join(", ", names.GetRange(0, last)) + " and " + names[last];
    }

    private static string? RoomSlot(ItemSource source)
    {
        if (source.CanonicalLocation == null)
            return null;
        string? slot = null;
        foreach (var condition in source.CanonicalLocation.Conditions)
        {
            if (condition.Predicate != "room_furnished")
                continue;
            if (slot != null && slot != condition.ReferenceSlot)
                return null;
            slot = condition.ReferenceSlot;
        }
        return slot;
    }

    public static string? AreaLabel(ItemSource source)
    {
        if (
            ItemSourcePolicy.IsRandomSource(source)
            || source.IsChest
            || source.Level is not int level
        )
            return null;
        return source.Type is "fishing" or "mining" ? $"Area Lv{level}"
            : source.Type is "drop" or "vendor" or "dialog_give" ? $"NPC Lv{level}"
            : $"Lv{level}";
    }

    public static string? OptionOdds(ItemSource source)
    {
        if (source.Type == "fishing")
        {
            if (source.TimeRestriction == "day")
                return $"Day only (6 AM to 10 PM) · {Percent(source.DayChance!.Value)} per catch";
            if (source.TimeRestriction == "night")
                return $"Night only (10 PM to 6 AM) · {Percent(source.NightChance!.Value)} per catch";
            return source.DayChance == source.NightChance
                ? $"{Percent(source.DayChance!.Value)} per catch"
                : $"Day {Percent(source.DayChance!.Value)} / night {Percent(source.NightChance!.Value)} per catch";
        }
        if (source.Chance is not double chance)
            return null;
        string odds =
            source.ChanceMax is double maximum && maximum != chance
                ? $"{Percent(chance)} to {Percent(maximum)}"
                : Percent(chance);
        if (source.Type != "treasure_chest")
            return odds;
        return $"{odds} · {DigLevels(source.Level, source.LevelMax)}";
    }

    /// <summary>A treasure map chest with the levels of all its places together.</summary>
    public static string TreasureOdds(SourceChoice choice)
    {
        int? low = null;
        int? high = 0;
        foreach (var place in choice.Members)
        {
            low = Math.Min(low ?? int.MaxValue, place.Level ?? 0);
            high =
                high == null || place.LevelMax == null
                    ? null
                    : Math.Max(high.Value, place.LevelMax.Value);
        }
        string chance = (choice.Primary.Chance ?? 0).ToString("0", CultureInfo.InvariantCulture);
        return $"{chance}% · {DigLevels(low, high)}";
    }

    private static string DigLevels(int? low, int? high) =>
        high == null ? $"Dig at level {low} or higher" : $"Dig at level {low} to {high}";

    private static string Percent(double chance) =>
        chance > 0 && chance < 0.01
            ? "<0.01%"
            : chance.ToString("0.##", CultureInfo.InvariantCulture) + "%";

    /// <summary>Phase changes select literal text without rebuilding source labels.</summary>
    public static string? Timing(ItemSource? source, int hour)
    {
        if (source?.Type != "fishing" || ItemSourcePolicy.FishingChance(source, hour) > 0)
            return null;
        return source.TimeRestriction == "day" ? "Wait for day."
            : source.TimeRestriction == "night" ? "Wait for night."
            : null;
    }

    public static string FishingStatus(ItemSource source, int hour) =>
        ItemSourcePolicy.FishingChance(source, hour) == 0
            ? source.TimeRestriction == "day"
                ? "Fishing: wait for day"
                : "Fishing: wait for night"
            : source.TimeRestriction == "day"
                ? "Fishing: day only"
                : source.TimeRestriction == "night"
                    ? "Fishing: night only"
                    : "Fishing";
}
