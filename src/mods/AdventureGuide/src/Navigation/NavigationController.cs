using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;
using UnityEngine;
using UnityEngine.AI;

namespace AdventureGuide.Navigation;

/// <summary>
/// Resolves quest steps to navigation targets and manages the active
/// navigation state. Uses EntityRegistry for O(1) live NPC lookups
/// (closest alive NPC by display name), falling back to static spawn
/// data from the guide JSON.
/// </summary>
public sealed class NavigationController
{
    private readonly GuideData _data;
    private readonly EntityRegistry _entities;
    private readonly QuestStateTracker _state;
    private readonly Func<string, int> _countItem;
    private readonly SpawnTimerTracker _timers;
    private readonly MiningNodeTracker _miningTracker;
    private readonly LootScanner _lootScanner;
    private readonly GroundPickups _pickups;
    private readonly ZoneGraph _zoneGraph;
    private readonly RequirementResolver _requirements;
    private readonly StepPlanner _planner;
    private readonly Func<string, int> _scriptedLiveId;

    /// <summary>
    /// Whether offerings, won fights or spoken words bring characters or chests into this
    /// zone. Few zones have any.
    /// </summary>
    private bool _hasScripted;

    /// <summary>
    /// Whether the character lives in this zone, or the item that the step needs from it
    /// lies here in a body or a chest. Nobody has to win a fight for it then.
    /// </summary>
    private bool IsThere(string character, string? item) =>
        _entities.FindClosest(character, GetPlayerPosition() ?? Vector3.zero) != null
        || item != null && _lootScanner.Holds(item);

    private bool IsOfferingCharacterLive(string key) =>
        _entities.FindClosestScripted(key, GetPlayerPosition() ?? Vector3.zero) != null;

    /// <summary>The state and the zone that the target was last resolved for.</summary>
    private (int Version, string? Scene) _renewedFor;
    private string? _lastResolvedScene;
    private readonly HashSet<string> _reportedResolutionErrors = new(
        StringComparer.OrdinalIgnoreCase
    );

    // What the player has chosen for a step: a character that it needs, a source or a
    // zone line. A choice rests while another step is current, such as when its items
    // are on the cursor for a moment, and only the player's next choice ends it.
    private (QuestStep Step, IReadOnlyList<RequirementLink> Advisories)? _chosenCharacter;
    private (ZoneLineEntry Line, string? QuestKey, int StepOrder)? _chosenLine;

    /// <summary>The zone that the chosen line was to lead to. The line ends when the target leaves it.</summary>
    private string? _chosenLineGoal;
    private readonly SourceNavigationSelection _sourceSelection = new();

    public RequirementResolution? Requirements { get; private set; }
    private (QuestStep Step, IReadOnlyList<RequirementLink> Advisories)? NavigationOverride =>
        _chosenCharacter?.Step.Order == _originStepOrder ? _chosenCharacter : null;
    public string? RequirementCharacterKey => NavigationOverride?.Step.TargetKey;
    public string? NextActionLabel =>
        SelectedSourceSummary ?? (Target == null ? null : _resolvedStep?.Description);
    public ZoneLineEntry? ChosenEntryLine => _chosenEntryLine ?? Requirements?.EntryLine;

    public ZoneGraph.Destination? ResolveDestination(ZoneLineEntry line) =>
        _zoneGraph.ResolveDestination(line);

    public string? GetZoneLineDestinationDisplay(ZoneLineEntry line)
    {
        var destination = ResolveDestination(line);
        if (!destination.HasValue)
            return null;
        return _data.ZoneLineDestinationContexts.ContainsKey(line.StableKey)
            ? _data.GetZoneDisplayName(destination.Value.Scene)
            : line.DestinationDisplay;
    }

    private bool CanUseZoneLine(ZoneLineEntry line) =>
        ResolveDestination(line).HasValue
        && NavigationResolutionPolicy.CanUseZoneLine(line, _state.Gates);

    public ItemSource? SelectedItemSource { get; private set; }
    public SourceChoice? ChosenSourceChoice => _sourceSelection.Choice;
    public string? SelectedSourceSummary { get; private set; }
    public string? SelectedSourceLocation { get; private set; }
    public string? SelectedSourceOdds { get; private set; }
    public string? SelectedSourceTiming =>
        SelectedItemSource == null
            ? null
            : UI.SourceListText.Timing(SelectedItemSource, GameData.Time.hour);

    private void SetSelectedSource(ItemSource? source)
    {
        if (ReferenceEquals(source, SelectedItemSource))
            return;
        SelectedItemSource = source;
        SelectedSourceSummary =
            source == null
                ? null
                : "Next: "
                    + UI.SourceListText.Action(
                        source,
                        Requirements?.Step is { TargetType: "item" } step ? step.TargetName : null
                    );
        SelectedSourceLocation = source == null ? null : UI.SourceListText.Location(source);
        SelectedSourceOdds =
            source?.Type == "fishing" ? UI.SourceListText.OptionOdds(source) : null;
    }

    public string CurrentScene => _state.CurrentZone;
    public QuestEntry? OriginQuest =>
        _originQuestKey == null ? null : _data.GetByDBName(_originQuestKey);
    public QuestStep? OriginStep
    {
        get
        {
            var steps = OriginQuest?.Steps;
            if (steps != null)
                foreach (var step in steps)
                    if (step.Order == _originStepOrder)
                        return step;
            return null;
        }
    }

    // ── Cross-zone routing cache ──────────────────────────────────
    private ZoneLineEntry? _cachedZoneLine;
    private ZoneLineEntry? _pinnedZoneLine;
    private ZoneLineEntry? _chosenEntryLine;
    private Vector3 _lastCrossZoneCalcPos;
    private string? _navigationScene;
    private bool _cachedRouteLocked;
    private readonly UnroutableRoute _unroutableRoute = new();
    private const float CrossZoneRecalcDistance = 10f;
    private readonly List<ZoneLineAccess> _cachedHopAccess = new();
    private string? _cachedHopScene;
    private string? _cachedNextHopZoneKey;
    private ZoneLineEntry? _cachedEntryLine;
    private WaypointTargetState? _cachedWaypointTarget;

    private readonly struct WaypointTargetState
    {
        private readonly NavigationTarget.Kind _kind;
        private readonly Vector3 _position;
        private readonly string _scene;
        private readonly string? _source;
        private readonly string _quest;
        private readonly int _step;
        private readonly string _origin;
        private readonly int _originStep;

        public WaypointTargetState(NavigationTarget target)
        {
            _kind = target.TargetKind;
            _position = target.Position;
            _scene = target.Scene;
            _source = target.SourceId;
            _quest = target.QuestKey;
            _step = target.StepOrder;
            _origin = target.OriginQuestKey;
            _originStep = target.OriginStepOrder;
        }

        public bool Matches(NavigationTarget target) =>
            _kind == target.TargetKind
            && _position == target.Position
            && _step == target.StepOrder
            && _originStep == target.OriginStepOrder
            && string.Equals(_scene, target.Scene, StringComparison.OrdinalIgnoreCase)
            && string.Equals(_source, target.SourceId, StringComparison.OrdinalIgnoreCase)
            && string.Equals(_quest, target.QuestKey, StringComparison.OrdinalIgnoreCase)
            && string.Equals(_origin, target.OriginQuestKey, StringComparison.OrdinalIgnoreCase);
    }

    private readonly struct CrossZoneApproach
    {
        public string? NextHopZoneKey { get; }
        public ZoneLineEntry? EntryLine { get; }
        public ZoneLineEntry? FixedLine { get; }
        public bool IsLocked { get; }
        public bool PlacementUnreachable { get; }

        public CrossZoneApproach(
            string? nextHopZoneKey,
            ZoneLineEntry? entryLine,
            ZoneLineEntry? fixedLine,
            bool isLocked,
            bool placementUnreachable = false
        )
        {
            NextHopZoneKey = nextHopZoneKey;
            EntryLine = entryLine;
            FixedLine = fixedLine;
            IsLocked = isLocked;
            PlacementUnreachable = placementUnreachable;
        }
    }

    // ── Item source navigation state ──────────────────────────────

    /// <summary>Every place that yields the current item step's item.</summary>
    private readonly SourcePlaces _places;

    /// <summary>The place the arrow leads to, or null when the target is no item source.</summary>
    private SourcePlace? _place;

    /// <summary>Whether <see cref="_places"/> were chosen by daylight, when other fish bite.</summary>
    private bool _placesByDay;
    private readonly Func<string, int> _routeCost;

    /// <summary>Item names the navigated quest still needs; refilled every frame.</summary>
    private readonly HashSet<string> _neededItems = new(System.StringComparer.OrdinalIgnoreCase);

