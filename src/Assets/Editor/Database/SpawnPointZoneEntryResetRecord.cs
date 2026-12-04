#nullable enable

using SQLite;

/// <summary>
/// A spawn point whose respawn delay a scene controller sets when the zone loads.
/// </summary>
[Table("SpawnPointZoneEntryResets")]
public sealed class SpawnPointZoneEntryResetRecord
{
    [PrimaryKey]
    public string ResetKey { get; set; } = "";

    [ForeignKey(typeof(SpawnPointRecord), "StableKey")]
    public string SpawnPointStableKey { get; set; } = "";

    /// <summary>Hierarchy key of the controller that sets the delay.</summary>
    public string ControllerObjectKey { get; set; } = "";

    /// <summary>Game type of the controller. Its delay is pinned by a code fact.</summary>
    public string Script { get; set; } = "";
}
