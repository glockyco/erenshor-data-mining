using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Navigation;

public sealed class RequirementLink
{
    public string Label { get; }
    public IReadOnlyList<string> Alternatives { get; }
    public GateAtom? Atom { get; }

    public RequirementLink(string label, IReadOnlyList<string> alternatives, GateAtom? atom = null)
    {
        Label = label;
        Alternatives = alternatives;
        Atom = atom;
    }
}

public sealed class RequirementResolution
{
    public QuestEntry Quest { get; }
    public QuestStep Step { get; }
    public bool CanNavigate { get; }
    public string? Message { get; }
    public IReadOnlyList<RequirementLink> Chain { get; }
    public IReadOnlyList<GateAtom> Advisories { get; }
    public string? SelectedScene { get; }
    public AdventureGuide.Data.SpawnPoint? SelectedSpawn { get; }
    public ZoneLineEntry? EntryLine { get; }

    /// <summary>Allowed placements after source filtering. Null leaves placements unconstrained.</summary>
    public IReadOnlyList<AdventureGuide.Data.SpawnPoint>? AvailableSpawns { get; }
    private HashSet<AdventureGuide.Data.SpawnPoint>? _availableSpawns;

    /// <summary>Whether <see cref="AvailableSpawns"/> has the spawn point. An item can have thousands.</summary>
    internal bool IsAvailableSpawn(AdventureGuide.Data.SpawnPoint spawn) =>
        (_availableSpawns ??= new(AvailableSpawns!)).Contains(spawn);

    public string DisplayText { get; }
    internal OfferingEndpoint? Activation { get; set; }

    /// <summary>What to do where no arrow can lead, such as crafting with what is in the bags.</summary>
    internal ManualAction? Manual { get; set; }

    /// <summary>Whether the message names ways without a place, such as a drop from any enemy.</summary>
    internal bool IsRandom { get; set; }

    /// <summary>
    /// Whether the plan failed because no way leads there: no route, or only one
    /// that waits for the quest itself. Leaving the zone can then help.
    /// </summary>
    internal bool IsWayBlocked { get; set; }

    public RequirementResolution(
        QuestEntry quest,
        QuestStep step,
        bool canNavigate,
        string? message,
        IReadOnlyList<RequirementLink> chain,
        IReadOnlyList<GateAtom> advisories,
        string? selectedScene = null,
        AdventureGuide.Data.SpawnPoint? selectedSpawn = null,
        ZoneLineEntry? entryLine = null,
        IReadOnlyList<AdventureGuide.Data.SpawnPoint>? availableSpawns = null
    )
    {
        Quest = quest;
        Step = step;
        CanNavigate = canNavigate;
        Message = message;
        Chain = chain;
        Advisories = advisories;
        SelectedScene = selectedScene;
        SelectedSpawn = selectedSpawn;
        EntryLine = entryLine;
        AvailableSpawns = availableSpawns;
        var lines = new List<string>(chain.Count + 1);
        foreach (var link in chain)
            lines.Add(
                link.Label
                    + (
                        link.Alternatives.Count == 0
                            ? ""
                            : " (or " + string.Join(" or ", link.Alternatives) + ")"
                    )
            );
        if (message != null)
            lines.Add(message);
        DisplayText = string.Join("\n", lines);
    }
}

/// <summary>
/// A way to an item that has no place: craft it, use another item, read it, or
/// defeat an enemy whose spawn points the guide doesn't know.
/// </summary>
internal record struct ManualAction(string ItemKey, ItemSource? Source, string Text);

/// <summary>Follows one requirement chain. Route-cost ties never expand dependency chains.</summary>
public sealed class RequirementResolver
{
    private readonly GuideData _data;
    private readonly GateConditions _gates;
    private readonly ZoneGraph _graph;

    // The step that brings a quest forward, given the item set that pays what is needed.
    private readonly Func<QuestEntry, string?, QuestStep?> _currentStep;
    private readonly Func<string, bool> _isLive;

    // Whether a character, or what the step needs from it, is in the zone.
    private readonly Func<string, string?, bool> _isThere;

    // The quest to follow in place of a needed one, see StepProgress.QuestThatAsksFor.
    private readonly Func<QuestEntry, QuestStep, QuestEntry?> _askedBy;

    // What each requirement, zone change and source takes for the current quest,
    // within one Resolve. An item can have thousands of ways, and most of them
    // share these.
    private readonly Dictionary<
        (GateAtomKind Kind, string Ref, string? Slot),
        (int Cost, Failure? Failure)
    > _costs = new();
    private readonly Dictionary<(string From, string To), Choice?> _hops = new();
    private readonly Dictionary<ItemSource, (Failure? Failure, List<Choice> Choices)> _sources =
        new();
    private QuestEntry? _rememberedOwner;
    private static readonly List<Choice> NoChoices = new();
    private static readonly List<GateAtom> NoAtoms = new();

    // The ways to the current step, reused because an item can have thousands.
    private readonly List<Candidate> _evaluated = new();

    // The quests on the way to the current requirement. None of them can be
    // what opens the way, because each still waits for this requirement.
    private readonly HashSet<string> _pursued = new(StringComparer.Ordinal);

    /// <summary>
    /// How many searches have run, and how many ways they looked at, also those to what
    /// a way needs first. A search is what costs the most, so the tests set limits for both.
    /// </summary>
    internal int Searches { get; private set; }
    internal int WaysLookedAt { get; private set; }

    public RequirementResolver(
        GuideData data,
        GateConditions gates,
        ZoneGraph graph,
        Func<QuestEntry, string?, QuestStep?> currentStep,
        Func<string, bool>? isLive = null,
        Func<QuestEntry, QuestStep, QuestEntry?>? askedBy = null,
        Func<string, string?, bool>? isThere = null
    )
    {
        _data = data;
        _gates = gates;
        _graph = graph;
        _currentStep = currentStep;
        _isLive = isLive ?? (_ => false);
        _isThere = isThere ?? ((_, _) => false);
        _askedBy = askedBy ?? ((_, _) => null);
    }

    internal bool NeedsInput(ItemSource source, List<ItemSource> siblings) =>
        ItemSourcePolicy.NeedsUsedItem(source, _gates.Facts.ItemCount, siblings);

