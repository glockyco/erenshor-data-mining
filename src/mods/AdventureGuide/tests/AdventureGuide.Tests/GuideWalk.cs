using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>What can change in the game while the guide runs.</summary>
internal enum GameChange
{
    /// <summary>An item that nothing in the guide asks for.</summary>
    OtherItem,
    NeededItem,
    LostItem,
    WornItem,
    Charm,

    /// <summary>An item that opens a way between two zones comes or goes.</summary>
    WayItem,

    /// <summary>The player takes an item onto the cursor, or puts it back into the bag.</summary>
    Cursor,

    /// <summary>The player takes something from the ground, which puts it on the cursor.</summary>
    PickedUp,

    /// <summary>Items change their places in the bag, but not their number.</summary>
    SortedBag,
    QuestAccepted,
    QuestFinished,

    /// <summary>A script of the game writes to the quest lists itself.</summary>
    QuestByScript,
    Key,
    Level,
    Class,
    ReliquaryClaimed,
    Standing,
    Furnishing,

    /// <summary>Where the way out of the Reliquary leads.</summary>
    WayBack,
    Hour,
    Zone,

    /// <summary>A script brings a character or chest into the zone, or takes it away.</summary>
    Scripted,

    /// <summary>A script switches a character of the scene on or off, or stops a spawn point.</summary>
    Switched,
    TreasureHunt,
    Death,
    Respawn,
    LootedChest,
    MinedNode,
    Steps,

    /// <summary>The player tracks a quest or stops tracking it.</summary>
    Tracked,
    Arrow,
}

/// <summary>An answer that the running guide kept although a fresh one says otherwise.</summary>
internal sealed record OldAnswer(
    int Number,
    GameChange After,
    string Answer,
    string Kept,
    string Right
)
{
    public override string ToString()
    {
        var kept = Kept.Split('\n');
        var right = Right.Split('\n');
        int at = Enumerable
            .Range(0, Math.Max(kept.Length, right.Length))
            .First(i => kept.ElementAtOrDefault(i) != right.ElementAtOrDefault(i));
        return $"{Answer} after change {Number} ({After})\n"
            + $"  kept:  {kept.ElementAtOrDefault(at)}\n  right: {right.ElementAtOrDefault(at)}";
    }
}

/// <summary>
/// Changes the game at random, but only in ways that can happen, and compares
/// after each change what the running guide shows with what a guide shows that
/// starts at that moment and has nothing to remember.
///
/// It can't see a mistake that the fresh guide makes too, and it leaves out what
/// changes with every frame: marker positions and the time until a respawn.
/// </summary>
internal sealed class GuideWalk : IDisposable
{
    private const int MostTracked = 14;

    /// <summary>The tracker checks one row every 0.1 s, so a frame takes a bit longer here.</summary>
    private const float FrameTime = 0.11f;

    /// <summary>
    /// The arrow looks for the nearest place every 0.25 s, and each of three pages
    /// waits for a frame in which nothing else searches.
    /// </summary>
    private const int FramesToSettle = 6;

    /// <summary>The tracker looks at hours and living creatures every 2 s.</summary>
    private const int FramesToLookAround = 20;

    /// <summary>The spawn points of a new zone wait up to 2 s before that.</summary>
    private const int FramesToFill = 2 * FramesToLookAround;

    private static readonly GameChange[] Kinds = Enum.GetValues<GameChange>();
    private readonly GuideData _data;
    private readonly Random _random;
    private readonly string[] _scenes;
    private readonly string[] _eventScenes;
    private readonly string[] _wayItems;
    private readonly QuestEntry[] _wayQuests;
    private readonly string[] _worn;
    private readonly string[] _keys;
    private readonly (string Slot, string Item)[] _stored;
    private readonly string[] _factions;
    private int _number;

    /// <summary>What the player last chose to follow. Only the player or the end of the quest ends it.</summary>
    private sealed record Click(QuestEntry Quest, int StepOrder, SourceChoice? Way, bool IsPinned);

    private Click? _click;

