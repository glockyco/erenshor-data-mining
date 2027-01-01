using AdventureGuide.State;

namespace AdventureGuide.Data;

/// <summary>Sources without fixed locations never enter static spawn resolution.</summary>
internal static class ItemSourcePolicy
{
    public static List<ItemSource>? SourcesFor(QuestEntry quest, QuestStep step)
    {
        if (step.Sources != null)
            return step.Sources;
        if (quest.RequiredItems != null)
            foreach (var item in quest.RequiredItems)
                if (
                    (step.RequirementVariant == null || item.VariantKey == step.RequirementVariant)
                    && item.OutputQuality == step.OutputQuality
                    && (
                        step.TargetKey != null
                            ? item.ItemStableKey == step.TargetKey
                            : string.Equals(
                                item.ItemName,
                                step.TargetName,
                                StringComparison.OrdinalIgnoreCase
                            )
                    )
                )
                    return item.Sources;
        return null;
    }

    public static bool IsRandomSource(ItemSource source) =>
        source.Type is "world_drop" or "common_world_item" or "fishing_bonus" or "treasure_chest";

    public static bool IsStaticCandidate(ItemSource source) =>
        !IsRandomSource(source)
        && source.Type != "item_use"
        && source.Type != "quest_reward"
        && source.Type != "ingredient";

    // Water.Update uses a different window from night-only NPC spawns.
    public static bool IsFishingDay(int hour) => hour > 5 && hour < 22;

    public static double? FishingChance(ItemSource source, int hour) =>
        IsFishingDay(hour) ? source.DayChance : source.NightChance;

    /// <summary>Whether the source gives nothing at this hour but will later in the day.</summary>
    public static bool WaitsForHour(ItemSource source, int hour) =>
        source.Type == "fishing" && source.TimeRestriction != null
            ? FishingChance(source, hour) is not > 0
            : false;

    /// <summary>
    /// Order of two ways to an item. Characters who leave the player alone or
    /// whose death costs standing come last. The others follow the
    /// progression build's rank, and a way without a rank follows them.
    /// </summary>
    public static int CompareWays(ItemSource left, ItemSource right)
    {
        if (left.Friendly != right.Friendly)
            return left.Friendly ? 1 : -1;
        if (left.Rank == null || right.Rank == null)
            return (left.Rank == null).CompareTo(right.Rank == null);
        int tier = left.Rank.Tier.CompareTo(right.Rank.Tier);
        return tier != 0 ? tier : left.Rank.Depth.CompareTo(right.Rank.Depth);
    }

    /// <summary>
    /// Whether the source is a friendly character although the item has another
    /// way with a place, even one that still needs something.
    /// </summary>
    internal static bool IsNeedlessKill(
        ItemSource source,
        List<ItemSource> ways,
        GateConditions gates
    )
    {
        if (!source.Friendly)
            return false;
        foreach (var way in ways)
            if (
                !way.Friendly
                && !IsRandomSource(way)
                && !IsGamble(way)
                && gates.CanBecomeAvailable(way.Condition)
            )
                return true;
        return false;
    }

    /// <summary>
    /// Whether the source gives the item less than one time in four. Such a way
    /// never competes with a quest that pays the item, because it can take the
    /// player hours or a fortune.
    /// </summary>
    public static bool IsUnlikely(ItemSource source) =>
        source.Type == "fishing"
            ? Math.Max(source.DayChance ?? 0, source.NightChance ?? 0) < 25
            : (source.ChanceMax ?? source.Chance) is < 25;

    private const int ReachMargin = 5;

    /// <summary>
    /// The highest level among the ways that the player can take on now: a few
    /// levels above their own, or above the easiest way if that is higher, since
    /// the player has to grow for that one anyway. Nothing is too strong for a
    /// player who can't grow any further.
    /// </summary>
    public static int Reach(List<ItemSource> ways, IGateFacts facts)
    {
        int playerLevel = facts.PlayerLevel;
        if (playerLevel <= 0 || playerLevel >= facts.MaxLevel)
            return int.MaxValue;
        bool chests = HasLikelyTreasure(ways);
        int? easiest = null;
        foreach (var way in ways)
            if (way.Level is int level && (!IsRandomSource(way) || LeadsAtRandom(way, chests)))
                easiest = Math.Min(easiest ?? level, level);
        return Math.Max(playerLevel, easiest ?? 0) + ReachMargin;
    }

