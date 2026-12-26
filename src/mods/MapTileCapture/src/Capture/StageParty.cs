using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

/// <summary>SimPlayers in the player's party.</summary>
internal static class StageParty
{
    /// <summary>
    /// Bring a SimPlayer of a class to the player, as an accepted invitation does, and add them to
    /// the party. Every new save has other SimPlayers, so a recipe cannot name one.
    /// </summary>
    public static IEnumerator Invite(string className, float forward, float side)
    {
        var player = GameData.PlayerControl.transform;
        var candidates = GameData
            .SimMngr.Sims.Where(s =>
                DisplayClass(s) == className
                && !s.IsGMCharacter
                && !s.Rival
                && !s.Grouped
                && !GameData.SimMngr.IsSimGrouped(s)
                && s.Level <= GameData.PlayerStats.Level + 3
            )
            .OrderBy(s => Math.Abs(s.Level - GameData.PlayerStats.Level))
            .Take(5)
            .ToArray();
        SimPlayerTracking? sim = null;
        // Some join another party on their arrival, so ask the next one then.
        foreach (var candidate in candidates)
        {
            if (candidate.MyAvatar == null)
                GameData.SimMngr.SpawnMeInPlayerZone(
                    candidate,
                    SceneManager.GetActiveScene().name,
                    player.position,
                    _FromTut: false
                );
            yield return StageCharacter.Until(
                () => candidate.MyAvatar != null,
                30f,
                candidate.SimName
            );
            yield return new WaitForSecondsRealtime(1f);
            GameData.SimPlayerGrouping.InviteToGroup(candidate.MyAvatar.GetComponent<Character>());
            if (GameData.GroupMembers.Contains(candidate))
            {
                sim = candidate;
                break;
            }
        }
        if (sim == null)
            throw new StageException(
                $"No {className} near level {GameData.PlayerStats.Level} joined the party."
            );
        sim.MyAvatar.enabled = false;
        // They may have started a spell, whose light would stay in front of them.
        sim.MyAvatar.GetComponent<Character>().MySpells.InterruptCast();
        // They may have sat down to rest in the meantime. This also resets their place.
        sim.MyAvatar.GetComponent<Animator>().Rebind();
        StageFight.Hold(
            sim.MyAvatar.GetComponent<NPC>(),
            player.forward * forward + player.right * side
        );
        sim.MyAvatar.transform.rotation = player.rotation;
    }

    /// <summary>Let the party and the target fight, as a click on Attack does.</summary>
    public static void Fight()
    {
        var target = GameData.PlayerControl.CurrentTarget
            ?? throw new StageException("The party needs a target.");
        // Everyone survives, however long the pictures take.
        GameData.PlayerControl.Myself.Invulnerable = true;
        foreach (var member in GameData.GroupMembers)
            if (member?.MyAvatar != null)
            {
                member.MyAvatar.enabled = true;
                member.MyAvatar.MyStats.Myself.Invulnerable = true;
                StageFight.Release(member.MyAvatar.GetComponent<NPC>());
            }
        StageFight.Release(target.MyNPC);
        GameData.SimPlayerGrouping.GroupAttack();
        // The state of a fight that goes well: the tank has aggro, and the enemy has lost health.
        var tank = GameData.SimPlayerGrouping.MainTank?.MyAvatar;
        if (tank == null)
            throw new StageException("The party has no main tank.");
        target.MyNPC.ForceAggroOn(tank.GetComponent<Character>());
        target.MyStats.CurrentHP = target.MyStats.CurrentMaxHP / 3 * 2;
    }

    /// <summary>The party member of a class.</summary>
    public static SimPlayer Member(string className) =>
        GameData
            .GroupMembers.FirstOrDefault(m => m != null && DisplayClass(m) == className)
            ?.MyAvatar
        ?? throw new StageException($"The party has no {className}.");

    private static string DisplayClass(SimPlayerTracking sim) =>
        sim.ClassName == "Duelist" ? "Windblade" : sim.ClassName;
}
