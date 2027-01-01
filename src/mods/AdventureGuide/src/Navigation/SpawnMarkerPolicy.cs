namespace AdventureGuide.Navigation;

internal static class SpawnMarkerPolicy
{
    internal static bool ShowsPlacement(bool offeringSpawned, bool targetAlive) =>
        !offeringSpawned || targetAlive;

    /// <summary>
    /// Whether a missing character stands there again after leaving and
    /// entering the zone. Only characters that the scene itself holds do.
    /// Scripts, triggers, won fights and furniture bring the others.
    /// </summary>
    internal static bool RespawnsOnEntry(
        AdventureGuide.Data.SpawnPoint spawn,
        AdventureGuide.State.GateConditions gates
    ) =>
        spawn.IsDirectlyPlaced
        && string.IsNullOrEmpty(spawn.SourceScript)
        && spawn.Appears == null
        && !gates.UsesFurnishings(spawn.Condition)
        && !gates.FollowsFight(spawn.Condition);

    internal static MarkerType? TypeWhenTargetLost(SpawnPointPhase phase) =>
        phase switch
        {
            SpawnPointPhase.NightLocked => MarkerType.NightSpawn,
            SpawnPointPhase.Respawning => MarkerType.DeadSpawn,
            _ => null,
        };

    internal static bool ResetReady(int resetFrame, int currentFrame) =>
        resetFrame >= 0 && currentFrame > resetFrame;
}
