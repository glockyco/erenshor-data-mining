using AdventureGuide.Config;
using AdventureGuide.Data;

namespace AdventureGuide.Tests;

/// <summary>
/// What the running guide shows must be what a guide shows that has nothing to
/// remember. A change to what is kept between two frames has to pass this first.
/// </summary>
[Collection("Game state")]
public sealed class GuideWalkTests
{
    private const int ChangesPerWalk = 40;

    /// <summary>Set it to a number of seeds for a longer run after a change to what is kept.</summary>
    private const string LongRun = "ADVENTURE_GUIDE_WALKS";

    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly List<TestPlayer> Players = TestPlayers.Build(Guide, 7, 1);

    [Fact]
    public void Whatever_changes_the_guide_shows_what_a_new_one_would()
    {
        int seeds = int.TryParse(Environment.GetEnvironmentVariable(LongRun), out int set)
            ? set
            : 1;
        var old = new List<string>();
        for (int seed = 1; seed <= seeds; seed++)
            foreach (var player in seed == 1 ? Players : TestPlayers.Build(Guide, 7, seed))
            {
                using var walk = new GuideWalk(Guide, player, seed, PagesOf(player));
                // A mistake can stay, so one of them is enough for a walk.
                int before = old.Count;
                for (int i = 0; i < ChangesPerWalk && old.Count == before; i++)
                    old.AddRange(
                        walk.Next().Select(answer => $"Seed {seed}, {player.Name}: {answer}")
                    );
            }

        Assert.True(old.Count == 0, $"{old.Count} old answers\n{string.Join('\n', old.Take(10))}");
    }

    // Any of these could be forgotten when less is recalculated. So the walk has
    // to see it wherever the change can show.
    [Theory]
    [InlineData(GameChange.NeededItem, "plan", "row", "needed loot", "markers")]
    [InlineData(GameChange.LostItem, "plan", "row", "page", "needed loot", "markers")]
    [InlineData(GameChange.WornItem, "plan", "row")]
    [InlineData(GameChange.Charm, "plan", "row")]
    [InlineData(GameChange.QuestAccepted, "plan", "row", "needed loot", "markers", "quest list")]
    [InlineData(GameChange.QuestFinished, "plan", "row", "needed loot", "markers", "quest list")]
    [InlineData(GameChange.QuestByScript, "plan", "row", "needed loot", "markers", "quest list")]
    [InlineData(GameChange.Key, "plan", "row")]
    [InlineData(GameChange.Level, "page")]
    [InlineData(GameChange.Class, "place", "row", "arrow")]
    [InlineData(GameChange.ReliquaryClaimed, "plan", "row", "page")]
    [InlineData(GameChange.Standing, "row", "page")]
    [InlineData(GameChange.Furnishing, "plan", "row", "arrow")]
    [InlineData(GameChange.WayBack, "plan", "row")]
    [InlineData(GameChange.Hour, "place", "row", "page")]
    [InlineData(GameChange.Zone, "plan", "row", "page", "arrow", "needed loot", "markers")]
    [InlineData(GameChange.Scripted, "plan", "row", "needed loot", "markers")]
    [InlineData(GameChange.TreasureHunt, "arrow")]
    [InlineData(GameChange.Death, "needed loot", "markers", "arrow")]
    [InlineData(GameChange.Respawn, "markers")]
    [InlineData(GameChange.LootedChest, "needed loot", "markers")]
    [InlineData(GameChange.MinedNode, "markers")]
    [InlineData(GameChange.Steps, "row", "arrow")]
    [InlineData(GameChange.Tracked, "row", "needed loot", "markers")]
    [InlineData(GameChange.Arrow, "arrow", "row", "needed loot", "markers")]
    internal void The_walk_sees_a_change_that_the_guide_misses(
        GameChange change,
        params string[] shownIn
    )
    {
        var missing = shownIn.ToHashSet();
        for (int round = 1; round <= 5 && missing.Count > 0; round++)
            foreach (var player in Players)
            {
                using var walk = new GuideWalk(Guide, At(player, change), round, PagesOf(player));
                for (int i = 0; i < 6 && missing.Count > 0; i++)
                    foreach (var answer in walk.NextUnheard(change))
                        missing.RemoveWhere(name =>
                            answer.Answer.StartsWith(name, StringComparison.Ordinal)
                        );
            }

        Assert.Empty(missing);
    }

    [Theory]
    [InlineData(GameChange.OtherItem)]
    [InlineData(GameChange.OpenedBag)]
    internal void Nothing_that_the_guide_shows_rests_on_this(GameChange change)
    {
        foreach (var player in Players)
        {
            using var walk = new GuideWalk(Guide, player, 1, PagesOf(player));
            for (int i = 0; i < 6; i++)
                Assert.Empty(walk.NextUnheard(change));
        }
    }

    [Fact]
    public void A_plan_from_before_the_new_routes_is_made_again()
    {
        int old = 0;
        foreach (bool forgotten in new[] { false, true })
        foreach (var player in Players)
        {
            var pages = player.Tracked.Select(name => Guide.GetByDBName(name)!);
            using var walk = new GuideWalk(Guide, player, 1, pages);
            for (int i = 0; i < 8; i++)
            {
                var answers = walk.NextBeforeRoutes(forgotten);
                if (forgotten)
                    old += answers.Count;
                else
                    Assert.Empty(answers);
            }
        }

        Assert.True(old > 0, "The walk doesn't see a plan on old routes.");
    }

    /// <summary>Some changes show only in one situation, which the players rarely meet.</summary>
    private static TestPlayer At(TestPlayer player, GameChange change) =>
        change switch
        {
            // The planning table opens the ways out of the claimed Reliquary.
            GameChange.Furnishing => player with
            {
                Scene = "Reliquary",
                Completed = [.. player.Completed, "CLAIMRELIQUARY"],
                Claimed = true,
            },
            // Another living creature of the same kind takes the place of a dead one.
            GameChange.Death => player with
            {
                Scene = "Ripper",
                Tracked = ["RipperBadges", .. player.Tracked],
            },
            _ => player,
        };

    private static List<QuestEntry> PagesOf(TestPlayer player) =>
        [.. player.Tracked.Take(3).Select(name => Guide.GetByDBName(name)!)];
}
