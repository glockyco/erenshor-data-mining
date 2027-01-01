using UnityEngine;

namespace AdventureGuide.Navigation;

/// <summary>
/// The items that lie on the ground of the current scene. Taking one destroys
/// its object, and the game puts no new one there before the next scene load.
/// </summary>
public sealed class GroundPickups
{
    private ItemBag[] _bags = System.Array.Empty<ItemBag>();
    private int _scannedFrame = -1;

    /// <summary>Look at the scene that has just loaded.</summary>
    public void OnSceneLoaded() => Scan();

    /// <summary>The pickup at an exported position, if it is still there.</summary>
    public ItemBag? FindAt(Vector3 position)
    {
        var bag = Known(position);
        if (bag != null || _scannedFrame == Time.frameCount)
            return bag;
        // An event can switch on a part of the scene later.
        Scan();
        return Known(position);
    }

    /// <summary>The same without another look at the whole scene, for the arrow's frequent questions.</summary>
    public bool IsThere(Vector3 position) => Known(position) != null;

    private void Scan()
    {
        _scannedFrame = Time.frameCount;
        _bags = UnityEngine.Object.FindObjectsOfType<ItemBag>();
    }

    private ItemBag? Known(Vector3 position)
    {
        foreach (var bag in _bags)
            // Exported coordinates are rounded to centimeters.
            if (bag != null && (bag.transform.position - position).sqrMagnitude <= 0.01f)
                return bag;
        return null;
    }
}