    /// <summary>Whether an unlikely treasure map chest counts, because those of other levels are likely.</summary>
    private static bool HasLikelyTreasure(List<ItemSource> ways) =>
        ways.Exists(way => way.Type == "treasure_chest" && !IsUnlikely(way));

    private static bool LeadsAtRandom(ItemSource source, bool chests) =>
        source.Type == "treasure_chest" ? chests : !IsUnlikely(source);

    /// <summary>Whether the player can dig up this chest at their level. Anything else fits.</summary>
    public static bool FitsLevel(ItemSource source, int playerLevel) =>
        source.Type != "treasure_chest"
        || playerLevel <= 0
        || (source.Level ?? 0) <= playerLevel && playerLevel <= (source.LevelMax ?? int.MaxValue);

    /// <summary>
    /// The ways in the order in which the player should read them: first what
    /// they can take on now, then random ways worth trying, then what is far
    /// above their level, and last what rarely gives the item. Each group keeps
    /// the guide's order. Chests that the player has outgrown never come back,
    /// so they are left out.
    /// </summary>
    public static IReadOnlyList<SourceChoice> InReadingOrder(
        IReadOnlyList<SourceChoice> choices,
        List<ItemSource> ways,
        IGateFacts facts
    )
    {
        int playerLevel = facts.PlayerLevel;
        if (choices.Count < 2 || playerLevel <= 0 || choices[0].Primary.Type == "ingredient")
            return choices;
        int reach = Reach(ways, facts);
        bool chests = HasLikelyTreasure(ways);
        var groups = new List<SourceChoice>[4];
        foreach (var choice in choices)
        {
            var way = choice.Primary;
            bool fits = false;
            bool outgrown = true;
            foreach (var member in choice.Members)
            {
                fits |= FitsLevel(member, playerLevel);
                outgrown &= member.Type == "treasure_chest" && member.LevelMax < playerLevel;
            }
            if (outgrown)
                continue;
            int group =
                !IsRandomSource(way) ? (way.Level <= reach ? 0 : 2)
                : !LeadsAtRandom(way, chests) ? 3
                : way.Level > reach || !fits ? 2
                : 1;
            (groups[group] ??= new()).Add(choice);
        }
        var ordered = new List<SourceChoice>(choices.Count);
        foreach (var group in groups)
            if (group != null)
                ordered.AddRange(group);
        return ordered;
    }

    /// <summary>
    /// Whether the way is to buy something that only sometimes holds the item.
    /// The list shows it with its price and chance, but the guide never leads
    /// there by itself: until the item turns up, the player pays the price many
    /// times over.
    /// </summary>
    public static bool IsGamble(ItemSource source) =>
        source.Type == "item_use"
        && (source.ChanceMax ?? source.Chance) is < 100
        && IsBought(source.Children);

    private static bool IsBought(List<ItemSource>? ways) =>
        ways?.Exists(way => way.Type == "vendor" || IsBought(way.Children)) == true;

    /// <summary>
    /// The quest reward that is the first way to the item, or null when the
    /// player can get it more directly. Only likely ways with a known place compete.
    /// </summary>
    public static ItemSource? FirstRewardWay(
        List<ItemSource>? sources,
        QuestStateTracker state,
        GuideData data
    )
    {
        if (sources == null)
            return null;
        ItemSource? reward = null;
        foreach (var source in sources)
            if (
                source.Type == "quest_reward"
                && source.QuestKey != null
                && (reward == null || CompareWays(source, reward) < 0)
                && data.GetByStableKey(source.QuestKey) is { HasSteps: true } quest
                && !state.IsFinished(quest)
            )
                reward = source;
        return reward != null && LeadsAsReward(reward, sources, state.Gates.IsSourceAvailable)
            ? reward
            : null;
    }

    /// <summary>Whether no likely way to the item with a known place ranks before the reward.</summary>
    internal static bool LeadsAsReward(
        ItemSource reward,
        List<ItemSource> sources,
        Func<ItemSource, bool> isAvailable
    )
    {
        foreach (var source in sources)
            if (
                source.Type != "quest_reward"
                && !IsRandomSource(source)
                && !IsUnlikely(source)
                && CompareWays(source, reward) <= 0
                && isAvailable(source)
            )
                return false;
        return true;
    }

