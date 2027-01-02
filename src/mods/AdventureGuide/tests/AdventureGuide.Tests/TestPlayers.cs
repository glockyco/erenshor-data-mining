using AdventureGuide.Data;

namespace AdventureGuide.Tests;

/// <summary>
/// Characters as the game produces them. Each one is caught in the middle of a
/// quest while <see cref="QuestWalk"/> plays the guide from the first quest on.
/// </summary>
internal static class TestPlayers
{
    private const int Tracked = 12;

    /// <summary>A new character, and then "count" others, each further on than the one before.</summary>
    public static List<TestPlayer> Build(GuideData data, int count, int seed)
    {
        var random = new Random(seed);
        var quests = data
            .All.Where(quest => quest is { HasSteps: true, CannotComplete: false })
            .OrderBy(quest => quest.LevelEstimate?.Recommended ?? 99)
            .ThenBy(quest => quest.DBName, StringComparer.Ordinal)
            .ToList();
        var players = new List<TestPlayer>
        {
            new(
                "new character",
                1,
                "Stowaway",
                [],
                [],
                [],
                [],
                [],
                false,
                [.. quests.Take(Tracked).Select(quest => quest.DBName)]
            ),
        };
        var rewards = QuestWalk.RewardItems(data);
        var walk = new QuestWalk(data, rewards);
        for (int i = 0; i < count; i++)
        {
            // One quest of each part of the guide is left unfinished for a player.
            int from = quests.Count * i / count;
            int to = quests.Count * (i + 1) / count;
            int stop = random.Next(from, to);
            for (int at = from; at < to; at++)
            {
                var quest = quests[at];
                if (at == stop && Catch(walk, quest, random) is { } caught)
                    players.Add(Save(caught, quest, quests, random));
                else
                    walk.Finish(quest);
            }
        }
        return players;
    }

    /// <summary>Play the quest and remember the character before one of the moves.</summary>
    private static GameSnapshot? Catch(QuestWalk walk, QuestEntry quest, Random random)
    {
        GameSnapshot? caught = null;
        int moves = 0;
        // Each move has the same chance to be the one, however many there are.
        walk.BeforeMove = () =>
        {
            if (random.Next(++moves) == 0)
                caught = Copy(walk);
        };
        walk.Finish(quest);
        walk.BeforeMove = () => { };
        return caught;
    }

    private static GameSnapshot Copy(QuestWalk walk)
    {
        var copy = new GameSnapshot
        {
            AccountClaimed = walk.Game.AccountClaimed,
            ReturnZone = walk.State.CurrentZone,
        };
        copy.Active.UnionWith(walk.Game.Active);
        copy.Completed.UnionWith(walk.Game.Completed);
        foreach (var (key, count) in walk.Game.Inventory)
            copy.Inventory[key] = count;
        foreach (var (key, count) in walk.Game.Equipped)
            copy.Equipped[key] = count;
        return copy;
    }

    private static TestPlayer Save(
        GameSnapshot game,
        QuestEntry quest,
        List<QuestEntry> quests,
        Random random
    )
    {
        var table = new Dictionary<string, string>();
        foreach (var slot in typeof(PlanningTableUI).GetFields())
            if (((ItemIcon)slot.GetValue(GameData.PlanningUI)!).MyItem is { } item)
                table[slot.Name] = item.name;
        // The quest in hand, the next ones and some of any kind.
        var open = quests.Where(other => !game.Completed.Contains(other.DBName)).ToList();
        var tracked = open.Take(Tracked / 2)
            .Concat(open.OrderBy(_ => random.Next()))
            .Prepend(quest)
            .Distinct()
            .Take(Tracked)
            .Select(other => other.DBName)
            .ToArray();
        return new TestPlayer(
            $"in the middle of {quest.DisplayName}",
            Math.Clamp(quest.LevelEstimate?.Recommended ?? 35, 1, 35),
            game.ReturnZone!,
            [.. game.Active],
            [.. game.Completed],
            game.Inventory.Where(item => item.Value > 0).ToDictionary(),
            game.Equipped.Where(item => item.Value > 0).ToDictionary(),
            table,
            game.AccountClaimed,
            tracked
        );
    }
}
