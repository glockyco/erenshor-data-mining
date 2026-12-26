using System.Collections;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.AI;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>
/// Staged fights: an experienced character, enemies that hold still, and one moment of a swing or
/// a cast. Nothing here happens by itself in the game, so only pictures about how something looks
/// use it.
/// </summary>
internal static class StageFight
{
    /// <summary>Raise the level through the game's own level-ups, which also raise the attributes.</summary>
    public static void RaiseLevel(int level)
    {
        while (GameData.PlayerStats.Level < level)
        {
            int before = GameData.PlayerStats.Level;
            GameData.PlayerStats.DoLevelUp();
            if (GameData.PlayerStats.Level == before)
                throw new StageException($"The game stops at level {before}.");
        }
        GameData.PlayerStats.CurrentHP = GameData.PlayerStats.CurrentMaxHP;
        // The congratulation would stay on the screen for 20 seconds.
        var banner = GameData.Misc.Fanfaire;
        banner.str.gameObject.SetActive(false);
        foreach (var letter in banner.LevelUp)
            letter.gameObject.SetActive(false);
    }

    /// <summary>Wear exactly these items.</summary>
    public static void Wear(string[] names)
    {
        var bag = GameData.PlayerInv;
        foreach (var slot in bag.EquipmentSlots)
        {
            slot.MyItem = bag.Empty;
            slot.Quantity = 1;
        }
        foreach (string name in names)
        {
            var item = GameData.ItemDB.ItemDB.FirstOrDefault(i => i != null && i.ItemName == name)
                ?? throw new StageException($"No item is called {name}.");
            if (
                item.Classes.Count > 0
                && !item.Classes.Contains(GameData.PlayerStats.CharacterClass)
            )
                throw new StageException(
                    $"A {GameData.PlayerStats.CharacterClass.DisplayName} cannot wear {name}."
                );
            var slot = bag.EquipmentSlots.FirstOrDefault(s =>
                s.MyItem == bag.Empty && Fits(item, s.ThisSlotType)
            ) ?? throw new StageException($"No slot is free for {name}.");
            slot.MyItem = item;
        }
        bag.UpdatePlayerInventory();
    }

    private static bool Fits(Item item, Item.SlotType slot) =>
        item.RequiredSlot == slot
        || (
            item.RequiredSlot == Item.SlotType.PrimaryOrSecondary
            && slot is Item.SlotType.Primary or Item.SlotType.Secondary
        );

    /// <summary>
    /// Stand living enemies of the zone in front of the player, side by side and without a will of
    /// their own, and hide every other creature nearby.
    /// </summary>
    public static void PlaceEnemies(string name, int count, float distance, bool turnedAway)
    {
        var player = GameData.PlayerControl;
        var enemies = Resources
            .FindObjectsOfTypeAll<NPC>()
            .Where(n =>
                n.gameObject.scene.IsValid()
                && n.transform.name == name
                && n.GetComponent<Character>() is { Alive: true }
            )
            .Take(count)
            .ToArray();
        if (enemies.Length < count)
            throw new StageException($"The zone has {enemies.Length} living {name}, not {count}.");
        foreach (var other in Object.FindObjectsOfType<NPC>())
            if (
                !enemies.Contains(other)
                && other != player.Myself.MyCharmedNPC
                && !GameData.GroupMembers.Any(m =>
                    m?.MyAvatar != null && m.MyAvatar.gameObject == other.gameObject
                )
                && Vector3.Distance(other.transform.position, player.transform.position) < 45f
            )
                other.gameObject.SetActive(false);
        for (int i = 0; i < count; i++)
        {
            float angle = (i - (count - 1) / 2f) * 40f;
            Hold(enemies[i], Quaternion.Euler(0, angle, 0) * player.transform.forward * distance);
            var facing = player.transform.position - enemies[i].transform.position;
            facing.y = 0;
            // Enough health to survive the pictures.
            var stats = enemies[i].GetComponent<Character>().MyStats;
            stats.CurrentMaxHP = 9_000_000;
            stats.CurrentHP = 9_000_000;
            enemies[i].transform.rotation = Quaternion.LookRotation(turnedAway ? -facing : facing);
        }
        if (count > 0)
        {
            player.CurrentTarget?.UntargetMe();
            player.CurrentTarget = enemies[0].GetComponent<Character>();
            player.CurrentTarget.TargetMe();
        }
        GameData.Autoattacking = false;
    }

