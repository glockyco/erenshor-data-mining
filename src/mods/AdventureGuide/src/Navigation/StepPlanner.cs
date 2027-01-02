using AdventureGuide.Data;
using AdventureGuide.State;
using AdventureGuide.UI;
using UnityEngine;

namespace AdventureGuide.Navigation;

/// <summary>What to do for a quest's step, and where, as [NAV] would lead there.</summary>
internal sealed class StepPlan
{
    public readonly RequirementResolution Requirements;

    /// <summary>Where the item comes from, or null when the plan leads to none with a place.</summary>
    public readonly ItemSource? Source;
    public readonly StepDistance Where;

    public StepPlan(RequirementResolution requirements, ItemSource? source, StepDistance where)
    {
        Requirements = requirements;
        Source = source;
        Where = where;
    }
}

/// <summary>
/// Plans a step. Navigation, the tracker and the quest page all ask here, so
/// that they never name different things for the same quest.
/// </summary>
internal sealed class StepPlanner
{
    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly RequirementResolver _resolver;
    private readonly ZoneGraph _graph;
    private readonly Func<SourcePlaces, (SourcePlace Place, Vector3 Position)?> _nearest;
    private readonly Func<Vector3> _player;
    private readonly SourcePlaces _places;

    // Resolving takes milliseconds, so a plan is kept until something that it
    // rests on changes: the player's state, the routes or who stands in the
    // zone because of a script. The player's distance is always new.
    private readonly Dictionary<
        (QuestEntry Quest, QuestStep Step),
        (RequirementResolution Requirements, int Revision)
    > _plans = new();
    private string? _scene;
    private int _busyIn = -1;
    private int _revision;
    private int _stateVersion;

    private readonly string[] _observed;

    // Which scripted characters, chests and items that they leave are in the zone.
    private readonly int[] _liveIds;

    /// <summary>Whether the last round still used a plan from before the last change.</summary>
    public bool IsBehind { get; private set; }

    /// <summary>"nearest" picks the place that the arrow would lead to in this zone.</summary>
    public StepPlanner(
        GuideData data,
        QuestStateTracker state,
        RequirementResolver resolver,
        ZoneGraph graph,
        Func<SourcePlaces, (SourcePlace Place, Vector3 Position)?> nearest,
        Func<Vector3> player
    )
    {
        _data = data;
        _state = state;
        _resolver = resolver;
        _graph = graph;
        _nearest = nearest;
        _player = player;
        _places = new SourcePlaces(data, state.Gates, state.CountItemDelegate);
        _stateVersion = state.Version;
        _observed = data
            .ActivationCharacters.Concat(data.AwaitedCharacters)
            .Concat(data.AwaitedItems)
            .ToArray();
        _liveIds = new int[_observed.Length];
    }

    /// <summary>
    /// Whether this frame has already done something that takes milliseconds, such as a
    /// search for the arrow, a page or a row. What can wait takes another one.
    /// </summary>
    public bool IsBusy => _busyIn == Time.frameCount;

    public void Occupy() => _busyIn = Time.frameCount;

    /// <summary>Changes when a plan can come out differently than before.</summary>
    public int Revision
    {
        get
        {
            if (_stateVersion != _state.Version)
            {
                _stateVersion = _state.Version;
                _revision++;
            }
            return _revision;
        }
    }

    /// <summary>
    /// Look for characters and chests that a script brings or takes away, such
    /// as the chest after an arena round, and for the items in their bodies. Nothing else in the state changes with
    /// them. "liveId" names the closest living one, or 0 without one. Returns
    /// whether one came or went. Which of several is the closest changes no plan.
    /// </summary>
    public bool ObserveScripted(Func<string, int> liveId)
    {
        bool cameOrWent = false;
        for (int i = 0; i < _liveIds.Length; i++)
        {
            int id = liveId(_observed[i]);
            if (_liveIds[i] == id)
                continue;
            cameOrWent |= _liveIds[i] == 0 || id == 0;
            _liveIds[i] = id;
        }
        if (cameOrWent)
        {
            _revision++;
            IsBehind = true;
        }
        return cameOrWent;
    }

    /// <summary>
    /// The plans for a list of quests. A search can take milliseconds, so only one
    /// plan from before the last change is searched again, and none in a frame that
    /// is busy already. The one that has waited longest comes first, so each has
    /// its turn even when the next change comes before all are done.
    /// </summary>
    public void PlanRound(
        IReadOnlyList<(QuestEntry Quest, QuestStep Step)> wanted,
        Dictionary<QuestEntry, StepPlan> plans
    )
    {
        KeepPlansOf(_state.CurrentZone);
        int behind = 0;
        (QuestEntry, QuestStep) oldest = default;
        int oldestRevision = int.MaxValue;
        for (int i = 0; i < wanted.Count; i++)
        {
            // Nothing can stand in for a plan that was never made.
            if (!_plans.TryGetValue(wanted[i], out var known))
                Search(wanted[i]);
            else if (known.Revision != Revision)
            {
                behind++;
                if (known.Revision < oldestRevision)
                    (oldest, oldestRevision) = (wanted[i], known.Revision);
            }
        }
        if (behind > 0 && !IsBusy)
        {
            Search(oldest);
            behind--;
        }
        IsBehind = behind > 0;
        for (int i = 0; i < wanted.Count; i++)
            plans[wanted[i].Quest] = WithPlace(_plans[wanted[i]].Requirements);
    }

    /// <summary>The plan for a step that the player doesn't follow, with its place.</summary>
    public StepPlan Plan(QuestEntry quest, QuestStep step)
    {
        KeepPlansOf(_state.CurrentZone);
        if (!_plans.TryGetValue((quest, step), out var plan) || plan.Revision != Revision)
            Search((quest, step));
        return WithPlace(_plans[(quest, step)].Requirements);
    }