    public QuestStep? BuildAcquisitionStep(QuestEntry quest)
    {
        if (quest.Acquisition == null || quest.Acquisition.Count == 0)
            return null;
        var sources = new List<ItemSource>();
        foreach (var acquisition in quest.Acquisition)
        {
            if (acquisition.Method == "item_read")
            {
                var itemStep = new QuestStep
                {
                    TargetKey = acquisition.SourceStableKey,
                    TargetName = acquisition.SourceName,
                };
                var itemSources = ItemSourcePolicy.SourcesFor(quest, itemStep);
                if (itemSources != null)
                    sources.AddRange(itemSources);
            }
            else if (acquisition.SourceStableKey != null || acquisition.ZoneName != null)
            {
                sources.Add(
                    new ItemSource
                    {
                        Type = acquisition.Method == "quest_chain" ? "quest_reward" : "pickup",
                        Name = acquisition.SourceName,
                        SourceKey = acquisition.SourceStableKey,
                        QuestKey =
                            acquisition.Method == "quest_chain"
                                ? acquisition.SourceStableKey
                                : null,
                        Scene =
                            acquisition.Method == "zone_entry"
                                ? _graph.SceneOf(acquisition.SourceStableKey)
                                : null,
                        Zone = acquisition.ZoneName,
                    }
                );
            }
        }
        return sources.Count == 0
            ? null
            : new QuestStep
            {
                Action = "acquire",
                TargetType = "item",
                TargetKey = quest.StableKey,
                TargetName = quest.DisplayName,
                Description = "Start " + quest.DisplayName + ".",
                Sources = sources,
            };
    }

