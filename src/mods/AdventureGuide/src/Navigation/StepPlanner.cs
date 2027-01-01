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

    /// <summary>What to do at the place in the step's own words, or null without a place.</summary>
    public string? NextAction => Where.Scene == null ? null : Requirements.Step.Description;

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
    private bool _hasResolved;
    private int _revision;
    private int _stateVersion;

    // The state that the routes were last built for. The player can pick up a
    // key after navigation updated, and the tracker draws before its next update.
    private int _routesVersion;
    private bool _plannedOnOldRoutes;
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
        _stateVersion = _routesVersion = state.Version;
        _liveIds = new int[data.ActivationCharacters.Count];
    }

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

    /// <summary>Whether the routes know the player's current state.</summary>
    public bool HasCurrentRoutes => _routesVersion == _state.Version;

    /// <summary>Build the routes for the current state. Plans on the old ones no longer count.</summary>
    public void RebuildRoutes()
    {
        _graph.Rebuild();
        _routesVersion = _state.Version;
        if (!_plannedOnOldRoutes)
            return;
        _plannedOnOldRoutes = false;
        _revision++;
    }

    /// <summary>
    /// Look for characters and chests that a script brings or takes away, such
    /// as the chest after an arena round. Nothing else in the state changes with
    /// them. "liveId" names the closest living one, or 0 without one. Returns
    /// whether any of these changed.
    /// </summary>
    public bool ObserveScripted(Func<string, int> liveId)
    {
        bool changed = false;
        bool cameOrWent = false;
        for (int i = 0; i < _liveIds.Length; i++)
        {
            int id = liveId(_data.ActivationCharacters[i]);
            if (_liveIds[i] == id)
                continue;
            changed = true;
            cameOrWent |= _liveIds[i] == 0 || id == 0;
            _liveIds[i] = id;
        }
        if (cameOrWent)
        {
            _revision++;
            IsBehind = true;
        }
        return changed;
    }

    /// <summary>
    /// Start planning a list of quests. One changed plan is resolved per round,
    /// so that picking up an item never holds up a frame for all of them.
    /// </summary>
    public void BeginRound() => IsBehind = _hasResolved = false;

    /// <summary>The plan for a quest of the list, which may be from before the last change.</summary>
    public StepPlan PlanInRound(QuestEntry quest, QuestStep step)
    {
        KeepPlansOf(_state.CurrentZone);
        if (
            (_hasResolved || !HasCurrentRoutes)
            && _plans.TryGetValue((quest, step), out var known)
            && known.Revision != Revision
        )
        {
            IsBehind = true;
            return WithPlace(known.Requirements);
        }
        return Plan(quest, step);
    }

    /// <summary>The plan for a step that the player doesn't follow, with its place.</summary>
    public StepPlan Plan(QuestEntry quest, QuestStep step)
    {
        string scene = _state.CurrentZone;
        KeepPlansOf(scene);
        if (!_plans.TryGetValue((quest, step), out var plan) || plan.Revision != Revision)
        {
            _hasResolved = true;
            if (!HasCurrentRoutes)
                _plannedOnOldRoutes = IsBehind = true;
            plan = (
                NavigationResolutionPolicy.ExplainDeadEnd(
                    Resolve(quest, step, scene, null, null, out _, out _),
                    scene,
                    _graph.HasOpenExit(scene)
                ),
                Revision
            );
            _plans[(quest, step)] = plan;
        }
        return WithPlace(plan.Requirements);
    }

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
