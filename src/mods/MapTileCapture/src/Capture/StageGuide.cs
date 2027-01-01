using System.Reflection;
using HarmonyLib;
using MapTileCapture.Protocol;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MapTileCapture.Capture;

/// <summary>
/// Shows what a picture of Adventure Guide needs. The pictures show the released mod, which has no
/// interface for this, so the members are found by name. A renamed one ends the stage.
/// </summary>
internal static class StageGuide
{
    private const BindingFlags Any =
        BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;

    public static void Show(StageStep step)
    {
        object guide = Runtime();
        object state = Get(guide, "_state");
        object nav = Get(guide, "_nav");
        object tracked = Get(guide, "_trackerState");
        object window = Get(guide, "_window");
        object config = Get(guide, "_config");
        IgnoreMouse(guide);

        Set(Get(config, "ShowGroundPath"), step.Path);
        foreach (
            string quest in ((System.Collections.IEnumerable)Get(tracked, "TrackedQuests"))
                .Cast<string>()
                .ToArray()
        )
            Call(tracked, "Untrack", quest);
        foreach (string title in step.Track)
            Call(tracked, "Track", StageActions.Quest(title).DBName);

        Call(nav, "Clear");
        if (step.Follow.Length > 0)
        {
            object quest = Entry(guide, step.Follow);
            object? followed = ((System.Collections.IEnumerable)Get(quest, "Steps"))
                .Cast<object>()
                .FirstOrDefault(s => (int)Get(s, "Order") == step.Number);
            if (followed == null)
                throw new StageException($"{step.Follow} has no step {step.Number} in the guide.");
            if (
                Call(nav, "NavigateTo", followed, quest, SceneManager.GetActiveScene().name)
                is not true
            )
                throw new StageException($"The guide knows no way for {step.Follow}.");
        }

        if (step.Page.Length == 0)
            Call(window, "Hide");
        else
        {
            Call(state, "SelectQuest", Entry(guide, step.Page));
            Call(window, "Show");
        }
        // The guide adapts its size when a zone loads, not when the window changes.
        Call(guide, "OnUiScaleChanged", guide, EventArgs.Empty);
        Set(Get(config, "ResetWindowLayout"), true);
    }

    /// <summary>
    /// The mouse of the person at the computer rests anywhere on the screen, and the tracker and the
    /// buttons look different below it. Tell the guide that it is elsewhere.
    /// </summary>
    private static void IgnoreMouse(object guide)
    {
        if (_ignoresMouse)
            return;
        var read = Get(guide, "_imgui").GetType().GetMethod("UpdateInput", Any)
            ?? throw new StageException("Adventure Guide reads the mouse in another way.");
        new Harmony("maptilecapture.guide").Patch(
            read,
            prefix: new HarmonyMethod(typeof(StageGuide).GetMethod(nameof(PutMouseAway), Any))
        );
        _ignoresMouse = true;
    }

    private static bool _ignoresMouse;

    private static bool PutMouseAway(object[] __args)
    {
        Call(__args[0], "AddMousePosEvent", -9999f, -9999f);
        return false;
    }

    private static object Entry(object guide, string title) =>
        Call(Get(guide, "_data"), "GetByDBName", StageActions.Quest(title).DBName)
        ?? throw new StageException($"The guide doesn't have the quest {title}.");

    private static object Runtime() =>
        Get(
            Plugin() ?? throw new StageException("Adventure Guide is not in this game."),
            "_runtime"
        );

    private static MonoBehaviour? Plugin() =>
        Resources
            .FindObjectsOfTypeAll<MonoBehaviour>()
            .FirstOrDefault(m => m != null && m.GetType().FullName == "AdventureGuide.Plugin");

    private static object Get(object owner, string name) =>
        owner.GetType().GetField(name, Any)?.GetValue(owner)
        ?? owner.GetType().GetProperty(name, Any)?.GetValue(owner)
        ?? throw new StageException($"Adventure Guide has no {owner.GetType().Name}.{name}.");

    private static void Set(object setting, object value) =>
        setting.GetType().GetProperty("Value")!.SetValue(setting, value);

    private static object? Call(object owner, string name, params object[] arguments)
    {
        var method = owner
            .GetType()
            .GetMethods(Any)
            .FirstOrDefault(m =>
                m.Name == name
                && m.GetParameters().Length == arguments.Length
                && m.GetParameters()
                    .Zip(arguments, (p, a) => p.ParameterType.IsInstanceOfType(a))
                    .All(fits => fits)
            );
        return method == null
            ? throw new StageException($"Adventure Guide has no {owner.GetType().Name}.{name}.")
            : method.Invoke(owner, arguments);
    }
}
