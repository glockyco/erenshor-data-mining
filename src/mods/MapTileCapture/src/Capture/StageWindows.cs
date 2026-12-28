using System.Text.RegularExpressions;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace MapTileCapture.Capture;

/// <summary>The game's windows by the names that recipes use.</summary>
internal static class StageWindows
{
    /// <summary>The object that is as large as the window looks.</summary>
    public static GameObject Find(string name) =>
        name switch
        {
            "conversation" => Visible(GameData.LocalLog.gameObject),
            "inventory" => GameData.PlayerInv.InvWindow,
            "trade" => GameData.TradeWindow.WindowParent,
            "spells" => GameData.PlayerSpellBook.Spellbook,
            "hotbar" => GameData.HKMngr.AllHotkeys[0].transform.parent.gameObject,
            "target" => GameData.PlayerControl.CurrentTarget != null
                ? Under(Interface(), "TargCanv")
                : throw new StageException("Nothing is targeted, so there is no target window."),
            "group builder" => GameData.Misc.GroupBuilder,
            "group commands" => Under(Interface(), "GroupCommandPar"),
            "roles" => GameData.SimPlayerGrouping.TaskWindow,
            "inspect" => GameData.InspectSim.InspectWindow,
            "song" => UnityEngine.Object.FindObjectOfType<SongMngr>().SongWindow,
            "smithing" => GameData.Smithing.SmithingWindow,
            "auction" => GameData.AHUI.AHWindow,
            "listings" => GameData.AHUI.PlayerListings,
            "price" => GameData.AHUI.ListWindow,
            "bank" => GameData.BankUI.BankWindow,
            // The effect of the item is part of this window.
            "item" => GameData.ItemInfoWindow.ParentWindow,
            "treasure" => StageTreasure.Hunt.TreasureGuide.gameObject,
            _ => throw new StageException($"Unknown window {name}."),
        };

    public static void Open(string name)
    {
        switch (name)
        {
            case "inventory":
                GameData.PlayerInv.ForceOpenInv();
                break;
            // A click on a banker does this. The bank closes when the player walks away.
            case "bank":
                GameData.BankUI.OpenBank(GameData.PlayerControl.transform.position);
                break;
            case "group builder" when !GameData.Misc.GroupBuilder.activeSelf:
                GameData.Misc.ToggleGroupBuilder();
                break;
            case "roles" when !GameData.SimPlayerGrouping.TaskWindow.activeSelf:
                GameData.SimPlayerGrouping.OpenTaskWindow();
                break;
            case "spells" when !GameData.PlayerSpellBook.Spellbook.activeSelf:
                GameData.PlayerSpellBook.OpenCloseSpellbook();
                break;
        }
        if (!Find(name).activeInHierarchy)
            throw new StageException($"The window {name} did not open.");
    }

    public static void CloseAll()
    {
        if (GameData.TradeWindow.WindowParent.activeSelf)
            GameData.TradeWindow.CancelTrade();
        if (GameData.Smithing.SmithingWindow.activeSelf)
            GameData.Smithing.CloseWindow();
        if (GameData.AHUI.AHWindow.activeSelf)
        {
            GameData.AHUI.CloseListItem();
            GameData.AHUI.ClosePlayerListings();
            GameData.AHUI.CloseWindow();
        }
        GameData.BankUI.CloseBank();
        if (GameData.PlayerSpellBook.Spellbook.activeSelf)
            GameData.PlayerSpellBook.OpenCloseSpellbook();
        if (GameData.Misc.GroupBuilder.activeSelf)
            GameData.Misc.ToggleGroupBuilder();
        if (GameData.SimPlayerGrouping.TaskWindow.activeSelf)
            GameData.SimPlayerGrouping.OpenTaskWindow();
        if (GameData.InspectSim.InspectWindow.activeSelf)
            GameData.InspectSim.CloseWindow();
        GameData.ItemInfoWindow.CloseItemWindow();
        GameData.ItemInfoWindow.enabled = true;
        GameData.PlayerInv.InvWindow.SetActive(false);
    }

    /// <summary>Hide every part of the interface except the named windows, and move those that have a place.</summary>
    public static void ShowOnly(StageWindow[] windows, float scale, CleanupStack state)
    {
        var root = Interface();
        var keep = new HashSet<Transform>();
        foreach (var window in windows)
        {
            var part = Find(window.Name).transform;
            if (!part.gameObject.activeInHierarchy)
                throw new StageException($"The window {window.Name} is not open.");
            Enlarge(part, scale, state);
            if (window.At != null)
                Move((RectTransform)part, window.At, state);
            // The item window stands beside the rest of the interface, which hides without it.
            if (part.parent == root.parent)
                continue;
            while (part.parent != root && part.parent.name != "LogCanvas")
                part = part.parent;
            keep.Add(part);
        }
        foreach (Transform part in root)
            if (part.name == "LogCanvas")
                foreach (Transform log in part)
                    SetShown(log, keep.Contains(log), state);
            else
                SetShown(part, keep.Contains(part), state);
        // The coordinates of a treasure stand beside the compass and share its canvas.
        if (!windows.Any(w => w.Name == "treasure"))
            SetActive(GameData.TextInput.Compass, false, state);
        IgnoreMouse(state);
    }