    private void Search((QuestEntry Quest, QuestStep Step) wanted)
    {
        string scene = _state.CurrentZone;
        _plans[wanted] = (
            NavigationResolutionPolicy.ExplainDeadEnd(
                Resolve(wanted.Quest, wanted.Step, scene, null, null, out _, out _),
                scene,
                _graph.HasOpenExit(scene)
            ),
            Revision
        );
    }

    /// <summary>Another character may come, whose rows must not show the plans of this one.</summary>
    public void Forget() => _plans.Clear();

    private void KeepPlansOf(string scene)
    {
        if (_scene == scene)
            return;
        _plans.Clear();
        _scene = scene;
    }

    private StepPlan WithPlace(RequirementResolution requirements)
    {
        var where = Locate(requirements, out var source);
        return new StepPlan(requirements, source, where);
    }

    /// <summary>
    /// What the step needs. "selection" holds the source that the player picked
    /// for the followed step.
    /// </summary>
    public RequirementResolution Resolve(
        QuestEntry quest,
        QuestStep step,
        string scene,
        SourceNavigationSelection? selection,
        ZoneLineEntry? pinnedLine,
        out QuestStep activeStep,
        out QuestEntry activeQuest
    )
    {
        Occupy();
        // A manual source must be resolved before automatic quest-reward unwrapping.
        (activeStep, activeQuest) =
            selection?.IsFor(quest, step) == true
                ? (step, quest)
                : StepProgress.ResolveActiveStep(step, quest, _state, _data);
        var result = selection?.Resolve(_resolver, activeQuest, activeStep, scene, pinnedLine)
            ?? _resolver.Resolve(activeQuest, activeStep, scene, pinnedLine);
        return !ReferenceEquals(activeStep, step) && result.Chain.Count > 0
            ? NavigationResolutionPolicy.StartingWith(result, step.TargetName ?? step.Description)
            : result;
    }

    private StepDistance Locate(RequirementResolution plan, out ItemSource? source)
    {
        source = null;
        if (!plan.CanNavigate)
            return StepDistance.Unknown;
        var step = plan.Step;
        if (plan.Activation is { } activation)
        {
            source = step.Sources is { Count: > 0 } sources ? sources[0] : null;
            return At(
                plan.SelectedSpawn!.Scene,
                new Vector3(activation.X, activation.Y, activation.Z)
            );
        }
        if (step.Location is { } location)
            return At(location.Scene, new Vector3(location.X, location.Y, location.Z));
        switch (step.TargetType)
        {
            case "character":
                return LocateCharacter(plan);
            case "item" when ItemSourcePolicy.SourcesFor(plan.Quest, step) is { } sources:
                return LocateItem(plan, sources, out source);
            default:
                string? scene = plan.SelectedScene
                    ?? _graph.SceneOf(step.TargetKey)
                    ?? StepSceneResolver.ResolveScene(plan.Quest, step, _data);
                return scene == null ? StepDistance.Unknown
                    : IsHere(scene) ? new StepDistance(scene, float.MaxValue)
                    : StepDistance.Elsewhere(scene);
        }
    }

    private StepDistance LocateCharacter(RequirementResolution plan)
    {
        if (
            plan.Step.TargetKey == null
            || !_data.CharacterSpawns.TryGetValue(plan.Step.TargetKey, out var spawns)
        )
            return StepDistance.Unknown;
        var best = StepDistance.Unknown;
        int bestCost = int.MaxValue;
        foreach (var spawn in spawns)
        {
            if (!NavigationResolutionPolicy.IsSelectedSpawn(plan, spawn, _state.Gates))
                continue;
            if (IsHere(spawn.Scene))
            {
                var here = At(spawn.Scene, new Vector3(spawn.X, spawn.Y, spawn.Z));
                if (!best.InCurrentZone || here.Meters < best.Meters)
                    best = here;
                continue;
            }
            int cost = _state.RouteCost(spawn.Scene);
            if (best.InCurrentZone || best.Scene != null && cost >= bestCost)
                continue;
            best = StepDistance.Elsewhere(spawn.Scene);
            bestCost = cost;
        }
        return best;
    }

    private StepDistance LocateItem(
        RequirementResolution plan,
        List<ItemSource> sources,
        out ItemSource? source
    )
    {
        source = null;
        int hour = _state.Gates.Facts.Hour;
        _places.Collect(sources, spawn =>
            NavigationResolutionPolicy.IsSelectedSpawn(plan, spawn, _state.Gates)
        );
        if (_places.Count == 0)
            _places.CollectZones(sources);
        _places.SelectHere(_state.CurrentZone, hour, _state.RouteCost);
        if (_nearest(_places) is not var (place, position))
        {
            if (_places.Elsewhere(_state.RouteCost, hour) is not { } elsewhere)
                return StepDistance.Unknown;
            source = elsewhere.Source;
            return StepDistance.Elsewhere(elsewhere.Scene);
        }
        source = place.Source;
        return place.Kind != SourcePlaceKind.Zone
            ? At(place.Scene, position)
            : new StepDistance(
                place.Scene,
                float.MaxValue,
                source.Type == "fishing" ? SourceListText.FishingStatus(source, hour) : null
            );
    }

    private bool IsHere(string scene) =>
        string.Equals(scene, _state.CurrentZone, StringComparison.OrdinalIgnoreCase);

    private StepDistance At(string scene, Vector3 position)
    {
        if (!IsHere(scene))
            return StepDistance.Elsewhere(scene);
        var player = _player();
        return new StepDistance(
            scene,
            NavigationPolicy.EuclideanDistance(
                player.x,
                player.y,
                player.z,
                position.x,
                position.y,
                position.z
            )
        );
    }
}
