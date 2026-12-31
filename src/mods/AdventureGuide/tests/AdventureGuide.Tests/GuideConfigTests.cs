using AdventureGuide.Config;
using AdventureGuide.UI;
using Lunaris.Config;
using UnityEngine;

namespace AdventureGuide.Tests;

public sealed class GuideConfigTests
{
    [Fact]
    public void Constructor_binds_every_setting_with_its_loader_neutral_contract()
    {
        var backend = new RecordingGuideConfigBackend();
        var config = new GuideConfig(backend);

        var expected = new[]
        {
            new ExpectedBinding(
                "General",
                "ToggleKey",
                typeof(KeyCode),
                KeyCode.L,
                false,
                null,
                null
            ),
            new ExpectedBinding(
                "General",
                "ReplaceQuestLog",
                typeof(bool),
                false,
                false,
                null,
                null
            ),
            new ExpectedBinding("General", "UiScale", typeof(float), -1f, false, -1f, 4f),
            new ExpectedBinding("General", "HistoryMaxSize", typeof(int), 100, false, 10f, 500f),
            new ExpectedBinding(
                "General",
                "ResetWindowLayout",
                typeof(bool),
                false,
                false,
                null,
                null
            ),
            new ExpectedBinding("Navigation", "ShowArrow", typeof(bool), true, false, null, null),
            new ExpectedBinding(
                "Navigation",
                "ShowGroundPath",
                typeof(bool),
                false,
                false,
                null,
                null
            ),
            new ExpectedBinding(
                "Navigation",
                "GroundPathToggleKey",
                typeof(KeyCode),
                KeyCode.P,
                false,
                null,
                null
            ),
            new ExpectedBinding("World Markers", "Enabled", typeof(bool), true, false, null, null),
            new ExpectedBinding(
                "World Markers",
                "ShowAllRespawnTimers",
                typeof(bool),
                false,
                false,
                null,
                null
            ),
            new ExpectedBinding(
                "World Markers",
                "ShowBossRespawnTimers",
                typeof(bool),
                false,
                false,
                null,
                null
            ),
            new ExpectedBinding(
                "World Markers",
                "ShowEliteRespawnTimers",
                typeof(bool),
                false,
                false,
                null,
                null
            ),
            new ExpectedBinding("World Markers", "Scale", typeof(float), 1f, false, 0.05f, 2f),
            new ExpectedBinding("World Markers", "IconSize", typeof(float), 7f, false, 1f, 20f),
            new ExpectedBinding(
                "World Markers",
                "SubTextSize",
                typeof(float),
                3.5f,
                false,
                1f,
                10f
            ),
            new ExpectedBinding(
                "World Markers",
                "SubTextYOffset",
                typeof(float),
                -1f,
                false,
                -5f,
                5f
            ),
            new ExpectedBinding("World Markers", "IconYOffset", typeof(float), 1f, false, -5f, 5f),
            new ExpectedBinding("Tracker", "Enabled", typeof(bool), true, false, null, null),
            new ExpectedBinding(
                "Tracker",
                "ToggleKey",
                typeof(KeyCode),
                KeyCode.K,
                false,
                null,
                null
            ),
            new ExpectedBinding("Tracker", "AutoTrack", typeof(bool), true, false, null, null),
            new ExpectedBinding(
                "Tracker",
                "SortMode",
                typeof(string),
                "Proximity",
                false,
                null,
                null
            ),
            new ExpectedBinding(
                "Tracker",
                "BackgroundOpacity",
                typeof(float),
                0.75f,
                false,
                0f,
                1f
            ),
            new ExpectedBinding(
                "_State",
                "FilterMode",
                typeof(QuestFilterMode),
                QuestFilterMode.Active,
                true,
                null,
                null
            ),
            new ExpectedBinding(
                "_State",
                "SortMode",
                typeof(QuestSortMode),
                QuestSortMode.ByLevel,
                true,
                null,
                null
            ),
            new ExpectedBinding("_State", "ZoneFilter", typeof(string), "", true, null, null),
            new ExpectedBinding("_State", "TrackerLook", typeof(int), 0, true, null, null),
        };

        Assert.Equal(expected.Length, backend.Bindings.Count);
        Assert.Equal(
            expected.Length,
            backend.Bindings.Select(binding => (binding.Section, binding.Key)).Distinct().Count()
        );

        for (var index = 0; index < expected.Length; index++)
            AssertBinding(expected[index], backend.Bindings[index]);

        var boundEntries = new object[]
        {
            config.ToggleKey,
            config.ReplaceQuestLog,
            config.UiScale,
            config.HistoryMaxSize,
            config.ResetWindowLayout,
            config.ShowArrow,
            config.ShowGroundPath,
            config.GroundPathToggleKey,
            config.ShowWorldMarkers,
            config.ShowAllRespawnTimers,
            config.ShowBossRespawnTimers,
            config.ShowEliteRespawnTimers,
            config.MarkerScale,
            config.IconSize,
            config.SubTextSize,
            config.SubTextYOffset,
            config.IconYOffset,
            config.TrackerEnabled,
            config.TrackerToggleKey,
            config.TrackerAutoTrack,
            config.TrackerSortMode,
            config.TrackerBackgroundOpacity,
            config.FilterMode,
            config.SortMode,
            config.ZoneFilter,
            config.TrackerLook,
        };
        for (var index = 0; index < boundEntries.Length; index++)
            Assert.Equal(backend.Bindings[index].Key, (string)((dynamic)boundEntries[index]).Key);

        Assert.Equal(KeyCode.L, config.ToggleKey.Value);
        Assert.Equal(KeyCode.K, config.TrackerToggleKey.Value);
        Assert.Equal(KeyCode.P, config.GroundPathToggleKey.Value);

        config.Dispose();
    }

