using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.State;

namespace AdventureGuide.UI;

/// <summary>
/// What the page of a quest says. It draws nothing, so that the tests can
/// compare the page with a fresh one. Everything is rebuilt when the selection
/// or the player's state changes, so that drawing a frame formats nothing.
/// </summary>
internal sealed class QuestPage
{
    private readonly GuideData _data;
    private readonly QuestStateTracker _state;
    private readonly NavigationController _nav;
    private readonly Func<string, bool> _isCompleted;

    private DisplayCacheRevision _displayCacheRevision;
    private readonly Dictionary<QuestStep, StepDisplay> _steps = new();
    private readonly Dictionary<(SourceChoice Choice, ItemSource Source), Way> _ways = new();
    private int _currentStep;
    private readonly List<(string Label, string Value)> _headerLines = new();
    private readonly List<(string Text, bool Secondary)> _rewardLines = new();
    private readonly List<(Prerequisite Prerequisite, string Label)> _prerequisites = new();
    private bool _prerequisitesMet;
    private readonly Dictionary<QuestStep, ZoneLineAlternativeLabels> _zoneLineLabels = new();
    private readonly Dictionary<ZoneLineEntry, List<GateRequirement>> _zoneRequirements = new();
    private string? _levelZoneLine;

    private readonly QuestDependencies _dependencies;

    /// <summary>The quest that the cached steps and ways belong to.</summary>
    private QuestEntry? _quest;

    // Where the current step led when the page was made. That also rests on the
    // hour, the player's position, living creatures and ore.
    private (RequirementResolution? Plan, ItemSource? Source) _planned;
    private float _lookedAt;

    /// <summary>The tracker looks as often for the same.</summary>
    private const float SecondsBetweenLooks = 2f;

    public static readonly IReadOnlyList<SourceChoice> NoWays = Array.Empty<SourceChoice>();

    public QuestPage(GuideData data, QuestStateTracker state, NavigationController nav)
    {
        _data = data;
        _state = state;
        _nav = nav;
        _dependencies = new QuestDependencies(data, state);
        _isCompleted = key => _data.GetByStableKey(key) is { } quest && _state.IsCompleted(quest);
    }

    public int CurrentStep => _currentStep;
    public List<(string Label, string Value)> HeaderLines => _headerLines;
    public List<(string Text, bool Secondary)> RewardLines => _rewardLines;
    public List<(Prerequisite Prerequisite, string Label)> Prerequisites => _prerequisites;
    public bool PrerequisitesMet => _prerequisitesMet;
    public string? LevelZoneLine => _levelZoneLine;

    public StepDisplay this[QuestStep step] => _steps[step];

    public bool IsCompleted(string questStableKey) => _isCompleted(questStableKey);

    /// <summary>Bring the page up to date. Call before each frame that draws it.</summary>
    public void Show(string? selectedKey)
    {
        // A chest or a character that a script brings can change the planned way.
        int version = _nav.Planner.Revision;
        bool isCurrent = _displayCacheRevision.IsCurrent(selectedKey, version);
        float now = UnityEngine.Time.realtimeSinceStartup;
        if (isCurrent && now - _lookedAt < SecondsBetweenLooks)
            return;
        // The arrow has just searched for the same change. One frame later is soon
        // enough for a page that is open already.
        if (!isCurrent && _quest?.DBName == selectedKey && _nav.Planner.HasSearched)
            return;
        _lookedAt = now;
        if (!isCurrent)
        {
            _displayCacheRevision.Invalidate();
            Rebuild(selectedKey);
            _planned = PlannedNow();
            _displayCacheRevision.Commit(selectedKey, version);
            return;
        }
        var planned = PlannedNow();
        if (planned == _planned)
            return;
        _planned = planned;
        var step = _quest!.Steps![_currentStep];
        _steps[step] = CacheStep(_quest, step);
    }

