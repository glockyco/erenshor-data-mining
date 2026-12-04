#nullable enable

using System.Collections.Generic;
using SQLite;
using UnityEngine;

/// <summary>
/// Records the spawn points that <see cref="StowawayPortal"/> gives a fixed delay when
/// its zone loads. The delay itself is the code fact progression.stowaway.spawn_reset.
/// </summary>
public sealed class SpawnPointZoneEntryResetListener : IAssetScanListener<StowawayPortal>
{
    private readonly SQLiteConnection _db;
    private readonly ActivationTargetResolver _activationTargets;
    private readonly Dictionary<string, SpawnPointZoneEntryResetRecord> _records = new();

    public SpawnPointZoneEntryResetListener(
        SQLiteConnection db,
        ActivationTargetResolver activationTargets
    )
    {
        _db = db;
        _activationTargets = activationTargets;
    }

    // code-fact: progression.stowaway.spawn_reset
    public void OnAssetFound(StowawayPortal asset)
    {
        // A prefab asset holds no placement.
        if (!asset.gameObject.scene.IsValid() || asset.EventSpawnsToReset == null)
            return;
        string controller = _activationTargets.Hierarchy.Capture(asset.gameObject);
        foreach (SpawnPoint spawn in asset.EventSpawnsToReset)
        {
            if (spawn == null)
                continue;
            string spawnKey = _activationTargets.GetStableKey(spawn);
            string key = controller + ":" + spawnKey;
            _records[key] = new SpawnPointZoneEntryResetRecord
            {
                ResetKey = key,
                SpawnPointStableKey = spawnKey,
                ControllerObjectKey = controller,
                Script = nameof(StowawayPortal),
            };
        }
    }

    public void OnScanFinished()
    {
        _db.CreateTable<SpawnPointZoneEntryResetRecord>();
        _db.RunInTransaction(() =>
        {
            _db.DeleteAll<SpawnPointZoneEntryResetRecord>();
            _db.InsertAll(_records.Values);
        });
        _records.Clear();
    }
}
