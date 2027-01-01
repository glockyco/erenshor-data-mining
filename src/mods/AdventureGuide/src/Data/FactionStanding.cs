namespace AdventureGuide.Data;

/// <summary>
/// The player's standing with one faction. A character attacks on sight at a
/// standing of zero or less (NPCAggroArea), and a positive one also calms a
/// character that is hostile by nature (NPC.BehaviorUpdate). The standing
/// changes during play, so every source of the faction shares this object.
/// </summary>
public sealed class FactionStanding
{
    public FactionStanding(float value) => IsPeaceful = value > 0f;

    /// <summary>Whether the faction's characters leave the player alone.</summary>
    public bool IsPeaceful { get; private set; }

    /// <summary>Returns whether the characters' behavior towards the player changed.</summary>
    internal bool Update(float value)
    {
        bool peaceful = value > 0f;
        if (peaceful == IsPeaceful)
            return false;
        IsPeaceful = peaceful;
        return true;
    }
}
