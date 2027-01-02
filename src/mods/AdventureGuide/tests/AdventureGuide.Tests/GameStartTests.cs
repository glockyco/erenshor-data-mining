using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>
/// The way from the start of the game into a zone and back. Any failure that the guide
/// reports on the way fails the test.
/// </summary>
[Collection("Game state")]
public sealed class GameStartTests
{
    private static readonly TestPlayer Player = new(
        "player",
        20,
        "Azure",
        ["ANGLERRING"],
        ["CLAIMRELIQUARY"],
        new() { ["item:gen - wolf meat"] = 1 },
        [],
        [],
        true,
        []
    );

    // BepInEx starts the mod before the first scene, and Lunaris in the menu. A mod that is
    // loaded again while the game runs starts anywhere.
    [Theory]
    [InlineData("no scene")]
    [InlineData("menu")]
    [InlineData("character selection")]
    public void The_guide_works_from_wherever_the_mod_starts(string start)
    {
        // Its own guide, because the game adds a quest to it.
        var data = GuideData.Load(NullModLogger.Instance);
        using var game = new TestGame(data);
        if (start != "no scene")
            game.ShowMenu();
        if (start == "character selection")
            game.ShowCharacters();
        using var guide = new TestGuide(data, game, [data.GetByDBName("WoflMeat")!]);
        guide.Connect();
        guide.Run(5);
        Assert.False(GameScene.IsZone(guide.State.CurrentZone));
        Assert.Null(guide.Nav.Target);

        if (start == "no scene")
        {
            Assert.Equal(GameScene.None, guide.State.CurrentZone);
            game.ShowMenu();
            guide.Run(5);
        }
        game.ShowCharacters();
        GameData.QuestDB = new QuestDB { QuestDatabase = [new Quest { DBName = "New" }] };
        guide.Run(5);
        GameData.QuestDB = null;
        Assert.NotNull(data.GetByDBName("New"));
        PlayAndLogOut(game, guide);

        // The bags are gone, but the game keeps the last character's quests.
        guide.Run(5);
        Assert.Equal("Menu", guide.State.CurrentZone);
        Assert.Null(guide.Nav.OriginQuest);
        Assert.Empty(guide.Tracker.TrackedQuests);
        Assert.Equal(0, guide.State.CountItem("item:gen - wolf meat"));

        game.ShowCharacters();
        guide.Run(5);
        game.Choose(Player, slot: 0);
        guide.Run(5);
        Assert.Equal(["WoflMeat"], guide.Tracker.TrackedQuests);
        Assert.Equal("WoflMeat", guide.Nav.OriginQuest?.DBName);
    }

    private static void PlayAndLogOut(TestGame game, TestGuide guide)
    {
        game.Choose(Player, slot: 0);
        guide.Run(200);
        guide.Tracker.Track("WoflMeat");
        guide.Follow("WoflMeat");
        guide.Run(200);
        Assert.Equal("Azure", guide.State.CurrentZone);
        Assert.Equal(1, guide.State.CountItem("item:gen - wolf meat"));
        using (var fresh = guide.Fresh())
            Assert.Equal(fresh.Answers(), guide.Answers());
        game.LogOut();
    }
}
