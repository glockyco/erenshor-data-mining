using AdventureGuide.Data;
using AdventureGuide.State;

namespace AdventureGuide.Navigation;

public static class NavigationResolutionPolicy
{
    /// <summary>
    /// The step to lead to: the one the player picked while it is still to do,
    /// else the quest's current step. Zero means that no step is left to lead to.
    /// "pinned" says whether the player picked another step than the current one.
    /// </summary>
    public static int SelectOriginStepOrder(
        QuestEntry quest,
        int selectedOrder,
        ref bool pinned,
        QuestStateTracker state,
        GuideData data
    )
    {
        var steps = quest.Steps;
        if (steps == null)
            return 0;
        int current = StepProgress.GetCurrentStepIndex(quest, state, data);
        if (pinned)
        {
            int selected = steps.FindIndex(step => step.Order == selectedOrder);
            pinned =
                selected >= 0
                && selected != current
                && StepProgress.IsStillToDo(quest, selected, current, state, data);
            if (pinned)
                return selectedOrder;
        }
        for (int i = current; i < steps.Count; i++)
            if (steps[i].TargetKey != null || steps[i].Location != null)
                return steps[i].Order;
        return 0;
    }

    /// <summary>The prison, which releases the player after a while.</summary>
    private const string PrisonScene = "Detention";

    /// <summary>
    /// Tell the player how to leave a zone without an open way out, such as Brax's
    /// Plane of Elements, instead of only that nothing can be reached.
    /// </summary>
    public static RequirementResolution ExplainDeadEnd(
        RequirementResolution result,
        string scene,
        bool hasOpenExit
    ) =>
        hasOpenExit || !result.IsWayBlocked
            ? result
            : WithMessage(
                result,
                scene == PrisonScene
                    ? "You need to be released from prison first."
                    : "You need to leave this zone first, and no path leads out of it. Use a Mooring Coin or a Box of Portals, or have an Arcanist cast Returning Wish or Portal to Reliquary."
            );

    /// <summary>The same plan, but navigation is impossible for the given reason.</summary>
    public static RequirementResolution WithMessage(RequirementResolution result, string message) =>
        new(
            result.Quest,
            result.Step,
            false,
            message,
            result.Chain,
            result.Advisories,
            result.SelectedScene,
            result.SelectedSpawn,
            result.EntryLine,
            result.AvailableSpawns
        )
        {
            Manual = result.Manual,
            IsRandom = result.IsRandom,
        };

    /// <summary>The same plan for a step that led to another quest first.</summary>
    internal static RequirementResolution StartingWith(RequirementResolution result, string label)
    {
        var chain = new List<RequirementLink>(result.Chain.Count + 1)
        {
            new RequirementLink(label, Array.Empty<string>()),
        };
        chain.AddRange(result.Chain);
        return WithChain(result, chain, result.Advisories);
    }

    private static RequirementResolution WithChain(
        RequirementResolution result,
        IReadOnlyList<RequirementLink> chain,
        IReadOnlyList<GateAtom> advisories
    ) =>
        new(
            result.Quest,
            result.Step,
            result.CanNavigate,
            result.Message,
            chain,
            advisories,
            result.SelectedScene,
            result.SelectedSpawn,
            result.EntryLine,
            result.AvailableSpawns
        )
        {
            Activation = result.Activation,
            Manual = result.Manual,
            IsRandom = result.IsRandom,
            IsWayBlocked = result.IsWayBlocked,
        };

    public static IReadOnlyList<RequirementLink> CaptureAdvisories(RequirementResolution? result)
    {
        if (result == null || result.Advisories.Count == 0)
            return Array.Empty<RequirementLink>();
        var context = new List<RequirementLink>(result.Advisories.Count);
        foreach (var link in result.Chain)
            if (link.Atom is { IsAdvisory: true })
                context.Add(link);
        return context;
    }

    public static RequirementResolution PreserveAdvisories(
        RequirementResolution result,
        IReadOnlyList<RequirementLink> context
    )
    {
        List<RequirementLink>? chain = null;
        List<GateAtom>? advisories = null;
        foreach (var link in context)
        {
            if (link.Atom is not { IsAdvisory: true } atom)
                continue;
            bool present = false;
            var existing = advisories ?? result.Advisories;
            for (int i = 0; i < existing.Count; i++)
                if (ReferenceEquals(existing[i], atom))
                {
                    present = true;
                    break;
                }
            if (present)
                continue;
            chain ??= new List<RequirementLink>(result.Chain);
            advisories ??= new List<GateAtom>(result.Advisories);
            chain.Add(link);
            advisories.Add(atom);
        }
        return chain == null ? result : WithChain(result, chain, advisories!);
    }

