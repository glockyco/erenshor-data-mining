using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>
/// The tracker searches one way at a time, so a row shows its last answer until
/// its turn. That turn has to come, whatever else happens in the game.
/// </summary>
[Collection("Game state")]
public sealed class TrackerTurnsTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);

    /// <summary>A row every 0.1 s at 60 frames a second, and half as much again.</summary>
    private const int MostFramesPerRow = 9;

    [Fact]
    public void Every_row_has_its_turn_after_a_change() => ClaimWhile((_, _) => { });

    // Farming brings an item every second or faster.
    [Fact]
    public void Every_row_has_its_turn_while_the_player_loots_what_no_quest_needs() =>
        ClaimWhileLooting("item:cloth scrap", isNeeded: false);

    // Each of them makes all plans old again, before the last row has had its turn.
    [Fact]
    public void Every_row_has_its_turn_while_the_player_loots_what_a_quest_needs() =>
        ClaimWhileLooting("item:gen - luminstone", isNeeded: true);

    private static void ClaimWhileLooting(string item, bool isNeeded) =>
        ClaimWhile(
            (game, frame) =>
            {
                Assert.Equal(isNeeded, game.Mentioned.Contains(item));
                if (frame % 45 == 0)
                    game.Loot(item);
            }
        );

    // The arrow searches first after each change, so the rows find each of those frames busy.
    [Fact]
    public void Every_row_has_its_turn_while_something_changes_all_the_time() =>
        ClaimWhile(
            (game, frame) =>
            {
                if (frame % 3 == 0)
                    game.Loot("item:gen - luminstone");
            },
            followed: "BearMeat"
        );

    /// <summary>
    /// Claim the Reliquary, which opens other ways for all of the tracked quests.
    /// Every row has to know it in time, while "play" changes the game.
    /// </summary>
    private static void ClaimWhile(Action<TestGame, int> play, string? followed = null)
    {
        var player = new TestPlayer("player", 30, "Azure", [], [], [], [], [], false, []);
        using var game = new TestGame(Guide, player);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        game.Enter(player.Scene);
        string[] tracked = [.. ChangedByTheClaim(guide).Take(12)];
        Assert.Equal(12, tracked.Length);
        foreach (string name in tracked)
            guide.Tracker.Track(name);
        if (followed != null)
            guide.Follow(followed);
        guide.Run(300);

        GameData.AccountClaimedReliquary = true;
        for (int frame = 1; frame <= tracked.Length * MostFramesPerRow; frame++)
        {
            play(game, frame);
            guide.Run(1);
        }

        var kept = tracked.Select(name => Row(guide, name)).ToList();
        using var fresh = guide.Fresh();
        var behind = Enumerable
            .Range(0, tracked.Length)
            .Where(at => Row(fresh, tracked[at]) != kept[at])
            .ToList();
        Assert.True(behind.Count == 0, $"Rows {string.Join(", ", behind)} are behind");
    }

    private static string Row(TestGuide guide, string name)
    {
        var row = guide.Rows.RowOf(Guide.GetByDBName(name)!, name);
        return row.StepLine + row.Purpose?.Text + row.Task;
    }

    private static List<string> ChangedByTheClaim(TestGuide guide)
    {
        var before = Lines(guide);
        GameData.AccountClaimedReliquary = true;
        guide.Run(1);
        var after = Lines(guide);
        GameData.AccountClaimedReliquary = false;
        guide.Run(1);
        return
        [
            .. before.Keys.Where(name => after.ContainsKey(name) && before[name] != after[name]),
        ];
    }

    private static Dictionary<string, string?> Lines(TestGuide guide)
    {
        var lines = new Dictionary<string, string?>();
        foreach (var quest in Guide.All)
            if (StepProgress.GetCurrentStep(quest, guide.State, Guide) is { } step)
                lines[quest.DBName] = guide.Nav.Planner.Plan(quest, step).Requirements.DisplayText;
        return lines;
    }
}
