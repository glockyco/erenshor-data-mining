using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

/// <summary>SimPlayers in the player's party.</summary>
internal static class StageParty
{
    /// <summary>Bring a SimPlayer to the player, as an accepted invitation does, and add them to the party.</summary>
    public static IEnumerator Invite(string name, float forward, float side)
    {
        var sim = GameData.SimMngr.Sims.FirstOrDefault(s => s.SimName == name)
            ?? throw new StageException($"No SimPlayer is called {name}.");
        var player = GameData.PlayerControl.transform;
        if (sim.MyAvatar == null)
            GameData.SimMngr.SpawnMeInPlayerZone(
                sim,
                SceneManager.GetActiveScene().name,
                player.position,
                _FromTut: false
            );
        yield return StageCharacter.Until(() => sim.MyAvatar != null, 30f, name);
        yield return new WaitForSecondsRealtime(1f);
        GameData.SimPlayerGrouping.InviteToGroup(sim.MyAvatar.GetComponent<Character>());
        if (!sim.Grouped)
            throw new StageException(
                $"{name} did not join. They are level {sim.Level} and the player is level {GameData.PlayerStats.Level}."
            );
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
        foreach (var member in GameData.GroupMembers)
            if (member?.MyAvatar != null)
            {
                // Level 1 members would not survive the wait.
                member.MyAvatar.MyStats.Myself.Invulnerable = true;
                StageFight.Release(member.MyAvatar.GetComponent<NPC>());
            }
        StageFight.Release(target.MyNPC);
        GameData.SimPlayerGrouping.GroupAttack();
    }

    public static SimPlayer Member(string name) =>
        GameData.GroupMembers.FirstOrDefault(m => m != null && m.SimName == name)?.MyAvatar
        ?? throw new StageException($"{name} is not in the party.");
}
