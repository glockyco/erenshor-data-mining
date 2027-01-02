using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using AdventureGuide.UI;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>
/// Everything that the guide says in a fixed set of situations, as text. A change that
/// should only make the guide faster has to leave these files as they are. Two versions
/// are compared by compare-answers.sh.
///
/// All combinations would be too many. Each situation gets its zone, hour, standings,
/// class and so on from its number, so that every quest meets every value many times.
/// </summary>
internal sealed class AnswerBook
{
    private static readonly int[] Levels = [1, 10, 20, 30, 35];
    private static readonly int[] Hours = [3, 12, 23];
    private static readonly string[] Classes =
    [
        "Druid",
        "Paladin",
        "Arcanist",
        "Duelist",
        "Stormcaller",
        "Reaver",
    ];
    private const int PlayerSeeds = 4;
    private const int PagesAtOnce = 6;
    private const int ChoicesAtOnce = 8;
    private const int LinesAtOnce = 3;

    private readonly GuideData _data;
    private readonly string _folder;
    private readonly (int Number, int Count) _part;
    private readonly string[] _scenes;
    private readonly string[] _factions;
    private readonly List<QuestEntry> _quests;

    /// <summary>"part" is the share of the situations that this run answers.</summary>
    public AnswerBook(GuideData data, string folder, (int Number, int Count) part)
    {
        _data = data;
        _folder = folder;
        _part = part;
        _scenes = [.. data.ZoneLookup.Keys.Order(StringComparer.Ordinal)];
        _factions = [.. data.Standings.Keys.Order(StringComparer.Ordinal)];
        _quests = [.. data.All.Where(quest => quest.HasSteps)];
    }

    /// <summary>The same number for the same input in every run, and no pattern between neighbours.</summary>
    private static int Mix(int a, int b, int of)
    {
        uint hash = 2166136261;
        foreach (int value in (ReadOnlySpan<int>)[a, b, 77])
        {
            hash = (hash ^ (uint)value) * 16777619;
            hash ^= hash >> 15;
            hash *= 2246822519;
            hash ^= hash >> 13;
        }
        return (int)(hash % (uint)of);
    }

    private static string OnOneLine(string answer) => answer.Replace("\n", " // ");

    private bool IsMine(int number) => number % _part.Count == _part.Number;

    private StreamWriter Open(string name) =>
        new(Path.Combine(_folder, $"{name}.{_part.Number}.txt"));

    /// <summary>What surrounds a character, besides the zone.</summary>
    private sealed record Around(int Hour, string Class, int Standings, bool Scripted)
    {
        public override string ToString() => $"{Hour}h {Class} standings {Standings} {Scripted}";
    }

    private static Around At(int situation, int zone) =>
        new(
            Hours[Mix(situation, zone * 8, Hours.Length)],
            Classes[Mix(situation, zone * 8 + 1, Classes.Length)],
            Mix(situation, zone * 8 + 2, 4),
            Mix(situation, zone * 8 + 3, 2) == 0
        );

    /// <summary>All friendly, all hostile, or two mixtures.</summary>
    private float StandingOf(int faction, Around around) =>
        around.Standings switch
        {
            0 => 1f,
            1 => -1f,
            _ => Mix(faction, around.Standings, 2) == 0 ? 1f : -1f,
        };

    // ── The characters ──────────────────────────────────────────────

    /// <summary>
    /// A new character for each quest, and each one that following the guide to the end of
    /// a quest leads through. The old version writes them and the new one reads them, because
    /// a new answer would otherwise lead to other characters.
    /// </summary>
    public int WriteStates()
    {
        var states = new List<TestPlayer>();
        var known = new HashSet<string>();
        var rewards = QuestWalk.RewardItems(_data);
        foreach (int level in Levels)
        foreach (var quest in _quests)
        {
            var walk = new QuestWalk(_data, rewards);
            walk.Game.PlayerLevel = level;
            walk.State.Update();
            walk.BeforeMove = () => Add(Copy(walk, quest, level));
            Add(Copy(walk, quest, level));
            walk.Finish(quest);
            Add(Copy(walk, quest, level));
        }
        File.WriteAllLines(StatesFile, states.Select(state => JsonSerializer.Serialize(state)));
        return states.Count;

        void Add(TestPlayer state)
        {
            if (known.Add(JsonSerializer.Serialize(state with { Scene = "" })))
                states.Add(state);
        }
    }

    private string StatesFile => Path.Combine(_folder, "states.jsonl");

    private static TestPlayer Copy(QuestWalk walk, QuestEntry quest, int level) =>
        new(
            quest.DBName,
            level,
            walk.State.CurrentZone,
            [.. walk.Game.Active.Order(StringComparer.Ordinal)],
            [.. walk.Game.Completed.Order(StringComparer.Ordinal)],
            Held(walk.Game.Inventory),
            Held(walk.Game.Equipped),
            TableSlots
                .Select(field => (field.Name, Item: Icon(field).MyItem))
                .Where(slot => slot.Item != null)
                .ToDictionary(slot => slot.Name, slot => slot.Item!.name),
            walk.Game.AccountClaimed,
            [quest.DBName]
        );

