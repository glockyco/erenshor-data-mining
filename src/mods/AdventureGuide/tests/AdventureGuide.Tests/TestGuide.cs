using System.Globalization;
using System.Text;
using AdventureGuide.Config;
using AdventureGuide.Core;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.Patches;
using AdventureGuide.State;
using AdventureGuide.UI;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>
/// The running mod without its windows: the classes that AdventureGuideRuntime
/// creates, the patches that it connects, and everything that it would show.
/// </summary>
internal sealed class TestGuide : IDisposable
{
    private readonly GuideData _data;
    private readonly TestGame _game;
    private readonly MemoryBackend _saved = new();
    private readonly GuideConfig _config;
    private readonly EntityRegistry _entities = new();
    private readonly SpawnTimerTracker _timers = new();
    private readonly MiningNodeTracker _mining = new();
    private readonly SpawnPointBridge _bridge = new();
    private readonly LootScanner _loot = new();
    private readonly GroundPickups _pickups = new();
    private readonly GuideUpdates _updates;
    private readonly FilterState _filter = new();
    private readonly QuestList _list;
    private readonly Dictionary<QuestEntry, QuestPage> _pages = [];

    public QuestStateTracker State { get; }
    public NavigationController Nav { get; }
    public WorldMarkerSystem Markers { get; }
    public TrackerState Tracker { get; } = new();
    public TrackerRows Rows { get; }

    /// <summary>How often a setting was written to the config file.</summary>
    public int Writes => _saved.Writes;
    public IEnumerable<QuestEntry> Tracked =>
        Tracker.TrackedQuests.Select(name => _data.GetByDBName(name)!);

    public TestGuide(GuideData data, TestGame game, IEnumerable<QuestEntry> pages)
    {
        _data = data;
        _game = game;
        _config = new GuideConfig(_saved);
        Tracker.LoadFromConfig(_config);
        State = new QuestStateTracker(data);
        Nav = new NavigationController(data, _entities, State, _timers, _mining, _loot, _pickups);
        Markers = new WorldMarkerSystem(data, State, _bridge, _entities, _loot, _pickups, _config)
        {
            Enabled = true,
        };
        _updates = new GuideUpdates(
            data,
            _config,
            State,
            _entities,
            _timers,
            _mining,
            _loot,
            _pickups,
            Nav,
            Markers,
            Tracker
        );
        Rows = new TrackerRows(data, State, Nav, Tracker, []);
        _list = new QuestList(data, State, _filter);
        foreach (var quest in pages)
            _pages[quest] = new QuestPage(data, State, Nav);

        // As AdventureGuideRuntime.Start does, and then what the patches have seen so far.
        State.OnSceneChanged(game.Scene);
        foreach (var point in game.Points)
            if (point.SpawnedNPC != null)
            {
                _bridge.RecordSpawn(point);
                _entities.Register(point.SpawnedNPC, point);
            }
        foreach (var npc in UnityEngine.Object.FindObjectsOfType<NPC>())
            if (NpcOrigins.PlacedName(npc) != null)
                _entities.RegisterPlaced(npc);
            else if (!_entities.IsSpawnPointNpc(npc))
                _entities.Register(npc);
        foreach (var npc in game.Dead)
            _timers.OnNPCDeath(npc);
        _mining.Rescan();
        _loot.OnSceneLoaded();
        _pickups.OnSceneLoaded();
    }

    /// <summary>Let the game's changes reach this guide, as AdventureGuideRuntime.Start does.</summary>
    public void Connect()
    {
        QuestAssignPatch.Updates = _updates;
        QuestFinishPatch.Updates = _updates;
        SpawnPatch.Registry = _entities;
        SpawnPatch.Timers = _timers;
        SpawnPatch.Markers = Markers;
        SpawnPatch.Loot = _loot;
        SpawnResetPatch.Markers = Markers;
        NpcStartPatch.Markers = Markers;
        NpcStartPatch.Entities = _entities;
        DeathPatch.Registry = _entities;
        DeathPatch.Timers = _timers;
        DeathPatch.Markers = Markers;
        DeathPatch.Loot = _loot;
        DeathPatch.Nav = Nav;
        _game.SceneLoaded += _updates.OnSceneLoaded;
        // The tracker's window takes a finished quest off the list after a moment.
        Tracker.QuestCompleted += name =>
        {
            if (_data.GetByDBName(name)?.Flags is not { Repeatable: true })
                Tracker.Untrack(name);
        };
    }