    public RequirementResolution Resolve(
        QuestEntry quest,
        QuestStep step,
        string scene,
        ZoneLineEntry? pinnedLine = null,
        SourceChoice? selectedChoice = null
    )
    {
        var chain = new List<RequirementLink>();
        var advisories = new List<GateAtom>();
        List<string>? preparationWarnings = null;
        var visited = new HashSet<string>(StringComparer.Ordinal);
        var routes = default(ZoneGraph.RouteLookup)!;
        bool requirement = false;
        bool isOwnWayHeld = false;
        Searches++;
        _rememberedOwner = null;
        _pursued.Clear();
        while (true)
        {
            string identity = quest.DBName + ":" + step.Order + ":" + step.TargetKey;
            if (!visited.Add("step:" + identity))
                return Fail(Failure.Cycle);

            if (!ReferenceEquals(_rememberedOwner, quest))
            {
                _costs.Clear();
                _hops.Clear();
                _sources.Clear();
                _rememberedOwner = quest;
                _pursued.Add(quest.DBName);
                isOwnWayHeld |= _graph.IsHeldBy(quest.DBName);
                routes = isOwnWayHeld
                    ? _graph.BuildRouteLookup(scene, CanOpen)
                    : _graph.SharedRoutes(scene);
            }
            if (
                requirement
                && _askedBy(quest, step) is { } asking
                && !_pursued.Contains(asking.DBName)
                && _currentStep(asking, null) is { } askingStep
            )
            {
                chain.Add(
                    new RequirementLink("Requires " + asking.DisplayName, Array.Empty<string>())
                );
                quest = asking;
                step = askingStep;
                continue;
            }
            if (
                step.Action == "complete_quest"
                && step.TargetKey != null
                && _data.GetByStableKey(step.TargetKey) is { } inner
                && _currentStep(inner, null) is { } innerStep
            )
            {
                chain.Add(
                    new RequirementLink("Requires " + inner.DisplayName, Array.Empty<string>())
                );
                quest = inner;
                step = innerStep;
                requirement = true;
                continue;
            }
            if (
                QuestBeforeEnding(quest, step) is { } first
                && _currentStep(first, null) is { } firstStep
            )
            {
                chain.Add(
                    new RequirementLink("Requires " + first.DisplayName, Array.Empty<string>())
                );
                quest = first;
                step = firstStep;
                requirement = true;
                continue;
            }
            if (ReadyAction(quest, step) is { } ready)
                return FinishManually(ready);
            ItemSource? firstReward = null;
            _evaluated.Clear();
            bool gatedAlternative = false;
            List<Candidate>? available = step.TargetType == "item" ? new List<Candidate>() : null;
            var sourceChoice = SourceNavigationSelection.IsCurrent(
                ItemSourcePolicy.SourcesFor(quest, step),
                selectedChoice
            )
                ? selectedChoice
                : null;
            foreach (var candidate in Candidates(quest, step, routes, sourceChoice))
            {
                Evaluate(candidate, step, quest, routes, requirement ? null : pinnedLine);
                if (
                    candidate.Missing == null
                    && candidate.Failure == null
                    && candidate.RewardQuest == null
                )
                    available?.Add(candidate);
                gatedAlternative |= candidate.Missing != null || candidate.Failure != null;
                _evaluated.Add(candidate);
                if (
                    candidate is { RewardQuest: not null, Failure: null, Source: { } reward }
                    && (
                        firstReward == null || ItemSourcePolicy.CompareWays(reward, firstReward) < 0
                    )
                )
                    firstReward = reward;
            }
            // Unlikely ways drop out when a quest that pays the item leads. A likely
            // way before it counts even when it still needs something, because the
            // plan leads to that.
            var best =
                firstReward != null
                && ItemSourcePolicy.LeadsAsReward(
                    firstReward,
                    ItemSourcePolicy.SourcesFor(quest, step)!,
                    _ => true
                )
                    ? Best(_evaluated, likelyOnly: true)
                    : null;
            if (best?.RewardQuest == null)
                best = Best(_evaluated, likelyOnly: false);
            if (
                sourceChoice == null
                && best != null
                && RandomWaysBefore(best, quest, step) is { } random
            )
            {
                if (best.Input != null)
                {
                    if (!requirement)
                        chain.Insert(
                            0,
                            new RequirementLink(
                                step.TargetName ?? step.Description,
                                Array.Empty<string>()
                            )
                        );
                    step = IngredientStep(step, best.Input, best.InputQuantity);
                    requirement = true;
                }
                if (requirement)
                    chain.Add(
                        new RequirementLink(
                            step.TargetName ?? step.Description,
                            Array.Empty<string>()
                        )
                    );
                step = SourceStep(
                    step,
                    ItemSourcePolicy
                        .SourcesFor(quest, step)!
                        .FindAll(ItemSourcePolicy.IsRandomSource)
                );
                return FinishAtRandom(random);
            }
            if (best == null)
            {
                if (
                    step.TargetType == "item"
                    && HasAvailableRandomSource(
                        ItemSourcePolicy.SourcesFor(quest, step),
                        sourceChoice
                    )
                )
                {
                    if (sourceChoice != null)
                        step = SourceStep(step, new List<ItemSource>(sourceChoice.Members));
                    if (requirement)
                        chain.Add(
                            new RequirementLink(
                                step.TargetName ?? step.Description,
                                Array.Empty<string>()
                            )
                        );
                    return FinishAtRandom(
                        RandomWays.Describe(
                            ItemSourcePolicy.SourcesFor(quest, step),
                            step.TargetName ?? step.Description,
                            IsOpenAtRandom
                        )
                    );
                }
                if (requirement)
                    chain.Add(
                        new RequirementLink(
                            step.TargetName ?? step.Description,
                            Array.Empty<string>()
                        )
                    );
                return NestedAction(ItemSourcePolicy.SourcesFor(quest, step), step) is { } action
                    ? FinishManually(action)
                    : Finish(
                        false,
                        requirement ? NoWayToNeeded(quest, step) : NoSourceMessage(quest, step)
                    );
            }
            foreach (var atom in best.Advisories ?? NoAtoms)
            {
                if (
                    advisories.Exists(existing =>
                        existing.Kind == atom.Kind
                        && existing.Ref == atom.Ref
                        && existing.Slot == atom.Slot
                    )
                )
                    continue;
                advisories.Add(atom);
                chain.Add(new RequirementLink(_gates.Describe(atom), Array.Empty<string>(), atom));
            }
            if (best.Failure != null)
            {
                if (
                    best.Missing?.First is GateAtom failedAtom
                    && failedAtom.Kind != GateAtomKind.QuestNotDone
                )
                {
                    if (!requirement)
                        chain.Insert(
                            0,
                            new RequirementLink(
                                step.TargetName ?? step.Description,
                                Array.Empty<string>()
                            )
                        );
                    chain.Add(
                        new RequirementLink(
                            DescribeGroup(best.Missing.Group!),
                            Alternatives(best.Missing),
                            failedAtom
                        )
                    );
                }
                return Fail(best.Failure);
            }
            if (best.Missing != null)
            {
                if (!requirement)
                    chain.Insert(
                        0,
                        new RequirementLink(
                            step.TargetName ?? step.Description,
                            Array.Empty<string>()
                        )
                    );
                var choice = best.Missing;
                var atom = choice.First!;
                if (!visited.Add("atom:" + atom.Kind + ":" + atom.Ref + ":" + atom.Slot))
                    return Fail(Failure.Cycle);
                chain.Add(
                    new RequirementLink(DescribeGroup(choice.Group!), Alternatives(choice), atom)
                );
                if (best.Activation?.Warning is string offeringWarning)
                {
                    preparationWarnings ??= new List<string>();
                    if (!preparationWarnings.Contains(offeringWarning))
                        preparationWarnings.Add(offeringWarning);
                }
                if (!TryRequirement(atom, quest, out var nextQuest, out var nextStep))
                    return atom.Kind == GateAtomKind.ItemWorn
                        ? FinishManually(
                            new ManualAction(atom.Ref, null, _gates.Describe(atom) + ".")
                        )
                        : Finish(false, NoRequirementSourceMessage(atom, quest));
                quest = nextQuest;
                step = nextStep;
                requirement = true;
                continue;
            }
            if (best.RewardQuest != null)
            {
                if (!requirement)
                    chain.Insert(
                        0,
                        new RequirementLink(
                            step.TargetName ?? step.Description,
                            Array.Empty<string>()
                        )
                    );
                var nextStep = _currentStep(best.RewardQuest, best.Source?.VariantKey);
                if (nextStep == null)
                    return Finish(
                        false,
                        $"You need to finish {best.RewardQuest.DisplayName} first. The guide knows no next step for it."
                    );
                var atom = new GateAtom
                {
                    Kind = GateAtomKind.QuestDone,
                    Ref = best.RewardQuest.DBName,
                };
                chain.Add(new RequirementLink(_gates.Describe(atom), Array.Empty<string>(), atom));
                quest = best.RewardQuest;
                step = nextStep;
                requirement = true;
                continue;
            }
            if (best.Input != null && available != null)
                for (int i = available.Count - 1; i >= 0; i--)
                    if (!ReferenceEquals(available[i].Input, best.Input))
                        available.RemoveAt(i);
            if (best.Input != null)
            {
                if (!requirement)
                    chain.Insert(
                        0,
                        new RequirementLink(
                            step.TargetName ?? step.Description,
                            Array.Empty<string>()
                        )
                    );
                step = IngredientStep(step, best.Input, best.InputQuantity);
                requirement = true;
            }
            if (best.Activation.HasValue && available != null)
                available.RemoveAll(candidate => !ReferenceEquals(candidate, best));
            bool constrainSource =
                best.Source != null
                && (
                    sourceChoice != null
                    || requirement
                    || best.HadGatedAlternative
                    || best.Activation.HasValue
                    || best.Source.AcquisitionKey != null
                    || gatedAlternative
                );
            List<AdventureGuide.Data.SpawnPoint>? availableSpawns = null;
            if (constrainSource)
            {
                var sources = PlacesOf(available!, out availableSpawns);
                step = SourceStep(step, sources);
            }
            bool selectPlacement =
                step.TargetType != "item"
                || best.Activation.HasValue
                || (constrainSource && available!.Count == 1 && best.Source!.AlikePlaces == null);
            if (requirement)
                chain.Add(
                    new RequirementLink(
                        best.Source?.Name ?? step.TargetName ?? step.Description,
                        Array.Empty<string>()
                    )
                );
            var result = Finish(
                true,
                best.Activation?.Instruction,
                selectPlacement ? best.Scene : null,
                selectPlacement ? best.Spawn : null,
                selectPlacement ? best.Placement?.EntryLine : null,
                availableSpawns
            );
            result.Activation = best.Activation;
            return result;
        }

        RequirementResolution FinishManually(ManualAction action)
        {
            var result = Finish(false, action.Text);
            result.Manual = action;
            return result;
        }

        RequirementResolution FinishAtRandom(string? ways)
        {
            var result = Finish(true, ways);
            result.IsRandom = true;
            return result;
        }

        RequirementResolution Fail(Failure failure)
        {
            var result = Finish(false, failure.Message);
            result.IsWayBlocked = failure.IsWay;
            return result;
        }

        RequirementResolution Finish(
            bool canNavigate,
            string? message,
            string? selectedScene = null,
            AdventureGuide.Data.SpawnPoint? selectedSpawn = null,
            ZoneLineEntry? entryLine = null,
            IReadOnlyList<AdventureGuide.Data.SpawnPoint>? availableSpawns = null
        )
        {
            if (preparationWarnings != null)
                foreach (var warning in preparationWarnings)
                    if (message == null || message.IndexOf(warning, StringComparison.Ordinal) < 0)
                        message = message == null ? warning : message + "\n" + warning;
            return new RequirementResolution(
                quest,
                step,
                canNavigate,
                message,
                chain,
                advisories,
                selectedScene,
                selectedSpawn,
                entryLine,
                availableSpawns
            );
        }
    }

    /// <summary>Why something can't be reached. "IsWay" says that only the way there is missing.</summary>
    private sealed class Failure(string message, bool isWay)
    {
        public static readonly Failure NoRoute = new(
            "The guide knows no open way there yet.",
            true
        );
        public static readonly Failure Cycle = new("The guide knows no way there.", true);
        public static readonly Failure Gone = new("This is no longer available.", false);
        public static readonly Failure NoGroup = new("The guide knows no way there.", false);

        public string Message { get; } = message;
        public bool IsWay { get; } = isWay;
    }

