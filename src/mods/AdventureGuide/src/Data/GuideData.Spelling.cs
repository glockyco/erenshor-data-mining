namespace AdventureGuide.Data;

/// <summary>
/// The guide spells each scene, quest and item in one way and compares them exactly,
/// which takes a fraction of the time that a comparison without case takes. A name from
/// outside, such as the game, the settings file or a debug call, gets the guide's
/// spelling where it comes in. Names of characters and objects are looked up without
/// case where the living ones are kept, and so are texts.
/// </summary>
public sealed partial class GuideData
{
    private readonly Dictionary<string, string> _scenes = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, string> _dbNames = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>The scene as the guide spells it. One that it doesn't know stays as it is.</summary>
    public string SpellScene(string scene) =>
        _scenes.TryGetValue(scene, out var known) ? known : scene;

    /// <summary>
    /// The same for the DB name of a quest. The journal is a list of the game to which other
    /// mods can add, so an entry without a name stays as it is, too.
    /// </summary>
    public string SpellQuest(string dbName) =>
        dbName != null && _dbNames.TryGetValue(dbName, out var known) ? known : dbName!;

    /// <summary>The key of an item, from the name of its asset.</summary>
    internal static string ItemKey(string assetName) =>
        "item:" + assetName.Trim().ToLowerInvariant();

    /// <summary>Where a source stands. A source with places has the scene of its place.</summary>
    internal bool TryPlace(ItemSource source, out Navigation.PositionedSource place) =>
        source.AcquisitionKey == null
            ? TryPlace(source.SourceKey, out place)
            : Navigation.PositionedSource.TryCreate(source, out place);

    /// <summary>The key of an ore node, water or pickup holds its scene in lower case.</summary>
    internal bool TryPlace(string? sourceKey, out Navigation.PositionedSource place)
    {
        if (!Navigation.PositionedSource.TryParse(sourceKey, out place))
            return false;
        place = place.In(SpellScene(place.Scene));
        return true;
    }

    /// <summary>
    /// A second spelling in the guide itself would hide a place or a quest without a word.
    /// The keys are checked where they are read, see <see cref="KeySpelling"/>.
    /// </summary>
    private static void ValidateSpelling(GuideWrapper wrapper)
    {
        var scenes = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (string scene in wrapper.ZoneLookup?.Keys ?? Enumerable.Empty<string>())
            Check(scenes, scene);
        foreach (var spawn in wrapper.CharacterSpawns?.Values.SelectMany(all => all) ?? [])
            Check(scenes, spawn.Scene);
        foreach (var line in wrapper.ZoneLines ?? [])
            Check(scenes, line.Scene);
        foreach (var route in wrapper.ItemRoutes ?? [])
            Check(scenes, route.Scene);
        foreach (
            var activation in wrapper.Activations?.Values ?? Enumerable.Empty<OfferingActivation>()
        )
            Check(scenes, activation.Scene);
        foreach (var location in wrapper.PlaceSets.Values.SelectMany(places => places))
            Check(scenes, location.Scene);
        foreach (var source in wrapper.Sources.Values)
            CheckSources([source]);
        foreach (var item in wrapper.GateItems?.Values ?? Enumerable.Empty<GateItem>())
            CheckSources(item.Sources);
        Check(scenes, wrapper.PlanningTable?.Scene);

        var dbNames = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var quest in wrapper.Quests!)
        {
            Check(dbNames, quest.DBName);
            foreach (var step in quest.Steps ?? [])
            {
                Check(scenes, step.Location?.Scene);
                CheckSources(step.Sources);
            }
            foreach (var item in quest.RequiredItems ?? [])
                CheckSources(item.Sources);
        }
        foreach (var atom in wrapper.Conditions?.SelectMany(or => or).SelectMany(and => and) ?? [])
            if (atom.Kind is GateAtomKind.QuestDone or GateAtomKind.QuestNotDone)
                Check(dbNames, atom.Ref);
        foreach (string dbName in wrapper.QuestStateKeys.Values)
            Check(dbNames, dbName);

        void CheckSources(List<ItemSource>? sources)
        {
            foreach (var source in sources ?? [])
            {
                Check(scenes, source.Scene);
                CheckSources(source.Children);
            }
        }

        static void Check(Dictionary<string, string> names, string? name)
        {
            if (name == null)
                return;
            if (!names.TryGetValue(name, out var known))
                names.Add(name, name);
            else if (known != name)
                throw new InvalidDataException($"Two spellings of one name: {known} and {name}");
        }
    }
}

/// <summary>Finds a stable key that the guide's file spells in two ways, or an item key with capitals.</summary>
internal sealed class KeySpelling
{
    private readonly Dictionary<string, string> _keys = new(StringComparer.OrdinalIgnoreCase);

    public void Check(string text)
    {
        if (!IsKey(text))
            return;
        // The game's items get their keys in lower case, so no other spelling would be found.
        if (text.StartsWith("item:", StringComparison.Ordinal) && text != text.ToLowerInvariant())
            throw new InvalidDataException($"Item key with capitals: {text}");
        if (!_keys.TryGetValue(text, out var known))
            _keys.Add(text, text);
        else if (known != text)
            throw new InvalidDataException($"Two spellings of one key: {known} and {text}");
    }

    /// <summary>Such as "zone:azure". A text has a space or a line's end after its colon.</summary>
    private static bool IsKey(string text)
    {
        int colon = text.IndexOf(':');
        if (colon <= 0 || colon + 1 == text.Length || char.IsWhiteSpace(text[colon + 1]))
            return false;
        for (int i = 0; i < colon; i++)
            if (text[i] is not (>= 'a' and <= 'z' or '_'))
                return false;
        return true;
    }
}