    /// <summary>Whether a treasure hunt began after that.</summary>
    private bool _huntLeads;
    private string _huntZone = "";

    public TestGame Game { get; }
    public TestGuide Guide { get; }

    /// <summary>"pages" are the quests whose pages the player looks at.</summary>
    public GuideWalk(GuideData data, TestPlayer player, int seed, IEnumerable<QuestEntry> pages)
    {
        _data = data;
        _random = new Random(seed);
        _scenes = [.. data.ZoneLookup.Keys.Order(StringComparer.Ordinal)];
        _eventScenes =
        [
            .. data
                .CharacterSpawns.Values.SelectMany(spawns => spawns)
                .Where(spawn => spawn.IsBroughtByScript)
                .Select(spawn => spawn.Scene)
                .Distinct()
                .Order(StringComparer.Ordinal),
        ];
        // Blind choices rarely meet what the guide asks for, so most aim at it.
        var atoms = data
            .Conditions.SelectMany(groups => groups)
            .SelectMany(group => group)
            .ToList();
        _keys = Distinct(atoms, GateAtomKind.KeyHeld, atom => atom.GameId!);
        _worn = Distinct(atoms, GateAtomKind.ItemWorn, atom => atom.Ref);
        _stored =
        [
            .. atoms
                .Where(atom =>
                    atom.Kind is GateAtomKind.RoomFurnished or GateAtomKind.PlanningSlotItem
                )
                .Select(atom => (atom.Slot!, atom.Ref))
                .Distinct(),
        ];
        // What opens the ways between zones concerns every plan.
        var ways = data
            .ZoneLines.Where(line => line.Condition != null)
            .SelectMany(line => data.Conditions[line.Condition!.Value])
            .SelectMany(group => group)
            .ToList();
        _wayItems =
        [
            .. Distinct(ways, GateAtomKind.ItemHeld, atom => atom.Ref),
            .. Distinct(ways, GateAtomKind.KeyHeld, atom => atom.Ref),
        ];
        _wayQuests =
        [
            .. Distinct(ways, GateAtomKind.QuestDone, atom => atom.Ref)
                .Select(data.GetByDBName)
                .OfType<QuestEntry>(),
        ];
        _factions = [.. data.Standings.Keys.Order(StringComparer.Ordinal)];

        Game = new TestGame(data, player);
        Guide = new TestGuide(data, Game, pages);
        Guide.Connect();
        Game.Enter(player.Scene);
        foreach (string name in player.Tracked)
            Guide.Tracker.Track(name);
        if (player.Tracked.Length > 0)
            Choose(data.GetByDBName(player.Tracked[0])!, null);
        Settle(FramesToFill);
    }

    private static string[] Distinct(
        IEnumerable<GateAtom> atoms,
        GateAtomKind kind,
        Func<GateAtom, string> value
    ) =>
        [
            .. atoms
                .Where(atom => atom.Kind == kind)
                .Select(value)
                .Distinct()
                .Order(StringComparer.Ordinal),
        ];

    public void Dispose()
    {
        Guide.Dispose();
        Game.Dispose();
    }

    private T Pick<T>(IReadOnlyList<T> list) => list[_random.Next(list.Count)];

    private bool OneIn(int count) => _random.Next(count) == 0;

    /// <summary>Let the guide run until every row has had its turn.</summary>
    private void Settle(int frames)
    {
        int most = frames + MostTracked + 2;
        for (int frame = 0; frame < frames || Guide.Nav.Planner.IsBehind && frame < most; frame++)
        {
            Game.Wait(FrameTime);
            Guide.Frame();
        }
    }

    private void Settle(GameChange change) =>
        Settle(
            change switch
            {
                // Night spawns come and go with the hour, and others with their quest.
                GameChange.Hour
                or GameChange.Zone
                or GameChange.Class
                or GameChange.Scripted
                or GameChange.Switched
                or GameChange.QuestFinished
                or GameChange.QuestByScript
                or GameChange.Furnishing => FramesToFill,
                GameChange.Death
                or GameChange.Respawn
                or GameChange.MinedNode
                or GameChange.Steps => FramesToLookAround,
                _ => FramesToSettle,
            }
        );