    public void Dispose()
    {
        _game.SceneLoaded -= _updates.OnSceneLoaded;
        if (ReferenceEquals(QuestAssignPatch.Updates, _updates))
        {
            QuestAssignPatch.Updates = QuestFinishPatch.Updates = null;
            DeathPatch.Nav = null;
            SpawnPatch.Loot = DeathPatch.Loot = null;
            SpawnPatch.Registry = NpcStartPatch.Entities = DeathPatch.Registry = null;
            SpawnPatch.Timers = DeathPatch.Timers = null;
            SpawnPatch.Markers = SpawnResetPatch.Markers = null;
            NpcStartPatch.Markers = DeathPatch.Markers = null;
        }
        Markers.Destroy();
        _config.Dispose();
    }

    /// <summary>
    /// A guide that starts now and has nothing to remember, for the same game and
    /// the same choices of the player.
    /// </summary>
    public TestGuide Fresh() => Fresh(fresh => fresh.FollowLike(Nav), huntLeads: false);

    /// <summary>
    /// The same with the player's last choice, which "follow" makes again. A treasure
    /// hunt that began after that choice leads the arrow by itself.
    /// </summary>
    public TestGuide Fresh(Action<TestGuide> follow, bool huntLeads)
    {
        var fresh = new TestGuide(_data, _game, _pages.Keys);
        foreach (string name in Tracker.TrackedQuests)
            fresh.Tracker.Track(name);
        if (huntLeads)
            follow(fresh);
        fresh.Tick();
        if (!huntLeads)
            follow(fresh);
        fresh.Frame();
        return fresh;
    }

    /// <summary>Follow the same step by the same way, as if the player clicked it again.</summary>
    public void FollowLike(NavigationController other)
    {
        var (quest, step, choice) = (other.OriginQuest, other.OriginStep, other.ChosenSourceChoice);
        if (quest == null || step == null)
        {
            if (other.Target == null)
                Nav.Clear();
        }
        else if (choice != null)
            Nav.NavigateToSource(choice, step, quest, _game.Scene);
        else
            Nav.NavigateTo(step, quest, _game.Scene);
    }

    /// <summary>Follow the quest's current step, as a click on its NAV button does.</summary>
    public void Follow(string dbName)
    {
        var quest = _data.GetByDBName(dbName)!;
        Nav.NavigateTo(StepProgress.GetCurrentStep(quest, State, _data)!, quest, _game.Scene);
    }

    /// <summary>Let the game and the guide run, at 60 frames a second unless "each" says otherwise.</summary>
    public void Run(int frames, float each = 1f / 60f)
    {
        for (int frame = 0; frame < frames; frame++)
        {
            _game.Wait(each);
            Frame();
        }
    }

    /// <summary>What the mod does in one frame.</summary>
    public void Frame()
    {
        Tick();
        Draw();
    }

    public void Tick()
    {
        string zone = State.CurrentZone;
        _updates.Tick();
        Markers.Update(zone);
    }

    public void Draw()
    {
        foreach (var (quest, page) in _pages)
            page.Show(quest.DBName);
        Rows.RebuildIfNeeded();
    }

    // ── What it shows ───────────────────────────────────────────────

