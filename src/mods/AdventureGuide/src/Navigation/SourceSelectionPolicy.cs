namespace AdventureGuide.Navigation;

/// <summary>What is there now beats what has yet to come back, which goes by time.</summary>
public static class SourceSelectionPolicy
{
    /// <summary>"absent" is a mined ore node or a kind of enemy of which none lives.</summary>
    public static bool IsBetter(
        bool absent,
        float distance,
        float respawn,
        bool bestAbsent,
        float bestDistance,
        float bestRespawn
    )
    {
        if (absent != bestAbsent)
            return !absent;
        if (absent && respawn != bestRespawn)
            return respawn < bestRespawn;
        return distance < bestDistance;
    }

    // Source coordinates are rounded to two decimal places in the guide.
    public static bool MatchesNode(float squaredDistance) => squaredDistance <= 0.01f;
}
