using System.Collections;
using UnityEngine;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>A treasure hunt, from the coordinates on the screen to the guardians around the chest.</summary>
internal static class StageTreasure
{
    public static TreasureHunting Hunt => GameData.GM.GetComponent<TreasureHunting>();

    /// <summary>
    /// Continue a hunt in this zone as the game does on arrival. The game picks a spot at random, so
    /// it gets only the one nearest to the given place to choose from.
    /// </summary>
    public static void Reveal(Vector3 near)
    {
        var hunt = Hunt;
        var all = hunt.PossibleLocs;
        var spot = all.OrderBy(l => Vector3.Distance(l.transform.position, near)).FirstOrDefault()
            ?? throw new StageException("This zone has no treasure spots.");
        if (Vector3.Distance(spot.transform.position, near) > 5f)
            throw new StageException($"The nearest treasure spot is at {spot.transform.position}.");
        // Only one spot at a time is open in the game.
        foreach (var other in all)
            other.SetActive(false);
        hunt.TreasureLoc = Vector3.zero;
        hunt.PossibleLocs = new List<GameObject> { spot };
        try
        {
            hunt.SetTreasureLoc();
        }
        finally
        {
            hunt.PossibleLocs = all;
        }
    }

    /// <summary>
    /// What the game does when a player of this level clicks the pile. The click itself needs the
    /// mouse above the pile, so PlayerControl.LeftClick can't be called.
    /// </summary>
    public static void Dig()
    {
        var pile = Hunt.PossibleLocs.FirstOrDefault(l => l != null && l.activeSelf)
            ?? throw new StageException("No treasure spot is revealed.");
        var place = pile.transform;
        if (Vector3.Distance(GameData.PlayerControl.transform.position, place.position) >= 5f)
            throw new StageException("The treasure is out of reach, stand within 5 metres.");
        int level = GameData.PlayerStats.Level;
        var kind =
            level >= 30 ? GameData.Misc.TreasureChest30_35
            : level >= 20 ? GameData.Misc.TreasureChest20_30
            : level >= 10 ? GameData.Misc.TreasureChest10_20
            : GameData.Misc.TreasureChest0_10;
        Object.Instantiate(kind, place.position, place.rotation);
        Object.Instantiate(GameData.Misc.DigFX, place.position, place.rotation);
        Hunt.ResetTreasureHunt();
        pile.SetActive(false);
    }

    /// <summary>
    /// Strike the chest once, and stand the guardians that appear in an arc behind it. The game picks
    /// them at random. Names replace its choice, also while a wave already stands there.
    /// </summary>
    public static IEnumerator CallGuardians(string[] names, float distance)
    {
        var chest = Object.FindObjectOfType<TreasureChestEvent>()
            ?? throw new StageException("No chest is here.");
        var player = GameData.PlayerControl;
        if (chest.LiveGuardians.Count == 0)
            chest.SpawnGuardians(GameData.PlayerStats.Level);
        yield return StageCharacter.Until(
            () => chest.LiveGuardians.Count > 0,
            15f,
            "the guardians of the chest"
        );
        if (names.Length > 0)
            Replace(chest, names);
        // Each creature prepares itself in its first frames.
        yield return null;
        yield return null;
        var guardians = chest
            .LiveGuardians.Where(g => g != null)
            .Select(g => g.GetComponent<NPC>())
            .ToList();
        var toChest = chest.transform.position - player.transform.position;
        toChest.y = 0;
        for (int i = 0; i < guardians.Count; i++)
        {
            float angle = (i - (guardians.Count - 1) / 2f) * 55f;
            var place = toChest + Quaternion.Euler(0, angle, 0) * toChest.normalized * distance;
            StageFight.Hold(guardians[i], place);
            var facing = player.transform.position - guardians[i].transform.position;
            facing.y = 0;
            guardians[i].transform.rotation = Quaternion.LookRotation(facing);
        }
        GameData.Autoattacking = false;
        yield return new WaitForSecondsRealtime(1f);
    }

    private static void Replace(TreasureChestEvent chest, string[] names)
    {
        var kinds = names
            .Select(name =>
                chest.Guardians.FirstOrDefault(g => g.GetComponent<NPC>().NPCName == name)
                ?? throw new StageException($"The chest has no guardian called {name}.")
            )
            .ToList();
        foreach (var guardian in chest.LiveGuardians.Where(g => g != null))
            Object.Destroy(guardian);
        chest.LiveGuardians = kinds
            .Select(kind =>
                Object.Instantiate(kind, chest.transform.position, chest.transform.rotation)
            )
            .ToList();
    }
}