    private (RequirementResolution? Plan, ItemSource? Source) PlannedNow()
    {
        if (
            _quest?.Steps is not { } steps
            || _currentStep >= steps.Count
            || _state.IsFinished(_quest)
        )
            return default;
        var plan = _nav.Planner.Plan(_quest, steps[_currentStep]);
        return (plan.Requirements, plan.Source);
    }

    public ZoneLineAlternativeLabels LabelsOf(QuestStep step)
    {
        if (!_zoneLineLabels.TryGetValue(step, out var labels))
        {
            labels = new ZoneLineAlternativeLabels(step.Order);
            _zoneLineLabels.Add(step, labels);
        }
        return labels;
    }

    /// <summary>A part is an item of its own, such as an ingredient, and no way to the item.</summary>
    public static bool IsPart(SourceChoice choice) => choice.Primary.Type == "ingredient";

    /// <summary>A way on one line, such as "Defeat Lost Soul (45%), Island Tomb, enemy level 4".</summary>
    public static string Summary(ItemSource source, QuestEntry? reward)
    {
        string line =
            reward != null ? $"Reward of {reward.DisplayName}" : SourceListText.Name(source);
        if (SourceListText.Side(source) is string side)
            line += $" ({side})";
        if (SourceListText.Place(source) is string place)
            line += $", {place}";
        return source.IsPeaceful ? line + ", not hostile" : line;
    }

    public List<GateRequirement> RequirementsOf(ZoneLineEntry line)
    {
        if (!_zoneRequirements.TryGetValue(line, out var needs))
        {
            needs = CacheGateRequirements(_state.Gates.Explain(line.Condition));
            _zoneRequirements.Add(line, needs);
        }
        return needs;
    }

    public IReadOnlyList<SourceChoice> PartsOf(ItemSource source)
    {
        if (source.Children == null)
            return NoWays;
        if (!_parts.TryGetValue(source, out var parts))
        {
            parts = OpenWays(
                ItemSourcePolicy.PresentationSources(source.Children),
                source.Children
            );
            _parts.Add(source, parts);
        }
        return parts;
    }

    private readonly Dictionary<ItemSource, IReadOnlyList<SourceChoice>> _parts = new();

    // ── What the page shows ─────────────────────────────────────────

    internal sealed class StepDisplay
    {
        public string Number = "";
        public string Text = "";
        public string? Place;

        /// <summary>The quest that the step completes. Its name in the text is a link.</summary>
        public QuestEntry? Quest;
        public string LinkStart = "";
        public string LinkEnd = "";

        /// <summary>What to do now in that quest.</summary>
        public string? InnerStep;
        public List<string> Notes = null!;
        public string NavTooltip = "";
        public List<GateRequirement>? Requirements;

        /// <summary>What comes now when that isn't the step itself. Only the current step has it.</summary>
        public Guidance? Detour;
        public bool HasRequiredQuantity;
        public bool Navigable;
        public List<ItemSource>? Sources;
        public IReadOnlyList<SourceChoice> Choices = NoWays;
        public SourceChoice? Best;
        public string MoreWays = "";
        public bool HasDetails;
        private SourceChoice[]? _only;

        /// <summary>A list with one way, reused so that drawing allocates nothing.</summary>
        public IReadOnlyList<SourceChoice> Only(SourceChoice choice)
        {
            _only ??= new SourceChoice[1];
            _only[0] = choice;
            return _only;
        }
    }

    internal sealed class Way
    {
        public ItemSource Source = null!;
        public string Action = "";

        /// <summary>The chance or the price, at the right edge.</summary>
        public string? Side;
        public readonly List<string> Facts = new();
        public string? Fuel;
        public List<GateRequirement> Needs = new();
        public QuestEntry? Reward;
        public IReadOnlyList<SourceChoice> Parts = NoWays;
        public bool Navigable;
        public bool IsNeeded;
        public string? Places;
        public readonly List<string> PlaceLines = new();
        public ItemSource? CheckedFor;
        public bool LeadsHere;
        public ItemSource? LedToSource;
        public string LedTo = "";
        public float Height;
    }

