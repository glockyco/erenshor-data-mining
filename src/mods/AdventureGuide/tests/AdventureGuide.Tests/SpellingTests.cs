using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Patches;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>
/// The guide compares names exactly, so every name from outside has to get the guide's
/// spelling where it comes in. Each way in gets another spelling here.
/// </summary>
[Collection("Game state")]
public sealed class SpellingTests
{
    private const string Quest = "ANGLERRING";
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
    public void The_zone_that_the_game_loads()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        guide.State.OnSceneChanged("aZURE");
        Assert.Equal("Azure", guide.State.CurrentZone);
        // A zone of a newer game keeps its name.
        guide.State.OnSceneChanged("NewZone");
        Assert.Equal("NewZone", guide.State.CurrentZone);
    }

    [Fact]
    public void Where_the_way_out_of_the_Reliquary_and_the_treasure_hunt_lead()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        GameData.ReliqDest = "aZURE";
        GameData.ReliqLanding = new Vector3(1f, 2f, 3f);
        game.Hunt("sTOWAWAY");
        guide.Tick();
        Assert.Equal("Azure", guide.State.ReadCharacterZoneState(EncounterStateKeys.ReturnZone));
        Assert.Equal("Stowaway", guide.State.TreasureHunt.State.Scene);
        int version = guide.State.Version;
        guide.Tick();
        Assert.Equal(version, guide.State.Version);
    }

    [Fact]
    public void Quests_in_the_journal_and_finished_ones()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        GameData.HasQuest!.Add(Other(Quest));
        GameData.CompletedQuests!.Add("claimreliquary");
        guide.Tick();
        Assert.True(guide.State.IsGameQuestActive(Quest));
        Assert.True(guide.State.IsGameQuestCompleted("CLAIMRELIQUARY"));
        Assert.Equal([Quest], guide.State.ActiveQuests);
        int version = guide.State.Version;
        guide.Tick();
        Assert.Equal(version, guide.State.Version);
    }

    // The game never does this, but another mod can, and every look at the game reads the list.
    [Fact]
    public void A_journal_with_an_entry_without_a_name()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        QuestAssignPatch.Updates!.OnQuestAssigned(null!);
        GameData.HasQuest!.Add(null!);
        GameData.HasQuest.Add(Quest);
        GameData.CompletedQuests!.Add(null!);
        game.Loot("item:gen - luminstone");
        guide.Tick();
        Assert.True(guide.State.IsGameQuestActive(Quest));
        Assert.Equal(1, guide.State.CountItem("item:gen - luminstone"));
        // The mod can also start with such a journal.
        Assert.True(new QuestStateTracker(Guide).IsGameQuestActive(Quest));
    }

    [Fact]
    public void Quests_that_the_game_hands_out_and_ends()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        game.Accept(Other(Quest));
        guide.Tick();
        Assert.Equal([Quest], guide.Tracker.TrackedQuests);
        guide.Follow(Quest);
        Assert.NotNull(guide.Nav.OriginQuest);
        QuestFinishPatch.Updates!.OnQuestFinished(Other(Quest));
        GameData.CompletedQuests!.Add(Other(Quest));
        guide.Tick();
        Assert.Null(guide.Nav.OriginQuest);
        Assert.Empty(guide.Tracker.TrackedQuests);
    }

    [Fact]
    public void A_repeatable_quest_that_ends_once_more()
    {
        var quest = Guide.All.First(quest => quest.Flags is { Repeatable: true } && quest.HasSteps);
        using var game = new TestGame(Guide, Player with { Completed = [quest.DBName] });
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        guide.Tracker.Track(quest.DBName);
        var ended = new List<string>();
        guide.Tracker.QuestCompleted += ended.Add;
        guide.Tick();
        ended.Clear();
        QuestFinishPatch.Updates!.OnQuestFinishedAgain(Other(quest.DBName));
        guide.Tick();
        Assert.Equal([quest.DBName], ended);
    }

    [Fact]
    public void Items_in_bags_and_slots_and_on_the_planning_table()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        var inventory = GameData.PlayerInv!;
        ItemIcon Holding(string name) =>
            new()
            {
                MyItem = new Item { name = name },
                Quantity = 2,
            };
        inventory.StoredSlots.Add(Holding(" GEN - Luminstone "));
        inventory.EquipmentSlots.Add(Holding("RING - 6 - Angler's Ring"));
        inventory.CharmSlot = Holding("GEN - Seaglass");
        GameData.PlanningUI!.Rune1.MyItem = new Item { name = "GEN - Ruby" };
        guide.Tick();
        Assert.True(guide.State.CountItem("item:gen - luminstone") > 0);
        Assert.True(guide.State.IsWorn("item:ring - 6 - angler's ring"));
        Assert.True(guide.State.IsWorn("item:gen - seaglass"));
        Assert.Equal("item:gen - ruby", guide.State.Gates.Facts.StoredItemIn("Rune1"));
    }

    [Fact]
    public void Choices_in_a_settings_file_of_an_older_version()
    {
        using var game = new TestGame(Guide, Player);
        using var guide = new TestGuide(Guide, game, []);
        guide.Connect();
        game.Enter("Azure");
        game.LogOut();
        void Save<T>(CharacterSlotState.Key<T> entry, T value) =>
            guide.Config.BindPerCharacter(0, entry).Value = value;
        Save(CharacterSlotState.TrackedQuests, $"{Other(Quest)}; WOFLMEAT ;{Quest};Gone");
        Save(CharacterSlotState.NavQuest, Other(Quest));
        Save(CharacterSlotState.NavStep, 1);

        game.LogIn(Player, slot: 0);
        Assert.Equal([Quest, "WoflMeat"], guide.Tracker.TrackedQuests);
        Assert.Equal(Quest, guide.Nav.OriginQuest?.DBName);
        game.LogOut();
        Assert.Equal(
            $"{Quest};WoflMeat",
            guide.Config.BindPerCharacter(0, CharacterSlotState.TrackedQuests).Value
        );
    }

    [Fact]
    public void Quests_of_a_newer_game()
    {
        var data = TestData.Build(
            new QuestEntry
            {
                StableKey = "quest:known",
                DBName = "Known",
                DisplayName = "Known",
            }
        );
        using var game = new TestGame(data, Player);
        var state = new QuestStateTracker(data);
        GameData.HasQuest!.Add("nEW");
        state.Update();
        GameData.QuestDB = new QuestDB
        {
            QuestDatabase = [new Quest { DBName = "KNOWN" }, new Quest { DBName = "New" }],
        };
        try
        {
            Assert.Equal(1, data.MergeUnknownQuests());
            state.OnQuestsAdded();
        }
        finally
        {
            GameData.QuestDB = null;
        }
        Assert.Equal(["Known", "New"], data.All.Select(quest => quest.DBName));
        Assert.True(state.IsGameQuestActive("New"));
    }

    [Fact]
    public void The_zone_in_the_key_of_an_ore_node()
    {
        Assert.True(Guide.TryPlace("mining:azure:1:2:3", out var place));
        Assert.Equal("Azure", place.Scene);
        Assert.True(
            Guide.TryPlace(
                new ItemSource { Type = "mining", SourceKey = "mining:azure:1:2:3" },
                out place
            )
        );
        Assert.Equal("Azure", place.Scene);
    }

    [Fact]
    public void A_quest_that_only_a_condition_names()
    {
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [],
                Conditions =
                [
                    [
                        [new GateAtom { Kind = GateAtomKind.QuestDone, Ref = "Hidden" }],
                    ],
                ],
            }
        );
        var game = new GameSnapshot();
        game.Completed.Add("HIDDEN");
        Assert.True(new QuestStateTracker(data, game).Gates.IsAvailable(0));
        // The guide still learns of the quest from the game.
        Assert.True(data.ShouldStubUnknownQuest("HIDDEN"));
    }

    // Such a zone has no name in the guide, but what stands in it can still be found.
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void A_zone_that_the_guide_does_not_list(bool hasSpawnPoint)
    {
        var quest = new QuestEntry
        {
            StableKey = "quest:dig",
            DBName = "Dig",
            DisplayName = "Dig",
            Steps =
            [
                new()
                {
                    Order = 1,
                    Action = "collect",
                    Description = "Collect ore.",
                    TargetType = "item",
                    TargetKey = "item:ore",
                    TargetName = "Ore",
                    Sources =
                    [
                        new()
                        {
                            Type = "mining",
                            Name = "Ore",
                            SourceKey = "mining:newzone:1:2:3",
                        },
                    ],
                },
            ],
        };
        var wrapper = new GuideWrapper
        {
            Version = GuideData.SchemaVersion,
            Encounters = TestData.EmptyEncounters(),
            ZoneLookup = new() { ["Azure"] = new ZoneInfo { StableKey = "zone:azure" } },
            Quests = [quest],
        };
        if (hasSpawnPoint)
            wrapper.CharacterSpawns = new()
            {
                ["character:a"] = [new() { StableKey = "spawn:a", Scene = "NewZone" }],
            };
        var data = GuideData.FromWrapper(wrapper);
        var walk = new QuestWalk(data, []);
        walk.State.OnSceneChanged("NewZone");

        var plan = walk.Planner().Plan(quest, quest.Steps[0]);
        Assert.True(plan.Requirements.CanNavigate, plan.Requirements.Message);
        Assert.True(plan.Where.InCurrentZone);
    }

    [Fact]
    public void A_guide_with_two_spellings_of_a_name_does_not_load()
    {
        GuideWrapper Wrapper() =>
            new()
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                ZoneLookup = new() { ["Azure"] = new ZoneInfo { StableKey = "zone:azure" } },
                Quests =
                [
                    new()
                    {
                        StableKey = "quest:known",
                        DBName = "Known",
                        DisplayName = "Known",
                    },
                ],
            };
        GuideData.FromWrapper(Wrapper());

        var scene = Wrapper();
        scene.CharacterSpawns = new()
        {
            ["character:a"] = [new() { StableKey = "spawn:a", Scene = "azure" }],
        };
        Assert.Contains("azure", Rejected(() => GuideData.FromWrapper(scene)));

        var source = Wrapper();
        source.Quests![0].Steps =
        [
            new()
            {
                Order = 1,
                Action = "collect",
                Description = "Collect it.",
                TargetType = "item",
                TargetKey = "item:a",
                Sources = [new() { Type = "drop", Scene = "AZURE" }],
            },
        ];
        Assert.Contains("AZURE", Rejected(() => GuideData.FromWrapper(source)));

        var quest = Wrapper();
        quest.Conditions =
        [
            [
                [new GateAtom { Kind = GateAtomKind.QuestDone, Ref = "KNOWN" }],
            ],
        ];
        Assert.Contains("KNOWN", Rejected(() => GuideData.FromWrapper(quest)));
    }

    [Theory]
    [InlineData("zone:azure", "zone:Azure")]
    [InlineData("item:ruby", "item:Ruby")]
    public void A_file_with_two_spellings_of_a_key_does_not_load(string key, string other)
    {
        string File(string second) =>
            $$"""{"_strings":["{{key}}"],"_version":{{GuideData.SchemaVersion}},"_excluded_quests":["~0","{{second}}"],"quests":[]}""";

        // This file lacks other parts, but its keys are fine.
        Assert.ThrowsAny<Newtonsoft.Json.JsonException>(() => GuideData.Parse(File(key)));
        Assert.Contains(other, Rejected(() => GuideData.Parse(File(other))));
    }

    [Fact]
    public void Texts_with_a_colon_may_differ_in_case()
    {
        var keys = new KeySpelling();
        foreach (string text in (string[])["note: read this", "Note: Read this", "note: Read this"])
            keys.Check(text);
    }

    private static string Rejected(Action load) =>
        Assert.Throws<InvalidDataException>(load).Message;

    /// <summary>The same name with every letter in the other case.</summary>
    private static string Other(string name) =>
        string.Concat(
            name.Select(letter =>
                char.IsUpper(letter) ? char.ToLowerInvariant(letter) : char.ToUpperInvariant(letter)
            )
        );
}