    /// <summary>
    /// Make one change, at random if none is asked for, and let the guide catch up
    /// with it. Returns what stayed old.
    /// </summary>
    public List<OldAnswer> Next(GameChange? asked = null)
    {
        var change = asked ?? Pick(Kinds);
        Play(change);
        // The game can change between the guide's update and its drawing.
        if (OneIn(3))
            Guide.Draw();
        Settle(change);
        return Compare(change, Guide.Answers());
    }

    /// <summary>
    /// Make one change that the guide doesn't hear of, as if nobody had thought of
    /// it. Returns what such a mistake would leave old.
    /// </summary>
    public List<OldAnswer> NextUnheard(GameChange change)
    {
        if (change == GameChange.Respawn)
        {
            Play(GameChange.Death);
            Settle(GameChange.Death);
        }
        var kept = Guide.Answers();
        Play(change);
        var old = Compare(change, kept);
        Settle(change);
        return old;
    }

    private List<OldAnswer> Compare(GameChange change, Dictionary<string, string> kept)
    {
        _number++;
        // All guides share the standings, and only the first one to look would see a change.
        var standings = _data.Standings.Values.Select(known => known.IsPeaceful).ToList();
        Dictionary<string, string> right;
        using (var fresh = Guide.Fresh(ChooseAgain, _huntLeads))
            right = fresh.Answers();
        foreach (var (standing, peaceful) in _data.Standings.Values.Zip(standings))
            standing.Update(peaceful ? 1f : -1f);
        return
        [
            .. right
                .Keys.Union(kept.Keys)
                .Select(answer => new OldAnswer(
                    _number,
                    change,
                    answer,
                    kept.GetValueOrDefault(answer, "nothing"),
                    right.GetValueOrDefault(answer, "nothing")
                ))
                .Where(answer => answer.Kept != answer.Right),
        ];
    }

