using System.Reflection;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.Tests;

/// <summary>
/// A player who does only what the guide says. Each move asks the mod's own
/// rules for the next step and place, does it as the game would, and stops
/// when the guide has nothing to say, repeats itself or leads nowhere.
/// </summary>
internal sealed class QuestWalk
{
    private const int MaxMoves = 400;
    private readonly GuideData _data;
    private readonly ZoneGraph _graph;
    private readonly RequirementResolver _resolver;
    private readonly SourcePlaces _places;
    private readonly ILookup<string, ItemSource> _rewards;
    private readonly Dictionary<ItemSource, string> _rewardItems;
    private readonly HashSet<string> _gambles = [];

    public GameSnapshot Game { get; }
    public QuestStateTracker State { get; }
    public List<string> Moves { get; } = [];

    /// <summary>Called before each move, when the guide says what to do next.</summary>
    public Action BeforeMove { get; set; } = () => { };

    /// <summary>Whether a script has brought the character or chest into the zone.</summary>
    public Func<string, bool> IsLive { get; set; } = _ => true;

    public QuestWalk(
        GuideData data,
        Dictionary<ItemSource, string> rewardItems,
        GameSnapshot? game = null
    )
    {
        Game = game ?? new() { PlayerLevel = 35, PlayerClass = "Druid" };
        _data = data;
        _rewardItems = rewardItems;
        _rewards = rewardItems.Keys.ToLookup(source => source.QuestKey!);
        foreach (var item in data.GateItems.Values)
        foreach (var source in item.Sources ?? [])
            if (ItemSourcePolicy.IsGamble(source))
                _gambles.Add(source.SourceKey!);
        GameData.PlanningUI = new PlanningTableUI();
        State = new QuestStateTracker(data, Game);
        State.OnSceneChanged("Azure");
        _graph = new ZoneGraph(data, State.Gates);
        State.RouteCost = scene => _graph.RouteCost(State.CurrentZone, scene);
        _places = new SourcePlaces(data, State.Gates, State.CountItemDelegate);
        RequirementResolver? resolver = null;
        _resolver = resolver = new RequirementResolver(
            data,
            State.Gates,
            _graph,
            (quest, variant) =>
                StepProgress.GetRequirementStep(
                    quest,
                    State,
                    data,
                    resolver!.BuildAcquisitionStep,
                    variant
                ),
            key => IsLive(key),
            (quest, step) => StepProgress.QuestThatAsksFor(quest, step, State, data)
        );
    }

    /// <summary>The planner that the tracker asks, for a player at the origin of the zone.</summary>
    public StepPlanner Planner() =>
        new(
            _data,
            State,
            _resolver,
            _graph,
            places =>
                places.Here.Count == 0
                    ? null
                    : places
                        .Here.Select(place =>
                            ((SourcePlace, UnityEngine.Vector3)?)(place, place.Position)
                        )
                        .MinBy(at => Length(at!.Value.Item2)),
            () => default
        );

    private static float Length(UnityEngine.Vector3 at) =>
        NavigationPolicy.EuclideanDistance(0, 0, 0, at.x, at.y, at.z);

    /// <summary>Every quest reward in the guide with the item it stands for.</summary>
    public static Dictionary<ItemSource, string> RewardItems(GuideData data)
    {
        var rewards = new Dictionary<ItemSource, string>(ReferenceEqualityComparer.Instance);
        foreach (var quest in data.All)
        {
            foreach (var item in quest.RequiredItems ?? [])
                Read(item.Sources, item.ItemStableKey);
            foreach (var step in quest.Steps ?? [])
                if (step.TargetKey != null)
                    Read(step.Sources, step.TargetKey);
        }
        foreach (var (key, item) in data.GateItems)
            Read(item.Sources, key);
        return rewards;

        void Read(List<ItemSource>? sources, string key)
        {
            foreach (var source in sources ?? [])
            {
                if (source is { Type: "quest_reward", QuestKey: not null })
                    rewards[source] = key;
                Read(
                    source.Children,
                    source.Type == "ingredient" ? source.ItemStableKey ?? key
                        : source.Type == "item_use" ? source.SourceKey ?? key
                        : key
                );
            }
        }
    }

