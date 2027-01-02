using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;
using Newtonsoft.Json.Linq;

namespace AdventureGuide.Tests;

/// <summary>
/// Two lists of one item differ when one of the quests also pays the item, for example.
/// The guide's writer (wire.py) then stores the sources that both have once and refers to
/// them. Today's guide has no such pair, but the next one can.
/// </summary>
[Collection("Game state")]
public sealed class SharedSourcesTests
{
    private static readonly string[] Zones = ["Azure", "Stowaway", "Hidden", "Reliquary"];

    [Fact]
    public void A_guide_that_refers_to_sources_says_the_same_as_one_that_repeats_them()
    {
        var (shared, quests) = Changed(refer: true);
        var (repeated, _) = Changed(refer: false);
        Assert.True(quests.Count > 10);
        Assert.Equal(Answers(repeated, quests), Answers(shared, quests));
    }

    private static List<string> Answers(GuideData data, IEnumerable<string> quests)
    {
        var walk = new QuestWalk(data, []);
        walk.Game.PlayerLevel = 20;
        var planner = walk.Planner();
        var answers = new List<string>();
        foreach (string scene in Zones)
        {
            walk.State.OnSceneChanged(scene);
            foreach (string name in quests)
            {
                var quest = data.GetByDBName(name)!;
                if (StepProgress.GetCurrentStep(quest, walk.State, data) is not { } step)
                    continue;
                var plan = planner.Plan(quest, step);
                var spawns = plan.Requirements.AvailableSpawns?.Select(spawn => spawn.StableKey);
                answers.Add(
                    $"{scene} {name}: {TestGuide.Show(plan.Requirements)}{TestGuide.Show(plan.Where)} "
                        + string.Join(' ', spawns ?? [])
                );
            }
        }
        return answers;
    }

    /// <summary>
    /// The real guide, in which each list that refers to another one lacks its last source.
    /// It gets the others as references to single sources, or as sources of its own.
    /// </summary>
    private static (GuideData Data, List<string> Quests) Changed(bool refer)
    {
        using var stream = typeof(GuideData).Assembly.GetManifestResourceStream(
            "AdventureGuide.quest-guide.json"
        )!;
        using var reader = new GuideJsonReader(new StreamReader(stream));
        var guide = JObject.Load(reader);
        var known = guide
            .Descendants()
            .OfType<JObject>()
            .Where(node => node["$id"] != null && node["$values"] is JArray)
            .ToDictionary(node => (string)node["$id"]!);
        var quests = new List<string>();
        foreach (var quest in guide["quests"]!.Cast<JObject>())
        foreach (
            var list in quest
                .Descendants()
                .OfType<JProperty>()
                .Where(property => property.Name == "sources")
                .ToList()
        )
        {
            if (
                (string?)(list.Value as JObject)?["$ref"] is not { } key
                || known[key]["$values"] is not JArray { Count: > 1 } sources
            )
                continue;
            list.Value = new JArray(
                sources.Cast<JObject>().SkipLast(1).Select((source, at) => Again(source, key, at))
            );
            quests.Add((string)quest["db_name"]!);
        }
        return (GuideData.Parse(guide.ToString()), [.. quests.Distinct()]);

        JObject Again(JObject source, string list, int at)
        {
            if (source["$ref"] != null)
                return (JObject)source.DeepClone();
            if (refer)
            {
                if (source["$id"] == null)
                    source.AddFirst(new JProperty("$id", $"{list}-{at}"));
                return new JObject(new JProperty("$ref", source["$id"]!));
            }
            var copy = (JObject)source.DeepClone();
            foreach (var id in copy.DescendantsAndSelf().OfType<JObject>().ToList())
                id.Property("$id")?.Remove();
            return copy;
        }
    }
}