    private static Dictionary<string, int> Held(Dictionary<string, int> items) =>
        items
            .Where(item => item.Value > 0)
            .OrderBy(item => item.Key, StringComparer.Ordinal)
            .ToDictionary();

    private static readonly FieldInfo[] TableSlots = typeof(PlanningTableUI).GetFields();

    private static ItemIcon Icon(FieldInfo slot) => (ItemIcon)slot.GetValue(GameData.PlanningUI)!;

    // ── Plans and places ────────────────────────────────────────────

    /// <summary>
    /// The plan and the place of each character's quest from every zone, and in one zone
    /// also for every way that the player can choose and for the zone lines with a condition.
    /// </summary>
    public int WritePlans()
    {
        using var file = Open("plans");
        var walk = new QuestWalk(_data, []);
        var planner = walk.Planner();
        var closable = _data.ZoneLines.Where(line => line.Condition != null).ToList();
        var said = new HashSet<string>();
        int number = 0;
        int answers = 0;
        bool scripted = true;
        string where = "";
        walk.IsLive = _ => scripted;
        foreach (string text in File.ReadLines(StatesFile))
        {
            int state = number++;
            if (!IsMine(state))
                continue;
            var player = JsonSerializer.Deserialize<TestPlayer>(text)!;
            var quest = _data.GetByDBName(player.Name)!;
            file.WriteLine($"== {state} {quest.DBName} level {player.Level}");
            Load(walk.Game, player);
            for (int zone = 0; zone < _scenes.Length; zone++)
            {
                Enter(zone);
                Write(
                    StepProgress.GetCurrentStep(quest, walk.State, _data) is { } step
                        ? Show(planner.Plan(quest, step))
                        : "no step"
                );
            }

            Enter(Mix(state, 1, _scenes.Length));
            if (StepProgress.GetCurrentStep(quest, walk.State, _data) is not { } current)
                continue;
            var selection = new SourceNavigationSelection();
            foreach (var choice in Choices(ItemSourcePolicy.SourcesFor(quest, current)))
                if (selection.Select(choice, current, quest))
                    Write("chosen: " + Resolve(selection, null));
            for (int i = 0; i < LinesAtOnce; i++)
            {
                var line = closable[Mix(state, 100 + i, closable.Count)];
                Enter(Array.IndexOf(_scenes, line.Scene));
                Write(line.StableKey + ": " + Resolve(null, line));
            }

            string Resolve(SourceNavigationSelection? chosen, ZoneLineEntry? line) =>
                TestGuide.Show(
                    planner.Resolve(
                        quest,
                        current,
                        walk.State.CurrentZone,
                        chosen,
                        line,
                        out _,
                        out _
                    )
                );

            void Enter(int zone)
            {
                var around = At(state, zone);
                GameData.Time.Hour = around.Hour;
                walk.Game.PlayerClass = around.Class;
                for (int i = 0; i < _factions.Length; i++)
                    walk.Game.Standings[_factions[i]] = StandingOf(i, around);
                scripted = around.Scripted;
                walk.State.OnSceneChanged(_scenes[zone]);
                walk.State.Update();
                // The planner compares the living characters itself, but only in the game.
                planner.Forget();
                where = $"{_scenes[zone]} {around}: ";
            }

            // Most answers come again and again, so each one is written once. Its name comes
            // from its text, so that one new answer doesn't rename all that follow.
            void Write(string answer)
            {
                answers++;
                answer = OnOneLine(answer);
                string name = Convert.ToHexString(
                    SHA256.HashData(Encoding.UTF8.GetBytes(answer)).AsSpan(0, 6)
                );
                file.WriteLine(where + name + (said.Add(answer) ? " = " + answer : ""));
            }
        }
        return answers;
    }

    private static void Load(GameSnapshot game, TestPlayer player)
    {
        game.PlayerLevel = player.Level;
        game.AccountClaimed = player.Claimed;
        game.ReturnZone = player.Scene;
        Replace(game.Active, player.Active);
        Replace(game.Completed, player.Completed);
        game.Inventory.Clear();
        foreach (var (key, count) in player.Bags)
            game.Inventory[key] = count;
        game.Equipped.Clear();
        foreach (var (key, count) in player.Worn)
            game.Equipped[key] = count;
        GameData.PlanningUI = new PlanningTableUI();
        foreach (var slot in TableSlots)
            if (player.Table.TryGetValue(slot.Name, out string? item))
                Icon(slot).MyItem = new Item { name = item };
    }

    private static void Replace(HashSet<string> quests, string[] others)
    {
        quests.Clear();
        quests.UnionWith(others);
    }

    private static string Show(StepPlan plan)
    {
        // The markers and the arrow follow these one after the other, so the order counts.
        int spawns = 0;
        foreach (var spawn in plan.Requirements.AvailableSpawns ?? [])
        foreach (char letter in spawn.StableKey)
            spawns = spawns * 31 + letter;
        return $"{TestGuide.Show(plan.Requirements)} | {spawns} | {TestGuide.Show(plan.Source)}{TestGuide.Show(plan.Where)}";
    }