    internal sealed class GateRequirement
    {
        public string Text = "";
        public QuestEntry? Quest;

        /// <summary>Whether [NAV] leads to it by itself, so that it is no task for the player.</summary>
        public bool IsLedTo;
    }

    private List<GateRequirement> CacheGateRequirements(IReadOnlyList<GateAtom> atoms)
    {
        var requirements = new List<GateRequirement>(atoms.Count);
        foreach (var atom in atoms)
            requirements.Add(RequirementOf(atom));
        return requirements;
    }

    private GateRequirement RequirementOf(GateAtom atom) =>
        new()
        {
            Text = _state.Gates.Describe(atom),
            Quest = atom.Kind is GateAtomKind.QuestDone or GateAtomKind.QuestNotDone
                ? _data.GetByDBName(atom.Ref)
                : null,
            IsLedTo = NavigationResolutionPolicy.LeadsTo(atom, _data),
        };

    private void Rebuild(string? questKey)
    {
        _steps.Clear();
        _ways.Clear();
        _parts.Clear();
        _representatives.Clear();
        _zoneLineLabels.Clear();
        _zoneRequirements.Clear();
        _headerLines.Clear();
        _rewardLines.Clear();
        _prerequisites.Clear();
        _levelZoneLine = null;
        _prerequisitesMet = true;

        var quest = _quest = questKey == null ? null : _data.GetByDBName(questKey);
        if (quest == null)
            return;

        CacheHeader(quest);
        CacheRewards(quest.Rewards);
        if (quest.Prerequisites != null)
        {
            _prerequisitesMet =
                _state.IsFinished(quest)
                || PrerequisitePolicy.AllMet(quest.Prerequisites, _isCompleted);
            var inSteps = CollectStepTreeQuestKeys(quest);
            foreach (var prerequisite in quest.Prerequisites)
            {
                // An alternative stays, or the others would look required.
                if (prerequisite.Alternative == null && inSteps.Contains(prerequisite.QuestKey))
                    continue;
                _prerequisites.Add(
                    (
                        prerequisite,
                        PrerequisitePolicy.Label(
                            prerequisite,
                            _prerequisites.Count == 0 ? null : _prerequisites[^1].Prerequisite
                        )
                    )
                );
            }
        }
        _currentStep = StepProgress.GetCurrentStepIndex(quest, _state, _data);
        if (quest.Steps != null)
            foreach (var step in quest.Steps)
                _steps.Add(step, CacheStep(quest, step));
    }

    /// <summary>
    /// Collect quest stable keys that are already visible in the step tree:
    /// complete_quest step targets and quest_reward item sources.
    /// Called once per display-cache rebuild, not during frame rendering.
    /// </summary>
    private static HashSet<string> CollectStepTreeQuestKeys(QuestEntry quest)
    {
        var keys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        if (quest.Steps != null)
        {
            foreach (var step in quest.Steps)
            {
                if (step.Action == "complete_quest" && step.TargetKey != null)
                    keys.Add(step.TargetKey);
                if (step.Sources != null)
                    CollectQuestRewardKeys(step.Sources, keys);
            }
        }
        if (quest.RequiredItems != null)
        {
            foreach (var ri in quest.RequiredItems)
            {
                if (ri.Sources != null)
                    CollectQuestRewardKeys(ri.Sources, keys);
            }
        }
        return keys;
    }

    private static void CollectQuestRewardKeys(List<ItemSource> sources, HashSet<string> keys)
    {
        foreach (var src in sources)
        {
            if (src.Type == "quest_reward" && src.QuestKey != null)
                keys.Add(src.QuestKey);
            if (src.Children != null)
                CollectQuestRewardKeys(src.Children, keys);
        }
    }