    /// <summary>Origin identity for the current NavigateTo call chain.</summary>
    private string? _originQuestKey;
    private int _originStepOrder;

    /// <summary>
    /// Whether the player picked a step other than the current one. Without
    /// that, navigation follows the quest's current step.
    /// </summary>
    private bool _pinnedStep;
    private QuestStep? _resolvedStep;
    private bool _navigatingTreasure;

    /// <summary>
    /// Whether the hunt leads because the step has no other source. Then it ends with the
    /// step, unless the player began the hunt last. A hunt that leads by itself or by a
    /// click has no requirements.
    /// </summary>
    private bool HuntServesStep => _navigatingTreasure && Requirements != null;
    private readonly TreasureHuntNavigation _treasureHunt = new();

    // ── Per-character config persistence ──────────────────────────
    private IConfigValue<string>? _navQuestEntry;
    private IConfigValue<int>? _navStepEntry;
    private IConfigValue<string>? _navTargetEntry;
    private int _boundSlotIndex = -1;

    /// <summary>Throttle for multi-source closest-spawn resolution.</summary>
    private float _sourceRescanTimer;
    private const float SourceRescanInterval = 0.25f;

    /// <summary>Where the player stood when the nearest spawn point was last chosen, which searches paths.</summary>
    private Vector3? _spawnPickedAt;
    private const float SpawnPickDistance = 10f;

    // Scratch path for reachability checks — avoids allocation per candidate
    private readonly NavMeshPath _scratchPath = new();

    /// <summary>Currently active navigation target, or null if not navigating.</summary>
    public NavigationTarget? Target { get; private set; }

    /// <summary>Distance from player to current target. Updated each frame via Update().</summary>
    public float Distance { get; private set; }

    /// <summary>World-space direction from player to target (normalized). Zero if no target.</summary>
    public Vector3 Direction { get; private set; }

    /// <summary>
    /// When navigating cross-zone, this holds the zone line we're routing through.
    /// Null when navigating within the current zone.
    /// </summary>
    public NavigationTarget? ZoneLineWaypoint { get; private set; }

    /// <summary>What to do when the way on is no zone line, such as using an item.</summary>
    public string? RouteInstruction { get; private set; }

    internal RequirementResolver Resolver => _requirements;

    public NavigationController(
        GuideData data,
        EntityRegistry entities,
        QuestStateTracker state,
        SpawnTimerTracker timers,
        MiningNodeTracker miningTracker,
        LootScanner lootScanner,
        GroundPickups pickups
    )
    {
        _data = data;
        _entities = entities;
        _state = state;
        _countItem = state.CountItemDelegate;
        _timers = timers;
        _miningTracker = miningTracker;
        _lootScanner = lootScanner;
        _pickups = pickups;
        _zoneGraph = new ZoneGraph(data, state.Gates, () => state.Version);
        _routeCost = scene => _zoneGraph.RouteCost(_state.CurrentZone, scene);
        state.RouteCost = _routeCost;
        _places = new SourcePlaces(data, state.Gates, _countItem);
        _requirements = new RequirementResolver(
            data,
            state.Gates,
            _zoneGraph,
            CurrentRequirementStep,
            IsOfferingCharacterLive,
            (quest, step) => StepProgress.QuestThatAsksFor(quest, step, _state, _data),
            IsThere
        );
        _planner = new StepPlanner(data, state, _requirements, _zoneGraph, NearestPlace, () =>
            GetPlayerPosition() ?? Vector3.zero
        );
        _scriptedLiveId = key =>
        {
            if (data.AwaitedItems.Contains(key))
                return lootScanner.Holds(key) ? 1 : 0;
            var at = GetPlayerPosition() ?? Vector3.zero;
            var npc = data.AwaitedCharacters.Contains(key)
                ? _entities.FindClosest(key, at)
                : _entities.FindClosestScripted(key, at);
            return npc != null ? npc.GetInstanceID() : 0;
        };
    }

    /// <summary>What [NAV] would do for a step that the player doesn't follow.</summary>
    internal StepPlanner Planner => _planner;

    internal UI.Guidance Explain(
        RequirementResolution? requirements,
        ItemSource? source,
        QuestEntry? origin,
        QuestStep? originStep
    ) => UI.Guidance.For(requirements, source, origin, originStep, _data);

    /// <summary>
    /// Start a new navigation session from a quest step. Records the
    /// quest+step as origin identity (for IsNavigating), then resolves
    /// through sub-quests and sets the navigation target.
    /// </summary>
    public bool NavigateTo(QuestStep step, QuestEntry quest, string currentScene)
    {
        ForgetChoices();
        _treasureHunt.Drop();
        SelectStep(quest, step);
        return ResolveAndLead(step, quest, currentScene);
    }

    /// <summary>How often the player has chosen where to go. The tracker then looks again.</summary>
    public int Choices { get; private set; }

    /// <summary>
    /// For a click, which comes while the windows are drawn. The tracker may be
    /// drawn after it in the same frame and shows the distance.
    /// </summary>
    private bool ResolveAndLead(QuestStep step, QuestEntry quest, string currentScene)
    {
        Choices++;
        bool navigated = ResolveAndNavigate(step, quest, currentScene);
        Lead(currentScene);
        return navigated;
    }

    private void SelectStep(QuestEntry quest, QuestStep step)
    {
        _originQuestKey = quest.DBName;
        _originStepOrder = step.Order;
        _pinnedStep = StepProgress.GetCurrentStep(quest, _state, _data)?.Order != step.Order;
        HasUnsavedChoice = true;
    }

    /// <summary>Choose an acquisition while allowing its actual placements to be resolved.</summary>
    public bool NavigateToSource(
        SourceChoice choice,
        QuestStep step,
        QuestEntry quest,
        string currentScene
    )
    {
        if (!_sourceSelection.Select(choice, step, quest))
            return false;
        _chosenCharacter = null;
        _chosenLine = null;
        _treasureHunt.Drop();
        SelectStep(quest, step);
        return ResolveAndLead(step, quest, currentScene);
    }

    public bool NavigateToRequirementCharacter(
        string characterKey,
        string displayName,
        string currentScene
    )
    {
        var quest = OriginQuest;
        if (quest == null)
            return false;
        var advisoryContext = NavigationResolutionPolicy.CaptureAdvisories(Requirements);
        var step = new QuestStep
        {
            Order = _originStepOrder,
            Action = "kill",
            Description = displayName,
            TargetType = "character",
            TargetKey = characterKey,
            TargetName = displayName,
        };
        _chosenCharacter = (step, advisoryContext);
        return ResolveAndLead(step, quest, currentScene);
    }

    private QuestStep? CurrentRequirementStep(QuestEntry quest, string? variant) =>
        StepProgress.GetRequirementStep(
            quest,
            _state,
            _data,
            _requirements.BuildAcquisitionStep,
            variant
        );

    /// <summary>
    /// Follow the live hunt for a step that lists treasure chests. Ordinary
    /// routing leads to the hunt's zone until the dig position is known.
    /// </summary>
    public bool NavigateToTreasureHunt(string questKey, int stepOrder)
    {
        if (!_state.TreasureHunt.State.Active)
            return false;
        ForgetChoices();
        _treasureHunt.Drop();
        _originQuestKey = questKey;
        _originStepOrder = stepOrder;
        _pinnedStep = false;
        HasUnsavedChoice = true;
        EngageTreasureHunt(questKey, stepOrder);
        Choices++;
        Lead(_state.CurrentZone);
        return true;
    }

    /// <summary>Follow the live hunt; see <see cref="TreasureHuntNavigation"/>.</summary>
    internal void OnTreasureHuntChanged(TreasureHuntChange change)
    {
        string scene = _state.CurrentZone;
        switch (change)
        {
            case TreasureHuntChange.Started:
                if (_navigatingTreasure)
                {
                    RetargetTreasureHunt();
                    return;
                }
                LeadToHunt(scene);
                return;
            case TreasureHuntChange.Updated:
                if (_navigatingTreasure)
                    RetargetTreasureHunt();
                return;
            case TreasureHuntChange.Ended:
                EndTreasureHunt(scene);
                return;
        }
    }

    /// <summary>Lead to the hunt that the player began last, for the followed step or beside it.</summary>
    private void LeadToHunt(string scene)
    {
        // A step whose only sources are treasure chests leads to the hunt itself.
        bool serves = _originQuestKey != null && ResolveOrigin(scene) && _navigatingTreasure;
        if (!serves)
        {
            _treasureHunt.Pause(_originQuestKey, _originStepOrder);
            _originQuestKey = null;
            _originStepOrder = 0;
            EngageTreasureHunt("", 0);
        }
        _treasureHunt.Begin();
    }

