using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>What the guide keeps for each character, and that it never mixes them up.</summary>
[Collection("Game state")]
public sealed class CharacterSwitchTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly TestPlayer First = new(
        "First",
        20,
        "Azure",
        [],
        [],
        [],
        [],
        [],
        false,
        []
    );
    private static readonly TestPlayer Second = First with { Name = "Second" };

    [Fact]
    public void Each_character_gets_back_what_it_follows_and_tracks()
    {
        using var game = new TestGame(Guide, First);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        game.Enter(First.Scene);
        // The player logs out before the guide has had a quiet frame.
        guide.Tracker.Track("WoflMeat");
        guide.Follow("WoflMeat");
        game.LogOut();
        guide.Run(5);
        Assert.Null(guide.Nav.OriginQuest);

        game.LogIn(Second, slot: 1);
        guide.Run(5);
        Assert.Null(guide.Nav.OriginQuest);
        Assert.Empty(guide.Tracker.TrackedQuests);
        guide.Tracker.Track("ANGLERRING");
        guide.Follow("ANGLERRING");
        game.LogOut();

        game.LogIn(First, slot: 0);
        Assert.Equal("WoflMeat", guide.Nav.OriginQuest?.DBName);
        Assert.Equal(["WoflMeat"], guide.Tracker.TrackedQuests);
        guide.Run(5);
        game.LogOut();
        game.LogIn(Second, slot: 1);
        Assert.Equal("ANGLERRING", guide.Nav.OriginQuest?.DBName);
        Assert.Equal(["ANGLERRING"], guide.Tracker.TrackedQuests);
    }

    [Fact]
    public void A_click_is_saved_in_a_frame_without_a_search()
    {
        using var game = new TestGame(Guide, First);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        game.Enter(First.Scene);
        guide.Run(5);
        int writes = guide.Writes;
        guide.Tracker.Track("WoflMeat");
        guide.Follow("WoflMeat");
        Assert.Equal(writes, guide.Writes);

        for (int frame = 0; frame < 5; frame++)
        {
            int searches = guide.Nav.Resolver.Searches;
            int before = guide.Writes;
            guide.Run(1);
            Assert.True(guide.Writes == before || guide.Nav.Resolver.Searches == searches);
        }
        // The quest, its step and the step's target, and the tracked quests.
        Assert.Equal(writes + 4, guide.Writes);
        guide.Run(60);
        Assert.Equal(writes + 4, guide.Writes);
    }

    [Fact]
    public void A_character_that_is_further_on_shows_no_finished_step()
    {
        var quest = Guide.GetByDBName("LUNCHBAG")!;
        using var game = new TestGame(Guide, First);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        int advances = 0;
        guide.Tracker.StepAdvanced += _ => advances++;
        var further = Second with
        {
            Bags = quest.RequiredItems!.ToDictionary(
                item => item.ItemStableKey,
                item => item.Quantity
            ),
        };
        foreach (var (player, slot) in new[] { (further, 1), (First, 0), (further, 1) })
        {
            game.LogIn(player, slot);
            guide.Tracker.Track(quest.DBName);
            guide.Run(5);
            Assert.Equal(
                player == further,
                StepProgress.GetCurrentStepIndex(quest, guide.State, Guide) > 0
            );
            game.LogOut();
        }
        Assert.Equal(0, advances);
    }

    [Fact]
    public void The_rows_of_a_character_never_show_the_plans_of_another()
    {
        // The claim of the Reliquary opens other ways for some of them.
        string[] tracked =
        [
            .. Guide.All.Where(quest => quest.HasSteps).Select(quest => quest.DBName),
        ];
        using var game = new TestGame(Guide, First);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        foreach (var (player, slot) in new[] { (First, 0), (Second with { Claimed = true }, 1) })
        {
            game.LogIn(player, slot);
            foreach (string name in tracked)
                guide.Tracker.Track(name);
            guide.Run(1);
            using var fresh = guide.Fresh();
            foreach (string name in tracked)
                Assert.Equal(Line(fresh, name), Line(guide, name));
            game.LogOut();
        }
    }

    private static string Line(TestGuide guide, string name) =>
        guide.Rows.RowOf(Guide.GetByDBName(name)!, name).StepLine;

    [Fact]
    public void A_hand_in_that_fails_halfway_still_ends_the_navigation()
    {
        var quest = Guide.All.First(quest =>
            quest is { HasSteps: true, Flags: not { Repeatable: true } }
        );
        using var walk = new GuideWalk(
            Guide,
            First with
            {
                Active = [quest.DBName],
                Tracked = [quest.DBName],
            },
            1,
            []
        );
        Assert.Same(quest, walk.Guide.Nav.OriginQuest);
        // GameData.FinishQuest writes the lists first. When it throws after that, the
        // patch never hears of it.
        walk.Game.FinishByScript(quest.DBName);
        walk.Guide.Frame();
        Assert.Null(walk.Guide.Nav.OriginQuest);
        Assert.Equal("Completed", walk.Guide.Rows.RowOf(quest, quest.DBName).StepLine);
    }
}