    private sealed class Choice
    {
        public List<GateAtom>? Group;
        public GateAtom? First;
        public IReadOnlyList<List<GateAtom>>? Groups;
        public int Missing;
        public int Cost = int.MaxValue;
        public Failure? Failure;
    }

    private sealed class Candidate
    {
        public string Scene = "";
        public ItemSource? Source;
        public AdventureGuide.Data.SpawnPoint? Spawn;
        public PlacementRoute? Placement;
        public QuestEntry? RewardQuest;
        public readonly List<int> Conditions = new();
        public List<GateAtom>? Advisories;
        public readonly List<ItemSource> SourceChain = new();
        public ItemSource? Input;
        public double InputQuantity;
        public Choice? Missing;
        public Failure? Failure;
        public int Hops;
        public bool Friendly => SourceChain.Exists(source => source.Friendly);
        public bool HadGatedAlternative;
        public ActivationReference? ActivationReference;
        public OfferingEndpoint? Activation;
    }

    private IEnumerable<Candidate> Candidates(
        QuestEntry quest,
        QuestStep step,
        ZoneGraph.RouteLookup routes,
        SourceChoice? selectedChoice
    )
    {
        foreach (var candidate in RawCandidates(quest, step, routes, selectedChoice))
        {
            if (candidate.Spawn?.Activations == null)
            {
                WaysLookedAt++;
                yield return candidate;
                continue;
            }
            foreach (var reference in candidate.Spawn.Activations)
            {
                var offered = new Candidate
                {
                    Scene = candidate.Scene,
                    Source = candidate.Source,
                    Spawn = candidate.Spawn,
                    Placement = candidate.Placement,
                    RewardQuest = candidate.RewardQuest,
                    Input = candidate.Input,
                    InputQuantity = candidate.InputQuantity,
                    HadGatedAlternative = candidate.HadGatedAlternative,
                    ActivationReference = reference,
                };
                offered.Conditions.AddRange(candidate.Conditions);
                offered.SourceChain.AddRange(candidate.SourceChain);
                WaysLookedAt++;
                yield return offered;
            }
        }
    }

    private IEnumerable<Candidate> RawCandidates(
        QuestEntry quest,
        QuestStep step,
        ZoneGraph.RouteLookup routes,
        SourceChoice? selectedChoice
    )
    {
        if (step.Location != null)
        {
            yield return new Candidate { Scene = step.Location.Scene };
            yield break;
        }
        if (step.TargetType == "item")
        {
            var sources = ItemSourcePolicy.SourcesFor(quest, step);
            if (sources != null)
                foreach (var candidate in SourceCandidates(sources, routes, selectedChoice))
                    yield return candidate;
            yield break;
        }
        if (
            step.TargetKey != null
            && _data.CharacterSpawns.TryGetValue(step.TargetKey, out var spawns)
        )
        {
            bool gated = spawns.Exists(spawn => !_gates.IsSpawnAvailable(spawn));
            foreach (var spawn in spawns)
            {
                var candidate = new Candidate
                {
                    Scene = spawn.Scene,
                    Spawn = spawn,
                    HadGatedAlternative = gated,
                };
                if (spawn.Condition.HasValue)
                    candidate.Conditions.Add(spawn.Condition.Value);
                yield return candidate;
            }
            yield break;
        }
        string? destinationScene = step.ZoneName == null ? null : _data.GetSceneName(step.ZoneName);
        if (destinationScene == null && step.TargetType == "zone")
            destinationScene = _graph.SceneOf(step.TargetKey);
        if (destinationScene != null)
            yield return new Candidate { Scene = destinationScene };
    }

    private IEnumerable<Candidate> SourceCandidates(
        List<ItemSource> sources,
        ZoneGraph.RouteLookup routes,
        SourceChoice? selectedChoice = null
    )
    {
        bool gated = sources.Exists(source =>
            !source.IsRepeatedPlace
            && (!_gates.IsSourceAvailable(source) || HasEntryPlacement(source))
        );
        foreach (var source in sources)
        {
            // The first place of its kind stands for the others until the way is chosen.
            if (source.IsRepeatedPlace)
                continue;
            if (
                selectedChoice != null
                && !selectedChoice.Contains(source)
                && !SourceNavigationSelection.ContainsMember(source.Children, selectedChoice)
            )
                continue;
            if (!ItemSourcePolicy.NeedsUsedItem(source, _gates.Facts.ItemCount, sources))
                continue;
            if (selectedChoice == null && ItemSourcePolicy.IsGamble(source))
                continue;
            if (source.Type == "quest_reward" && source.QuestKey != null)
            {
                var quest = _data.GetByStableKey(source.QuestKey);
                var step = quest == null ? null : _currentStep(quest, source.VariantKey);
                string? rewardScene =
                    step == null ? null : StepSceneResolver.ResolveScene(quest!, step, _data);
                if (step != null)
                {
                    var candidate = new Candidate
                    {
                        Scene = rewardScene ?? "",
                        Source = source,
                        RewardQuest = quest,
                        HadGatedAlternative = gated,
                        SourceChain = { source },
                    };
                    if (source.Condition.HasValue)
                        candidate.Conditions.Add(source.Condition.Value);
                    yield return candidate;
                }
                continue;
            }
            if (
                source.Children is { Count: > 0 }
                && ItemSourcePolicy.HasPendingChildren(source, _gates.Facts.ItemCount)
            )
            {
                foreach (
                    var candidate in SourceCandidates(
                        source.Children,
                        routes,
                        selectedChoice?.Contains(source) == true ? null : selectedChoice
                    )
                )
                {
                    if (source.Condition.HasValue)
                        candidate.Conditions.Insert(0, source.Condition.Value);
                    candidate.HadGatedAlternative |= gated;
                    candidate.SourceChain.Insert(0, source);
                    if (source.Type == "ingredient")
                    {
                        candidate.Input = source;
                        candidate.InputQuantity = ItemSourcePolicy.RequiredInputQuantity(
                            source,
                            sources
                        );
                    }
                    yield return candidate;
                }
                continue;
            }
            if (!ItemSourcePolicy.IsStaticCandidate(source))
                continue;
            if (source.AcquisitionKey != null)
            {
                var location = source.CanonicalLocation;
                if (location?.Scene == null || location.Relation == "unlocated")
                {
                    // Without a place, only what the source requires can lead anywhere.
                    if (!_gates.IsSourceAvailable(source))
                        yield return new Candidate { Source = source, SourceChain = { source } };
                }
                else
                {
                    var spawn = source.CanonicalSpawn;
                    var candidate = new Candidate
                    {
                        Scene = location.Scene,
                        Source = source,
                        Spawn = spawn,
                        SourceChain = { source },
                        HadGatedAlternative = gated,
                    };
                    if (source.Condition.HasValue)
                        candidate.Conditions.Add(source.Condition.Value);
                    if (spawn?.Condition is int condition)
                        candidate.Conditions.Add(condition);
                    yield return candidate;
                }
                continue;
            }

            if (
                source.SourceKey != null
                && _data.CharacterSpawns.TryGetValue(source.SourceKey, out var spawns)
            )
            {
                foreach (var spawn in spawns)
                {
                    var placement = spawn.Entries == null ? null : routes.GetPlacementRoute(spawn);
                    if (spawn.Entries != null && placement == null)
                        continue;
                    var candidate = new Candidate
                    {
                        Scene = spawn.Scene,
                        Source = source,
                        Spawn = spawn,
                        Placement = placement,
                        HadGatedAlternative = gated,
                        SourceChain = { source },
                    };
                    if (source.Condition.HasValue)
                        candidate.Conditions.Add(source.Condition.Value);
                    if (spawn.Condition.HasValue)
                        candidate.Conditions.Add(spawn.Condition.Value);
                    yield return candidate;
                }
                continue;
            }
            string? sourceScene = source.Scene;
            if (_data.TryPlace(source.SourceKey, out var position))
                sourceScene = position.Scene;
            sourceScene ??= source.Zone == null ? null : _data.GetSceneName(source.Zone);
            if (sourceScene != null)
            {
                var candidate = new Candidate
                {
                    Scene = sourceScene,
                    Source = source,
                    HadGatedAlternative = gated,
                    SourceChain = { source },
                };
                if (source.Condition.HasValue)
                    candidate.Conditions.Add(source.Condition.Value);
                yield return candidate;
            }
        }
    }

