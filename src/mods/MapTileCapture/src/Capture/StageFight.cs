using System.Collections;
using System.Reflection;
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
        // The game keeps the aura beside its list of equipment slots.
        var slots = bag.EquipmentSlots.Append(bag.AuraSlot).ToList();
        foreach (var slot in slots)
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
            var slot = slots.FirstOrDefault(s =>
                s.MyItem == bag.Empty && Fits(item, s.ThisSlotType)
            ) ?? throw new StageException($"No slot is free for {name}.");
            slot.MyItem = item;
        }
        bag.UpdatePlayerInventory();
        GameData.PlayerStats.CurrentMana = GameData.PlayerStats.GetCurrentMaxMana();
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
    public static IEnumerator PlaceEnemies(string name, int count, float distance, bool turnedAway)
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
            .ToList();
        // Not every creature of a zone is there at every visit, so the rest come from its spawn points.
        while (enemies.Count < count)
            enemies.Add(Spawn(name));
        // A creature that was switched off far away prepares itself when it is switched on.
        foreach (var enemy in enemies)
            enemy.gameObject.SetActive(true);
        yield return new WaitForSecondsRealtime(0.5f);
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
            if (enemies[i].ArmedIdle != null)
                Idle(stats.Myself.GetMyAnim(), enemies[i].ArmedIdle);
        }
        DrawWeapon(count > 0);
        if (count > 0)
        {
            player.CurrentTarget?.UntargetMe();
            player.CurrentTarget = enemies[0].GetComponent<Character>();
            player.CurrentTarget.TargetMe();
        }
        GameData.Autoattacking = false;
    }

    private static NPC Spawn(string name)
    {
        var points = Object.FindObjectsOfType<SpawnPoint>(true);
        var kind = points
            .SelectMany(p => p.CommonSpawns.Concat(p.RareSpawns))
            .FirstOrDefault(s => s != null && s.GetComponent<NPC>().NPCName == name)
            ?? throw new StageException($"No {name} lives in this zone.");
        var player = GameData.PlayerControl.transform;
        return Object
            .Instantiate(kind, player.position + player.forward * 3f, player.rotation)
            .GetComponent<NPC>();
    }

    /// <summary>
    /// Stand ready to fight, or relaxed. The game changes to the same clip when auto attacks start,
    /// which would also swing the weapon.
    /// </summary>
    private static void DrawWeapon(bool ready)
    {
        var body = GameData.PlayerControl.Myself.GetMyAnim();
        var clips = GameData.PlayerControl.GetComponent<PlayerCombat>();
        Idle(
            body,
            !ready ? clips.RelaxedIdle
                : body.GetBool("2HMelee") ? clips.TwoHandSwordIdle
                : body.GetBool("2HStaff") ? clips.TwoHandStaffIdle
                : clips.ArmedIdle
        );
    }

    private static void Idle(Animator body, AnimationClip clip) =>
        ((AnimatorOverrideController)body.runtimeAnimatorController)["Idle"] = clip;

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
        // Starts the two routines that Hold stops.
        if (npc.navDo != null && npc.behDo != null)
            npc.Revive();
    }

    public static void Hold(NPC npc, Vector3 offset)
    {
        npc.gameObject.SetActive(true);
        if (npc.GetComponent<NavMeshAgent>() is { } agent && agent != null)
            agent.enabled = false;
        npc.enabled = false;
        // A creature thinks and walks in two routines that go on without the component. Despite its
        // name, this only stops them.
        npc.Die();
        var body = npc.GetChar().GetMyAnim();
        body.SetBool("Walking", false);
        body.SetBool("Patrol", false);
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
        yield return PlayFor(cast.At);
    }

    /// <summary>Let the game run for this much game time, then stop its clock.</summary>
    private static IEnumerator PlayFor(float seconds)
    {
        float end = Time.time + seconds;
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

    /// <summary>Start the Bard's first song with room for these notes and chords and add them to it.</summary>
    public static IEnumerator Song(string[] notes)
    {
        var skills = GameData.PlayerControl.Myself.MySkills;
        var window = Object.FindObjectOfType<SongMngr>();
        skills.CurrentBardSong = notes.Length switch
        {
            <= 2 => skills.SimpleSong,
            3 => skills.TavernSong,
            4 => skills.Medely,
            _ => skills.ElrehonSong,
        };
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

    /// <summary>Start an animation and stop the clock at one moment of it, so that its effects show too.</summary>
    public static IEnumerator PoseUntil(StagePose pose)
    {
        var body = GameData.PlayerControl.Myself.GetMyAnim();
        if (!body.parameters.Any(p => p.name == pose.Animation))
            throw new StageException($"The character has no animation {pose.Animation}.");
        body.SetTrigger(pose.Animation);
        yield return PlayFor(pose.At);
    }

    /// <summary>
    /// Let the nearest spawn point that knows the creature create it now. The game waits for a while
    /// and picks one of the point's creatures at random.
    /// </summary>
    public static void SpawnAtHome(string name)
    {
        var player = GameData.PlayerControl.transform.position;
        var point = Object
            .FindObjectsOfType<SpawnPoint>()
            .Where(p => Creature(p) != null)
            .OrderBy(p => Vector3.Distance(p.transform.position, player))
            .FirstOrDefault()
            ?? throw new StageException($"No {name} lives in this zone.");
        if (point.SpawnedNPC != null)
        {
            NPCTable.LiveNPCs.Remove(point.SpawnedNPC);
            Object.DestroyImmediate(point.SpawnedNPC.gameObject);
        }
        var (common, rare) = (point.CommonSpawns, point.RareSpawns);
        point.CommonSpawns = new List<GameObject> { Creature(point)! };
        point.RareSpawns = new List<GameObject>();
        typeof(SpawnPoint)
            .GetMethod("SpawnNPC", BindingFlags.Instance | BindingFlags.NonPublic)!
            .Invoke(point, new object[] { false });
        (point.CommonSpawns, point.RareSpawns) = (common, rare);

        GameObject? Creature(SpawnPoint place) =>
            place
                .CommonSpawns.Concat(place.RareSpawns)
                .FirstOrDefault(c => c != null && c.GetComponent<NPC>().NPCName == name);
    }

    /// <summary>Kill the nearest creature of that name, without its body, which would hide the place.</summary>
    public static IEnumerator Kill(string name)
    {
        var victim = StageActions.Person(name);
        victim.Invulnerable = false;
        // The step "hold" switches it off.
        victim.MyNPC.enabled = true;
        for (int hit = 0; hit < 40 && victim.Alive; hit++)
            victim.DamageMe(
                9999999,
                true,
                GameData.DamageType.Physical,
                GameData.PlayerControl.Myself,
                false,
                false
            );
        // The game notices the death in a later frame, and then spawn points and mods do.
        yield return new WaitForSecondsRealtime(3f);
        if (victim != null && victim.Alive)
            throw new StageException($"{name} survived.");
        if (victim != null)
            UnityEngine.Object.Destroy(victim.gameObject);
        yield return new WaitForSecondsRealtime(1f);
    }
}