    /// <summary>Follow the guide until the quest is handed in. Returns what went wrong, or null.</summary>
    public string? Finish(QuestEntry quest)
    {
        _finished.Clear();
        // Another quest can have finished this one on the way.
        if (State.IsFinished(quest))
            return null;
        for (int move = 0; move < MaxMoves; move++)
        {
            if (_finished.Contains(quest.DBName))
                return null;
            BeforeMove();
            var active = StepProgress.GetActiveStep(quest, State, _data);
            if (active.Step == null)
                return "has no next step";
            var plan = _resolver.Resolve(active.Quest, active.Step, State.CurrentZone);
            if (plan.Manual is { } manual)
            {
                Moves.Add(manual.Text);
                if (DoManually(plan, manual) is { } trouble)
                    return $"stops at \"{manual.Text}\": {trouble}";
                continue;
            }
            if (!plan.CanNavigate)
            {
                if (!plan.IsWayBlocked || _graph.HasOpenExit(State.CurrentZone))
                    return $"stops at \"{plan.Step.Description}\": {plan.Message} [{string.Join(" > ", plan.Chain.Select(link => link.Label))}] in {State.CurrentZone}";
                // The guide names the ways out of a zone without an open exit.
                MoveTo("Azure");
                continue;
            }
            string? problem = Do(plan);
            Moves.Add($"{plan.Quest.DBName} {plan.Step.Order} {plan.Step.Description}");
            if (problem != null)
                return $"stops at \"{plan.Step.Description}\": {problem}";
        }
        return "never ends: " + string.Join(" / ", Moves.TakeLast(4));
    }

    /// <summary>What the guide says about the quest's next step in the scene.</summary>
    public RequirementResolution? PlanFrom(string scene, QuestEntry quest)
    {
        MoveTo(scene);
        var active = StepProgress.GetActiveStep(quest, State, _data);
        return active.Step == null
            ? null
            : NavigationResolutionPolicy.ExplainDeadEnd(
                _resolver.Resolve(active.Quest, active.Step, scene),
                scene,
                _graph.HasOpenExit(scene)
            );
    }

    /// <summary>The scene that the guide leads to from another one, or null without a place.</summary>
    public string? PlaceFrom(string scene, QuestEntry quest)
    {
        if (PlanFrom(scene, quest) is not { CanNavigate: true } plan)
            return null;
        if (plan.Activation != null)
            return plan.SelectedSpawn!.Scene;
        if (
            plan.Step.TargetType != "item"
            || ItemSourcePolicy.SourcesFor(plan.Quest, plan.Step) is not { } sources
        )
            return plan.Step.Location?.Scene ?? PlaceOf(plan.Step, plan);
        Choose(_places, sources, plan, out var elsewhere);
        return _places.Here.Count > 0 ? scene : elsewhere?.Scene;
    }

    private readonly HashSet<string> _finished = new(StringComparer.OrdinalIgnoreCase);

    private string? DoManually(RequirementResolution plan, ManualAction manual)
    {
        if (manual.Source == null)
        {
            if (plan.Step.Action == "read")
                return Perform(plan.Quest, plan.Step);
            Game.Equipped[manual.ItemKey] = Game.Inventory[manual.ItemKey];
            Give(manual.ItemKey, -Game.Inventory[manual.ItemKey]);
            return null;
        }
        if (manual.Source.Type == "crafting")
            foreach (var input in manual.Source.Children!)
                Give(input.ItemStableKey!, -(int)(input.Quantity ?? 1));
        if (IsPoorWay(manual.Source) && SureWay(manual.ItemKey, plan) is { } sure)
            return $"{sure} is sure";
        // Opening a container uses it up.
        if (manual.Source is { Type: "item_use", SourceKey: { } used })
            Give(used, -1);
        Give(manual.ItemKey, 1);
        return null;
    }