    /// <summary>
    /// The sources and spawn points of the chosen ways, each with all places of its kind.
    /// The places of a source follow each other in the guide's order, as if the search had
    /// looked at each of them.
    /// </summary>
    private static List<ItemSource> PlacesOf(
        List<Candidate> chosen,
        out List<AdventureGuide.Data.SpawnPoint> spawns
    )
    {
        var sources = new List<ItemSource>();
        spawns = new List<AdventureGuide.Data.SpawnPoint>();
        var seen = new HashSet<object>();
        for (int i = 0; i < chosen.Count; )
        {
            int start = sources.Count;
            var first = chosen[i].Source?.FirstPlace;
            do
            {
                var (source, spawn) = (chosen[i].Source, chosen[i].Spawn);
                if (source != null && seen.Add(source))
                {
                    if (source.AlikePlaces is { } alike)
                        sources.AddRange(alike);
                    else
                        sources.Add(source);
                }
                if (first == null && spawn != null && seen.Add(spawn))
                    spawns.Add(spawn);
                i++;
            } while (first != null && i < chosen.Count && chosen[i].Source?.FirstPlace == first);
            if (first == null)
                continue;
            sources.Sort(start, sources.Count - start, ByPlace);
            for (int at = start; at < sources.Count; at++)
                if (sources[at].CanonicalSpawn is { } place && seen.Add(place))
                    spawns.Add(place);
        }
        return sources;
    }

    private static readonly Comparer<ItemSource> ByPlace = Comparer<ItemSource>.Create(
        (one, two) => one.PlaceIndex.CompareTo(two.PlaceIndex)
    );

    private bool HasEntryPlacement(ItemSource source)
    {
        if (source.AcquisitionKey != null)
            return source.CanonicalSpawn?.Entries != null;
        if (
            source.SourceKey != null
            && _data.CharacterSpawns.TryGetValue(source.SourceKey, out var spawns)
            && spawns.Exists(spawn => spawn.Entries != null)
        )
            return true;
        return source.Children?.Exists(HasEntryPlacement) == true;
    }

    private void Evaluate(
        Candidate candidate,
        QuestStep step,
        QuestEntry owner,
        ZoneGraph.RouteLookup routes,
        ZoneLineEntry? pinnedLine
    )
    {
        string scene = routes.Scene;
        foreach (var source in candidate.SourceChain)
        {
            var (failure, choices) = SourceChoices(source, owner, routes);
            candidate.Failure ??= failure;
            foreach (var choice in choices)
                Apply(candidate, choice);
        }
        if (candidate.Spawn != null)
            candidate.Placement ??= routes.GetPlacementRoute(candidate.Spawn);
        if (candidate.Spawn != null && candidate.Placement == null)
        {
            candidate.Failure = Failure.NoRoute;
            return;
        }
        if (
            candidate.Spawn?.Entries == null
            && pinnedLine?.Condition is int pinnedCondition
            && string.Equals(scene, pinnedLine.Scene, StringComparison.Ordinal)
            && _graph.ResolveDestination(pinnedLine).HasValue
            && !string.Equals(scene, candidate.Scene, StringComparison.Ordinal)
        )
            Apply(candidate, Select(pinnedCondition, owner, routes));
        foreach (int condition in candidate.Conditions)
            Apply(candidate, Select(condition, owner, routes));
        if (candidate.Placement?.EntryLine?.Condition is int entryCondition)
            Apply(candidate, Select(entryCondition, owner, routes));
        if (candidate.ActivationReference is { } activationReference)
        {
            var spawn = candidate.Spawn!;
            string character = _data.ActivationCharacter(spawn);
            var endpoint = OfferingNavigation.Resolve(
                _data,
                spawn,
                activationReference,
                character,
                scene,
                _gates.Facts.ItemCount,
                _isLive
            );
            candidate.Activation = endpoint;
            if (endpoint.MissingItem != null)
            {
                var offering = _data.Activations[activationReference.Key].Offerings[
                    activationReference.Offering
                ];
                Apply(
                    candidate,
                    SelectGroups(
                        new List<List<GateAtom>> { new() { offering.Requirement } },
                        owner,
                        routes
                    )
                );
            }
        }
        // The fight that brings the character is won when it is there.
        if (
            candidate.Advisories != null
            && candidate.Spawn is { } awaited
            && _data.IsAwaited(awaited)
            && string.Equals(awaited.Scene, scene, StringComparison.Ordinal)
            && (candidate.Source == null ? step.TargetKey : candidate.Source.SourceKey) is { } there
            && _isThere(there, step.TargetType == "item" ? step.TargetName : null)
        )
            candidate.Advisories = null;
        if (candidate.Scene.Length == 0)
        {
            candidate.Hops = int.MaxValue;
            return;
        }
        var route =
            candidate.Spawn == null
                ? routes.FindRoute(candidate.Scene)
                : candidate.Placement!.Value.Route;
        if (
            route == null
            && (
                candidate.Spawn != null
                || string.Equals(scene, candidate.Scene, StringComparison.Ordinal)
            )
        )
            return;
        if (route == null)
        {
            // A reward's scene is only the first source of its quest's current step.
            // Following the reward resolves that step's own sources and routes.
            if (candidate.RewardQuest != null)
                candidate.Hops = int.MaxValue;
            else
                candidate.Failure ??= Failure.NoRoute;
            return;
        }
        candidate.Hops = route.Path.Count - 1;
        // The fallback route may have an open first hop and a locked later hop.
        for (int hop = 1; hop < route.Path.Count; hop++)
            if (HopChoice(route.Path[hop - 1], route.Path[hop], owner, routes) is { } choice)
                Apply(candidate, choice);
    }

