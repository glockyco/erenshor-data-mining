using System.Collections;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

/// <summary>Creates the character through the game's creation screen and enters the world.</summary>
internal static class StageCharacter
{
    public static IEnumerator Create(CharacterSpec spec)
    {
        // The interface of a character stays when the game returns to the character screen this way.
        if (GameSession.InWorld)
            throw new StageException(
                "A character is already in the world. Restart the capture copy."
            );
        // The menu may still be loading when the first request arrives.
        yield return Until(() => SceneManager.GetActiveScene().name == "Menu", 60f, "the menu");
        yield return new WaitForSecondsRealtime(3f);
        SceneManager.LoadScene("LoadScene");
        yield return Until(
            () => SceneManager.GetActiveScene().name == "LoadScene",
            30f,
            "the character screen"
        );
        yield return null;
        yield return null;
        var screen = UnityEngine.Object.FindObjectOfType<CharSelectManager>();
        int slot = FreeSlot();
        screen.SelectSlot(slot);
        yield return Until(
            () => GameData.SimMngr?.LoadedSimplayers == true,
            240f,
            "the SimPlayers"
        );

        PickClass(screen, spec.Class);
        screen.Name.text = spec.Name;
        screen.SaveChar();
        if (GameData.CurrentCharacterSlot.CharName != spec.Name)
            throw new StageException($"The game refused the character: {screen.Error.text}");
        yield return null;
        screen.EnterWorld.onClick.Invoke();
        yield return null;
        if (!screen.STARTSELECT.activeSelf)
            throw new StageException("The game did not ask where the character starts.");
        if (spec.Start == "Stowaway's Step")
            screen.PickedStowaway();
        else
            screen.PickedWillow();

        yield return Until(
            () =>
                GameSession.InWorld
                && SceneManager.GetActiveScene().name is not ("Menu" or "LoadScene"),
            60f,
            spec.Start
        );
        yield return new WaitForSecondsRealtime(4f);
        SetLook(spec);
        StageActions.CloseTips();
    }

    private static int FreeSlot()
    {
        for (int i = 0; i < GameData.SaveSlots.Count; i++)
            if (string.IsNullOrEmpty(GameData.SaveSlots[i].CharName))
                return i;
        throw new StageException(
            "Every character slot of the capture copy is in use. Restart it without --keep-saves."
        );
    }

    private static void PickClass(CharSelectManager screen, string name)
    {
        switch (name)
        {
            case "Arcanist":
                screen.ArcanistSelect();
                break;
            case "Bard":
                screen.BardSelect();
                break;
            case "Druid":
                screen.DruidSelect();
                break;
            case "Paladin":
                screen.WarSelect();
                break;
            case "Reaver":
                screen.ReaverSelect();
                break;
            case "Stormcaller":
                screen.StormSelect();
                break;
            case "Windblade":
                screen.DuelistSelect();
                break;
            default:
                throw new StageException($"Unknown class {name}.");
        }
    }

    private static void SetLook(CharacterSpec spec)
    {
        var hair = GameData.SimMngr.HairColors;
        var skin = GameData.SimMngr.SkinColors;
        if (spec.HairColor >= hair.Count || spec.SkinColor >= skin.Count)
            throw new StageException(
                $"The game has {hair.Count} hair colors and {skin.Count} skin colors."
            );
        var body = GameData.PlayerInv.Modulars;
        if (spec.Hair.Length > 0)
            body.HairName = spec.Hair;
        body.HairCol = hair[spec.HairColor];
        body.SkinCol = skin[spec.SkinColor];
        GameData.PlayerInv.UpdatePlayerInventory();
        body.UpdateHair(body.HairName, body.HairCol);
    }

    internal static IEnumerator Until(Func<bool> ready, float seconds, string what)
    {
        float end = Time.realtimeSinceStartup + seconds;
        while (!ready())
        {
            if (Time.realtimeSinceStartup > end)
                throw new StageException($"Waited {seconds:0} seconds for {what}.");
            yield return null;
        }
    }
}