    [Fact]
    public void BindPerCharacter_uses_hidden_slot_scoped_entries_and_preserves_defaults()
    {
        var backend = new RecordingGuideConfigBackend();
        var config = new GuideConfig(backend);

        var quest = config.BindPerCharacter(3, CharacterSlotState.NavQuest);
        var step = config.BindPerCharacter(0, CharacterSlotState.NavStep);

        Assert.Equal("", quest.Value);
        Assert.Equal(0, step.Value);

        AssertBinding(
            new ExpectedBinding(
                "_Character",
                "NavQuest_Slot3",
                typeof(string),
                "",
                true,
                null,
                null
            ),
            backend.Bindings[^2]
        );
        AssertBinding(
            new ExpectedBinding("_Character", "NavStep_Slot0", typeof(int), 0, true, null, null),
            backend.Bindings[^1]
        );

        config.Dispose();
    }

    [Theory]
    [InlineData(-1f, -1f)]
    [InlineData(-0.5f, 0.5f)]
    [InlineData(0f, 0.5f)]
    [InlineData(0.05f, 0.5f)]
    [InlineData(0.5f, 0.5f)]
    [InlineData(4f, 4f)]
    [InlineData(5f, 4f)]
    public void UiScale_changes_preserve_auto_or_clamp_to_usable_sizes(float value, float expected)
    {
        using var config = new GuideConfig(new RecordingGuideConfigBackend());
        config.UiScale.Value = value;
        Assert.Equal(expected, config.UiScale.Value);
    }

    [Theory]
    [InlineData("0.4", "0.75")]
    [InlineData("0.6", "0.6")]
    [InlineData("0", "0")]
    public void A_background_opacity_from_an_older_version_changes_only_if_it_was_the_default(
        string saved,
        string expected
    )
    {
        var folder = Directory.CreateTempSubdirectory();
        try
        {
            string path = Path.Combine(folder.FullName, "guide.cfg");
            File.WriteAllText(path, $"[Tracker]\nBackgroundOpacity = {saved}\n");
            float Read(float? change = null)
            {
                using var config = new GuideConfig(
                    new BepInExConfigBackend(new BepInEx.Configuration.ConfigFile(path, true))
                );
                if (change is float value)
                    config.TrackerBackgroundOpacity.Value = value;
                return config.TrackerBackgroundOpacity.Value;
            }

            var culture = System.Globalization.CultureInfo.InvariantCulture;
            Assert.Equal(float.Parse(expected, culture), Read());
            Read(0.4f);
            Assert.Equal(0.4f, Read());
        }
        finally
        {
            folder.Delete(true);
        }
    }

    [Fact]
    public void Dispose_releases_every_entry_and_backend_exactly_once()
    {
        var backend = new RecordingGuideConfigBackend();
        var config = new GuideConfig(backend);
        config.BindPerCharacter(2, CharacterSlotState.NavQuest);

        config.Dispose();

        Assert.Equal(1, backend.DisposeCount);
        Assert.All(backend.Bindings, binding => Assert.Equal(1, binding.Entry.DisposeCount));
    }

    [Fact]
    public void A_value_that_cannot_be_saved_lasts_for_the_session_and_is_reported_once()
    {
        var backend = new RecordingGuideConfigBackend();
        var log = new CountingLogger();
        AdventureGuideLog.Current = log;
        try
        {
            using var config = new GuideConfig(backend);
            var quest = config.BindPerCharacter(0, CharacterSlotState.NavQuest);
            var step = config.BindPerCharacter(0, CharacterSlotState.NavStep);
            int changes = 0;
            quest.SettingChanged += (_, _) => changes++;

            quest.Value = "FIRST";
            backend.WriteError = new UnauthorizedAccessException("read-only");
            quest.Value = "SECOND";
            step.Value = 4;
            Assert.Equal("SECOND", quest.Value);
            Assert.Equal(4, step.Value);
            Assert.Equal(2, changes);
            Assert.Equal(1, log.Warnings);

            backend.WriteError = null;
            quest.Value = "THIRD";
            Assert.Equal("THIRD", quest.Value);
        }
        finally
        {
            ConfigWriteFailure.Reset();
            AdventureGuideLog.Reset();
        }
    }