    private (Failure? Failure, List<Choice> Choices) SourceChoices(
        ItemSource source,
        QuestEntry owner,
        ZoneGraph.RouteLookup routes
    )
    {
        if (_sources.TryGetValue(source, out var result))
            return result;
        var requirements = _gates.SourceRequirements(source);
        result = (
            _gates.CanonicalSourceFailure(source) is { } message
                ? new Failure(message, false)
                : null,
            requirements.Count == 0 ? NoChoices : new List<Choice>(requirements.Count)
        );
        foreach (var groups in requirements)
            result.Choices.Add(SelectGroups(groups, owner, routes));
        _sources.Add(source, result);
        return result;
    }

    /// <summary>What the easiest zone line between two scenes takes.</summary>
    private Choice? HopChoice(
        string from,
        string to,
        QuestEntry owner,
        ZoneGraph.RouteLookup routes
    )
    {
        if (_hops.TryGetValue((from, to), out var best))
            return best;
        foreach (var condition in _graph.ConditionsForHop(from, to))
        {
            if (!_gates.CanBecomeAvailable(condition))
                continue;
            var choice = condition.HasValue ? Select(condition.Value, owner, routes) : new Choice();
            if (best == null || Better(choice, best))
                best = choice;
        }
        _hops.Add((from, to), best);
        return best;
    }

    private void Apply(Candidate candidate, Choice choice)
    {
        if (choice.Group != null || choice.Failure != null)
        {
            if (candidate.Missing == null && candidate.Failure == null)
            {
                candidate.Missing = choice.First == null ? null : choice;
                candidate.Failure = choice.Failure;
            }
        }
        if (choice.Groups == null)
            return;
        foreach (var group in choice.Groups)
        foreach (var atom in group)
            if (atom.IsAdvisory)
                (candidate.Advisories ??= new()).Add(atom);
    }

    private bool WaitsForPursuedQuest(GateAtom atom) =>
        atom.Kind == GateAtomKind.QuestDone && _pursued.Contains(atom.Ref) && !_gates.Holds(atom);

    private bool CanOpen(int? condition)
    {
        if (!_gates.CanBecomeAvailable(condition))
            return false;
        if (!condition.HasValue)
            return true;
        foreach (var group in _data.Conditions[condition.Value])
            if (!group.Exists(WaitsForPursuedQuest))
                return true;
        return false;
    }

    private Choice Select(int condition, QuestEntry owner, ZoneGraph.RouteLookup routes) =>
        SelectGroups(_data.Conditions[condition], owner, routes);

    private Choice SelectGroups(
        IReadOnlyList<List<GateAtom>> groups,
        QuestEntry owner,
        ZoneGraph.RouteLookup routes
    )
    {
        Choice? best = null;
        foreach (var group in groups)
        {
            var choice = new Choice { Groups = groups, Group = group };
            foreach (var atom in group)
            {
                if (_gates.Holds(atom))
                    continue;
                choice.Missing++;
                choice.First ??= atom;
                if (
                    atom.Kind == GateAtomKind.QuestNotDone
                    || atom.Kind == GateAtomKind.AccountState && atom.Value == "false"
                )
                    choice.Failure = Failure.Gone;
                else if (WaitsForPursuedQuest(atom))
                    choice.Failure ??= Failure.Cycle;
            }
            // An item that only has to be put on needs no way to it.
            if (
                choice.First is { Kind: GateAtomKind.ItemWorn } worn
                && _gates.Facts.ItemCount(worn.Ref) > 0
            )
                choice.Cost = 0;
            else if (choice.First != null && choice.Failure == null)
                (choice.Cost, choice.Failure) = CachedCost(choice.First, owner, routes);
            if (best == null || Better(choice, best))
                best = choice;
        }
        return best ?? new Choice { Groups = groups, Failure = Failure.NoGroup };
    }

    private static bool Better(Choice candidate, Choice best)
    {
        if ((candidate.Failure == null) != (best.Failure == null))
            return candidate.Failure == null;
        if (candidate.Missing != best.Missing)
            return candidate.Missing < best.Missing;
        return candidate.Cost < best.Cost;
    }

    private static Candidate? Best(List<Candidate> candidates, bool likelyOnly)
    {
        Candidate? best = null;
        foreach (var candidate in candidates)
        {
            if (
                likelyOnly
                && candidate.SourceChain.Count > 0
                && ItemSourcePolicy.IsUnlikely(candidate.SourceChain[0])
            )
                continue;
            if (best == null || Better(candidate, best))
                best = candidate;
        }
        return best;
    }

    private static bool Better(Candidate candidate, Candidate best)
    {
        if ((candidate.Failure == null) != (best.Failure == null))
            return candidate.Failure == null;
        // Killing a friendly character is the last way, however near they are.
        if (candidate.Friendly != best.Friendly)
            return best.Friendly;
        if ((candidate.Missing == null) != (best.Missing == null))
            return candidate.Missing == null;
        // A quest reward competes by rank. The nearest place says nothing about
        // it, because the quest leads on to other places.
        if (
            (candidate.RewardQuest == null) != (best.RewardQuest == null)
            && candidate.SourceChain.Count > 0
            && best.SourceChain.Count > 0
        )
        {
            int way = ItemSourcePolicy.CompareWays(candidate.SourceChain[0], best.SourceChain[0]);
            return way != 0 ? way < 0 : candidate.RewardQuest == null;
        }
        if (candidate.Missing != null && best.Missing != null)
        {
            // The progression build orders ways that still need something, so a
            // way that comes later, such as a buy-back after the quest that takes
            // the item, never leads before an earlier one.
            int order =
                candidate.SourceChain.Count == 0 || best.SourceChain.Count == 0
                    ? 0
                    : ItemSourcePolicy.CompareWays(candidate.SourceChain[0], best.SourceChain[0]);
            if (order != 0)
                return order < 0;
            if (candidate.Missing.Missing != best.Missing.Missing)
                return candidate.Missing.Missing < best.Missing.Missing;
            if (candidate.Missing.Cost != best.Missing.Cost)
                return candidate.Missing.Cost < best.Missing.Cost;
        }
        return candidate.Hops < best.Hops;
    }

    private (int Cost, Failure? Failure) CachedCost(
        GateAtom atom,
        QuestEntry owner,
        ZoneGraph.RouteLookup routes
    )
    {
        var key = (atom.Kind, atom.Ref, atom.Slot);
        if (!_costs.TryGetValue(key, out var result))
        {
            int cost = RequirementCost(atom, owner, routes, out bool hasCandidate);
            result = (
                cost,
                cost == int.MaxValue
                    ? new Failure(NoRequirementSourceMessage(atom, owner), hasCandidate)
                    : null
            );
            _costs.Add(key, result);
        }
        return result;
    }