    private void EndTreasureHunt(string scene)
    {
        switch (_treasureHunt.OnEnded(_navigatingTreasure, _originQuestKey != null))
        {
            case TreasureHuntEndAction.RestorePaused:
                _treasureHunt.TryTakePaused(out var questKey, out int stepOrder);
                _originQuestKey = questKey;
                _originStepOrder = stepOrder;
                HasUnsavedChoice = true;
                goto case TreasureHuntEndAction.ResolveSelection;
            case TreasureHuntEndAction.ResolveSelection:
                // First, because resolving can end with an explanation instead of a target.
                ResetTargetState();
                ResolveOrigin(scene);
                return;
            case TreasureHuntEndAction.Clear:
                Clear();
                return;
            default:
                _treasureHunt.Drop();
                return;
        }
    }

    private void EngageTreasureHunt(string questKey, int stepOrder)
    {
        ResetTargetState();
        _navigatingTreasure = true;
        SetTreasureTarget(questKey, stepOrder);
    }

    private void RetargetTreasureHunt()
    {
        if (Target != null)
            SetTreasureTarget(Target.QuestKey, Target.StepOrder);
    }

    /// <summary>Resolve the selected step again, keeping it selected.</summary>
    private bool ResolveOrigin(string currentScene, bool preserveCrossZoneCache = false)
    {
        var quest = _originQuestKey != null ? _data.GetByDBName(_originQuestKey) : null;
        if (quest?.Steps == null)
            return false;
        if (_state.IsFinished(quest))
        {
            Clear();
            return false;
        }
        int order = NavigationResolutionPolicy.SelectOriginStepOrder(
            quest,
            _originStepOrder,
            ref _pinnedStep,
            _state,
            _data
        );
        if (order <= 0)
        {
            Clear();
            return false;
        }
        SetOriginStepOrder(order);
        if (NavigationOverride is { } navigationOverride)
            return ResolveAndNavigate(
                navigationOverride.Step,
                quest,
                currentScene,
                preserveCrossZoneCache
            );
        foreach (var step in quest.Steps)
        {
            if (step.Order == _originStepOrder)
                return ResolveAndNavigate(step, quest, currentScene, preserveCrossZoneCache);
        }
        return false;
    }

    private void SetOriginStepOrder(int order)
    {
        if (_originStepOrder == order)
            return;
        _originStepOrder = order;
        HasUnsavedChoice = true;
    }

    private void SetTreasureTarget(string questKey, int stepOrder)
    {
        var hunt = _state.TreasureHunt.State;
        InvalidateCrossZoneCache();
        Target = MakeTarget(
            hunt.HasLocation ? NavigationTarget.Kind.Position : NavigationTarget.Kind.Zone,
            new Vector3(hunt.X, hunt.Y, hunt.Z),
            TreasureHuntState.DisplayName,
            hunt.Scene,
            questKey,
            stepOrder,
            TreasureHuntState.SourceId
        );
    }

    internal static NavigationTarget CreateFixedPositionTarget(
        QuestStep step,
        QuestEntry quest,
        string originQuestKey,
        int originStepOrder
    )
    {
        var spec = NavigationPolicy.CreateFixedPositionTargetSpec(
            step,
            quest,
            originQuestKey,
            originStepOrder
        );
        return new NavigationTarget(
            NavigationTarget.Kind.Position,
            new Vector3(spec.X, spec.Y, spec.Z),
            spec.DisplayName,
            spec.Scene,
            spec.QuestKey,
            spec.StepOrder,
            spec.SourceId,
            spec.OriginQuestKey,
            spec.OriginStepOrder
        );
    }

    /// <summary>
    /// Resolve a step through sub-quests and set the navigation target.
    /// Does not change origin identity — used by both NavigateTo (after setting
    /// origin) and auto-advance (which preserves the existing origin).
    /// </summary>
    private bool ResolveAndNavigate(
        QuestStep step,
        QuestEntry quest,
        string currentScene,
        bool preserveCrossZoneCache = false
    )
    {
        bool navigated = ResolveOnce(step, quest, currentScene, preserveCrossZoneCache);
        if (
            _chosenLineGoal == null
            || Target == null
            || Target.Scene == _chosenLineGoal
            || ChosenLineHere(currentScene) == null
        )
            return navigated;
        // It would lead away from the new target, and back here again and again.
        _chosenLine = null;
        _chosenLineGoal = null;
        return ResolveOnce(step, quest, currentScene, preserveCrossZoneCache: false);
    }

    private bool ResolveOnce(
        QuestStep step,
        QuestEntry quest,
        string currentScene,
        bool preserveCrossZoneCache
    )
    {
        var pinnedLine = ChosenLineHere(currentScene);
        _renewedFor = (_state.Version, currentScene);
        bool sameResolutionScene = string.Equals(
            _lastResolvedScene,
            currentScene,
            StringComparison.OrdinalIgnoreCase
        );
        _lastResolvedScene = currentScene;
        try
        {
            var result = _planner.Resolve(
                quest,
                step,
                currentScene,
                _sourceSelection,
                pinnedLine,
                out var activeStep,
                out var activeQuest
            );
            if (NavigationOverride is { } navigationOverride)
                result = NavigationResolutionPolicy.PreserveAdvisories(
                    result,
                    navigationOverride.Advisories
                );
            bool sameOrigin =
                sameResolutionScene
                && Target != null
                && IsMatch(
                    Target.OriginQuestKey,
                    Target.OriginStepOrder,
                    _originQuestKey ?? quest.DBName,
                    _originStepOrder
                );
            if (
                preserveCrossZoneCache
                && !_navigatingTreasure
                && NavigationResolutionPolicy.CanReuseEndpoint(
                    Requirements,
                    result,
                    sameOrigin,
                    ContainsItemUse(ItemSourcePolicy.SourcesFor(activeQuest, activeStep))
                )
            )
            {
                Requirements = result;
                _resolvedStep = result.Step;
                // Which places compete also rests on level, standings and routes.
                if (
                    _places.Count == 0
                    || ResolveItemTarget(result.Step, result.Quest, currentScene)
                )
                    return true;
            }
            ResetTargetState(preserveCrossZoneCache);
            Requirements = result;
            if (!result.CanNavigate)
            {
                Requirements = NavigationResolutionPolicy.ExplainDeadEnd(
                    result,
                    currentScene,
                    _zoneGraph.HasOpenExit(currentScene)
                );
                InvalidateCrossZoneCache();
                return false;
            }
            if (
                NavigationResolutionPolicy.SameStep(
                    result.Quest,
                    result.Step,
                    activeQuest,
                    activeStep
                )
            )
                _pinnedZoneLine = pinnedLine;
            bool navigated = ResolveEndpoint(result.Step, result.Quest, currentScene);
            Requirements = navigated
                ? result
                : NavigationResolutionPolicy.WithMessage(
                    result,
                    result.Message ?? "The guide knows no open way there yet."
                );
            if (!navigated)
                InvalidateCrossZoneCache();
            return navigated;
        }
        catch (Exception error)
        {
            ResetTargetState();
            if (_reportedResolutionErrors.Add(quest.DBName))
                AdventureGuideLog.Current.LogError(
                    $"Cannot resolve navigation for {quest.DisplayName}",
                    error
                );
            Requirements = new RequirementResolution(
                quest,
                step,
                false,
                "Navigation requirements could not be resolved.",
                Array.Empty<RequirementLink>(),
                Array.Empty<GateAtom>()
            );
            return false;
        }
        finally
        {
            if (preserveCrossZoneCache)
                RevalidateCrossZoneCache(currentScene);
        }
    }

    private bool ResolveEndpoint(QuestStep step, QuestEntry quest, string currentScene)
    {
        if (step.Action == "complete_quest")
            return false;

        _resolvedStep = step;

        if (Requirements?.Activation is { } activation)
        {
            var spawn = Requirements.SelectedSpawn!;
            var live =
                activation.LiveCharacter == null
                    ? null
                    : _entities.FindClosestScripted(
                        activation.LiveCharacter,
                        GetPlayerPosition() ?? Vector3.zero
                    );
            if (step.Sources is { Count: > 0 })
                SetSelectedSource(step.Sources[0]);
            Target = MakeTarget(
                live != null ? NavigationTarget.Kind.Character : NavigationTarget.Kind.Position,
                live != null
                    ? live.transform.position
                    : new Vector3(activation.X, activation.Y, activation.Z),
                activation.Instruction ?? step.TargetName ?? step.Description,
                spawn.Scene,
                quest.DBName,
                step.Order,
                activation.LiveCharacter
            );
            return true;
        }
        if (step.Location != null)
        {
            Target = CreateFixedPositionTarget(
                step,
                quest,
                _originQuestKey ?? quest.DBName,
                _originStepOrder
            );
            return true;
        }

        if (step.TargetKey == null)
            return false;

        if (
            step.TargetType == "character"
            && _state.Gates.IsCharacterAvailable(step.TargetKey)
            && (
                Requirements?.SelectedScene == null
                || string.Equals(
                    Requirements.SelectedScene,
                    currentScene,
                    StringComparison.OrdinalIgnoreCase
                )
            )
        )
        {
            var playerPos = GetPlayerPosition();
            if (playerPos.HasValue)
            {
                var liveNpc = _entities.FindClosest(step.TargetKey, playerPos.Value);
                if (liveNpc != null)
                {
                    Target = MakeTarget(
                        NavigationTarget.Kind.Character,
                        liveNpc.transform.position,
                        WithCharacterUnlockText(
                            step.TargetName ?? step.Description,
                            step.TargetKey
                        ),
                        currentScene,
                        quest.DBName,
                        step.Order,
                        step.TargetKey
                    );
                    return true;
                }
            }
        }

        return step.TargetType switch
        {
            "character" => ResolveCharacterTarget(step, quest, currentScene),
            "zone" => ResolveZoneTarget(step, quest, currentScene),
            "item" => ResolveItemTarget(step, quest, currentScene),
            _ => false,
        };
    }

