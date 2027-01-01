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
        Place(place, Quaternion.LookRotation(-out_) * Quaternion.Euler(0, step.Turn, 0));
    }

    public static void Place(Vector3 position, Quaternion rotation)
    {
        var player = GameData.PlayerControl;
        // The character controller undoes a move of an enabled player.
        var body = player.GetComponent<CharacterController>();
        body.enabled = false;
        player.transform.SetPositionAndRotation(position, rotation);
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
        // An item that a player can use again stays in the bags, so its cast shows that it worked.
        bool casting = GameData.PlayerControl.Myself.MySpells.isCasting();
        if (slot.MyItem != null && slot.MyItem.ItemName == itemName && !casting)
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
    public static void FinishQuest(string title) => GameData.FinishQuest(Quest(title).DBName);

    public static Quest Quest(string title) =>
        GameData.QuestDB.QuestDatabase.FirstOrDefault(q => q.QuestName == title)
        ?? throw new StageException($"No quest is called {title}.");

    /// <summary>
    /// Put runes into their places on the planning table of the Reliquary Hall and build the plan, as
    /// its button does. Each plane has its own place. The other runes fill the six shared ones.
    /// </summary>
    public static IEnumerator OpenPortals(string[] runes)
    {
        var plan = GameData.PlanningUI;
        if (plan.LiveTable == null)
            throw new StageException(
                "There is no planning table. Finish Claiming the Reliquary, then travel to the hall."
            );
        var shared = new Queue<ItemIcon>(
            new[] { plan.Rune1, plan.Rune2, plan.Rune3, plan.Rune4, plan.Rune5, plan.Rune6 }
        );
        foreach (string name in runes)
        {
            var rune = Named(name);
            // The places in which the planning table looks for each of these items.
            var slot = rune.Id switch
            {
                "134379" => plan.PlanarFern,
                "12094245" => plan.PlanarBrax,
                "96186750" => plan.PlanarVith,
                "25900083" => plan.PlanarSol,
                _ when plan.LiveTable.GetPortalObj(rune.Id) != null => shared.Dequeue(),
                _ => throw new StageException($"{name} opens no portal."),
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

    /// <summary>
    /// Show the worn aura and its effect, as holding the right mouse button on the item does. The game
    /// closes the effect in the next frame without the button, so its window pauses until it closes.
    /// </summary>
    public static void ShowDetails(string name)
    {
        var slot = GameData.PlayerInv.AuraSlot;
        if (slot.MyItem == null || slot.MyItem.ItemName != name)
            throw new StageException($"The character does not wear the aura {name}.");
        var window = GameData.ItemInfoWindow;
        slot.ShowInfoWindow();
        window.enabled = false;
        window.LoadSpellDetails(slot.MyItem.Aura, true);
    }

    /// <summary>Put items and an amount of gold into the bags.</summary>
    public static void Carry(string[] names, int gold)
    {
        // As with a purchase, an item without room lands in the trash slot, but only one fits there.
        bool trashed = false;
        foreach (string name in names)
        {
            var item = Named(name);
            if (GameData.PlayerInv.AddItemToInv(item))
                continue;
            if (trashed)
                throw new StageException($"The bags have no room for {name}.");
            GameData.PlayerInv.ForceItemToInv(item);
            trashed = true;
        }
        GameData.PlayerInv.Gold += gold;
    }

    /// <summary>
    /// Open the smithing window as a click on a forge does, and move a mold, a fuel and the materials
    /// from the bags into their places. A material that is named twice takes one place.
    /// </summary>
    public static void Smith(string[] names)
    {
        var forge = GameData.Smithing;
        var player = GameData.PlayerControl.transform.position;
        if (
            !GameObject
                .FindGameObjectsWithTag("Forge")
                .Any(f => Vector3.Distance(f.transform.position, player) < 5f)
        )
            throw new StageException("No forge is within reach.");
        forge.OpenWindow(player);
        Move(names[0], 1, forge.Template);
        Move(names[1], 1, forge.FuelSource);
        var materials = names.Skip(2).GroupBy(name => name).ToArray();
        if (materials.Length > forge.Components.Count)
            throw new StageException("The smithing window has too few places.");
        for (int i = 0; i < materials.Length; i++)
            Move(materials[i].Key, materials[i].Count(), forge.Components[i]);
    }

    private static void Move(string name, int count, ItemIcon place)
    {
        var item = Named(name);
        for (int i = 0; i < count; i++)
        {
            var slot = BagSlot(name);
            if (slot.Quantity > 1)
            {
                slot.Quantity--;
                slot.UpdateSlotImage();
            }
            else
                GameData.PlayerInv.RemoveItemFromInv(slot);
        }
        place.MyItem = item;
        place.Quantity = count;
        place.UpdateSlotImage();
    }

    /// <summary>Click an item in the bags while the auction house shows the player's listings, and type a price.</summary>
    public static void Price(string itemName, int gold)
    {
        if (!GameData.AHUI.PlayerListings.activeSelf)
            throw new StageException("The player's listings are not open.");
        GameData.ActivateSlotForAuction(BagSlot(itemName));
        if (!GameData.AHUI.ListWindow.activeSelf)
            throw new StageException($"The auction house asks no price for {itemName}.");
        GameData.AHUI.ListPrice.text = gold.ToString();
    }

    private static Item Named(string name) =>
        GameData.ItemDB.ItemDB.FirstOrDefault(i => i != null && i.ItemName == name)
        ?? throw new StageException($"No item is called {name}.");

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