    private void CacheHeader(QuestEntry quest)
    {
        int? level = quest.LevelEstimate?.Recommended;
        string? zone = quest.ZoneContext;
        bool repeatable = quest.Flags is { Repeatable: true };
        if (level != null || zone != null || repeatable)
        {
            string meta = level != null ? $"Level {level}" : "";
            if (zone != null)
            {
                if (meta.Length > 0)
                    meta += "  \u00b7  ";
                meta += zone;
            }
            if (repeatable)
            {
                if (meta.Length > 0)
                    meta += "  \u00b7  ";
                meta += "Repeatable";
            }
            if (_state.IsCompleted(quest))
                meta += "  \u00b7  Completed";
            _levelZoneLine = meta;
        }

        if (quest.Acquisition != null)
        {
            foreach (var acq in quest.Acquisition)
            {
                string? line = acq.Method switch
                {
                    "dialog" when acq.SourceName != null => $"Given by: {acq.SourceName}",
                    "item_read" when acq.SourceName != null => $"Read: {acq.SourceName}",
                    "zone_entry" when acq.SourceName != null => $"Enter: {acq.SourceName}",
                    "quest_chain" when acq.SourceName != null => $"Chain from: {acq.SourceName}",
                    _ => acq.SourceName != null ? $"From: {acq.SourceName}" : null,
                };
                if (line == null)
                    continue;
                if (acq.ZoneName != null && acq.Method == "dialog")
                    line += $" ({acq.ZoneName})";
                // A giver with two lines still is one giver.
                AddHeaderLine(quest, line, acq.SourceName);
            }
        }

        if (quest.Completion != null)
        {
            foreach (var comp in quest.Completion)
            {
                string? line = comp.Method switch
                {
                    "item_turnin" or "dialog" when comp.SourceName != null =>
                        $"Turn in to: {comp.SourceName}",
                    "zone" or "scripted" when comp.SourceName != null =>
                        $"Complete at: {comp.SourceName}",
                    _ when comp.SourceName != null => $"Complete: {comp.SourceName}",
                    _ => null,
                };
                if (line == null)
                    continue;
                if (comp.ZoneName != null && comp.Method is "item_turnin" or "dialog")
                    line += $" ({comp.ZoneName})";
                AddHeaderLine(quest, line, comp.SourceName);
            }
        }
    }

    /// <summary>
    /// Split "Given by: Fredrick" so that the page can show the label. A step
    /// that names the same person or place already says it.
    /// </summary>
    private void AddHeaderLine(QuestEntry quest, string line, string? name)
    {
        if (quest.Steps != null)
            foreach (var step in quest.Steps)
                if (
                    name != null
                    && (
                        string.Equals(step.TargetName, name, StringComparison.OrdinalIgnoreCase)
                        || step.Description.Contains(name, StringComparison.OrdinalIgnoreCase)
                    )
                )
                    return;
        if (string.Equals(name, quest.ZoneContext, StringComparison.OrdinalIgnoreCase))
            return;
        int end = line.IndexOf(": ", StringComparison.Ordinal) + 1;
        var parts = (line.Substring(0, end), line.Substring(end).TrimStart());
        if (!_headerLines.Contains(parts))
            _headerLines.Add(parts);
    }