    private void Play(GameChange change)
    {
        switch (change)
        {
            case GameChange.OtherItem:
                Game.Loot("item:cloth scrap " + _random.Next(9), _random.Next(1, 4));
                break;
            case GameChange.NeededItem:
                Game.Loot(Pick(Game.Mentioned), _random.Next(1, 4));
                break;
            case GameChange.LostItem:
                if (Game.Held.ToList() is { Count: > 0 } held)
                    Game.Lose(Pick(held));
                break;
            case GameChange.Cursor:
                if (Game.OnCursor != null || Game.Held.Any())
                    Game.Move(Game.OnCursor?.Key ?? Pick(Game.Held.ToList()));
                break;
            case GameChange.PickedUp:
                if (Game.Pickups.Count > 0)
                    Game.PickUp(Pick(Game.Pickups.ToList()));
                break;
            case GameChange.WayItem:
                string opener = Pick(_wayItems);
                if (Game.CountOf(opener) > 0)
                    Game.Lose(opener);
                else
                    Game.Loot(opener);
                break;
            case GameChange.WornItem:
                Game.Wear(Pick(OneIn(2) ? _worn : Game.Mentioned));
                break;
            case GameChange.Charm:
                Game.Charm(Pick(_worn));
                break;
            case GameChange.SortedBag:
                Game.SortBag();
                break;
            case GameChange.QuestAccepted:
                Game.Accept(Pick(Open()).DBName);
                break;
            case GameChange.QuestFinished:
                // The player hands in what the arrow leads to more often than another quest.
                var finished =
                    OneIn(4) && _click != null
                        ? _click.Quest
                        : Pick(OneIn(3) ? _wayQuests : Open());
                Game.Finish(finished.DBName);
                if (finished == _click?.Quest)
                    _click = null;
                break;
            case GameChange.QuestByScript:
                Game.FinishByScript(Pick(OneIn(3) ? _wayQuests : Open()).DBName);
                break;
            case GameChange.Key:
                string key = Pick(_keys);
                // The game never takes a key off the ring, but another character has other keys.
                if (!GameData.Keyring!.Remove(key))
                    GameData.Keyring.Add(key);
                break;
            case GameChange.Level:
                GameData.PlayerStats!.Level = _random.Next(1, 36);
                break;
            case GameChange.Class:
                // Another character. The game loads a zone for it.
                GameData.PlayerStats!.CharacterClass!.ClassName = Pick<string>([
                    "Druid",
                    "Paladin",
                    "Arcanist",
                    "Duelist",
                    "Stormcaller",
                    "Reaver",
                ]);
                Enter(Game.Scene);
                break;
            case GameChange.ReliquaryClaimed:
                GameData.AccountClaimedReliquary = !GameData.AccountClaimedReliquary;
                break;
            case GameChange.Standing:
                Game.SetStanding(Pick(_factions), OneIn(2) ? 1f : -1f);
                break;
            case GameChange.Furnishing:
                var (slot, item) = Pick(_stored);
                Game.Furnish(slot, item);
                break;
            case GameChange.WayBack:
                GameData.ReliqDest = Pick(_scenes);
                GameData.ReliqLanding = new Vector3(_random.Next(99), 0f, 0f);
                break;
            case GameChange.Hour:
                GameData.Time.Hour = _random.Next(24);
                break;
            case GameChange.Zone:
                Enter(Pick(OneIn(4) ? _eventScenes : _scenes));
                break;
            case GameChange.Scripted:
                PlayScript();
                break;
            case GameChange.Switched:
                if (
                    OneIn(2) && Game.Placed.Where(npc => npc != null).ToList() is { Count: > 0 } all
                )
                {
                    var body = Pick(all).gameObject;
                    Game.Switch(body, !body.activeInHierarchy);
                }
                else if (Game.Points.ToList() is { Count: > 0 } points)
                {
                    var point = Pick(points);
                    point.canSpawn = !point.canSpawn;
                }
                break;
            case GameChange.TreasureHunt:
                PlayHunt(OneIn(3) ? "" : Pick(_scenes));
                break;
            case GameChange.Death:
                var target = Guide.Nav.Target?.Position ?? Vector3.zero;
                if (
                    NPCTable
                        .LiveNPCs.OrderBy(npc => (npc.transform.position - target).sqrMagnitude)
                        .Skip(OneIn(2) ? 0 : _random.Next(NPCTable.LiveNPCs.Count))
                        .FirstOrDefault() is
                    { } victim
                )
                    Game.Kill(victim, Pick(Game.Mentioned));
                break;
            case GameChange.Respawn:
                if (Game.Points.Where(point => !point.MyNPCAlive).ToList() is { Count: > 0 } empty)
                    Game.Spawn(Pick(empty));
                break;
            case GameChange.LootedChest:
                if (
                    OneIn(2)
                    && Game.Bodies.Find(body =>
                        body.GetComponent<LootTable>() is { ActualDrops.Count: > 0 }
                    )
                        is { } corpse
                )
                {
                    var loot = corpse.GetComponent<LootTable>()!;
                    Game.Take(loot, "item:" + loot.ActualDrops[0].name);
                }
                else if (Game.Chest != null && Game.Chest.ActualDrops.Count > 0)
                    Game.Take(Game.Chest, "item:" + Pick(Game.Chest.ActualDrops).name);
                break;
            case GameChange.MinedNode:
                if (Game.Nodes.Count > 0)
                    Pick(Game.Nodes).SetMined(OneIn(2) ? 0f : 600f);
                break;
            case GameChange.Steps:
                Stroll();
                break;
            case GameChange.Tracked:
                var quest = Pick(Open());
                if (Guide.Tracker.IsTracked(quest.DBName))
                    Guide.Tracker.Untrack(quest.DBName);
                else
                    Guide.Tracker.Track(quest.DBName);
                break;
            case GameChange.Arrow:
                FollowAnother();
                break;
            default:
                throw new ArgumentOutOfRangeException(nameof(change));
        }
        // Accepted quests join the tracker, which would hold all of them in the end.
        while (Guide.Tracker.TrackedQuests.Count > MostTracked)
            Guide.Tracker.Untrack(Guide.Tracker.TrackedQuests[0]);
    }