    /// <summary>Pin a specific zone line for cross-zone routing, overriding auto-selection.</summary>
    public void PinZoneLine(ZoneLineEntry zoneLine)
    {
        if (!CanUseZoneLine(zoneLine))
            return;
        _pinnedZoneLine = zoneLine;
        _chosenLine = (zoneLine, _originQuestKey, _originStepOrder);
        _chosenLineGoal = null;
        Choices++;
        InvalidateCrossZoneCache();
        if (_originQuestKey != null)
            ResolveOrigin(_state.CurrentZone, preserveCrossZoneCache: true);
        _chosenLineGoal = Target?.Scene;
        Lead(_state.CurrentZone);
    }

    private ZoneLineEntry? ChosenLineHere(string scene) =>
        _chosenLine is var (line, questKey, stepOrder)
        && questKey == _originQuestKey
        && stepOrder == _originStepOrder
        && string.Equals(line.Scene, scene, StringComparison.OrdinalIgnoreCase)
        && CanUseZoneLine(line)
            ? line
            : null;

    private void ForgetChoices()
    {
        _chosenCharacter = null;
        _chosenLine = null;
        _sourceSelection.Clear();
    }

    /// <summary>End the navigation session entirely.</summary>
    public void Clear()
    {
        _treasureHunt.Drop();
        ForgetChoices();
        ResetTargetState();
        _originQuestKey = null;
        _originStepOrder = 0;
        _pinnedStep = false;
        HasUnsavedChoice = true;
    }

    /// <summary>Hide navigation without erasing the outgoing character's save.</summary>
    public void SuspendForMenu()
    {
        SavePerCharacter();
        _planner.Forget();
        _treasureHunt.Drop();
        ForgetChoices();
        ResetTargetState();
        _originQuestKey = null;
        _originStepOrder = 0;
        _pinnedStep = false;
        _navQuestEntry = null;
        _navStepEntry = null;
        _navTargetEntry = null;
        _boundSlotIndex = -1;
    }

    // ── Per-character persistence ─────────────────────────────────

    /// <summary>
    /// Bind per-character config entries and restore the saved navigation
    /// target (if any). Call after character login. On zone transitions for
    /// the same character, the in-memory state is authoritative.
    /// </summary>
    public void LoadPerCharacter(GuideConfig config, string currentScene)
    {
        if (
            !NavigationPolicy.ShouldLoadCharacter(
                currentScene,
                _boundSlotIndex,
                GameData.CurrentCharacterSlot?.index
            )
        )
            return;
        var slot = GameData.CurrentCharacterSlot;
        if (slot == null)
            return;

        // Switching characters: save outgoing state before rebinding
        SavePerCharacter();
        _treasureHunt.Drop();
        ForgetChoices();
        ResetTargetState();
        _originQuestKey = null;
        _originStepOrder = 0;
        _pinnedStep = false;

        _boundSlotIndex = slot.index;
        _navQuestEntry = config.BindPerCharacter(slot.index, CharacterSlotState.NavQuest);
        _navStepEntry = config.BindPerCharacter(slot.index, CharacterSlotState.NavStep);
        _navTargetEntry = config.BindPerCharacter(slot.index, CharacterSlotState.NavTarget);
        var quest = _data.GetByDBName(_navQuestEntry.Value);
        int order = _navStepEntry.Value;
        if (quest != null && order > 0)
            order = (
                StepProgress.FindSaved(quest, order, _navTargetEntry.Value)
                ?? StepProgress.GetCurrentStep(quest, _state, _data)
            )?.Order
                ?? 0;
        TryNavigateToSaved(_navQuestEntry.Value, order, currentScene);
    }

    /// <summary>
    /// Navigate to a saved quest step. Returns false when it can no longer be
    /// followed: no step saved, or its quest is gone or finished.
    /// </summary>
    private bool TryNavigateToSaved(string? questKey, int stepOrder, string currentScene)
    {
        if (string.IsNullOrEmpty(questKey) || stepOrder <= 0)
            return false;
        var quest = _data.GetByDBName(questKey!);
        if (quest?.Steps == null || _state.IsFinished(quest))
            return false;
        foreach (var step in quest.Steps)
        {
            if (step.Order == stepOrder)
            {
                NavigateTo(step, quest, currentScene);
                return true;
            }
        }
        return false;
    }

    /// <summary>Whether the player's choice differs from the one that was last saved.</summary>
    public bool HasUnsavedChoice { get; private set; }

    /// <summary>
    /// Write the selected step to the per-character config, or the step a
    /// treasure hunt paused. That writes a file, so it waits for a frame without a
    /// search, but never longer than the character stays.
    /// </summary>
    public void SavePerCharacter()
    {
        HasUnsavedChoice = false;
        if (_navQuestEntry == null)
            return;
        var (questKey, stepOrder) = _treasureHunt.Saved(_originQuestKey, _originStepOrder);
        _navQuestEntry.Value = questKey;
        _navStepEntry!.Value = stepOrder;
        var quest = string.IsNullOrEmpty(questKey) ? null : _data.GetByDBName(questKey);
        var step = quest?.Steps?.Find(step => step.Order == stepOrder);
        _navTargetEntry!.Value = step == null ? "" : StepProgress.Identity(step);
    }

    /// <summary>
    /// Clear target and rendering state without ending the session.
    /// Preserves origin identity so auto-advance and source changes
    /// keep the parent quest's NAV button highlighted.
    /// </summary>
    private void ResetTargetState(bool preserveCrossZoneCache = false)
    {
        Target = null;
        Requirements = null;
        SetSelectedSource(null);
        if (!preserveCrossZoneCache)
            InvalidateCrossZoneCache();
        _pinnedZoneLine = null;
        _places.Clear();
        _place = null;
        _spawnPickedAt = null;
        _sourceRescanTimer = 0f;
        Distance = 0f;
        Direction = Vector3.zero;
        _navigatingTreasure = false;
    }

    private void InvalidateCrossZoneCache()
    {
        _cachedZoneLine = null;
        _chosenEntryLine = null;
        _lastCrossZoneCalcPos = Vector3.zero;
        ZoneLineWaypoint = null;
        _unroutableRoute.Clear();
        _cachedHopAccess.Clear();
        _cachedHopScene = null;
        _cachedNextHopZoneKey = null;
        _cachedEntryLine = null;
        _cachedWaypointTarget = null;
        RouteInstruction = null;
    }

    /// <summary>
    /// Resolve the target again after a change of the state or the zone. Moves on to
    /// the quest's current step once the selected one is done.
    /// </summary>
    private void Renew(string currentScene)
    {
        if (CrossZoneWaypointPolicy.SceneChanged(_navigationScene, currentScene))
        {
            _navigationScene = currentScene;
            _hasScripted = HasScripted(currentScene);
            InvalidateCrossZoneCache();
        }
        // A script brings or takes a character without a change of the state.
        bool scripted = _hasScripted && _planner.ObserveScripted(_scriptedLiveId);
        if (!scripted && _renewedFor == (_state.Version, currentScene))
            return;
        _renewedFor = (_state.Version, currentScene);
        if (_navigatingTreasure && !HuntServesStep)
            RevalidateCrossZoneCache(currentScene);
        else if (_navigatingTreasure && _treasureHunt.IsLastChoice)
            LeadToHunt(currentScene);
        else
            ResolveOrigin(currentScene, preserveCrossZoneCache: true);
    }

