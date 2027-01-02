using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

/// <summary>
/// How much the guide may work, in numbers that are the same on every computer.
/// A search or a page may need about twice of what today's guide data asks for, so that
/// a data update doesn't fail here. A mistake in the rules costs many times more, such
/// as ten times the ways when a search looks at each place of an item again.
/// </summary>
[Collection("Game state")]
public sealed class SearchBudgetTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly List<TestPlayer> Players = TestPlayers.Build(Guide, 7, 1);

    /// <summary>One for each tracked quest, and one for an arrow whose way the tracker can't share.</summary>
    private const int SearchesPerChange = 13;

    /// <summary>One as the creature dies, and one when its place begins to wait.</summary>
    private const int MarkersPerDeath = 2;

    private const int SearchesPerFrame = 1;
    private const int WaysPerSearch = 3_000;
    private const long BytesPerSearch = 2_000_000;
    private const long BytesPerPage = 500_000;

    /// <summary>In all frames together. Four times a second the arrow looks for the nearest place.</summary>
    private const long BytesWithoutAChange = 250_000;

    /// <summary>Just under the two seconds after which the tracker looks at everything again.</summary>
    private const int Frames = 119;

    [Theory]
    [InlineData(GameChange.OtherItem, 0, 0)]
    [InlineData(GameChange.SortedBag, 0, 0)]
    [InlineData(GameChange.NeededItem, SearchesPerChange, 1)]
    [InlineData(GameChange.Level, SearchesPerChange, 1)]
    [InlineData(GameChange.Death, 0, MarkersPerDeath)]
    internal void A_change_starts_few_searches(GameChange change, int most, int mostMarkers)
    {
        foreach (var player in Players)
        {
            using var walk = Settled(player);
            var resolver = walk.Guide.Nav.Resolver;
            int before = resolver.Searches;
            int markers = walk.Guide.Markers.Rebuilds;
            switch (change)
            {
                case GameChange.OtherItem:
                    walk.Game.Loot("item:cloth scrap");
                    break;
                case GameChange.SortedBag:
                    walk.Game.SortBag();
                    break;
                case GameChange.NeededItem:
                    walk.Game.Loot(walk.Game.Mentioned[0]);
                    break;
                case GameChange.Level:
                    GameData.PlayerStats!.Level++;
                    break;
                case GameChange.Death:
                    walk.Game.Kill(NPCTable.LiveNPCs[^1]);
                    break;
            }
            for (int frame = 0; frame < Frames; frame++)
            {
                int soFar = resolver.Searches;
                walk.Guide.Run(1);
                Assert.InRange(resolver.Searches - soFar, 0, SearchesPerFrame);
            }
            Assert.InRange(resolver.Searches - before, 0, most);
            Assert.InRange(walk.Guide.Markers.Rebuilds - markers, 0, mostMarkers);
        }
    }

    [Fact]
    public void Without_a_change_nothing_is_searched_and_most_frames_need_no_memory()
    {
        foreach (var player in Players)
        {
            using var walk = Settled(player);
            int searches = walk.Guide.Nav.Resolver.Searches;
            var bytes = new long[Frames];
            for (int frame = 0; frame < Frames; frame++)
            {
                walk.Game.Wait(1f / 60f);
                bytes[frame] = Allocated(walk.Guide.Frame);
            }

            Assert.Equal(searches, walk.Guide.Nav.Resolver.Searches);
            Assert.InRange(bytes.Sum(), 0, BytesWithoutAChange);
            Assert.InRange(bytes.Count(count => count > 0), 0, Frames / 10);
        }
    }

    // Each quest as its own start and as a quest in the journal, from zones in
    // different parts of the world.
    [Theory]
    [InlineData("Azure", false)]
    [InlineData("Azure", true)]
    [InlineData("Reliquary", true)]
    [InlineData("ShiveringStep", true)]
    public void A_single_search_stays_small(string scene, bool active)
    {
        string[] quests = active ? [.. Guide.All.Select(quest => quest.DBName)] : [];
        var player = new TestPlayer("player", 20, scene, quests, [], [], [], [], false, []);
        using var walk = new GuideWalk(Guide, player, 1, []);
        var nav = walk.Guide.Nav;
        foreach (var quest in Guide.All)
        {
            if (StepProgress.GetCurrentStep(quest, walk.Guide.State, Guide) is not { } step)
                continue;
            void Search() => nav.Planner.Resolve(quest, step, scene, null, null, out _, out _);

            Search();
            int ways = nav.Resolver.WaysLookedAt;
            long bytes = Allocated(Search);
            ways = nav.Resolver.WaysLookedAt - ways;
            Assert.True(ways <= WaysPerSearch, $"{quest.DBName} looks at {ways} ways");
            Assert.True(bytes <= BytesPerSearch, $"{quest.DBName} needs {bytes} bytes");
        }
    }

    [Fact]
    public void A_page_stays_small()
    {
        foreach (var player in Players)
        {
            using var walk = new GuideWalk(Guide, player, 1, []);
            foreach (var quest in Guide.All)
            {
                void Show() =>
                    new QuestPage(Guide, walk.Guide.State, walk.Guide.Nav).Show(quest.DBName);

                Show();
                long bytes = Allocated(Show);
                Assert.True(bytes <= BytesPerPage, $"{quest.DBName} needs {bytes} bytes");
            }
        }
    }

    private static long Allocated(Action action)
    {
        long before = GC.GetAllocatedBytesForCurrentThread();
        action();
        return GC.GetAllocatedBytesForCurrentThread() - before;
    }

    private static GuideWalk Settled(TestPlayer player)
    {
        var page = Guide.GetByDBName(player.Tracked[1])!;
        var walk = new GuideWalk(Guide, player, 1, [page]);
        walk.Guide.Run(2 * Frames);
        return walk;
    }
}