    /// <summary>Everything that the player can see or follow now, by where it stands.</summary>
    public Dictionary<string, string> Answers()
    {
        var answers = new Dictionary<string, string>();
        foreach (var quest in Tracked.Concat(_pages.Keys).Distinct())
            if (StepProgress.GetCurrentStep(quest, State, _data) is { } step)
            {
                var plan = Nav.Planner.Plan(quest, step);
                answers["plan of " + quest.DBName] = Show(plan.Requirements);
                answers["place of " + quest.DBName] = Show(plan.Source) + Show(plan.Where);
            }
        answers["order of the tracker"] = string.Join(", ", Rows.Sorted);
        foreach (string name in Rows.Sorted)
            answers["row of " + name] = Show(Rows.RowOf(_data.GetByDBName(name)!, name));
        foreach (var (quest, page) in _pages)
            answers["page of " + quest.DBName] = Show(page, quest);
        answers["arrow"] = ShowArrow();
        answers["needed loot"] = string.Join(
            "\n",
            _loot.Containers.Select(container =>
                $"{container.DisplayName} {container.Position.x:0}: "
                + string.Join(
                    ", ",
                    container
                        .Items.OrderBy(item => item.Key, StringComparer.Ordinal)
                        .Select(item => item.Key + item.Value)
                )
            )
        );
        answers["markers"] = ShowMarkers();
        answers["quest list"] = string.Join(", ", _list.Current().Select(quest => quest.DBName));
        return answers;
    }

    private static string Show(ItemSource? source) =>
        source == null ? "-" : source.CanonicalSourceId ?? source.SourceKey ?? source.Name ?? "?";

    private static string Show(StepDistance where) =>
        Invariant($" in {where.Scene} {where.InCurrentZone} {where.Meters:0.0} {where.Label}");

    private static string Invariant(FormattableString text) =>
        text.ToString(CultureInfo.InvariantCulture);

    private static string Show(RequirementResolution plan) =>
        string.Join(
            " | ",
            plan.Quest.DBName,
            plan.Step.Order,
            plan.Step.TargetKey,
            plan.Step.Description,
            plan.Step.Sources?.Count,
            plan.CanNavigate,
            plan.DisplayText,
            string.Join(
                " > ",
                plan.Chain.Select(link =>
                    $"{link.Label} {link.Atom?.Kind} {string.Join("/", link.Alternatives)}"
                )
            ),
            plan.SelectedScene,
            plan.SelectedSpawn?.StableKey,
            plan.EntryLine?.StableKey,
            plan.AvailableSpawns?.Count,
            plan.IsRandom,
            plan.IsWayBlocked,
            plan.Manual?.Text,
            plan.Activation?.Instruction,
            plan.Activation?.LiveCharacter,
            plan.Activation?.Warning,
            string.Join(", ", plan.Advisories.Select(atom => atom.Kind + atom.Ref))
        );

    private static string Show(TrackerRow row) =>
        string.Join(
            " | ",
            row.RawStep?.Order,
            row.DisplayStep?.Description,
            row.Name,
            row.Level,
            row.Distance,
            row.StepLine,
            row.Travels,
            row.Count,
            row.IsWarning,
            row.Purpose?.Text,
            row.Task,
            string.Join(" / ", row.Details)
        );

    private string ShowArrow()
    {
        var target = Nav.Target;
        var line = Nav.ZoneLineWaypoint;
        return string.Join(
            " | ",
            Nav.OriginQuest?.DBName,
            Nav.OriginStep?.Order,
            Nav.Requirements == null ? null : Show(Nav.Requirements),
            target == null
                ? null
                : Invariant(
                    $"{target.TargetKind} {target.DisplayName} {target.Scene} {target.Position.x:0.0} {target.Position.z:0.0}"
                ),
            line == null ? null : Invariant($"{line.DisplayName} {line.Position.x:0.0}"),
            Invariant($"{Nav.Distance:0.0}"),
            // A creature from two spawn points that are equally near counts as one way.
            Show(Nav.SelectedItemSource).Split('|')[0],
            Nav.SelectedSourceSummary,
            Nav.SelectedSourceTiming,
            Nav.RouteInstruction
        );
    }