    private void CacheRewards(RewardInfo? r)
    {
        if (r == null)
            return;
        if (r.XP > 0)
            _rewardLines.Add(($"{r.XP} XP", false));
        if (r.Gold > 0)
            _rewardLines.Add(($"{r.Gold} Gold", false));
        if (r.Items is { Count: > 0 })
            _rewardLines.Add(
                (string.Join(" or ", r.Items.ConvertAll(item => item.ItemName)), false)
            );
        else if (r.ItemName != null)
            _rewardLines.Add((r.ItemName, false));

        // Vendor item unlock
        if (r.VendorUnlock != null)
            _rewardLines.Add(
                ($"Unlocks {r.VendorUnlock.ItemName} at {r.VendorUnlock.VendorName}", false)
            );

        // Zone line unlocks
        if (r.UnlockedZoneLines != null)
        {
            foreach (var zl in r.UnlockedZoneLines)
            {
                string text = $"Opens path from {zl.FromZone} to {zl.ToZone}";
                if (zl.CoRequirements is { Count: > 0 })
                    text += $" (also requires {string.Join(", ", zl.CoRequirements)})";
                _rewardLines.Add((text, false));
            }
        }

        // Character spawn unlocks
        if (r.UnlockedCharacters != null)
        {
            foreach (var ch in r.UnlockedCharacters)
            {
                string text =
                    ch.Zone != null ? $"Enables {ch.Name} in {ch.Zone}" : $"Enables {ch.Name}";
                if (ch.CoRequirements is { Count: > 0 })
                    text += $" (also requires {string.Join(", ", ch.CoRequirements)})";
                _rewardLines.Add((text, false));
            }
        }

        // Next quest in chain
        if (r.NextQuestName != null)
            _rewardLines.Add(($"Next quest: {r.NextQuestName}", true));
        if (r.FactionEffects != null)
        {
            foreach (var fe in r.FactionEffects)
            {
                string sign = fe.Amount >= 0 ? "+" : "";
                _rewardLines.Add(($"{fe.FactionName}: {sign}{fe.Amount}", false));
            }
        }
        if (r.AlsoCompletes is { Count: > 0 })
            _rewardLines.Add(($"Also completes: {string.Join(", ", r.AlsoCompletes)}", true));
    }

    private StepDisplay CacheStep(QuestEntry quest, QuestStep step)
    {
        var display = new StepDisplay
        {
            Number = step.Order.ToString(),
            Text = step.Description,
            NavTooltip = $"Show the way to {step.TargetName ?? "this step"}",
            Notes = StepText.Notes(quest, step, _state),
        };

        // Collect steps: have/need counts change only with the state version.
        if (StepCountPolicy.ShowsInventoryCount(step))
        {
            int have = _state.CountItem(step.TargetKey!);
            display.Text += $" ({have}/{step.Quantity})";
            display.HasRequiredQuantity = have >= step.Quantity!.Value;
        }
        else if (step.Action == "event")
            display.Place = step.TargetName;
        else if (
            step.Action is not "collect" and not "obtain" and not "read"
            && step.LevelEstimate?.Factors is { Count: > 0 } factors
            && !string.Equals(factors[0].Name, step.TargetName, StringComparison.OrdinalIgnoreCase)
        )
            display.Place = factors[0].Name;
        if (
            step.Action is "kill"
            && step.LevelEstimate?.Recommended is int level
            && level != quest.LevelEstimate?.Recommended
        )
            display.Text += $" (level {level})";

        var sources = ItemSourcePolicy.SourcesFor(quest, step);
        if (step.TargetType == "item" && sources != null)
        {
            foreach (var source in sources)
            {
                if (HasNavigableSource(source))
                {
                    display.Navigable = true;
                    break;
                }
            }
        }
        else if (step.TargetType == "character")
        {
            display.Navigable =
                step.TargetKey != null
                && _data.CharacterSpawns.ContainsKey(step.TargetKey)
                && _state.Gates.IsCharacterAvailable(step.TargetKey);
            if (step.TargetKey != null)
                display.Requirements = CacheGateRequirements(
                    _state.Gates.ExplainCharacter(step.TargetKey)
                );
        }
        if (!_state.IsFinished(quest))
        {
            var closed = _state.Gates.Explain(
                (
                    _state.IsActionable(quest) || _state.CanRepeat(quest)
                        ? null
                        : QuestStarts.ConditionOf(quest, step)
                ) ?? QuestStarts.EndingConditionOf(quest, step)
            );
            if (closed.Count > 0)
                (display.Requirements ??= new()).AddRange(CacheGateRequirements(closed));
        }
        if (step.TargetType == "zone")
            display.Navigable = step.ZoneName != null || step.TargetKey != null;

        if (
            (step.Action is "collect" or "obtain" or "read")
            && step.TargetName != null
            && sources is { Count: > 0 }
        )
        {
            display.Sources = sources;
            display.Choices = OpenWays(SourceChoice.ForSources(sources), sources);
            display.Best = PlannedWay(quest, step, display.Choices)
                ?? BestWay(display.Choices, sources);
            display.Choices = StartingWith(display.Choices, display.Best!);
            display.MoreWays =
                display.Choices.Count == 2
                    ? "1 more way"
                    : $"{display.Choices.Count - 1} more ways";
            display.Navigable |= GetWay(
                display.Best!,
                Representative(display.Best!, sources),
                sources
            ).Navigable;
        }

        if (step.Action == "complete_quest" && step.TargetKey != null)
        {
            var target = _data.GetByStableKey(step.TargetKey);
            int start =
                target == null
                    ? -1
                    : display.Text.IndexOf(target.DisplayName, StringComparison.Ordinal);
            if (start >= 0)
            {
                display.Quest = target;
                display.LinkStart = display.Text.Substring(0, start);
                display.LinkEnd = display.Text.Substring(start + target!.DisplayName.Length);
                var inner = StepProgress.GetActiveStep(target, _state, _data);
                if (inner.Step != null && !_state.IsCompleted(target))
                    display.InnerStep = StepText.Line(inner.Quest, inner.Step, _state);
            }
        }
        display.HasDetails = display.Choices.Count > 0 || display.Notes.Count > 0;
        if (quest.Steps!.IndexOf(step) == _currentStep && !_state.IsFinished(quest))
        {
            var plan = _nav.Planner.Plan(quest, step);
            var guidance = _nav.Explain(plan.Requirements, plan.Source, quest, step);
            if (guidance.IsDetour)
                display.Detour = guidance;
        }
        return display;
    }

