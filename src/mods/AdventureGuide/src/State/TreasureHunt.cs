using AdventureGuide.Data;
using UnityEngine;

namespace AdventureGuide.State;

/// <summary>Cache the manager component; sample its fields without per-frame allocations.</summary>
internal sealed class TreasureHunt
{
    private readonly GuideData _data;
    private Component? _manager;
    private TreasureHunting? _hunting;

    /// <summary>The zone as the game spells it, and as the guide does.</summary>
    private (string? Game, string? Guide) _zone;

    public TreasureHunt(GuideData data) => _data = data;

    public TreasureHuntState State { get; } = new();

    /// <summary>What the last look found.</summary>
    public TreasureHuntChange Change { get; private set; }

    /// <summary>Returns whether the hunt changed.</summary>
    public bool Poll(string currentScene)
    {
        var manager = GameData.GM;
        if (manager != _manager)
        {
            _manager = manager;
            _hunting = manager != null ? manager.GetComponent<TreasureHunting>() : null;
        }
        if (currentScene is "Menu" or "LoadScene" || _hunting == null)
            Change = State.Observe("", 0, 0, 0);
        else
        {
            var loc = _hunting.TreasureLoc;
            string? zone = _hunting.TreasureZone;
            if (zone != _zone.Game)
                _zone = (zone, zone == null ? null : _data.SpellScene(zone));
            Change = State.Observe(_zone.Guide, loc.x, loc.y, loc.z);
        }
        return Change != TreasureHuntChange.None;
    }

    public void Clear()
    {
        _manager = null;
        _hunting = null;
        State.Observe("", 0, 0, 0);
    }
}