    // Apart from Renew, which would otherwise create the lambda's object in every frame.
    private bool HasScripted(string scene) =>
        _data.Activations.Values.Any(activation =>
            string.Equals(activation.Scene, scene, StringComparison.OrdinalIgnoreCase)
        )
        || _data.AwaitedCharacters.Any(key =>
            _data
                .CharacterSpawns[key]
                .Exists(spawn =>
                    string.Equals(spawn.Scene, scene, StringComparison.OrdinalIgnoreCase)
                )
        );

    /// <summary>Whether navigation retains an explicit source choice.</summary>
    public bool IsManualSourceOverride => _sourceSelection.IsActive;

    /// <summary>
    /// Called when a quest was handed in. Its navigation ends, also for a
    /// repeatable quest, whose next round starts when the player selects it.
    /// </summary>
    public void OnQuestFinished(string dbName)
    {
        if (
            !string.Equals(dbName, _originQuestKey, StringComparison.OrdinalIgnoreCase)
            && !_treasureHunt.HasPausedFor(dbName)
        )
            return;
        bool huntLeads = _navigatingTreasure && _treasureHunt.IsLastChoice;
        Clear();
        // The hunt goes on, but nothing is left to return to after it.
        if (huntLeads)
            LeadToHunt(_state.CurrentZone);
    }

    /// <summary>Look for the nearest place in the next frame, because a creature has died.</summary>
    public void LookAgain() => _sourceRescanTimer = SourceRescanInterval;

    /// <summary>
    /// Call each frame. Updates distance/direction to the active target.
    /// Upgrades to live NPC position when one becomes available.
    /// Routes through zone lines for cross-zone targets.
    /// </summary>
    public void Update(string currentScene)
    {
        Renew(currentScene);
        Lead(currentScene);
    }

    /// <summary>Point the arrow from where the player stands now.</summary>
    private void Lead(string currentScene)
    {
        if (Target == null)
            return;

        var playerPos = GetPlayerPosition();
        if (!playerPos.HasValue)
            return;

        // Other fish bite by night, so another source can lead now.
        if (
            _places.Count > 0
            && ItemSourcePolicy.IsFishingDay(_state.Gates.Facts.Hour) != _placesByDay
        )
        {
            SelectPlaces(currentScene);
            LeadToPlace(currentScene);
        }

        // Cross-zone: navigate to zone line instead of target directly
        if (Target.IsCrossZone(currentScene))
        {
            UpdateCrossZoneRouting(currentScene, playerPos.Value);
            return;
        }

        if (ZoneLineWaypoint != null || _cachedZoneLine != null)
            InvalidateCrossZoneCache();

        // Same-zone Zone target (e.g. fishing): player is already in the
        // right zone. Keep Target alive so IsNavigating returns true (UI
        // highlights), but set distance/direction to zero so arrow hides.
        if (Target.TargetKind == NavigationTarget.Kind.Zone)
        {
            Distance = 0f;
            Direction = Vector3.zero;
            return;
        }

        // Same zone: update position from closest match
        // Priority: corpse/chest with quest loot > alive NPC > shortest respawn
        if (Target.TargetKind == NavigationTarget.Kind.Character || _place != null)
        {
            // The nearest of all places also names what to do next while a body leads.
            if (_place != null)
            {
                _sourceRescanTimer += UnityEngine.Time.deltaTime;
                if (_sourceRescanTimer >= SourceRescanInterval)
                {
                    _sourceRescanTimer = 0f;
                    LeadToPlace(currentScene);
                    if (Target.IsCrossZone(currentScene))
                    {
                        UpdateCrossZoneRouting(currentScene, playerPos.Value);
                        return;
                    }
                }
            }
            var neededItems = BuildNeededItems(Target.QuestKey);
            var corpse =
                neededItems.Count > 0
                    ? _lootScanner.FindClosestWithAnyItem(neededItems, playerPos.Value)
                    : null;

            if (corpse != null)
            {
                Target.Position = corpse.Position;
            }
            else if (_place != null)
            {
                TrackPlace(playerPos.Value);
            }
            else
            {
                var liveNpc =
                    Requirements?.Activation != null
                        ? _entities.FindClosestScripted(Target.SourceId, playerPos.Value)
                        : _entities.FindClosest(Target.SourceId, playerPos.Value);
                if (liveNpc != null)
                    Target.Position = liveNpc.transform.position;
                else if (Requirements?.Activation == null)
                {
                    var bestRespawn = FindShortestRespawnPosition(Target.SourceId);
                    if (bestRespawn.HasValue)
                        Target.Position = bestRespawn.Value;
                    else if (HasWalkedSincePick(playerPos.Value))
                        LeadToNearestSpawn(currentScene);
                }
            }
        }

        UpdateDistanceAndDirection(Target.Position, playerPos.Value);
    }

    /// <summary>
    /// Check if the given quest+step is the current navigation target.
    /// Matches against both the resolved target AND the originating quest
    /// so that parent quests and sub-quests both show as active.
    /// </summary>
    public bool IsNavigating(string questKey, int stepOrder) =>
        (
            _originQuestKey != null
            && Requirements != null
            && IsMatch(_originQuestKey, _originStepOrder, questKey, stepOrder)
        )
        || (
            Target != null
            && (
                IsMatch(Target.QuestKey, Target.StepOrder, questKey, stepOrder)
                || IsMatch(Target.OriginQuestKey, Target.OriginStepOrder, questKey, stepOrder)
            )
        );

    private static bool IsMatch(string aQuest, int aStep, string bQuest, int bStep) =>
        string.Equals(aQuest, bQuest, System.StringComparison.OrdinalIgnoreCase) && aStep == bStep;

    /// <summary>
    /// Get all zone lines from the current scene to the navigation target's zone.
    /// Returns empty if not cross-zone navigating or no zone lines found.
    /// </summary>
    public List<(
        ZoneLineEntry line,
        float distance,
        bool isActive,
        bool isAccessible
    )> GetAlternativeZoneLines(string currentScene)
    {
        var result =
            new List<(ZoneLineEntry line, float distance, bool isActive, bool isAccessible)>();
        if (Target == null || !Target.IsCrossZone(currentScene))
            return result;

        var playerPos = GetPlayerPosition() ?? Vector3.zero;
        var targetZoneKey = FindZoneKeyBySceneName(Target.Scene);
        if (targetZoneKey == null)
            return result;

        if (
            ChosenEntryLine is { } entry
            && string.Equals(entry.Scene, currentScene, StringComparison.OrdinalIgnoreCase)
        )
        {
            if (CanUseZoneLine(entry))
                result.Add(
                    (
                        entry,
                        Vector3.Distance(playerPos, new Vector3(entry.X, entry.Y, entry.Z)),
                        true,
                        IsZoneLineAccessible(entry)
                    )
                );
            return result;
        }
        foreach (var zl in _data.ZoneLines)
        {
            if (!CanUseZoneLine(zl))
                continue;
            if (!string.Equals(zl.Scene, currentScene, System.StringComparison.OrdinalIgnoreCase))
                continue;
            if (
                !string.Equals(
                    ResolveDestination(zl)?.ZoneKey,
                    targetZoneKey,
                    System.StringComparison.OrdinalIgnoreCase
                )
            )
                continue;

            var zlPos = new Vector3(zl.X, zl.Y, zl.Z);
            float dist = Vector3.Distance(playerPos, zlPos);
            var activeZl = _pinnedZoneLine ?? _cachedZoneLine;
            bool selected =
                activeZl != null && zl.X == activeZl.X && zl.Y == activeZl.Y && zl.Z == activeZl.Z;
            bool accessible = IsZoneLineAccessible(zl);
            result.Add((zl, dist, selected, accessible));
        }

        // Accessible first, then by distance within each group
        result.Sort(
            (a, b) =>
            {
                int cmp = b.isAccessible.CompareTo(a.isAccessible);
                return cmp != 0 ? cmp : a.distance.CompareTo(b.distance);
            }
        );
        return result;
    }

    /// <summary>Per-frame: follow the living character the arrow leads to.</summary>
    private void TrackPlace(Vector3 playerPos)
    {
        if (_place?.CharacterKey is { } key && CharacterPosition(key, playerPos) is { } position)
            Target!.Position = position;
    }

    /// <summary>The nearest living one, or the spawn point where the next one appears first.</summary>
    private Vector3? CharacterPosition(string key, Vector3 playerPos)
    {
        var npc = _entities.FindClosest(key, playerPos);
        return npc != null ? npc.transform.position : FindShortestRespawnPosition(key);
    }

    private Vector3? FindShortestRespawnPosition(string? stableKey)
    {
        if (stableKey == null)
            return null;

        // Check dead enemy spawns
        var bestPoint = _timers.FindSoonestRespawn(_entities.RuntimeIdentity(stableKey));
        return bestPoint != null ? bestPoint.transform.position : null;
    }

    // ── Target resolution ──────────────────────────────────────────

