using System.Collections;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.EventSystems;
using Object = UnityEngine.Object;

namespace MapTileCapture.Capture;

/// <summary>What the character does. Each action uses the game function that a player's key or click reaches.</summary>
internal static class StageActions
{
    /// <summary>The living person of that name nearest to the player, or "party:" and a class.</summary>
    public static Character Person(string name)
    {
        if (name.StartsWith("party:", StringComparison.Ordinal))
            return StageParty.Member(name.Substring(6)).GetComponent<Character>();
        var player = GameData.PlayerControl.transform.position;
        return Object
            .FindObjectsOfType<Character>()
            .Where(c => c.transform.name == name && c.Alive)
            .OrderBy(c => Vector3.Distance(c.transform.position, player))
            .FirstOrDefault()
            ?? throw new StageException($"Nobody called {name} is here.");
    }

    public static Character Target(string name, float reach)
    {
        var person = Person(name);
        float distance = Vector3.Distance(
            person.transform.position,
            GameData.PlayerControl.transform.position
        );
        if (distance >= reach)
            throw new StageException(
                $"{name} is {distance:0.0} metres away, and this needs {reach:0}."
            );
        var player = GameData.PlayerControl;
        if (player.CurrentTarget != null && player.CurrentTarget != person)
            player.CurrentTarget.UntargetMe();
        person.TargetMe();
        player.CurrentTarget = person;
        return person;
    }

    public static void Stand(StageStep step)
    {
        Vector3 point;
        Vector3 out_;
        if (step.Who.Length > 0)
        {
            var person = Person(step.Who).transform;
            point = person.position;
            out_ = Quaternion.Euler(0, step.Bearing, 0) * person.forward;
        }
        else
        {
            point = Landscape.Point(step.At!);
            out_ = Quaternion.Euler(0, step.Bearing, 0) * Vector3.forward;
        }
        out_.y = 0;
        out_.Normalize();
        var place = point + out_ * step.Distance;
        if (
            Physics.Raycast(
                place + Vector3.up * 3f,
                Vector3.down,
                out var ground,
                15f,
                Physics.DefaultRaycastLayers,
                QueryTriggerInteraction.Ignore
            )
        )
            place = ground.point + Vector3.up * 0.1f;
        else
            throw new StageException("There is no ground to stand on there.");
        var player = GameData.PlayerControl;
        // The character controller undoes a move of an enabled player.
        var body = player.GetComponent<CharacterController>();
        body.enabled = false;
        player.transform.SetPositionAndRotation(
            place,
            Quaternion.LookRotation(-out_) * Quaternion.Euler(0, step.Turn, 0)
        );
        body.enabled = true;
    }

    /// <summary>Take the item out of the bag and open the trade window with it, as a click on the person does.</summary>
    public static void Give(string who, string itemName)
    {
        var person = Target(who, 4f);
        var slot = BagSlot(itemName);
        var item = slot.MyItem;
        int quantity = slot.Quantity;
        GameData.PlayerInv.RemoveItemFromInv(slot);
        GameData.TradeWindow.LoadWindow(item, quantity, person.transform);
    }

    /// <summary>Right-click an item in the bag.</summary>
    public static IEnumerator Use(string itemName)
    {
        GameData.PlayerInv.ForceOpenInv();
        yield return null;
        var slot = BagSlot(itemName);
        var click = new PointerEventData(EventSystem.current)
        {
            button = PointerEventData.InputButton.Right,
        };
        slot.OnPointerEnter(click);
        GameData.HighlightedItem = slot;
        slot.OnPointerDown(click);
        yield return null;
        slot.OnPointerUp(click);
        slot.OnPointerExit(click);
        yield return new WaitForSecondsRealtime(0.5f);
        if (slot.MyItem != null && slot.MyItem.ItemName == itemName)
            throw new StageException($"Using {itemName} did nothing.");
    }

    /// <summary>Keep a person where they are, without walking, casting or fighting.</summary>
    public static void Hold(string name)
    {
        var person = Person(name);
        // The game keeps casting from this list even when the person is switched off.
        person.MyNPC.MyBuffSpells.Clear();
        person.MySpells.InterruptCast();
        person.MyNPC.enabled = false;
    }

    /// <summary>Complete a quest whose steps the pictures do not show, for the people who appear after it.</summary>
    public static void FinishQuest(string title)
    {
        var quest = GameData.QuestDB.QuestDatabase.FirstOrDefault(q => q.QuestName == title)
            ?? throw new StageException($"No quest is called {title}.");
        GameData.FinishQuest(quest.DBName);
    }

    /// <summary>
    /// Put the runes of the planes into their places on the planning table of the Reliquary Hall and
    /// build the plan, as its button does.
    /// </summary>
    public static IEnumerator OpenPortals(string[] runes)
    {
        var plan = GameData.PlanningUI;
        if (plan.LiveTable == null)
            throw new StageException(
                "There is no planning table. Finish Claiming the Reliquary, then travel to the hall."
            );
        foreach (string name in runes)
        {
            var rune = GameData.ItemDB.ItemDB.FirstOrDefault(i => i != null && i.ItemName == name)
                ?? throw new StageException($"No item is called {name}.");
            // The places in which the planning table looks for each of these items.
            var slot = rune.Id switch
            {
                "134379" => plan.PlanarFern,
                "12094245" => plan.PlanarBrax,
                "96186750" => plan.PlanarVith,
                "25900083" => plan.PlanarSol,
                _ => throw new StageException($"{name} opens no plane."),
            };
            slot.MyItem = rune;
        }
        plan.BuildPlan();
        // The table builds one room or portal per frame.
        yield return new WaitForSecondsRealtime(2f);
    }

    /// <summary>Click a spell in the open spellbook.</summary>
    public static void SelectSpell(string name)
    {
        var slot = GameData.PlayerSpellBook.Slots.FirstOrDefault(s =>
            s.AssignedSpell != null && s.AssignedSpell.SpellName == name
        ) ?? throw new StageException($"The open page of the spellbook has no {name}.");
        var click = new PointerEventData(EventSystem.current)
        {
            button = PointerEventData.InputButton.Left,
        };
        slot.OnPointerDown(click);
        slot.OnPointerUp(click);
    }

    private static ItemIcon BagSlot(string itemName) =>
        GameData.PlayerInv.StoredSlots.FirstOrDefault(s =>
            s.MyItem != null
            && s.MyItem != GameData.PlayerInv.Empty
            && s.MyItem.ItemName == itemName
        ) ?? throw new StageException($"The character has no {itemName}.");

    public static void CloseTips()
    {
        if (GameData.TutPopup != null && GameData.TutPopup.TutWindow.activeSelf)
            GameData.TutPopup.CloseWindow();
    }
}

/// <summary>Light and weather, which the game otherwise changes over time and at random.</summary>
internal static class StageScene
{
    public static void SetLight(int hour, float sunAngle)
    {
        var clock = GameData.Time;
        clock.TimeScale = 0;
        clock.hour = hour;
        clock.min = 0;
        clock.SunParent.localEulerAngles = new Vector3(
            0f,
            clock.SunParent.localEulerAngles.y,
            sunAngle
        );
        var sky = GameData.Atmos;
        sky.isRaining = false;
        sky.Cloudiness = 0.15f;
        sky.ForceColors();
    }
}