    /// <summary>
    /// The ways worth reading, in the order in which the player can take them
    /// on. Ways that open only after the quest itself are left out.
    /// </summary>
    private IReadOnlyList<SourceChoice> OpenWays(
        IReadOnlyList<SourceChoice> choices,
        List<ItemSource> sources
    ) =>
        choices.Count == 0 || IsPart(choices[0])
            ? choices
            : ItemSourcePolicy.InReadingOrder(
                _dependencies.WithoutWaiting(choices, _quest!),
                sources,
                _state.Gates.Facts
            );

    /// <summary>The way that [NAV] would take, or null when the plan leads to none of them directly.</summary>
    private SourceChoice? PlannedWay(
        QuestEntry quest,
        QuestStep step,
        IReadOnlyList<SourceChoice> choices
    )
    {
        // Only the current step is worth planning on every change.
        if (choices.Count < 2 || quest.Steps!.IndexOf(step) != _currentStep)
            return null;
        var plan = _nav.Planner.Plan(quest, step);
        if (!plan.Requirements.CanNavigate)
            return null;
        foreach (var choice in choices)
            if (
                plan.Source != null
                    ? choice.Contains(plan.Source)
                        || SourceChoice.FindContaining(choice.Primary.Children, plan.Source) != null
                    : plan.Requirements.Quest == quest && IsLikelyAtRandom(choice)
            )
                return choice;
        return null;
    }

    private bool IsLikelyAtRandom(SourceChoice choice) =>
        ItemSourcePolicy.IsRandomSource(choice.Primary)
        && !ItemSourcePolicy.IsUnlikely(choice.Primary)
        && IsSourceAvailable(choice.Primary);

    private static IReadOnlyList<SourceChoice> StartingWith(
        IReadOnlyList<SourceChoice> choices,
        SourceChoice first
    )
    {
        if (ReferenceEquals(choices[0], first))
            return choices;
        var ordered = new List<SourceChoice>(choices.Count) { first };
        foreach (var choice in choices)
            if (!ReferenceEquals(choice, first))
                ordered.Add(choice);
        return ordered;
    }

