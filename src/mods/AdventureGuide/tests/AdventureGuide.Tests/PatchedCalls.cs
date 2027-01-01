using System.Reflection;
using AdventureGuide.Core;
using AdventureGuide.Patches;
using HarmonyLib;

namespace AdventureGuide.Tests;

/// <summary>
/// Calls a method of the game as Harmony would: first the mod's prefixes for
/// it, then the method, then the postfixes. So a test that forgets what a patch
/// has to report can't pass.
/// </summary>
internal static class PatchedCalls
{
    private const BindingFlags Any =
        BindingFlags.Public
        | BindingFlags.NonPublic
        | BindingFlags.Static
        | BindingFlags.Instance
        | BindingFlags.DeclaredOnly;

    private static readonly ILookup<MethodBase, Type> Patches = (
        from patch in typeof(FailureGuard).Assembly.GetTypes()
        where patch.IsDefined(typeof(HarmonyPatch), inherit: false)
        from target in TargetsOf(patch)
        select (target, patch)
    ).ToLookup(pair => pair.target, pair => pair.patch);

    /// <summary>"play" does what the method does in the game.</summary>
    public static void Run(
        Type type,
        string method,
        object? instance,
        object[] arguments,
        Action? play = null
    )
    {
        var target = type.GetMethod(method, Any, [.. arguments.Select(value => value.GetType())])!;
        var patches = Patches[target].ToArray();
        var states = new object?[patches.Length];
        for (int i = 0; i < patches.Length; i++)
            Invoke(patches[i], "Prefix", target, instance, arguments, ref states[i]);
        play?.Invoke();
        for (int i = 0; i < patches.Length; i++)
            Invoke(patches[i], "Postfix", target, instance, arguments, ref states[i]);
    }

    private static IEnumerable<MethodBase> TargetsOf(Type patch)
    {
        var methods = patch
            .GetMethods(Any)
            .FirstOrDefault(method => method.IsDefined(typeof(HarmonyTargetMethods)));
        var targets =
            methods != null
                ? (IEnumerable<MethodBase>)methods.Invoke(null, null)!
                : patch
                    .GetCustomAttributes<HarmonyPatch>()
                    .Select(attribute =>
                        attribute.info.declaringType.GetMethod(attribute.info.methodName, Any)!
                    );
        foreach (var target in targets)
            yield return target
                ?? throw new InvalidOperationException($"{patch.Name} patches a missing method");
    }

    private static void Invoke(
        Type patch,
        string name,
        MethodBase target,
        object? instance,
        object[] arguments,
        ref object? state
    )
    {
        if (patch.GetMethod(name, Any) is not { } method)
            return;
        var parameters = method.GetParameters();
        var names = target.GetParameters().Select(parameter => parameter.Name).ToList();
        var values = new object?[parameters.Length];
        int stateAt = -1;
        for (int i = 0; i < parameters.Length; i++)
            if (parameters[i].Name == "__instance")
                values[i] = instance;
            else if (parameters[i].Name == "__state")
                values[stateAt = i] = state;
            else
                values[i] = arguments[names.IndexOf(parameters[i].Name)];
        method.Invoke(null, values);
        if (stateAt >= 0)
            state = values[stateAt];
    }
}
