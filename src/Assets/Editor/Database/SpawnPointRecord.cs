#nullable enable

using SQLite;

[Table("SpawnPoints")]
public class SpawnPointRecord
{
    public const string TableName = "SpawnPoints";

    [PrimaryKey]
    public string StableKey { get; set; } = string.Empty;
    public string ObjectKey { get; set; } = string.Empty;
    public bool ComponentIsEnabled { get; set; }

    public string Scene { get; set; } = string.Empty;
    public float X { get; set; }
    public float Y { get; set; }
    public float Z { get; set; }

    public bool IsEnabled { get; set; }

    /// <summary>
    /// Off for a point that waits for a script or a quest. Without one of them it never spawns.
    /// </summary>
    public bool CanSpawn { get; set; }
    public bool IsDirectlyPlaced { get; set; }
    public int RareNPCChance { get; set; }
    public int LevelMod { get; set; }
    public float? SpawnDelay1 { get; set; }
    public float? SpawnDelay2 { get; set; }
    public float? SpawnDelay3 { get; set; }
    public float? SpawnDelay4 { get; set; }
    public bool Staggerable { get; set; }
    public float StaggerMod { get; set; }
    public bool NightSpawn { get; set; }

    /// <summary>
    /// The game skips the saved respawn timer, so the spawn starts over each time you
    /// enter the zone.
    /// </summary>
    public bool IgnoresPastData { get; set; }
    public string? PatrolPoints { get; set; }
    public bool LoopPatrol { get; set; }
    public float RandomWanderRange { get; set; }

    [ForeignKey(typeof(QuestRecord), "StableKey")]
    public string? SpawnUponQuestCompleteStableKey { get; set; }

    [ForeignKey(typeof(CharacterRecord), "StableKey")]
    public string? ProtectorStableKey { get; set; }
}