    [Fact]
    public void The_guide_starts_and_binds_a_character_when_nothing_can_be_saved()
    {
        var log = new CountingLogger();
        AdventureGuideLog.Current = log;
        try
        {
            using var config = new GuideConfig(
                new RecordingGuideConfigBackend
                {
                    WriteError = new UnauthorizedAccessException("read-only"),
                }
            );
            Assert.Equal(KeyCode.L, config.ToggleKey.Value);
            Assert.Equal("", config.BindPerCharacter(0, CharacterSlotState.NavQuest).Value);
            Assert.Equal(1, log.Warnings);
        }
        finally
        {
            ConfigWriteFailure.Reset();
            AdventureGuideLog.Reset();
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void BepInEx_reads_and_keeps_settings_of_a_file_that_cannot_be_written(bool exists)
    {
        var folder = Directory.CreateTempSubdirectory();
        string path = Path.Combine(folder.FullName, "guide.cfg");
        // A folder at the path of the file stops every write, too.
        if (exists)
        {
            File.WriteAllText(path, "[General]\nHistoryMaxSize = 250\n");
            File.SetAttributes(path, FileAttributes.ReadOnly);
        }
        else
            Directory.CreateDirectory(path);
        var log = new CountingLogger();
        AdventureGuideLog.Current = log;
        try
        {
            var file = new BepInEx.Configuration.ConfigFile(path, saveOnInit: false);
            Assert.Throws<UnauthorizedAccessException>(() => file.Bind("Other", "Key", 1));

            using var config = new GuideConfig(new BepInExConfigBackend(file));
            Assert.True(file.SaveOnConfigSet);
            Assert.Equal(exists ? 250 : 100, config.HistoryMaxSize.Value);
            var quest = config.BindPerCharacter(0, CharacterSlotState.NavQuest);
            quest.Value = "FIRST";
            Assert.Equal("FIRST", quest.Value);
            Assert.Equal(1, log.Warnings);
        }
        finally
        {
            ConfigWriteFailure.Reset();
            AdventureGuideLog.Reset();
            if (exists)
                File.SetAttributes(path, FileAttributes.Normal);
            folder.Delete(recursive: true);
        }
    }

    [Fact]
    public void Lunaris_tells_of_every_change_when_nothing_can_be_saved()
    {
        var file = new ReadOnlyLunarisConfig();
        AdventureGuideLog.Current = new CountingLogger();
        try
        {
            using var config = new GuideConfig(new LunarisConfigBackend(file));
            bool shown = config.ShowGroundPath.Value;
            config.ShowGroundPath.SettingChanged += (_, _) => shown = config.ShowGroundPath.Value;
            for (int press = 1; press <= 4; press++)
            {
                config.ShowGroundPath.Value = !config.ShowGroundPath.Value;
                Assert.Equal(press % 2 == 1, shown);
                Assert.Equal(shown, file.Values["Navigation.ShowGroundPath"]);
            }
            config.FilterMode.Value = QuestFilterMode.All;
            Assert.Equal(QuestFilterMode.All, config.FilterMode.Value);
        }
        finally
        {
            ConfigWriteFailure.Reset();
            AdventureGuideLog.Reset();
        }
    }

    /// <summary>Like Lunaris: Write holds the value, saves the file and then tells of the change.</summary>
    private sealed class ReadOnlyLunarisConfig : IConfig
    {
        public Dictionary<string, object> Values { get; } = new();

        public T Read<T>(string key, T defaultValue) =>
            Values.TryGetValue(key, out var value) ? (T)value : defaultValue;

        public void Write<T>(string key, T value)
        {
            Values[key] = value!;
            Save();
        }

        public void Save() => throw new UnauthorizedAccessException("read-only");

        public void SetDesc(string key, string description) { }

        public void SetRange(string key, float min, float max) { }

        public void SetSection(string key, string section) { }

        public void OnChanged(string key, Action<object> callback) { }
    }

    [Fact]
    public void BepInEx_writes_new_settings_once_the_guide_has_started()
    {
        var folder = Directory.CreateTempSubdirectory();
        string path = Path.Combine(folder.FullName, "guide.cfg");
        try
        {
            using var config = new GuideConfig(
                new BepInExConfigBackend(
                    new BepInEx.Configuration.ConfigFile(path, saveOnInit: false)
                )
            );
            Assert.Contains("HistoryMaxSize = 100", File.ReadAllText(path));
            config.BindPerCharacter(0, CharacterSlotState.NavQuest).Value = "FIRST";
            Assert.Contains("NavQuest_Slot0 = FIRST", File.ReadAllText(path));
        }
        finally
        {
            folder.Delete(recursive: true);
        }
    }

    [Fact]
    public void A_failing_patch_never_throws_into_the_game_and_is_reported_once()
    {
        var log = new CountingLogger();
        AdventureGuideLog.Current = log;
        try
        {
            for (int i = 0; i < 3; i++)
                Patches.PatchGuard.Run<string>("Patch", "quest", _ =>
                    throw new InvalidOperationException()
                );
            Assert.Equal(1, log.Errors);
        }
        finally
        {
            Patches.PatchGuard.Reset();
            AdventureGuideLog.Reset();
        }
    }

    private sealed class CountingLogger : IModLogger
    {
        public int Warnings { get; private set; }
        public int Errors { get; private set; }

        public void LogDebug(string message) { }

        public void LogInfo(string message) { }

        public void LogWarning(string message) => Warnings++;

        public void LogError(string message) => Errors++;

        public void LogError(string message, Exception exception) => Errors++;
    }

    private static void AssertBinding(ExpectedBinding expected, BindingCall actual)
    {
        Assert.Equal(expected.Section, actual.Section);
        Assert.Equal(expected.Key, actual.Key);
        Assert.Equal(expected.ValueType, actual.ValueType);
        Assert.Equal(expected.DefaultValue, actual.DefaultValue);
        Assert.Equal(expected.Hidden, actual.Hidden);
        Assert.Equal(expected.Minimum, actual.Minimum);
        Assert.Equal(expected.Maximum, actual.Maximum);
    }

    private sealed class ExpectedBinding
    {
        public ExpectedBinding(
            string section,
            string key,
            Type valueType,
            object? defaultValue,
            bool hidden,
            float? minimum,
            float? maximum
        )
        {
            Section = section;
            Key = key;
            ValueType = valueType;
            DefaultValue = defaultValue;
            Hidden = hidden;
            Minimum = minimum;
            Maximum = maximum;
        }

        public string Section { get; }
        public string Key { get; }
        public Type ValueType { get; }
        public object? DefaultValue { get; }
        public bool Hidden { get; }
        public float? Minimum { get; }
        public float? Maximum { get; }
    }

    private sealed class BindingCall
    {
        public BindingCall(
            string section,
            string key,
            Type valueType,
            object? defaultValue,
            bool hidden,
            float? minimum,
            float? maximum,
            IRecordingConfigValue entry
        )
        {
            Section = section;
            Key = key;
            ValueType = valueType;
            DefaultValue = defaultValue;
            Hidden = hidden;
            Minimum = minimum;
            Maximum = maximum;
            Entry = entry;
        }

        public string Section { get; }
        public string Key { get; }
        public Type ValueType { get; }
        public object? DefaultValue { get; }
        public bool Hidden { get; }
        public float? Minimum { get; }
        public float? Maximum { get; }
        public IRecordingConfigValue Entry { get; }
    }

    private interface IRecordingConfigValue
    {
        int DisposeCount { get; }
    }

    private sealed class RecordingGuideConfigBackend : IGuideConfigBackend
    {
        public List<BindingCall> Bindings { get; } = new();
        public int DisposeCount { get; private set; }
        public Exception? WriteError { get; set; }

        public IConfigValue<T> Bind<T>(
            string section,
            string key,
            T defaultValue,
            string description,
            bool hidden = false,
            float? min = null,
            float? max = null
        )
        {
            var entry = new RecordingConfigValue<T>(this, key, defaultValue);
            Bindings.Add(
                new BindingCall(section, key, typeof(T), defaultValue, hidden, min, max, entry)
            );
            return entry;
        }

        public void Save()
        {
            if (WriteError != null)
                throw WriteError;
        }

        public void Dispose() => DisposeCount++;
    }

    private sealed class RecordingConfigValue<T> : IConfigValue<T>, IRecordingConfigValue
    {
        private readonly RecordingGuideConfigBackend _backend;
        private T _value;

        public RecordingConfigValue(RecordingGuideConfigBackend backend, string key, T defaultValue)
        {
            _backend = backend;
            Key = key;
            _value = defaultValue;
        }

        public T Value
        {
            get => _value;
            set
            {
                _value = value;
                if (_backend.WriteError != null)
                    throw _backend.WriteError;
                SettingChanged?.Invoke(this, EventArgs.Empty);
            }
        }

        public string Key { get; }
        public int DisposeCount { get; private set; }
        public event EventHandler? SettingChanged;

        public void Dispose() => DisposeCount++;
    }
}