    /// <summary>Cast the spell that calls the companion, wait for it and stand it beside the player.</summary>
    public static IEnumerator Summon(string spell, float forward, float side)
    {
        var me = GameData.PlayerControl.Myself;
        yield return StageCharacter.Until(
            () => !me.MySpells.isCasting(),
            15f,
            "the end of the last cast"
        );
        StartCast(spell, true);
        yield return StageCharacter.Until(
            () => me.MyCharmedNPC != null,
            30f,
            $"the companion of {spell}"
        );
        // The smoke of the summoning lasts for some seconds.
        yield return new WaitForSecondsRealtime(20f);
        var player = GameData.PlayerControl.transform;
        Hold(me.MyCharmedNPC, player.forward * forward + player.right * side);
        me.MyCharmedNPC.transform.rotation = player.rotation;
    }

    /// <summary>Give a held creature its own will back.</summary>
    public static void Release(NPC npc)
    {
        npc.enabled = true;
        if (npc.GetComponent<NavMeshAgent>() is { } agent && agent != null)
            agent.enabled = true;
    }

    public static void Hold(NPC npc, Vector3 offset)
    {
        npc.gameObject.SetActive(true);
        if (npc.GetComponent<NavMeshAgent>() is { } agent && agent != null)
            agent.enabled = false;
        npc.enabled = false;
        var place = GameData.PlayerControl.transform.position + offset;
        if (
            Physics.Raycast(
                place + Vector3.up * 2f,
                Vector3.down,
                out var ground,
                6f,
                ~(1 << npc.gameObject.layer)
            )
        )
            place = ground.point;
        npc.transform.position = place;
    }

    /// <summary>Start a cast and stop the clock when it has run for the given game time.</summary>
    public static IEnumerator CastUntil(StageCast cast)
    {
        yield return StageCharacter.Until(
            () => !GameData.PlayerControl.Myself.MySpells.isCasting(),
            15f,
            "the end of the last cast"
        );
        StartCast(cast.Spell, cast.OnSelf);
        float end = Time.time + cast.At;
        while (Time.time < end)
            yield return null;
        Time.timeScale = 0f;
    }

    private static void StartCast(string name, bool onSelf)
    {
        var spell = FindSpell(name);
        var player = GameData.PlayerControl;
        if (!onSelf && player.CurrentTarget == null)
            throw new StageException($"{name} needs a target.");
        GameData.Autoattacking = false;
        GameData.PlayerStats.CurrentMana = GameData.PlayerStats.GetCurrentMaxMana();
        if (
            !player.Myself.MySpells.StartSpell(
                spell,
                onSelf ? GameData.PlayerStats : player.CurrentTarget.MyStats
            )
        )
            throw new StageException($"The game did not start {name}.");
    }

    /// <summary>Start the Bard's Simple Song and add these notes and chords to it.</summary>
    public static IEnumerator Song(string[] notes)
    {
        var skills = GameData.PlayerControl.Myself.MySkills;
        var window = Object.FindObjectOfType<SongMngr>();
        skills.CurrentBardSong = skills.SimpleSong;
        yield return StageCharacter.Until(
            () => window.SongWindow.activeSelf,
            5f,
            "the song window"
        );
        // The song book registers itself with the song window when it opens for the first time.
        var book = Resources
            .FindObjectsOfTypeAll<Songbook>()
            .First(b => b.gameObject.scene.IsValid());
        book.gameObject.SetActive(true);
        book.OpenSongbook(0);
        for (int i = 0; i < notes.Length; i++)
            window.AddChordToWindow(i, FindSpell(notes[i]));
        yield return new WaitForSecondsRealtime(0.5f);
        book.SongbookWindow.SetActive(false);
    }

    private static Spell FindSpell(string name) =>
        GameData.SpellDatabase.SpellDatabase.FirstOrDefault(s => s.SpellName == name)
        ?? throw new StageException($"No spell is called {name}.");

    /// <summary>Hold one moment of an animation.</summary>
    public static void Pose(StagePose pose, CleanupStack state)
    {
        var body = GameData.PlayerControl.Myself.GetMyAnim();
        if (!body.parameters.Any(p => p.name == pose.Animation))
            throw new StageException($"The character has no animation {pose.Animation}.");
        body.SetTrigger(pose.Animation);
        // One large step can skip over the change to the new animation.
        for (float time = 0f; time < pose.At + 0.02f; time += 0.02f)
            body.Update(0.02f);
        float speed = body.speed;
        state.Push(() => body.speed = speed);
        body.speed = 0f;
    }
}