    /// <summary>
    /// The markers in the order of their text. Time that is left changes with
    /// every frame and only near the player, so it stays out.
    /// </summary>
    private string ShowMarkers() =>
        string.Join(
            "\n",
            Markers
                .Describe()
                .Split('\n')
                .Skip(1)
                .Select(line =>
                    line.StartsWith("DeadSpawn", StringComparison.Ordinal)
                    || line.StartsWith("NightSpawn", StringComparison.Ordinal)
                        ? string.Join(" | ", line.Split(" | ").Take(2))
                        : line
                )
                .Order(StringComparer.Ordinal)
        );

    private static string Show(QuestPage page, QuestEntry quest)
    {
        var text = new StringBuilder();
        text.Append(page.LevelZoneLine).Append('\n');
        foreach (var (label, value) in page.HeaderLines)
            text.Append(label).Append(value).Append('\n');
        foreach (var (reward, _) in page.RewardLines)
            text.Append(reward).Append('\n');
        text.Append("met ").Append(page.PrerequisitesMet).Append('\n');
        foreach (var (prerequisite, label) in page.Prerequisites)
            text.Append(label).Append(page.IsCompleted(prerequisite.QuestKey)).Append('\n');
        text.Append("current step ").Append(page.CurrentStep).Append('\n');
        foreach (var step in quest.Steps ?? [])
        {
            var display = page[step];
            text.AppendJoin(
                    " | ",
                    display.Number,
                    display.Text,
                    display.Place,
                    display.Quest?.DBName,
                    display.InnerStep,
                    string.Join(" / ", display.Notes),
                    string.Join(" / ", display.Requirements?.Select(Show) ?? []),
                    display.Detour?.Action,
                    display.Detour?.PurposeBelowStep?.Text,
                    display.Detour?.Task,
                    display.Detour?.Notice,
                    display.Detour?.Place,
                    display.HasRequiredQuantity,
                    display.Navigable,
                    display.Best == null ? null : Show(display.Best.Primary),
                    display.MoreWays
                )
                .Append('\n');
            Show(page, display.Choices, display.Sources, text, 1);
        }
        return text.ToString();
    }

    /// <summary>The ways of a step, and two levels of what they need.</summary>
    private static void Show(
        QuestPage page,
        IReadOnlyList<SourceChoice> choices,
        List<ItemSource>? siblings,
        StringBuilder text,
        int depth
    )
    {
        foreach (var choice in choices)
        {
            var way = page.GetWay(choice, page.Representative(choice, siblings), siblings);
            text.Append(' ', depth)
                .AppendJoin(
                    " | ",
                    way.Action,
                    way.Side,
                    string.Join(" / ", way.Facts),
                    string.Join(" / ", way.Needs.Select(Show)),
                    way.Reward?.DBName,
                    way.Navigable,
                    way.IsNeeded,
                    way.Places
                )
                .Append('\n');
            if (depth < 3)
                Show(page, way.Parts, way.Source.Children, text, depth + 1);
        }
    }

    private static string Show(QuestPage.GateRequirement need) => $"{need.Text} {need.IsLedTo}";

    /// <summary>Settings that nobody saves.</summary>
    private sealed class MemoryBackend : IGuideConfigBackend
    {
        public int Writes { get; private set; }

        public IConfigValue<T> Bind<T>(
            string section,
            string key,
            T defaultValue,
            string description,
            bool hidden = false,
            float? min = null,
            float? max = null
        )
        {
            var value = new MemoryValue<T>(key, defaultValue);
            value.SettingChanged += (_, _) => Writes++;
            return value;
        }

        public void Save() { }

        public void Dispose() { }
    }

    private sealed class MemoryValue<T>(string key, T value) : IConfigValue<T>
    {
        private T _value = value;
        public string Key { get; } = key;
        public event EventHandler? SettingChanged;
        public T Value
        {
            get => _value;
            set
            {
                if (EqualityComparer<T>.Default.Equals(_value, value))
                    return;
                _value = value;
                SettingChanged?.Invoke(this, EventArgs.Empty);
            }
        }

        public void Dispose() { }
    }
}