    /// <summary>The first way that the arrow can lead to or that is likely, or else the first that is open.</summary>
    private SourceChoice? BestWay(IReadOnlyList<SourceChoice> choices, List<ItemSource>? siblings)
    {
        foreach (var choice in choices)
        {
            if (IsLikelyAtRandom(choice))
                return choice;
            foreach (var member in choice.Members)
                if (HasNavigableSource(member, siblings))
                    return choice;
        }
        foreach (var choice in choices)
        foreach (var member in choice.Members)
            if (IsSourceAvailable(member))
                return choice;
        return choices.Count > 0 ? choices[0] : null;
    }

    /// <summary>The place to name for a way: where the arrow leads, or else the best one.</summary>
    public ItemSource Representative(SourceChoice choice, List<ItemSource>? siblings)
    {
        if (_nav.SelectedItemSource is ItemSource selected && choice.Contains(selected))
            return selected;
        if (choice.Members.Count == 1)
            return choice.Primary;
        if (_representatives.TryGetValue(choice, out var known))
            return known;
        ItemSource? open = null;
        foreach (var member in choice.Members)
        {
            if (HasNavigableSource(member, siblings))
            {
                open = member;
                break;
            }
            if (open == null && IsSourceAvailable(member))
                open = member;
        }
        return _representatives[choice] = open ?? choice.Primary;
    }

    private readonly Dictionary<SourceChoice, ItemSource> _representatives = new();

    /// <summary>What a row shows. Formatted when it is first in sight, then kept until the state changes.</summary>
    public Way GetWay(SourceChoice choice, ItemSource src, List<ItemSource>? siblings)
    {
        if (_ways.TryGetValue((choice, src), out var way))
            return way;
        way = new Way
        {
            Source = src,
            IsNeeded = ItemSourcePolicy.NeedsUsedItem(src, _state.CountItemDelegate, siblings),
            Parts = PartsOf(src),
        };
        _ways.Add((choice, src), way);
        foreach (var member in choice.Members)
            way.Navigable |= CanChooseSource(member, siblings);

        if (src.Type == "ingredient")
        {
            double count = ItemSourcePolicy.RequiredInputQuantity(src, siblings);
            way.Action = count > 1 ? $"{src.Name} x{count:0.##}" : src.Name ?? "";
            if (!way.IsNeeded)
                way.Facts.Add("In your bag");
            else if (BestWay(way.Parts, src.Children) is { } best)
            {
                var first = GetWay(best, Representative(best, src.Children), src.Children);
                way.Facts.Add(Summary(first.Source, first.Reward));
                if (way.Parts.Count > 1)
                    way.Facts.Add(
                        way.Parts.Count == 2 ? "1 more way" : $"{way.Parts.Count - 1} more ways"
                    );
            }
            return way;
        }

        way.Action = SourceListText.Name(src);
        bool isTreasure = src.Type == "treasure_chest";
        way.Side = isTreasure ? SourceListText.TreasureOdds(choice) : SourceListText.Side(src);
        if (src.Type == "quest_reward" && src.QuestKey != null)
        {
            way.Reward = _data.GetByStableKey(src.QuestKey);
            if (way.Reward != null && !_state.IsCompleted(way.Reward))
            {
                var inner = StepProgress.GetActiveStep(way.Reward, _state, _data);
                if (inner.Step != null)
                    way.Facts.Add(StepText.Line(inner.Quest, inner.Step, _state));
            }
            // The reward's quest has its own page with everything it needs.
            way.Parts = NoWays;
        }
        // The map names one of many zones, which are behind the arrow.
        if (!isTreasure && SourceListText.Place(src) is string where)
            way.Facts.Add(where);
        if (src.Type == "fishing" && SourceListText.OptionOdds(src) is string odds)
            way.Facts.Add(odds);
        if (SourceListText.Remarks(src) is string remarks)
            way.Facts.Add(remarks);
        if (
            src.Type != "vendor"
            && SourceListText.Preparation(src) is string instruction
            && !SourceListText.RepeatsAction(src, instruction)
        )
            way.Facts.Add(instruction);
        if (src.Fuel is { Count: > 0 } fuel)
            way.Fuel = $"Fuel: {string.Join(" or ", fuel.ConvertAll(item => item.ItemName))}";
        if (choice.Locations.Count > 1)
        {
            way.Places = $"{choice.Locations.Count} places";
            foreach (var location in choice.Locations)
            {
                var spot = location.Primary;
                string line = SourceListText.Place(spot) ?? SourceListText.Name(spot);
                if (spot.X is float x && spot.Y is float y && spot.Z is float z)
                    line += $" ({x:0}, {y:0}, {z:0})";
                if (!isTreasure && SourceListText.Side(spot) is string side && side != way.Side)
                    line += $", {side}";
                way.PlaceLines.Add(line);
            }
        }

        way.Needs = CacheGateRequirements(_state.Gates.Explain(src.Condition));
        if (src.AcquisitionKey != null)
            way.Needs.AddRange(
                CacheGateRequirements(_state.Gates.Explain(src.CanonicalSpawn?.Condition))
            );
        else if (src.SourceKey != null)
            way.Needs.AddRange(CacheGateRequirements(_state.Gates.ExplainCharacter(src.SourceKey)));
        foreach (var family in _state.Gates.SourceRequirements(src))
        {
            List<GateAtom>? best = null;
            int missing = int.MaxValue;
            foreach (var group in family)
            {
                int count = 0;
                foreach (var atom in group)
                    if (!_state.Gates.Holds(atom))
                        count++;
                if (count < missing)
                {
                    best = group;
                    missing = count;
                }
            }
            if (best == null || missing == 0)
                continue;
            foreach (var atom in best)
            {
                if (_state.Gates.Holds(atom))
                    continue;
                var need = RequirementOf(atom);
                if (!way.Needs.Exists(requirement => requirement.Text == need.Text))
                    way.Needs.Add(need);
            }
        }
        return way;
    }