    /// <summary>The mouse rests anywhere on the screen, and buttons below it change their color.</summary>
    private static void IgnoreMouse(CleanupStack state)
    {
        var events = EventSystem.current;
        if (events == null)
            return;
        var away = new PointerEventData(events);
        foreach (var button in Interface().GetComponentsInChildren<Selectable>())
            button.OnPointerExit(away);
        events.SetSelectedGameObject(null);
        events.enabled = false;
        state.Push(() => events.enabled = true);
    }

    /// <summary>The window's or button's rectangle in screen pixels: left, top, width and height.</summary>
    public static float[] ScreenRect(GameObject part)
    {
        // A window's own rectangle can be smaller than what it draws, so take its visible images.
        var images = part.GetComponentsInChildren<Image>()
            .Where(i => i.enabled && i.color.a > 0.05f)
            .ToArray<Graphic>();
        // Some parts of the interface are only text.
        if (images.Length == 0)
            images = part.GetComponentsInChildren<Graphic>().Where(g => g.enabled).ToArray();
        var corners = new Vector3[4 * images.Length];
        var own = new Vector3[4];
        for (int i = 0; i < images.Length; i++)
        {
            images[i].rectTransform.GetWorldCorners(own);
            own.CopyTo(corners, 4 * i);
        }
        if (corners.Length == 0)
            throw new StageException($"{part.name} draws nothing.");
        var canvas = part.GetComponentInParent<Canvas>().rootCanvas;
        if (canvas.renderMode != RenderMode.ScreenSpaceOverlay)
            for (int i = 0; i < corners.Length; i++)
                corners[i] = canvas.worldCamera.WorldToScreenPoint(corners[i]);
        float left = corners.Min(c => c.x);
        float top = Screen.height - corners.Max(c => c.y);
        return new[]
        {
            left,
            top,
            corners.Max(c => c.x) - left,
            Screen.height - corners.Min(c => c.y) - top,
        };
    }

    public static GameObject Button(string label)
    {
        // The game labels its buttons with either of Unity's two kinds of text.
        foreach (var button in Interface().GetComponentsInChildren<Button>())
        {
            var texts = button
                .GetComponentsInChildren<Text>()
                .Select(t => t.text)
                .Concat(
                    button.GetComponentsInChildren<TMPro.TextMeshProUGUI>().Select(t => t.text)
                );
            if (texts.Any(t => Plain(t) == Plain(label)))
                return button.gameObject;
        }
        throw new StageException($"No visible button is called {label}.");
    }

    /// <summary>A label without its colors and line breaks.</summary>
    private static string Plain(string text) =>
        string.Join(
                " ",
                Regex
                    .Replace(text, "<[^>]*>", "")
                    .Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)
            )
            .ToLowerInvariant();

    private static Transform Interface()
    {
        var part = GameData.TradeWindow.WindowParent.transform;
        while (part.name != "UIElements")
            part = part.parent
                ?? throw new StageException("The interface has a new structure: no UIElements.");
        return part;
    }

    private static GameObject Under(Transform root, string name) =>
        root.Find(name)?.gameObject ?? throw new StageException($"The interface has no {name}.");

    /// <summary>The nearest object around a text that draws a background, which is the window's frame.</summary>
    private static GameObject Visible(GameObject part)
    {
        for (var t = part.transform; t != null && t.name != "LogCanvas"; t = t.parent)
            if (t.parent != null && t.parent.name == "LogCanvas")
                return t.gameObject;
        return part;
    }

    /// <summary>
    /// The scale slider in the game's options covers only some windows and resets those each frame,
    /// so set both the slider and the window.
    /// </summary>
    private static void Enlarge(Transform window, float scale, CleanupStack state)
    {
        float slider = GameData.UIScale;
        var before = window.localScale;
        state.Push(() =>
        {
            GameData.UIScale = slider;
            window.localScale = before;
        });
        if (window.GetComponentInParent<UIScaleGlobal>() is { } scaled && scaled != null)
        {
            GameData.UIScale = scale;
            scaled.transform.localScale = Vector3.one * scale;
        }
        else
            window.localScale = before * scale;
    }

    private static void Move(RectTransform window, float[] at, CleanupStack state)
    {
        var before = window.position;
        state.Push(() => window.position = before);
        var rect = ScreenRect(window.gameObject);
        window.position += new Vector3(
            at[0] * Screen.width - rect[0],
            rect[1] - at[1] * Screen.height,
            0f
        );
    }

    private static void SetShown(Transform part, bool shown, CleanupStack state)
    {
        var group = part.GetComponent<CanvasGroup>() ?? part.gameObject.AddComponent<CanvasGroup>();
        float before = group.alpha;
        state.Push(() => group.alpha = before);
        group.alpha = shown ? 1f : 0f;
    }

    private static void SetActive(GameObject part, bool active, CleanupStack state)
    {
        bool before = part.activeSelf;
        state.Push(() => part.SetActive(before));
        part.SetActive(active);
    }
}