    private int RequirementCost(
        GateAtom atom,
        QuestEntry owner,
        ZoneGraph.RouteLookup routes,
        out bool hasCandidate
    )
    {
        hasCandidate = false;
        if (!TryRequirement(atom, owner, out var quest, out var step))
            return int.MaxValue;
        int best = int.MaxValue;
        foreach (var candidate in Candidates(quest, step, routes, null))
        {
            hasCandidate = true;
            // A reward's current step can name another reward. Follow it only
            // in Resolve, rather than expanding its dependency tree to rank it.
            if (candidate.Scene.Length == 0)
            {
                best = Math.Min(best, int.MaxValue - 1);
                continue;
            }
            if (candidate.Spawn != null)
            {
                var placement = candidate.Placement ?? routes.GetPlacementRoute(candidate.Spawn);
                if (placement != null)
                    best = Math.Min(best, placement.Value.Route?.Path.Count - 1 ?? 0);
                continue;
            }
            best = Math.Min(best, routes.HopCount(candidate.Scene));
        }
        // A known quest step can explain a non-spatial source such as crafting.
        // Follow it before stopping so the endpoint remains the quest's current step.
        if (
            !hasCandidate
            && (
                atom.Kind == GateAtomKind.QuestDone
                || ReadyAction(quest, step) != null
                || NestedAction(ItemSourcePolicy.SourcesFor(quest, step), step) != null
            )
        )
            return int.MaxValue - 1;
        return best;
    }

    /// <summary>
    /// The random ways to the item, such as treasure map chests, when a likely one
    /// ranks before the best way with a place, which still needs something or is
    /// far above the player's level. Null while the place should lead.
    /// </summary>
    private string? RandomWaysBefore(Candidate best, QuestEntry quest, QuestStep step)
    {
        if (
            step.TargetType != "item"
            || best.RewardQuest != null
            || best.Failure is { IsWay: true }
        )
            return null;
        int depth = best.Input == null ? 0 : best.SourceChain.IndexOf(best.Input) + 1;
        if (depth >= best.SourceChain.Count)
            return null;
        var way = best.SourceChain[depth];
        var siblings =
            best.Input == null ? ItemSourcePolicy.SourcesFor(quest, step) : best.Input.Children;
        if (
            siblings == null
            || best.Missing == null && !(way.Level > ItemSourcePolicy.Reach(siblings, _gates.Facts))
        )
            return null;
        if (
            !siblings.Exists(source =>
                ItemSourcePolicy.IsRandomSource(source)
                && !ItemSourcePolicy.IsUnlikely(source)
                && _gates.IsSourceAvailable(source)
                && ItemSourcePolicy.CompareWays(source, way) < 0
            )
        )
            return null;
        return RandomWays.Describe(
            siblings,
            (best.Input == null ? step.TargetName : best.Input.Name) ?? step.Description,
            IsOpenAtRandom
        );
    }

    /// <summary>Whether the way is open at the player's level, which decides the chest in the ground.</summary>
    private bool IsOpenAtRandom(ItemSource source) =>
        _gates.IsSourceAvailable(source)
        && ItemSourcePolicy.FitsLevel(source, _gates.Facts.PlayerLevel);

    private bool HasAvailableRandomSource(
        List<ItemSource>? sources,
        SourceChoice? selectedChoice = null
    )
    {
        if (sources == null)
            return false;
        foreach (var source in sources)
        {
            if (
                selectedChoice != null
                && !selectedChoice.Contains(source)
                && !SourceNavigationSelection.ContainsMember(source.Children, selectedChoice)
            )
                continue;
            if (!_gates.IsSourceAvailable(source))
                continue;
            if (
                ItemSourcePolicy.IsRandomSource(source)
                || HasAvailableRandomSource(
                    source.Children,
                    selectedChoice?.Contains(source) == true ? null : selectedChoice
                )
            )
                return true;
        }
        return false;
    }

    private string RequirementName(GateAtom atom) =>
        atom.Kind is GateAtomKind.QuestDone or GateAtomKind.QuestNotDone
            ? _data.GetByDBName(atom.Ref)?.DisplayName ?? atom.Ref
        : _data.GateItems.TryGetValue(atom.Ref, out var item) ? item.Name
        : atom.Ref;

    private string NoRequirementSourceMessage(GateAtom atom, QuestEntry owner)
    {
        if (TryRequirement(atom, owner, out var quest, out var step))
            return NoWayToNeeded(quest, step);
        if (atom.Kind == GateAtomKind.ItemWorn)
            return _gates.Describe(atom) + ".";
        string name = RequirementName(atom);
        return atom.Kind switch
        {
            GateAtomKind.QuestDone =>
                $"You need to finish {name} first. The guide knows no way to start it.",
            GateAtomKind.ItemNotHeld => _gates.Describe(atom) + ".",
            GateAtomKind.AccountState => "You need to claim your Reliquary first.",
            _ => $"You need {name} first. The guide knows no way to get it.",
        };
    }

    private string NoSourceMessage(QuestEntry quest, QuestStep step)
    {
        string name = step.TargetName ?? quest.DisplayName;
        var crafting = FindCraftingSource(ItemSourcePolicy.SourcesFor(quest, step));
        return crafting != null
            ? $"{name} is crafted ({crafting.Name}). The guide knows no way to what it is made of."
            : $"The guide knows no way to get {name}.";
    }

    /// <summary>The same for something that another step needs.</summary>
    private string NoWayToNeeded(QuestEntry quest, QuestStep step) =>
        FindCraftingSource(ItemSourcePolicy.SourcesFor(quest, step)) != null
            ? NoSourceMessage(quest, step)
            : $"You need {step.TargetName ?? quest.DisplayName} first. The guide knows no way to get it.";

    /// <summary>
    /// The quest that has to be done before the step's character finishes this
    /// one, or null when none is missing.
    /// </summary>
    private QuestEntry? QuestBeforeEnding(QuestEntry quest, QuestStep step)
    {
        if (
            QuestStarts.EndingConditionOf(quest, step) is not int condition
            || !CanOpen(condition)
            || _gates.IsAvailable(condition)
        )
            return null;
        foreach (var group in _data.Conditions[condition])
        foreach (var atom in group)
            if (
                atom.Kind == GateAtomKind.QuestDone
                && !_gates.Holds(atom)
                && !WaitsForPursuedQuest(atom)
            )
                return _data.GetByDBName(atom.Ref);
        return null;
    }

    /// <summary>What the player can do right now with what is in the bags.</summary>
    private ManualAction? ReadyAction(QuestEntry quest, QuestStep step)
    {
        if (step.TargetType != "item" || step.TargetKey == null)
            return null;
        if (step.Action == "read" && _gates.Facts.ItemCount(step.TargetKey) > 0)
            return new ManualAction(
                step.TargetKey,
                null,
                $"You have {step.TargetName}. Read it from your bags."
            );
        var sources = ItemSourcePolicy.SourcesFor(quest, step);
        if (sources != null)
            foreach (var source in sources)
                if (IsReady(source))
                    return Ready(source, step.TargetKey, step.TargetName ?? quest.DisplayName);
        return null;
    }