    /// <summary>Another place can be the nearest one now, and nobody alive shows the way.</summary>
    private bool HasWalkedSincePick(Vector3 playerPos) =>
        _spawnPickedAt is not { } pickedAt
        || (pickedAt - playerPos).sqrMagnitude > SpawnPickDistance * SpawnPickDistance;

    private void LeadToNearestSpawn(string currentScene)
    {
        if (
            _data.CharacterSpawns.TryGetValue(Target!.SourceId!, out var spawns)
            && PickBestSpawn(spawns, currentScene) is { } spawn
            && string.Equals(spawn.Scene, currentScene, StringComparison.OrdinalIgnoreCase)
        )
            Target.Position = new Vector3(spawn.X, spawn.Y, spawn.Z);
    }

    private bool ResolveCharacterTarget(QuestStep step, QuestEntry quest, string currentScene)
    {
        if (
            !_data.CharacterSpawns.TryGetValue(step.TargetKey!, out var spawns)
            || spawns.Count == 0
        )
            return false;

        var spawn = PickBestSpawn(spawns, currentScene);
        if (spawn == null)
            return false;
        Target = MakeTarget(
            NavigationTarget.Kind.Character,
            new Vector3(spawn.X, spawn.Y, spawn.Z),
            WithCharacterUnlockText(step.TargetName ?? step.Description, step.TargetKey),
            spawn.Scene,
            quest.DBName,
            step.Order,
            step.TargetKey
        );
        return true;
    }

    private bool ResolveZoneTarget(QuestStep step, QuestEntry quest, string currentScene)
    {
        // Resolve zone key from target_key or display name
        string? destZoneKey = step.TargetKey;
        if (
            destZoneKey != null
            && !_data.ZoneLookup.Values.Any(z =>
                string.Equals(z.StableKey, destZoneKey, System.StringComparison.OrdinalIgnoreCase)
            )
        )
        {
            destZoneKey = FindZoneKeyByDisplayName(step.TargetName);
        }

        if (destZoneKey == null)
            return false;

        // Find the scene name for this zone
        string? destScene = null;
        foreach (var kvp in _data.ZoneLookup)
        {
            if (
                string.Equals(
                    kvp.Value.StableKey,
                    destZoneKey,
                    System.StringComparison.OrdinalIgnoreCase
                )
            )
            {
                destScene = kvp.Key;
                break;
            }
        }

        if (destScene == null)
            return false;

        // The destination remains authoritative after arrival; zone lines are
        // only intermediate waypoints, including for adjacent destinations.
        Target = MakeTarget(
            NavigationTarget.Kind.Zone,
            Vector3.zero,
            step.TargetName ?? destScene,
            destScene,
            quest.DBName,
            step.Order
        );
        return true;
    }

    private bool ResolveItemTarget(QuestStep step, QuestEntry quest, string currentScene)
    {
        // For collect/read steps: build the active source set and navigate
        // to the closest spawn among all active sources.
        var sources = ItemSourcePolicy.SourcesFor(quest, step);

        if (sources == null || sources.Count == 0)
            return false;

        _places.Collect(sources, IsSelectedSpawnAvailable);
        if (_places.Count == 0)
        {
            if (_state.TreasureHunt.State.Active && ContainsTreasureChest(sources))
            {
                EngageTreasureHunt(quest.DBName, step.Order);
                return true;
            }
            _places.CollectZones(sources);
        }
        SelectPlaces(currentScene);
        return LeadToPlace(currentScene);
    }

    private static bool ContainsItemUse(List<ItemSource>? sources)
    {
        if (sources == null)
            return false;
        foreach (var source in sources)
            if (source.Type == "item_use" || ContainsItemUse(source.Children))
                return true;
        return false;
    }

    private static bool ContainsTreasureChest(List<ItemSource> sources)
    {
        foreach (var source in sources)
            if (
                source.Type == "treasure_chest"
                || (source.Children != null && ContainsTreasureChest(source.Children))
            )
                return true;
        return false;
    }

    private void SelectPlaces(string currentScene)
    {
        int hour = _state.Gates.Facts.Hour;
        _placesByDay = ItemSourcePolicy.IsFishingDay(hour);
        _places.SelectHere(currentScene, hour, _routeCost);
    }

    /// <summary>
    /// The nearest of the competing places in this zone, or null without one. A
    /// living enemy beats one that has yet to respawn, and a mined ore node
    /// waits likewise.
    /// </summary>
    private (SourcePlace Place, Vector3 Position)? NearestPlace(SourcePlaces places)
    {
        var playerPos = GetPlayerPosition() ?? Vector3.zero;
        SourcePlace? best = null;
        var bestPosition = Vector3.zero;
        bool bestAbsent = true;
        float bestDistance = float.MaxValue;
        float bestWait = float.MaxValue;
        string? npcKey = null;
        NPC? npc = null;
        var here = places.Here;
        for (int i = 0; i < here.Count; i++)
        {
            var place = here[i];
            var position = place.Position;
            bool absent = false;
            float wait = 0f;
            if (place.CharacterKey != null)
            {
                if (place.CharacterKey != npcKey)
                {
                    npcKey = place.CharacterKey;
                    npc = _entities.FindClosest(npcKey, playerPos);
                }
                absent = npc == null;
                if (npc != null)
                    position = npc.transform.position;
                else
                    wait = float.MaxValue;
            }
            else if (place.IsMining && _miningTracker.FindAtPosition(position) is { } node)
            {
                absent = MiningNodeTracker.IsMined(node);
                wait = MiningNodeTracker.GetRemainingSeconds(node) ?? float.MaxValue;
                position = node.transform.position;
            }
            else if (place.Source.Type == "pickup" && !_pickups.IsThere(position))
            {
                absent = true;
                wait = float.MaxValue;
            }
            float distance = (position - playerPos).sqrMagnitude;
            if (
                best != null
                && !SourceSelectionPolicy.IsBetter(
                    absent,
                    distance,
                    wait,
                    bestAbsent,
                    bestDistance,
                    bestWait
                )
            )
                continue;
            best = place;
            bestPosition = position;
            bestAbsent = absent;
            bestDistance = distance;
            bestWait = wait;
        }
        if (best == null)
            return null;
        if (bestAbsent && best.CharacterKey != null)
            bestPosition = FindShortestRespawnPosition(best.CharacterKey) ?? bestPosition;
        return (best, bestPosition);
    }

    /// <summary>
    /// Point at the nearest place in this zone, or at the place in another
    /// zone that <see cref="SourcePlaces.Elsewhere"/> picks.
    /// </summary>
    private bool LeadToPlace(string currentScene)
    {
        var step = _resolvedStep;
        var quest = Requirements?.Quest;
        if (step == null || quest == null)
            return false;
        SourcePlace best;
        Vector3 bestPosition;
        if (NearestPlace(_places) is var (place, position))
            (best, bestPosition) = (place, position);
        else
        {
            if (_places.Elsewhere(_routeCost, _state.Gates.Facts.Hour) is not { } elsewhere)
                return false;
            (best, bestPosition) = (elsewhere, elsewhere.Position);
        }

        _place = best;
        SetSelectedSource(best.Source);
        var kind = best.Kind switch
        {
            SourcePlaceKind.Character => NavigationTarget.Kind.Character,
            SourcePlaceKind.Position => NavigationTarget.Kind.Position,
            _ => NavigationTarget.Kind.Zone,
        };
        if (Target != null && Target.SourceId == best.Id && Target.TargetKind == kind)
        {
            Target.Position = bestPosition;
            Target.Scene = best.Scene;
            return true;
        }
        Target = MakeTarget(
            kind,
            bestPosition,
            WithCharacterUnlockText(
                best.Source.Name ?? best.Id,
                best.CharacterKey,
                step.TargetName
            ),
            best.Scene,
            quest.DBName,
            step.Order,
            best.Id
        );
        return true;
    }

    // ── Cross-zone routing ─────────────────────────────────────────

    private CrossZoneApproach GetCrossZoneApproach(string currentScene)
    {
        if (Target == null)
            return default;
        var spawn = FindTargetPlacement();
        var placement = spawn == null ? null : _zoneGraph.GetPlacementRoute(spawn, currentScene);
        if (spawn != null && !placement.HasValue)
            return new CrossZoneApproach(null, null, null, false, placementUnreachable: true);
        var entry = placement?.EntryLine;
        if (
            entry != null
            && string.Equals(entry.Scene, currentScene, StringComparison.OrdinalIgnoreCase)
        )
            return new CrossZoneApproach(
                ResolveDestination(entry)?.ZoneKey,
                entry,
                entry,
                !IsZoneLineAccessible(entry)
            );
        if (
            _pinnedZoneLine != null
            && CanUseZoneLine(_pinnedZoneLine)
            && string.Equals(
                _pinnedZoneLine.Scene,
                currentScene,
                StringComparison.OrdinalIgnoreCase
            )
            && (
                entry == null
                || ResolveDestination(_pinnedZoneLine)?.ZoneKey == placement?.Route?.NextHopZoneKey
            )
        )
            return new CrossZoneApproach(
                ResolveDestination(_pinnedZoneLine)?.ZoneKey,
                entry,
                _pinnedZoneLine,
                !IsZoneLineAccessible(_pinnedZoneLine)
            );
        var route = placement.HasValue
            ? placement.Value.Route
            : _zoneGraph.FindRoute(currentScene, Target.Scene);
        return new CrossZoneApproach(route?.NextHopZoneKey, entry, null, route?.IsLocked ?? false);
    }