    // ── Helpers ──────────────────────────────────────────────────────

    private bool IsSourceAvailable(ItemSource source) => _state.Gates.IsSourceAvailable(source);

    private bool CanChooseSource(ItemSource source, List<ItemSource>? inputSiblings = null)
    {
        if (source.Type == "treasure_chest")
            return _state.TreasureHunt.State.Active;
        if (ItemSourcePolicy.IsRandomSource(source))
            return false;
        if (
            ItemSourcePolicy.IsStaticCandidate(source)
            && (
                source.Scene != null
                || (source.SourceKey != null && _data.CharacterSpawns.ContainsKey(source.SourceKey))
            )
        )
            return true;
        if (source.Type == "quest_reward" && source.QuestKey != null)
            return _data.GetByStableKey(source.QuestKey)?.HasSteps == true;
        if (
            source.Children != null
            && ItemSourcePolicy.NeedsUsedItem(source, _state.CountItemDelegate, inputSiblings)
        )
        {
            foreach (var child in source.Children)
            {
                if (CanChooseSource(child, source.Children))
                    return true;
            }
        }
        return false;
    }

    private bool HasNavigableSource(ItemSource s, List<ItemSource>? inputSiblings = null)
    {
        if (!IsSourceAvailable(s))
            return false;
        if (s.Type == "treasure_chest")
            return _state.TreasureHunt.State.Active;
        if (
            ItemSourcePolicy.IsRandomSource(s)
            || !ItemSourcePolicy.NeedsUsedItem(s, _state.CountItemDelegate, inputSiblings)
        )
            return false;
        if (ItemSourcePolicy.IsStaticCandidate(s) && s.Scene != null)
            return true;
        if (
            ItemSourcePolicy.IsStaticCandidate(s)
            && s.SourceKey != null
            && _data.CharacterSpawns.TryGetValue(s.SourceKey, out var spawns)
            && spawns.Count > 0
        )
            return true;
        if (s.Children != null)
        {
            foreach (var child in s.Children)
            {
                if (HasNavigableSource(child, s.Children))
                    return true;
            }
        }
        return false;
    }
}