    private string? Do(RequirementResolution plan)
    {
        var step = plan.Step;
        var quest = plan.Quest;
        if (step.TargetType == "item")
            return Obtain(quest, step, plan);
        if (step.Location != null)
        {
            MoveTo(step.Location.Scene);
            return Furnish(plan);
        }
        string? scene = PlaceOf(step, plan);
        if (scene == null)
            return "no place";
        MoveTo(scene);
        return Perform(quest, step);
    }

    private string? PlaceOf(QuestStep step, RequirementResolution plan)
    {
        if (plan.SelectedScene != null)
            return plan.SelectedScene;
        if (step.TargetKey == null)
            return null;
        if (step.TargetType == "zone")
            return _data
                .ZoneLookup.FirstOrDefault(zone => zone.Value.StableKey == step.TargetKey)
                .Key;
        return _data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns)
            ? spawns
                .Where(State.Gates.IsSpawnAvailable)
                .MinBy(spawn => State.RouteCost(spawn.Scene))
                ?.Scene
            : null;
    }

    private string? Obtain(QuestEntry quest, QuestStep step, RequirementResolution plan)
    {
        var sources = ItemSourcePolicy.SourcesFor(quest, step);
        if (sources == null)
            return "no sources";
        var chosen = Choose(_places, sources, plan, out var place);
        if (NeedlessKill(sources, chosen) is { } kill)
            return kill;
        if (_gambles.Contains(step.TargetKey ?? ""))
            return $"buys {step.TargetName} for luck";
        if (
            step.TargetKey != null
            && chosen.Count > 0
            && chosen.TrueForAll(IsPoorWay)
            && SureWay(step.TargetKey, plan) is { } sure
        )
            return $"{chosen[0].Name} rarely gives {step.TargetName}, and {sure} is sure";
        if (_places.Here.Count == 0)
        {
            if (place != null)
                MoveTo(place.Scene);
            // World drops have no place. The guide lists them instead.
            else if (!sources.Exists(HasRandomSource))
                return "no place";
        }
        if (step.Action == "acquire")
        {
            // A start that the steps don't list: a character or a zone.
            Start(quest);
            return null;
        }
        if (step.TargetKey == null)
            return "no item";
        int before = State.CountItem(step.TargetKey);
        int needed = Math.Max(step.Quantity ?? 1, before + 1);
        Give(step.TargetKey, needed - before);
        return null;
    }

    /// <summary>The friendly character that the plan leads to although the item has another way.</summary>
    public string? NeedlessKill(RequirementResolution plan)
    {
        if (
            !plan.CanNavigate
            || plan.Step.TargetType != "item"
            || ItemSourcePolicy.SourcesFor(plan.Quest, plan.Step) is not { } sources
        )
            return null;
        return NeedlessKill(sources, Choose(_places, sources, plan, out _));
    }

    private string? NeedlessKill(List<ItemSource> sources, List<ItemSource> chosen)
    {
        if (chosen.Find(IsFriendlyKill) is not { } victim)
            return null;
        var other = sources.Find(source =>
            !IsFriendlyKill(source)
            && !ItemSourcePolicy.IsGamble(source)
            && State.Gates.CanBecomeAvailable(source.Condition)
            && (
                source.QuestKey == null
                || _data.GetByStableKey(source.QuestKey)
                    is { HasSteps: true, CannotComplete: false } quest
                    && !State.IsFinished(quest)
            )
        );
        return other == null
            ? null
            : $"leads to killing {victim.Name} instead of {other.Type} {other.Name}";
    }

    /// <summary>The facts themselves, so that a mistake in the mod's own rule shows.</summary>
    private static bool IsFriendlyKill(ItemSource source) =>
        source.IsPeaceful || source.StandingLoss is { Count: > 0 };

    private static bool IsPoorWay(ItemSource source) =>
        (source.ChanceMax ?? source.Chance ?? source.DayChance ?? source.NightChance) is < 25;

    /// <summary>A quest that always pays the item and that the guide can lead through, or null.</summary>
    private string? SureWay(string item, RequirementResolution plan)
    {
        foreach (var (reward, paid) in _rewardItems)
        {
            if (
                paid != item
                || _data.GetByStableKey(reward.QuestKey) is not { HasSteps: true } quest
            )
                continue;
            if (quest.CannotComplete || State.IsFinished(quest) || quest == plan.Quest)
                continue;
            if (StepProgress.GetActiveStep(quest, State, _data) is not { Step: { } step } active)
                continue;
            var way = _resolver.Resolve(active.Quest, step, State.CurrentZone);
            // A quest that leads to something just as rare is no surer.
            if ((way.CanNavigate || way.Manual != null) && !LeadsToPoorWay(way))
                return quest.DisplayName;
        }
        return null;
    }

    private bool LeadsToPoorWay(RequirementResolution plan)
    {
        if (
            plan.Step.TargetType != "item"
            || ItemSourcePolicy.SourcesFor(plan.Quest, plan.Step) is not { } sources
        )
            return false;
        // Its own places, because the walk still needs those of its current step.
        var places = new SourcePlaces(_data, State.Gates, State.CountItemDelegate);
        var chosen = Choose(places, sources, plan, out _);
        // Without a place, the guide names random ways, which are no surer either.
        return chosen.TrueForAll(IsPoorWay);
    }

    private List<ItemSource> Choose(
        SourcePlaces places,
        List<ItemSource> sources,
        RequirementResolution plan,
        out SourcePlace? elsewhere
    )
    {
        places.Collect(sources, spawn =>
            State.Gates.IsSpawnAvailable(spawn) && plan.AvailableSpawns?.Contains(spawn) != false
        );
        if (places.Count == 0)
            places.CollectZones(sources);
        int hour = State.Gates.Facts.Hour;
        places.SelectHere(State.CurrentZone, hour, State.RouteCost);
        elsewhere = places.Here.Count > 0 ? null : places.Elsewhere(State.RouteCost, hour);
        return elsewhere != null
            ? [elsewhere.Source]
            : [.. places.Here.Select(here => here.Source)];
    }

    private static bool HasRandomSource(ItemSource source) =>
        ItemSourcePolicy.IsRandomSource(source) || source.Children?.Exists(HasRandomSource) == true;

    /// <summary>Put the item that the plan asks for into the planning table.</summary>
    private string? Furnish(RequirementResolution plan)
    {
        var atom = plan
            .Chain.LastOrDefault(link =>
                link.Atom?.Kind is GateAtomKind.PlanningSlotItem or GateAtomKind.RoomFurnished
            )
            ?.Atom;
        if (atom?.Slot == null)
            return Perform(plan.Quest, plan.Step);
        var icon = (ItemIcon)
            typeof(PlanningTableUI)
                .GetField(atom.Slot, BindingFlags.Public | BindingFlags.Instance)!
                .GetValue(GameData.PlanningUI)!;
        icon.MyItem = new Item { name = atom.Ref["item:".Length..] };
        State.Update();
        Refresh();
        return null;
    }

    /// <summary>Talk, hand in, kill or enter, and let the game react.</summary>
    private string? Perform(QuestEntry quest, QuestStep step)
    {
        var steps = quest.Steps!;
        var last = steps[^1];
        bool ends =
            !quest.CannotComplete
            && (step.Order == last.Order || last.OrGroup != null && step.OrGroup == last.OrGroup);
        bool starts =
            step.Order == steps[0].Order
            || step.OrGroup != null && step.OrGroup == steps[0].OrGroup;
        // One step can do both, such as entering a zone that ends the quest.
        if (ends)
        {
            var endings = (quest.Completion ?? [])
                .Where(ending =>
                    ending.SourceStableKey == step.TargetKey
                    // A script ends the quest once everything in it is done.
                    || ending.Method == "scripted"
                        && steps.TrueForAll(done =>
                            StepProgress.IsStepComplete(quest, done, State, _data)
                        )
                )
                .ToList();
            if (endings.Count == 0)
                return "the quest lists no such ending";
            if (!endings.Exists(ending => State.Gates.IsAvailable(ending.Condition)))
                return "the game refuses this ending now";
            Complete(quest);
            return null;
        }
        if (!starts || Game.Active.Contains(quest.DBName) || Game.Completed.Contains(quest.DBName))
            return "the step is done, but the guide can't tell";
        var openings = (quest.Acquisition ?? [])
            .Where(start =>
                start.SourceStableKey == step.TargetKey && start.Keyword == step.Keyword
            )
            .ToList();
        if (openings.Count == 0)
            return "the quest lists no such start";
        if (!openings.Exists(start => State.Gates.IsAvailable(start.Condition)))
            return "the giver doesn't offer the quest now";
        Start(quest);
        return null;
    }

    public void Accept(QuestEntry quest) => Start(quest);

    private void Start(QuestEntry quest)
    {
        // GameData.AssignQuest ignores quests the player has or had.
        if (Game.Completed.Contains(quest.DBName) || !Game.Active.Add(quest.DBName))
            return;
        State.OnQuestAssigned(quest.DBName);
        Refresh();
    }

    private void Complete(QuestEntry quest)
    {
        var sets = TakeItems(quest);
        Game.Active.Remove(quest.DBName);
        Game.Completed.Add(quest.DBName);
        _finished.Add(quest.DBName);
        State.OnQuestCompleted(quest.DBName);
        foreach (var reward in _rewards[quest.StableKey])
            if (reward.VariantKey == null || sets?.Contains(reward.VariantKey) != false)
                Give(_rewardItems[reward], 1);
        if (quest.StableKey == "quest:claimreliquary")
            Game.AccountClaimed = true;
        State.Update();
        Refresh();
        if (quest.Rewards?.NextQuestStableKey is { } next)
            if (_data.GetByStableKey(next) is { } nextQuest)
                Start(nextQuest);
        foreach (string name in quest.Rewards?.AlsoCompletes ?? [])
        foreach (var other in _data.All)
            if (
                (other.DisplayName == name || other.DBName == name)
                && !Game.Completed.Contains(other.DBName)
            )
                Complete(other);
    }

    /// <summary>
    /// Hand in the items. When the player holds several sets, one can be part
    /// of another, and the player picks the one that pays what is needed. The
    /// walk counts each of them. Returns the sets, or null without items.
    /// </summary>
    private HashSet<string?>? TakeItems(QuestEntry quest)
    {
        if (quest.RequiredItems is not { Count: > 0 })
            return null;
        var sets = quest
            .RequiredItems.GroupBy(item => item.VariantKey)
            .Where(set => set.All(item => State.CountItem(item.ItemStableKey) >= item.Quantity))
            .ToList();
        bool givesBack = quest.Steps!.Exists(step => step.GivesBack);
        foreach (
            var item in givesBack
                ? []
                : sets.SelectMany(set => set).DistinctBy(item => item.ItemStableKey)
        )
        {
            int left = item.Quantity;
            foreach (var slots in new[] { Game.Inventory, Game.Equipped })
            {
                int taken = Math.Min(left, slots.GetValueOrDefault(item.ItemStableKey));
                if (taken == 0)
                    continue;
                slots[item.ItemStableKey] -= taken;
                left -= taken;
            }
        }
        State.OnInventoryChanged();
        return [.. sets.Select(set => set.Key)];
    }

    private void Give(string item, int count)
    {
        Game.Inventory[item] = Game.Inventory.GetValueOrDefault(item) + count;
        State.OnInventoryChanged();
        Refresh();
    }

    private void MoveTo(string scene)
    {
        if (string.Equals(scene, State.CurrentZone, StringComparison.OrdinalIgnoreCase))
            return;
        State.OnSceneChanged(scene);
        Refresh();
    }

    private void Refresh() => _graph.Rebuild();
}
