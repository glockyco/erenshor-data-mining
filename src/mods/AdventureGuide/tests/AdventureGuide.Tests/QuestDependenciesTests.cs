using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>Ways to an item that open only after the quest which needs the item.</summary>
[Collection("Game state")]
public sealed class QuestDependenciesTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);
    private readonly GameSnapshot _game = new() { PlayerLevel = 35 };

    private List<SourceChoice> Waiting(QuestEntry quest)
    {
        var state = new QuestStateTracker(Guide, _game);
        state.OnSceneChanged("Azure");
        var dependencies = new QuestDependencies(Guide, state);
        var waiting = new List<SourceChoice>();
        foreach (var step in quest.Steps!)
        {
            var all = SourceChoice.ForSources(ItemSourcePolicy.SourcesFor(quest, step));
            if (all.Count > 0 && all[0].Primary.Type != "ingredient")
                waiting.AddRange(all.Except(dependencies.WithoutWaiting(all, quest)));
        }
        return waiting;
    }

    [Fact]
    public void An_arena_fee_is_not_sold_before_the_fee_was_handed_in_once()
    {
        var quest = Guide.GetByDBName("VithTokenMOB2")!;
        var way = Assert.Single(Waiting(quest)).Primary;
        Assert.Equal(("vendor", "Master of Battle"), (way.Type, way.Name));

        _game.Completed.Add(quest.DBName);
        Assert.Empty(Waiting(quest));
    }

    [Fact]
    public void A_way_behind_a_chain_of_quests_waits_for_the_first_of_them()
    {
        // The Flame Warder needs Completing the Ritual, which needs A Cat for a
        // Deer, which needs The Ripper Ritual.
        var quest = Guide.GetByDBName("TheRipperRitual")!;
        Assert.Contains(Waiting(quest), way => way.Primary.Name == "Brax, God of Elements");

        _game.Completed.UnionWith(["BraxFlameWarder", "BraxIceWarder"]);
        Assert.DoesNotContain(Waiting(quest), way => way.Primary.Name == "Brax, God of Elements");
    }

    [Fact]
    public void Only_the_arena_fees_and_The_Ripper_Ritual_have_such_ways() =>
        Assert.Equal(
            ["TheRipperRitual", .. Enumerable.Range(1, 8).Select(round => $"VithTokenMOB{round}")],
            Guide
                .All.Where(quest => quest.HasSteps && Waiting(quest).Count > 0)
                .Select(quest => quest.DBName)
                .Order()
        );

    [Fact]
    public void A_recipe_keeps_its_ingredients_and_an_only_way_stays()
    {
        var quest = new QuestEntry
        {
            StableKey = "quest:relic",
            DBName = "RELIC",
            DisplayName = "Relic",
        };
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [quest],
                Conditions =
                [
                    [
                        [new GateAtom { Kind = GateAtomKind.QuestDone, Ref = "RELIC" }],
                    ],
                ],
            }
        );
        var dependencies = new QuestDependencies(data, new QuestStateTracker(data, _game));
        var sold = new ItemSource
        {
            Type = "vendor",
            Name = "Smith",
            Condition = 0,
        };
        var recipe = new ItemSource
        {
            Type = "crafting",
            Name = "Mold",
            Children =
            [
                new()
                {
                    Type = "ingredient",
                    Name = "Ore",
                    ItemStableKey = "item:ore",
                    Children = [sold],
                },
            ],
        };
        var open = new ItemSource { Type = "vendor", Name = "Other smith" };
        var all = SourceChoice.ForSources([sold, recipe, open]);
        Assert.Same(open, Assert.Single(dependencies.WithoutWaiting(all, quest)).Primary);
        var only = SourceChoice.ForSources([recipe]);
        Assert.Same(only, dependencies.WithoutWaiting(only, quest));
    }

    // No quest in the guide has such a circle today, so the comparison of two versions can't
    // see it. First needs the relic too, and it asks the others while it waits for an answer.
    [Theory]
    [InlineData("First")]
    [InlineData("Third")]
    [InlineData("Third", "First")]
    [InlineData("First", "Third")]
    public void A_circle_that_another_way_met_first_hides_nothing(params string[] secondNeeds)
    {
        static QuestEntry Quest(string name, params string[] first) =>
            new()
            {
                StableKey = "quest:" + name.ToLowerInvariant(),
                DBName = name,
                DisplayName = name,
                Prerequisites =
                [
                    .. first.Select(other => new Prerequisite
                    {
                        QuestKey = "quest:" + other.ToLowerInvariant(),
                    }),
                ],
            };
        static List<List<GateAtom>> Done(string name) =>
            [
                [new GateAtom { Kind = GateAtomKind.QuestDone, Ref = name }],
            ];
        var relic = Quest("Relic");
        var data = GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests =
                [
                    relic,
                    Quest("First", "Second", "Relic"),
                    Quest("Second", secondNeeds),
                    Quest("Third", "First", "Second"),
                ],
                Conditions = [Done("First"), Done("Second")],
            }
        );
        ItemSource Sold(string by, int? condition) =>
            new()
            {
                Type = "vendor",
                Name = by,
                Condition = condition,
            };
        var ways = SourceChoice.ForSources([
            Sold("after First", 0),
            Sold("after Second", 1),
            Sold("now", null),
        ]);
        var state = new QuestStateTracker(data, _game);
        var dependencies = new QuestDependencies(data, state);
        Assert.Equal("now", Assert.Single(dependencies.WithoutWaiting(ways, relic)).Primary.Name);

        // What it has learned ends with the question.
        _game.Completed.Add("First");
        state.Update();
        Assert.Same(ways, dependencies.WithoutWaiting(ways, relic));
    }
}
