namespace AdventureGuide.Config;

/// <summary>Loader-neutral logging surface used by the shared Adventure Guide runtime.</summary>
public interface IModLogger
{
    void LogDebug(string message);
    void LogInfo(string message);
    void LogWarning(string message);
    void LogError(string message);
    void LogError(string message, Exception exception);
}

/// <summary>A typed, persisted configuration value independent of the host loader.</summary>
public interface IConfigValue<T> : IDisposable
{
    /// <summary>
    /// Setting it saves the file. When that throws, the value counts anyway, but
    /// nobody is told of the change.
    /// </summary>
    T Value { get; set; }
    string Key { get; }
    event EventHandler? SettingChanged;
}

/// <summary>Configuration binding operations supplied by a native loader adapter.</summary>
public interface IGuideConfigBackend : IDisposable
{
    /// <summary>
    /// Read or add an entry. This may not fail when the file can't be written.
    /// <see cref="Save"/> writes added entries.
    /// </summary>
    IConfigValue<T> Bind<T>(
        string section,
        string key,
        T defaultValue,
        string description,
        bool hidden = false,
        float? min = null,
        float? max = null
    );

    /// <summary>Write the file. Throws when that fails.</summary>
    void Save();
}

internal static class AdventureGuideLog
{
    internal static IModLogger Current { get; set; } = NullModLogger.Instance;

    internal static void Reset() => Current = NullModLogger.Instance;
}

internal sealed class NullModLogger : IModLogger
{
    internal static readonly NullModLogger Instance = new();

    public void LogDebug(string message) { }

    public void LogInfo(string message) { }

    public void LogWarning(string message) { }

    public void LogError(string message) { }

    public void LogError(string message, Exception exception) { }
}