    /// <summary>The ways of a step and of everything that they need.</summary>
    private static IEnumerable<SourceChoice> Choices(List<ItemSource>? sources) =>
        SourceChoice
            .ForSources(sources)
            .SelectMany(choice => Choices(choice.Primary.Children).Prepend(choice));

    // ── Everything on the screen ────────────────────────────────────

    /// <summary>
    /// All that a player sees in each zone: markers, arrow, tracker, pages, list and needed
    /// loot, and then the arrow after a few clicks on other ways and zone lines.
    /// </summary>
    public int WriteScreens()
    {
        using var file = Open("screens");
        int number = 0;
        int answers = 0;
        for (int seed = 1; seed <= PlayerSeeds; seed++)
            foreach (var player in TestPlayers.Build(_data, 7, seed))
                for (int zone = 0; zone < _scenes.Length; zone++)
                {
                    int screen = number++;
                    if (IsMine(screen))
                        answers += WriteScreen(file, screen, zone, player);
                }
        return answers;
    }

    private int WriteScreen(StreamWriter file, int screen, int zone, TestPlayer player)
    {
        string scene = _scenes[zone];
        var around = At(screen, zone);
        file.WriteLine($"== {screen} {player.Name}, {scene} {around}");
        using var game = new TestGame(_data, player with { Scene = scene });
        GameData.Time.Hour = around.Hour;
        GameData.PlayerStats!.CharacterClass!.ClassName = around.Class;
        for (int i = 0; i < _factions.Length; i++)
            game.SetStanding(_factions[i], StandingOf(i, around));
        game.Enter(scene);
        // The spawn points take up to two seconds.
        for (int i = 0; i < 25; i++)
            game.Wait(0.1f);
        if (around.Scripted)
            foreach (var (key, spawns) in _data.CharacterSpawns)
                if (spawns.Exists(spawn => spawn.Scene == scene && spawn.IsBroughtByScript))
                    game.Appear(key);
        if (game.Points.ToList() is { Count: > 0 } points)
            game.StandAt(
                points[Mix(screen, 2, points.Count)].transform.position + new Vector3(3f, 0f, 1f)
            );

        var pages = Enumerable
            .Range(0, PagesAtOnce)
            .Select(i => _quests[(screen * PagesAtOnce + i) % _quests.Count])
            .ToList();
        using var guide = new TestGuide(_data, game, pages);
        guide.Filter.FilterMode = Of<QuestFilterMode>(3);
        guide.Filter.SortMode = Of<QuestSortMode>(4);
        guide.Filter.ZoneFilter = Mix(screen, 5, 3) == 0 ? QuestList.CurrentZoneSentinel : null;
        guide.Tracker.SortMode = Of<TrackerSortMode>(6);
        foreach (string name in player.Tracked)
            guide.Tracker.Track(name);
        guide.Tick();
        if (guide.Tracked.FirstOrDefault(HasStep) is { } first)
            guide.Follow(first.DBName);
        guide.Frame();
        int count = 0;
        foreach (var (name, answer) in guide.Answers())
            Write(name, answer);

        var choices = pages
            .Concat(guide.Tracked)
            .Where(HasStep)
            .SelectMany(quest =>
            {
                var step = StepProgress.GetCurrentStep(quest, guide.State, _data)!;
                return Choices(ItemSourcePolicy.SourcesFor(quest, step))
                    .Select(choice => (Quest: quest, Step: step, Way: choice));
            })
            .ToList();
        for (int i = 0; i < ChoicesAtOnce && choices.Count > 0; i++)
        {
            var (quest, step, way) = choices[Mix(screen, 10 + i, choices.Count)];
            if (!guide.Nav.NavigateToSource(way, step, quest, scene))
                continue;
            guide.Frame();
            Write($"arrow to {way.Primary.Name} for {quest.DBName}", guide.ShowArrow());
        }

        var lines = _data.ZoneLines.Where(line => line.Scene == scene).ToList();
        var followed = pages.Concat(guide.Tracked).Where(HasStep).ToList();
        for (int i = 0; i < LinesAtOnce && lines.Count > 0 && followed.Count > 0; i++)
        {
            var quest = followed[Mix(screen, 30 + i, followed.Count)];
            var line = lines[Mix(screen, 40 + i, lines.Count)];
            guide.Follow(quest.DBName);
            guide.Nav.PinZoneLine(line);
            guide.Frame();
            Write($"arrow by {line.StableKey} for {quest.DBName}", guide.ShowArrow());
        }
        return count;

        bool HasStep(QuestEntry quest) =>
            StepProgress.GetCurrentStep(quest, guide.State, _data) != null;

        T Of<T>(int salt)
            where T : struct, Enum
        {
            var values = Enum.GetValues<T>();
            return values[Mix(screen, salt, values.Length)];
        }

        void Write(string name, string answer)
        {
            count++;
            file.WriteLine($"{name}: {OnOneLine(answer)}");
        }
    }
}
