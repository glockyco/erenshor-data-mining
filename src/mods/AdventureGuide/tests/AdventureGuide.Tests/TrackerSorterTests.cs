using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.UI;

namespace AdventureGuide.Tests;

public sealed class TrackerSorterTests
{
    [Fact]
    public void A_tracked_quest_that_the_arrow_leads_through_keeps_a_plan_of_its_own()
    {
        var data = TestData.Build(Quest("FOLLOWED"), Quest("ON_THE_WAY"));
        var arrow = new NavigationTarget(
            NavigationTarget.Kind.Position,
            default,
            "Mineral Deposit",
            "Stowaway",
            "ON_THE_WAY",
            1,
            originQuestKey: "FOLLOWED"
        );
        var planned = new List<string>();
        var distances = new Dictionary<string, StepDistance>();
        TrackerSorter.ComputeDistances(
            ["FOLLOWED", "ON_THE_WAY"],
            data,
            "Stowaway",
            quest =>
            {
                planned.Add(quest.DBName);
                return new StepDistance("Stowaway", 30f);
            },
            arrow,
            61f,
            distances
        );
        Assert.Equal(["ON_THE_WAY"], planned);
        Assert.Equal(61f, distances["FOLLOWED"].Meters);
        Assert.Equal(30f, distances["ON_THE_WAY"].Meters);
    }

    private static QuestEntry Quest(string name) =>
        new()
        {
            StableKey = "quest:" + name.ToLowerInvariant(),
            DBName = name,
            DisplayName = name,
        };
}