    private void CaptureCrossZoneCache(string currentScene, CrossZoneApproach approach)
    {
        _cachedWaypointTarget = Target == null ? null : new WaypointTargetState(Target);
        _cachedHopScene = currentScene;
        _cachedNextHopZoneKey = approach.NextHopZoneKey;
        _cachedEntryLine = approach.EntryLine;
        _cachedHopAccess.Clear();
        foreach (var line in _data.ZoneLines)
            if (
                string.Equals(line.Scene, currentScene, StringComparison.OrdinalIgnoreCase)
                && string.Equals(
                    ResolveDestination(line)?.ZoneKey,
                    approach.NextHopZoneKey,
                    StringComparison.OrdinalIgnoreCase
                )
            )
                _cachedHopAccess.Add(new ZoneLineAccess(line, _state.Gates));
    }

    private void RevalidateCrossZoneCache(string currentScene)
    {
        if (_cachedZoneLine is not { } line || ZoneLineWaypoint is not { } waypoint)
        {
            InvalidateCrossZoneCache();
            return;
        }
        bool targetUnchanged =
            Target != null
            && Target.IsCrossZone(currentScene)
            && _cachedWaypointTarget.HasValue
            && _cachedWaypointTarget.Value.Matches(Target)
            && string.Equals(_cachedHopScene, currentScene, StringComparison.OrdinalIgnoreCase);
        if (!targetUnchanged)
        {
            InvalidateCrossZoneCache();
            return;
        }
        var approach = GetCrossZoneApproach(currentScene);
        bool nextHopUnchanged = string.Equals(
            _cachedNextHopZoneKey,
            approach.NextHopZoneKey,
            StringComparison.OrdinalIgnoreCase
        );
        if (
            !CrossZoneWaypointPolicy.ShouldKeepOnStateChange(
                hasLine: true,
                hasWaypoint: true,
                targetUnchanged,
                nextHopUnchanged,
                ReferenceEquals(_cachedEntryLine, approach.EntryLine),
                nextHopUnchanged
                    && CrossZoneWaypointPolicy.IsAccessibleSetUnchanged(
                        _cachedHopAccess,
                        _state.Gates
                    ),
                _cachedRouteLocked == approach.IsLocked
            )
            // One of several requirements can be met while the way stays locked.
            || waypoint.DisplayName != TextOf(line, _cachedRouteLocked)
        )
            InvalidateCrossZoneCache();
    }

    private string TextOf(ZoneLineEntry line, bool isLocked) =>
        ZoneLineText.Format(
            GetZoneLineDestinationDisplay(line)!,
            isLocked,
            isLocked ? GetZoneLineLockReason(line) : null
        );

    private void UpdateCrossZoneRouting(string currentScene, Vector3 playerPos)
    {
        if (_unroutableRoute.Matches(currentScene, Target!.Scene))
        {
            Distance = 0f;
            Direction = Vector3.zero;
            return;
        }
        // Missing waypoints must be restored even when the cached line and
        // player position are unchanged. Failed routes are memoized above.
        bool needsRecalc = CrossZoneWaypointPolicy.ShouldRecalculate(
            _cachedZoneLine != null,
            ZoneLineWaypoint != null,
            (_lastCrossZoneCalcPos - playerPos).sqrMagnitude,
            CrossZoneRecalcDistance * CrossZoneRecalcDistance
        );

        if (needsRecalc)
        {
            _lastCrossZoneCalcPos = playerPos;

            var approach = GetCrossZoneApproach(currentScene);
            if (approach.PlacementUnreachable)
            {
                if (Requirements is { } requirements)
                    Requirements = NavigationResolutionPolicy.WithMessage(
                        requirements,
                        "No usable entry reaches this target."
                    );
                Target = null;
                Distance = 0f;
                Direction = Vector3.zero;
                return;
            }
            _chosenEntryLine = approach.EntryLine;
            if (!ReferenceEquals(_pinnedZoneLine, approach.FixedLine))
                _pinnedZoneLine = null;
            ZoneLineEntry? bestLine = approach.FixedLine;
            bool routeIsLocked = approach.IsLocked;
            if (approach.NextHopZoneKey == null)
                _unroutableRoute.Remember(currentScene, Target!.Scene);
            else if (bestLine == null)
                bestLine = routeIsLocked
                    ? FindClosestZoneLineAny(approach.NextHopZoneKey, currentScene, playerPos)
                    : FindClosestZoneLine(approach.NextHopZoneKey, currentScene, playerPos);
            if (
                bestLine == null
                && approach.NextHopZoneKey != null
                && _zoneGraph.FindItemRoute(currentScene, approach.NextHopZoneKey) is { } route
            )
            {
                // No place to walk to: the item works anywhere in this zone.
                _unroutableRoute.Remember(currentScene, Target!.Scene);
                RouteInstruction = $"Use the {route.ItemName} to reach {route.DestinationDisplay}.";
            }

            if (
                CrossZoneWaypointPolicy.ShouldRebuild(
                    ZoneLineWaypoint != null,
                    bestLine != _cachedZoneLine,
                    _cachedRouteLocked,
                    routeIsLocked
                )
            )
            {
                _cachedZoneLine = bestLine;
                _cachedRouteLocked = routeIsLocked;
                if (bestLine != null)
                {
                    ZoneLineWaypoint = MakeTarget(
                        NavigationTarget.Kind.ZoneLine,
                        new Vector3(bestLine.X, bestLine.Y, bestLine.Z),
                        TextOf(bestLine, routeIsLocked),
                        currentScene,
                        Target!.QuestKey,
                        Target.StepOrder
                    );
                }
                else
                {
                    ZoneLineWaypoint = null;
                }
            }
            if (bestLine != null)
                CaptureCrossZoneCache(currentScene, approach);
        }

        if (ZoneLineWaypoint != null)
            UpdateDistanceAndDirection(ZoneLineWaypoint.Position, playerPos);
        else
        {
            Distance = 0f;
            Direction = Vector3.zero;
        }
    }

    // ── Spawn resolution ───────────────────────────────────────────

    /// <summary>
    /// Pick the best spawn in the current scene. Prefers fully reachable
    /// spawns (PathComplete), then partially reachable (PathPartial), then
    /// the spatially closest as a last resort.
    /// </summary>
    private Data.SpawnPoint? PickBestSpawn(List<Data.SpawnPoint> spawns, string currentScene)
    {
        var playerPos = GetPlayerPosition();
        _spawnPickedAt = playerPos;
        Data.SpawnPoint? bestComplete = null;
        float bestCompDist = float.MaxValue;
        Data.SpawnPoint? bestPartial = null;
        float bestPartDist = float.MaxValue;
        Data.SpawnPoint? bestFallback = null;
        float bestFallDist = float.MaxValue;

        foreach (var sp in spawns)
        {
            if (
                !string.Equals(sp.Scene, currentScene, System.StringComparison.OrdinalIgnoreCase)
                || !IsSelectedSpawnAvailable(sp)
            )
                continue;

            if (!playerPos.HasValue)
            {
                bestComplete ??= sp;
                continue;
            }

            var spPos = new Vector3(sp.X, sp.Y, sp.Z);
            float dist = Vector3.Distance(playerPos.Value, spPos);
            var reach = GetReachability(playerPos.Value, spPos);

            if (reach == NavMeshPathStatus.PathComplete)
            {
                if (dist < bestCompDist)
                {
                    bestCompDist = dist;
                    bestComplete = sp;
                }
            }
            else if (reach == NavMeshPathStatus.PathPartial)
            {
                if (dist < bestPartDist)
                {
                    bestPartDist = dist;
                    bestPartial = sp;
                }
            }
            else
            {
                if (dist < bestFallDist)
                {
                    bestFallDist = dist;
                    bestFallback = sp;
                }
            }
        }

        return bestComplete ?? bestPartial ?? bestFallback ?? FirstPresentSpawn(spawns);
    }