    public static bool ShouldResolveRequirements(int stateVersion, int resolutionVersion) =>
        stateVersion != resolutionVersion;

    /// <summary>Keeps an existing endpoint only when re-resolution preserves its effective plan.</summary>
    public static bool CanReuseEndpoint(
        RequirementResolution? previous,
        RequirementResolution current,
        bool hasTarget,
        bool containsItemUse
    ) =>
        hasTarget
        // Item-use children depend on inventory even when their source references are unchanged.
        && !containsItemUse
        && previous != null
        && previous.Activation == null
        && current.Activation == null
        && previous.CanNavigate
        && current.CanNavigate
        && SameStep(previous.Quest, previous.Step, current.Quest, current.Step)
        && ReferenceEquals(previous.Step.Location, current.Step.Location)
        && string.Equals(
            previous.SelectedScene,
            current.SelectedScene,
            StringComparison.OrdinalIgnoreCase
        )
        && ReferenceEquals(previous.SelectedSpawn, current.SelectedSpawn)
        && ReferenceEquals(previous.EntryLine, current.EntryLine)
        && SameReferences(previous.AvailableSpawns, current.AvailableSpawns)
        && SameReferences(
            ItemSourcePolicy.SourcesFor(previous.Quest, previous.Step),
            ItemSourcePolicy.SourcesFor(current.Quest, current.Step)
        );

    private static bool SameReferences<T>(IReadOnlyList<T>? previous, IReadOnlyList<T>? current)
        where T : class
    {
        if (ReferenceEquals(previous, current))
            return true;
        if (previous == null || current == null || previous.Count != current.Count)
            return false;
        for (int i = 0; i < previous.Count; i++)
        {
            if (!ReferenceEquals(previous[i], current[i]))
                return false;
        }
        return true;
    }

    public static bool SameStep(
        QuestEntry questA,
        QuestStep stepA,
        QuestEntry questB,
        QuestStep stepB
    ) =>
        string.Equals(questA.DBName, questB.DBName, StringComparison.OrdinalIgnoreCase)
        && stepA.Order == stepB.Order
        && string.Equals(stepA.TargetKey, stepB.TargetKey, StringComparison.OrdinalIgnoreCase);

    /// <summary>Whether the plan may lead to this spawn point, which is open now.</summary>
    internal static bool IsSelectedSpawn(
        RequirementResolution? plan,
        AdventureGuide.Data.SpawnPoint spawn,
        GateConditions gates
    )
    {
        if (!gates.IsSpawnAvailable(spawn))
            return false;
        if (plan?.AvailableSpawns != null)
            return plan.IsAvailableSpawn(spawn);
        return (
                plan?.SelectedSpawn == null
                || (plan.SelectedSpawn.Entries == null && spawn.Entries == null)
                || ReferenceEquals(plan.SelectedSpawn, spawn)
            )
            && (
                plan?.SelectedScene == null
                || string.Equals(
                    plan.SelectedScene,
                    spawn.Scene,
                    StringComparison.OrdinalIgnoreCase
                )
            );
    }

    /// <summary>What the plan goes for right before its action, or null when nothing is missing.</summary>
    internal static GateAtom? LastRequirement(RequirementResolution plan)
    {
        for (int i = plan.Chain.Count - 1; i >= 0; i--)
            if (plan.Chain[i].Atom is { IsAdvisory: false } atom)
                return atom;
        return null;
    }

    /// <summary>
    /// Whether the guide leads to what the requirement asks for. What is left is
    /// a task for the player, or can no longer be met.
    /// </summary>
    internal static bool LeadsTo(GateAtom requirement, GuideData data) =>
        requirement.Kind switch
        {
            GateAtomKind.QuestDone => data.GetByDBName(requirement.Ref)
                is { HasSteps: true, CannotComplete: false },
            GateAtomKind.ItemHeld
            or GateAtomKind.KeyHeld
            or GateAtomKind.PlanningSlotItem
            or GateAtomKind.RoomFurnished => data.GateItems.ContainsKey(requirement.Ref),
            _ => false,
        };

    public static bool CanUseZoneLine(ZoneLineEntry line, GateConditions gates) =>
        gates.CanBecomeAvailable(line.Condition);
}