    private bool IsReady(ItemSource source) =>
        source.Children is { Count: > 0 }
        && _gates.IsSourceAvailable(source)
        && (
            source.Type == "crafting"
                ? !ItemSourcePolicy.HasPendingChildren(source, _gates.Facts.ItemCount)
                : source.Type == "item_use"
                    && !ItemSourcePolicy.NeedsUsedItem(source, _gates.Facts.ItemCount)
        );

    private static ManualAction Ready(ItemSource source, string itemKey, string itemName)
    {
        if (source.Type == "item_use")
            return new ManualAction(itemKey, source, $"Use {source.Name} to get {itemName}.");
        string text =
            $"You have the materials for {itemName}. Craft it at a forge with {source.Name}";
        if (source.Fuel is { Count: > 0 } fuel)
            text +=
                ", and add fuel: " + string.Join(" or ", fuel.ConvertAll(item => item.ItemName));
        return new ManualAction(itemKey, source, text + ".");
    }

    /// <summary>
    /// The first action without a place among the sources and their inputs:
    /// one that is ready, or an enemy who appears anywhere in a zone.
    /// </summary>
    private ManualAction? NestedAction(List<ItemSource>? sources, QuestStep step) =>
        step.TargetKey == null
            ? null
            : NestedAction(sources, step.TargetKey, step.TargetName ?? step.Description);

    private ManualAction? NestedAction(List<ItemSource>? sources, string itemKey, string itemName)
    {
        if (sources == null)
            return null;
        foreach (var source in sources)
        {
            if (!_gates.IsSourceAvailable(source))
                continue;
            if (IsReady(source))
                return Ready(source, itemKey, itemName);
            if (ItemSourcePolicy.IsGamble(source))
                continue;
            if (source.Type is "crafting" or "item_use" or "ingredient")
            {
                if (!ItemSourcePolicy.NeedsUsedItem(source, _gates.Facts.ItemCount, sources))
                    continue;
                bool isInput = source.Type == "ingredient" && source.ItemStableKey != null;
                if (
                    NestedAction(
                        source.Children,
                        isInput ? source.ItemStableKey! : itemKey,
                        isInput ? source.Name ?? itemName : itemName
                    ) is
                    { } nested
                )
                    return nested;
            }
            else if (source.Type is "drop" or "vendor" or "dialog_give")
                return new ManualAction(
                    itemKey,
                    source,
                    source.Instruction
                        ?? $"{UI.SourceListText.Action(source)} to get {itemName}. The guide knows no exact place."
                );
        }
        return null;
    }

    private ItemSource? FindCraftingSource(List<ItemSource>? sources)
    {
        if (sources == null)
            return null;
        foreach (var source in sources)
        {
            if (!_gates.IsSourceAvailable(source))
                continue;
            if (source.Type == "crafting")
                return source;
            if (FindCraftingSource(source.Children) is { } crafting)
                return crafting;
        }
        return null;
    }

    private bool TryRequirement(
        GateAtom atom,
        QuestEntry owner,
        out QuestEntry quest,
        out QuestStep step
    )
    {
        quest = owner;
        step = null!;
        if (atom.Kind == GateAtomKind.QuestDone)
        {
            var requiredQuest = _data.GetByDBName(atom.Ref) ?? _data.GetByStableKey(atom.Ref);
            if (requiredQuest == null || _currentStep(requiredQuest, null) is not { } current)
                return false;
            quest = requiredQuest;
            step = current;
            return true;
        }
        if (
            (
                atom.Kind is GateAtomKind.ItemHeld or GateAtomKind.KeyHeld
                || atom.Kind
                    is GateAtomKind.PlanningSlotItem
                        or GateAtomKind.RoomFurnished
                        or GateAtomKind.ItemWorn
                    && _gates.Facts.ItemCount(atom.Ref) <= 0
            ) && _data.GateItems.TryGetValue(atom.Ref, out var item)
        )
        {
            step = new QuestStep
            {
                Action = "obtain",
                TargetType = "item",
                TargetKey = atom.Ref,
                TargetName = item.Name,
                Description = "Obtain " + item.Name + ".",
                Sources = item.Sources,
            };
            return true;
        }
        if (atom.Kind is GateAtomKind.RoomFurnished or GateAtomKind.PlanningSlotItem)
        {
            if (_data.PlanningTable is not { } table)
                return false;
            step = PlanningStep(table, atom);
            return true;
        }
        return false;
    }

    private QuestStep PlanningStep(StepLocation table, GateAtom atom) =>
        new()
        {
            Action = "go_to",
            TargetType = "location",
            TargetKey = table.StableKey,
            TargetName = table.DisplayName,
            Description =
                atom.Kind == GateAtomKind.PlanningSlotItem
                    ? atom.Instruction
                        ?? throw new InvalidOperationException(
                            "Planning slot atom has no instruction"
                        )
                    : $"Put the {RequirementName(atom)} in a Reliquary room at the planning table.",
            Location = table,
        };

    private static QuestStep IngredientStep(
        QuestStep original,
        ItemSource input,
        double quantity
    ) =>
        new()
        {
            Order = original.Order,
            Action = "obtain",
            Description = "Obtain " + input.Name + ".",
            TargetName = input.Name,
            TargetType = "item",
            TargetKey = input.ItemStableKey,
            Quantity = (int)Math.Ceiling(quantity),
            Sources = input.Children,
        };

    private static QuestStep SourceStep(QuestStep original, List<ItemSource> sources) =>
        new()
        {
            Order = original.Order,
            Action = original.Action,
            Description = original.Description,
            TargetName = original.TargetName,
            TargetType = original.TargetType,
            TargetKey = original.TargetKey,
            Quantity = original.Quantity,
            ZoneName = original.ZoneName,
            Keyword = original.Keyword,
            Tips = original.Tips,
            OrGroup = original.OrGroup,
            RequirementVariant = original.RequirementVariant,
            OutputQuality = original.OutputQuality,
            LevelEstimate = original.LevelEstimate,
            Sources = sources,
        };

    private string DescribeGroup(List<GateAtom> group) =>
        _gates.DescribeAll(group.FindAll(atom => !atom.IsAdvisory && !_gates.Holds(atom)));

    private IReadOnlyList<string> Alternatives(Choice choice)
    {
        var alternatives = new List<string>();
        foreach (var group in choice.Groups!)
        {
            if (ReferenceEquals(group, choice.Group))
                continue;
            string label = DescribeGroup(group);
            if (label.Length > 0)
                alternatives.Add(label);
        }
        return alternatives;
    }
}