    /// <summary>The open spawn point in another scene with the fewest zone crossings.</summary>
    private Data.SpawnPoint? FirstPresentSpawn(List<Data.SpawnPoint> spawns)
    {
        Data.SpawnPoint? best = null;
        int bestCost = int.MaxValue;
        foreach (var spawn in spawns)
        {
            if (!IsSelectedSpawnAvailable(spawn))
                continue;
            int cost = _routeCost(spawn.Scene);
            if (best != null && cost >= bestCost)
                continue;
            best = spawn;
            bestCost = cost;
        }
        return best;
    }

    private bool IsSelectedSpawnAvailable(Data.SpawnPoint spawn) =>
        NavigationResolutionPolicy.IsSelectedSpawn(Requirements, spawn, _state.Gates);

    private Data.SpawnPoint? FindTargetPlacement()
    {
        if (_place != null)
            return _place.Spawn;
        if (
            Target?.SourceId == null
            || !_data.CharacterSpawns.TryGetValue(Target.SourceId, out var spawns)
        )
            return null;
        Data.SpawnPoint? best = null;
        float bestDistance = float.MaxValue;
        foreach (var spawn in spawns)
        {
            if (
                !string.Equals(spawn.Scene, Target.Scene, StringComparison.OrdinalIgnoreCase)
                || !IsSelectedSpawnAvailable(spawn)
            )
                continue;
            float distance = (
                new Vector3(spawn.X, spawn.Y, spawn.Z) - Target.Position
            ).sqrMagnitude;
            if (distance < bestDistance)
            {
                best = spawn;
                bestDistance = distance;
            }
        }
        return best;
    }

    // ── Zone line helpers ──────────────────────────────────────────

    /// <summary>Check the shared gate condition for a zone line.</summary>
    private bool IsZoneLineAccessible(ZoneLineEntry zl) => _state.Gates.IsAvailable(zl.Condition);

    /// <summary>Describe the requirements for the closest viable gate alternative.</summary>
    private string? GetZoneLineLockReason(ZoneLineEntry zl)
    {
        var atoms = _state.Gates.Explain(zl.Condition);
        if (atoms.Count == 0)
            return null;
        var descriptions = new string[atoms.Count];
        for (int i = 0; i < atoms.Count; i++)
            descriptions[i] = _state.Gates.Describe(atoms[i]);
        return string.Join(" and ", descriptions);
    }

    private ZoneLineEntry? FindClosestZoneLine(
        string destinationZoneKey,
        string currentScene,
        Vector3 playerPos
    )
    {
        ZoneLineEntry? bestComplete = null;
        float bestCompDist = float.MaxValue;
        ZoneLineEntry? bestPartial = null;
        float bestPartDist = float.MaxValue;
        ZoneLineEntry? bestFallback = null;
        float bestFallDist = float.MaxValue;

        foreach (var zl in _data.ZoneLines)
        {
            if (!string.Equals(zl.Scene, currentScene, System.StringComparison.OrdinalIgnoreCase))
                continue;
            if (
                !string.Equals(
                    ResolveDestination(zl)?.ZoneKey,
                    destinationZoneKey,
                    System.StringComparison.OrdinalIgnoreCase
                )
            )
                continue;
            if (!IsZoneLineAccessible(zl))
                continue;

            var zlPos = new Vector3(zl.X, zl.Y, zl.Z);
            float dist = Vector3.Distance(playerPos, zlPos);
            var reach = GetReachability(playerPos, zlPos);

            if (reach == NavMeshPathStatus.PathComplete)
            {
                if (dist < bestCompDist)
                {
                    bestCompDist = dist;
                    bestComplete = zl;
                }
            }
            else if (reach == NavMeshPathStatus.PathPartial)
            {
                if (dist < bestPartDist)
                {
                    bestPartDist = dist;
                    bestPartial = zl;
                }
            }
            else
            {
                if (dist < bestFallDist)
                {
                    bestFallDist = dist;
                    bestFallback = zl;
                }
            }
        }

        return bestComplete ?? bestPartial ?? bestFallback;
    }

    /// <summary>
    /// Like FindClosestZoneLine but ignores accessibility — used to find locked
    /// zone lines when no accessible route exists, for directional guidance.
    /// </summary>
    private ZoneLineEntry? FindClosestZoneLineAny(
        string destinationZoneKey,
        string currentScene,
        Vector3 playerPos
    )
    {
        ZoneLineEntry? best = null;
        float bestDist = float.MaxValue;

        foreach (var zl in _data.ZoneLines)
        {
            if (!CanUseZoneLine(zl))
                continue;
            if (!string.Equals(zl.Scene, currentScene, System.StringComparison.OrdinalIgnoreCase))
                continue;
            if (
                !string.Equals(
                    ResolveDestination(zl)?.ZoneKey,
                    destinationZoneKey,
                    System.StringComparison.OrdinalIgnoreCase
                )
            )
                continue;

            float dist = Vector3.Distance(playerPos, new Vector3(zl.X, zl.Y, zl.Z));
            if (dist < bestDist)
            {
                bestDist = dist;
                best = zl;
            }
        }
        return best;
    }

    // ── Zone key resolution ────────────────────────────────────────

    private string? FindZoneKeyBySceneName(string sceneName)
    {
        return _data.ZoneLookup.TryGetValue(sceneName, out var info) ? info.StableKey : null;
    }

    private string? FindZoneKeyByDisplayName(string? displayName)
    {
        if (displayName == null)
            return null;
        foreach (var kvp in _data.ZoneLookup)
        {
            if (
                string.Equals(
                    kvp.Value.DisplayName,
                    displayName,
                    System.StringComparison.OrdinalIgnoreCase
                )
            )
                return kvp.Value.StableKey;
        }
        return null;
    }

    // ── Reachability ────────────────────────────────────────────────────

    /// <summary>
    /// Classify a target's reachability: Complete (fully connected path),
    /// Partial (path exists but doesn't reach the exact point), or Invalid
    /// (no NavMesh connection at all). Both positions are snapped to the
    /// NavMesh surface before testing.
    /// </summary>
    private NavMeshPathStatus GetReachability(Vector3 from, Vector3 to)
    {
        if (!NavMesh.SamplePosition(from, out var fromHit, 5f, NavMesh.AllAreas))
            return NavMeshPathStatus.PathInvalid;
        if (!NavMesh.SamplePosition(to, out var toHit, 5f, NavMesh.AllAreas))
            return NavMeshPathStatus.PathInvalid;

        _scratchPath.ClearCorners();
        NavMesh.CalculatePath(fromHit.position, toHit.position, NavMesh.AllAreas, _scratchPath);
        return _scratchPath.status;
    }

    // ── Utilities ──────────────────────────────────────────────────

    private void UpdateDistanceAndDirection(Vector3 targetPos, Vector3 playerPos)
    {
        var delta = targetPos - playerPos;
        Distance = delta.magnitude;
        Direction = Distance > 0.1f ? delta.normalized : Vector3.zero;
    }

    private static Vector3? GetPlayerPosition()
    {
        var pc = GameData.PlayerControl;
        return pc != null ? pc.transform.position : null;
    }

    /// <summary>Append gate requirements and advisory guidance to the target name.</summary>
    private string WithCharacterUnlockText(
        string displayName,
        string? targetKey,
        string? item = null
    )
    {
        if (targetKey == null)
            return displayName;
        var atoms = _state.Gates.ExplainCharacter(targetKey);
        // Nobody has to win the fight again that has brought the character.
        if (atoms.Any(atom => atom.IsAdvisory) && IsThere(targetKey, item))
        {
            atoms = atoms.Where(atom => !atom.IsAdvisory).ToList();
            if (atoms.Count == 0)
                return displayName;
        }
        if (atoms.Count == 0)
            return _state.Gates.IsCharacterAvailable(targetKey)
                ? displayName
                : $"{displayName}\nUnavailable";
        var descriptions = new string[atoms.Count];
        for (int i = 0; i < atoms.Count; i++)
            descriptions[i] = _state.Gates.Describe(atoms[i]);
        return $"{displayName}\n{string.Join("\n", descriptions)}";
    }

    /// <summary>
    /// Fill the reusable item set for the resolved navigation step.
    /// </summary>
    private HashSet<string> BuildNeededItems(string questKey)
    {
        CorpsePriorityPolicy.FillItems(
            _resolvedStep,
            _data.GetByDBName(questKey),
            _countItem,
            _neededItems
        );
        return _neededItems;
    }

    private NavigationTarget MakeTarget(
        NavigationTarget.Kind kind,
        Vector3 position,
        string displayName,
        string scene,
        string questKey,
        int stepOrder,
        string? sourceId = null
    )
    {
        return new NavigationTarget(
            kind,
            position,
            displayName,
            scene,
            questKey,
            stepOrder,
            sourceId,
            _originQuestKey,
            _originStepOrder
        );
    }
}