    private QuestEntry[] Open() =>
        [
            .. _data.All.Where(quest =>
                quest.HasSteps
                && (
                    quest.Flags is { Repeatable: true }
                    || !GameData.CompletedQuests!.Contains(quest.DBName)
                )
            ),
        ];

    private void Enter(string scene)
    {
        Game.Enter(scene);
        Stroll();
    }

    /// <summary>Stand at one of the zone's spawn points.</summary>
    private void Stroll()
    {
        if (Game.Points.ToList() is { Count: > 0 } points)
            Game.StandAt(Pick(points).transform.position + new Vector3(3f, 0f, 1f));
    }

    /// <summary>The place to dig is known only in the zone itself.</summary>
    private void PlayHunt(string scene)
    {
        Game.Hunt(
            scene,
            scene == Game.Scene ? new Vector3(_random.Next(1, 3), 0f, 0f) : Vector3.zero
        );
        _huntLeads = scene.Length > 0 && (_huntLeads || scene != _huntZone);
        _huntZone = scene;
    }

    private void PlayScript()
    {
        if (!_eventScenes.Contains(Game.Scene))
            Enter(Pick(_eventScenes));
        if (Game.Scripted.Count > 0 && OneIn(2))
        {
            var npc = Pick(Game.Scripted);
            if (OneIn(2))
                Game.Vanish(npc);
            else
                Game.Kill(npc);
            return;
        }
        Game.Appear(
            Pick<string>([
                .. _data
                    .CharacterSpawns.Where(known =>
                        known.Value.Exists(spawn =>
                            spawn.Scene == Game.Scene && spawn.IsBroughtByScript
                        )
                    )
                    .Select(known => known.Key),
            ])
        );
    }

    /// <summary>
    /// What a player would click now to get what the last click leads to. It doesn't ask
    /// the running guide, so a choice that the guide has lost shows.
    /// </summary>
    private void ChooseAgain(TestGuide guide)
    {
        if (_click is not { } click)
        {
            guide.Nav.Clear();
            return;
        }
        bool pinned = click.IsPinned;
        int order = NavigationResolutionPolicy.SelectOriginStepOrder(
            click.Quest,
            click.StepOrder,
            ref pinned,
            guide.State,
            _data
        );
        if (order == 0 || guide.State.IsFinished(click.Quest))
        {
            _click = null;
            guide.Nav.Clear();
            return;
        }
        _click = click with { IsPinned = pinned };
        var step = click.Quest.Steps!.Find(step => step.Order == order)!;
        if (click.Way == null || order != click.StepOrder)
            guide.Nav.NavigateTo(step, click.Quest, Game.Scene);
        else
            guide.Nav.NavigateToSource(click.Way, step, click.Quest, Game.Scene);
    }

    private void Choose(QuestEntry quest, SourceChoice? way)
    {
        if (StepProgress.GetCurrentStep(quest, Guide.State, _data) is not { } step)
            return;
        if (way == null)
            Guide.Nav.NavigateTo(step, quest, Game.Scene);
        else if (!Guide.Nav.NavigateToSource(way, step, quest, Game.Scene))
            return;
        _click = new Click(quest, step.Order, way, IsPinned: false);
        _huntLeads = false;
    }

    private void FollowAnother()
    {
        if (OneIn(6))
        {
            Guide.Nav.Clear();
            _click = null;
            _huntLeads = false;
            return;
        }
        var quest = Pick(Open());
        if (StepProgress.GetCurrentStep(quest, Guide.State, _data) is not { } step)
            return;
        // Half of the time a way of the player's own choice.
        if (OneIn(2) && ItemSourcePolicy.SourcesFor(quest, step) is { Count: > 0 } sources)
            Choose(quest, Pick(SourceChoice.ForSources(sources)));
        else
            Choose(quest, null);
    }
}
