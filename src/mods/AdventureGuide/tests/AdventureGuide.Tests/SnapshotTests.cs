using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>What the guide notices when it looks at the game once in each tick.</summary>
[Collection("Game state")]
public sealed class SnapshotTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private static readonly TestPlayer Player = new(
        "player",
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

    [Fact]
    public void Only_items_that_somebody_asked_for_count_as_a_change()
    {
        using var game = new TestGame(Guide, Player);
        var state = new QuestStateTracker(Guide);
        int version = state.Version;
        game.Loot("item:bread", 2);
        state.Update();
        Assert.Equal(version, state.Version);

        // The first question already gets the right number, and from then on it counts.
        Assert.Equal(2, state.CountItem("item:bread"));
        game.Loot("item:bread");
        state.Update();
        Assert.Equal(version + 1, state.Version);
        Assert.Equal(3, state.CountItem("item:bread"));

        game.SortBag();
        game.Loot("item:water");
        state.Update();
        Assert.Equal(version + 1, state.Version);

        Assert.False(state.IsWorn("item:ring"));
        game.Charm("item:ring");
        state.Update();
        Assert.Equal(version + 2, state.Version);
        Assert.True(state.IsWorn("item:ring"));
        Assert.Equal(0, state.CountItem("item:ring"));
    }

    [Fact]
    public void Looking_at_a_full_bag_needs_no_memory()
    {
        string[] quests = [.. Guide.All.Select(quest => quest.DBName)];
        using var game = new TestGame(Guide, Player with { Active = quests, Completed = quests });
        var state = new QuestStateTracker(Guide);
        foreach (string item in game.Mentioned.Take(80))
            game.Loot(item);
        state.Update();
        foreach (string item in game.Mentioned)
            state.CountItem(item);
        game.SortBag();
        state.Update();

        int version = state.Version;
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100; i++)
        {
            // A change that matters to nobody needs none either.
            game.SortBag();
            state.Update();
        }
        Assert.Equal(0, GC.GetAllocatedBytesForCurrentThread() - before);
        Assert.Equal(version, state.Version);
    }

    [Fact]
    public void Handing_in_a_repeatable_quest_again_ends_its_navigation()
    {
        // No list and no item changes, so the game's call is the only sign.
        var quest = Guide.All.First(quest => quest is { Flags.Repeatable: true, HasSteps: true });
        var player = Player with { Completed = [quest.DBName], Tracked = [quest.DBName] };
        using var walk = new GuideWalk(Guide, player, 1, []);
        Assert.Same(quest, walk.Guide.Nav.OriginQuest);
        int completed = 0;
        walk.Guide.Tracker.QuestCompleted += _ => completed++;
        int version = walk.Guide.State.Version;

        walk.Game.Finish(quest.DBName);
        walk.Guide.Frame();
        Assert.Equal(version, walk.Guide.State.Version);
        Assert.Null(walk.Guide.Nav.OriginQuest);
        Assert.Equal(1, completed);

        // Any other quest ends once, whether a script or the player finishes it.
        var other = Guide.All.First(quest => quest is { Flags: not { Repeatable: true } });
        walk.Guide.Tracker.Track(other.DBName);
        walk.Game.FinishByScript(other.DBName);
        walk.Guide.Frame();
        Assert.Equal(2, completed);
        walk.Game.Finish(other.DBName);
        walk.Guide.Frame();
        Assert.Equal(2, completed);
    }

    [Fact]
    public void A_quest_that_the_game_hands_out_inside_a_hand_in_arrives_with_it()
    {
        var quest = Guide.All.First(quest =>
            quest is { HasSteps: true, Flags: not { Repeatable: true } }
            && quest.Rewards?.NextQuestStableKey is { } key
            && Guide.GetByStableKey(key) is { HasSteps: true }
        );
        var next = Guide.GetByStableKey(quest.Rewards!.NextQuestStableKey!)!;
        var player = Player with { Active = [quest.DBName], Tracked = [quest.DBName] };
        using var walk = new GuideWalk(Guide, player, 1, []);
        int version = walk.Guide.State.Version;

        walk.Game.Finish(quest.DBName);
        // In the middle of the game's work, the guide still shows what was.
        Assert.Same(quest, walk.Guide.Nav.OriginQuest);
        walk.Guide.Frame();
        Assert.Equal(version + 1, walk.Guide.State.Version);
        Assert.Null(walk.Guide.Nav.OriginQuest);
        Assert.Equal([next.DBName], walk.Guide.Tracker.TrackedQuests);
        Assert.True(walk.Guide.State.IsActive(next));
    }
}