    public static bool NeedsUsedItem(
        ItemSource source,
        Func<string, int>? countItem,
        List<ItemSource>? siblings = null
    )
    {
        if (countItem == null)
            return true;
        if (source.Type == "ingredient" && source.ItemStableKey != null)
            return countItem(source.ItemStableKey) < RequiredInputQuantity(source, siblings);
        return source.Type != "item_use"
            || source.SourceKey == null
            || countItem(source.SourceKey) == 0;
    }

    public static double RequiredInputQuantity(ItemSource source, List<ItemSource>? siblings)
    {
        if (siblings == null)
            return source.Quantity ?? 1;
        double required = 0;
        foreach (var input in siblings)
        {
            if (input.Type == "ingredient" && input.ItemStableKey == source.ItemStableKey)
                required += input.Quantity ?? 1;
            if (ReferenceEquals(input, source))
                break;
        }
        return required;
    }

    public static IReadOnlyList<SourceChoice> PresentationSources(List<ItemSource> sources)
    {
        var choices = SourceChoice.ForSources(sources);
        bool hasInputs = false;
        foreach (var source in sources)
            if (source.Type == "ingredient" && source.CanonicalUse?.Kind == "crafting_material")
            {
                hasInputs = true;
                break;
            }
        if (!hasInputs)
            return choices;
        var rows = new List<SourceChoice>(choices.Count);
        foreach (var choice in choices)
        {
            int matching = -1;
            for (int i = 0; i < rows.Count; i++)
                if (SameMaterialInput(rows[i].Primary, choice.Primary))
                {
                    matching = i;
                    break;
                }
            // The last slot carries the cumulative threshold. Keep the original
            // choices and native use records intact for requirement resolution.
            if (matching >= 0)
                rows[matching] = choice;
            else
                rows.Add(choice);
        }
        return rows;
    }

    private static bool SameMaterialInput(ItemSource a, ItemSource b)
    {
        var x = a.CanonicalUse;
        var y = b.CanonicalUse;
        if (
            a.Type != "ingredient"
            || b.Type != "ingredient"
            || a.ItemStableKey == null
            || a.ItemStableKey != b.ItemStableKey
            || a.OutputQuality != b.OutputQuality
            || a.Condition != b.Condition
            || x == null
            || y == null
            || x.Kind != "crafting_material"
            || y.Kind != x.Kind
            || x.TargetStableKey == null
            || x.TargetStableKey != y.TargetStableKey
            || x.VariantKey != y.VariantKey
            || x.Conditions.Count != 0
            || y.Conditions.Count != 0
            || x.PlaceSetKey != null
            || y.PlaceSetKey != null
        )
            return false;
        return SameInputSources(a.Children, b.Children);
    }

    private static bool SameInputSources(List<ItemSource>? a, List<ItemSource>? b)
    {
        if (ReferenceEquals(a, b))
            return true;
        if ((a?.Count ?? 0) != (b?.Count ?? 0))
            return false;
        if (a == null || b == null)
            return true;
        for (int i = 0; i < a.Count; i++)
        {
            var left = a[i];
            var right = b[i];
            if (
                left.MakeSourceId() != right.MakeSourceId()
                || left.Condition != right.Condition
                || left.Quantity != right.Quantity
                || left.OutputQuality != right.OutputQuality
                || !SameInputSources(left.Children, right.Children)
            )
                return false;
        }
        return true;
    }

    public static bool HasPendingChildren(ItemSource source, Func<string, int>? countItem)
    {
        if (source.Children == null)
            return false;
        foreach (var child in source.Children)
            if (NeedsUsedItem(child, countItem, source.Children))
                return true;
        return false;
    }

    public static string? SceneOf(ItemSource source) =>
        source.AcquisitionKey != null ? source.CanonicalLocation?.Scene : source.Scene;

    public static void AddUsedItems(
        List<ItemSource>? sources,
        Func<string, int> countItem,
        HashSet<string> output
    )
    {
        if (sources == null)
            return;
        foreach (var source in sources)
        {
            if (!NeedsUsedItem(source, countItem, sources))
                continue;
            if (source.Type == "item_use" && source.Name != null)
                output.Add(source.Name);
            AddUsedItems(source.Children, countItem, output);
        }
    }
}
