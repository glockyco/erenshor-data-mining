namespace AdventureGuide.Config;

/// <summary>Shared by all values, so that a file nobody can write is reported once.</summary>
internal static class ConfigWriteFailure
{
    private static bool _reported;

    /// <summary>Whether the error only means that the file can't be written.</summary>
    internal static bool IsExpected(Exception error) =>
        error is IOException or UnauthorizedAccessException;

    /// <summary>Write to the config file, or report that it can't be written.</summary>
    internal static void Guard(Action write)
    {
        try
        {
            write();
        }
        catch (Exception error) when (IsExpected(error))
        {
            Report(error);
        }
    }

    internal static void Report(Exception error)
    {
        if (_reported)
            return;
        _reported = true;
        AdventureGuideLog.Current.LogWarning(
            "Adventure Guide cannot save its settings, so changes last until the game closes: "
                + error.Message
        );
    }

    internal static void Reset() => _reported = false;
}

/// <summary>
/// Keeps a setting that cannot be written to disk for the rest of the session.
/// The game calls the guide while it hands in a quest, so an unwritable config
/// file must not throw into it.
/// </summary>
internal sealed class SavedConfigValue<T> : IConfigValue<T>
{
    private readonly IConfigValue<T> _entry;
    private T _unsaved = default!;
    private bool _hasUnsaved;

    internal SavedConfigValue(IConfigValue<T> entry)
    {
        _entry = entry;
        _entry.SettingChanged += OnEntryChanged;
    }

    public T Value
    {
        get => _hasUnsaved ? _unsaved : _entry.Value;
        set
        {
            try
            {
                _hasUnsaved = false;
                _entry.Value = value;
            }
            catch (Exception error) when (ConfigWriteFailure.IsExpected(error))
            {
                // The loader stops before it tells anyone about the new value.
                _unsaved = value;
                _hasUnsaved = true;
                ConfigWriteFailure.Report(error);
                SettingChanged?.Invoke(this, EventArgs.Empty);
            }
        }
    }

    public string Key => _entry.Key;

    public event EventHandler? SettingChanged;

    public void SetSerializedValue(string value) => _entry.SetSerializedValue(value);

    public void Dispose()
    {
        _entry.SettingChanged -= OnEntryChanged;
        SettingChanged = null;
        _entry.Dispose();
    }

    private void OnEntryChanged(object? sender, EventArgs args)
    {
        _hasUnsaved = false;
        SettingChanged?.Invoke(this, args);
    }
}
