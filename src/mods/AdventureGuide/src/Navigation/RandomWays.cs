using System.Globalization;
using AdventureGuide.Data;

namespace AdventureGuide.Navigation;

/// <summary>
/// Names the ways to an item that have no place, such as a drop from any enemy.
/// No arrow can lead there, so the text says where the item turns up.
/// </summary>
internal static class RandomWays
{
    /// <summary>The available random ways in the order of their chance, or null without one.</summary>
    internal static string? Describe(
        List<ItemSource>? sources,
        string item,
        Func<ItemSource, bool> isAvailable
    )
    {
        if (sources == null)
            return null;
        // One entry for each kind and level, because a chest has many dig sites.
        var ways = new List<(string Name, double Low, double High)>();
        foreach (var source in sources)
        {
            if (!ItemSourcePolicy.IsRandomSource(source) || !isAvailable(source))
                continue;
            string name = Name(source);
            double low = source.Chance ?? 0;
            double high = source.ChanceMax ?? low;
            int known = ways.FindIndex(way => way.Name == name);
            if (known < 0)
                ways.Add((name, low, high));
            else
                ways[known] = (
                    name,
                    Math.Min(ways[known].Low, low),
                    Math.Max(ways[known].High, high)
                );
        }
        if (ways.Count == 0)
            return null;
        ways.Sort((a, b) => b.High.CompareTo(a.High));
        string text = string.Join(" or ", ways.ConvertAll(Odds));
        return $"You can get {item} from {text}.";
    }

    private static string Name(ItemSource source) =>
        source.Type switch
        {
            "treasure_chest" => "treasure map chests",
            "fishing_bonus" => "fishing",
            "common_world_item" => "any enemy with common drops",
            _ => "any enemy" + Levels(source),
        };

    private static string Levels(ItemSource source) =>
        source.Level is not { } level ? ""
        : source.LevelMax is { } maximum ? $" from level {level} to {maximum}"
        : $" from level {level}";

    private static string Odds((string Name, double Low, double High) way) =>
        way.High <= 0 ? way.Name
        : Percent(way.Low) == Percent(way.High) ? $"{way.Name} ({Percent(way.High)})"
        : $"{way.Name} ({Percent(way.Low)} to {Percent(way.High)})";

    /// <summary>
    /// A point that stays within a line. ImGui may start a new line after a
    /// full stop, even inside "0.1%". The font draws both alike.
    /// </summary>
    internal const char DecimalPoint = '\u2024';

    private static string Percent(double chance) =>
        chance
            .ToString(chance < 1 ? "0.##" : "0", CultureInfo.InvariantCulture)
            .Replace('.', DecimalPoint) + "%";
}
