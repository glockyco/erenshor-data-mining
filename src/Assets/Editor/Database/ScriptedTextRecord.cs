#nullable enable

using SQLite;

/// <summary>
/// One line of player-visible text that a scene or character script writes to the chat.
/// </summary>
[Table("ScriptedTexts")]
public sealed class ScriptedTextRecord
{
    [PrimaryKey]
    public string TextKey { get; set; } = "";

    /// <summary>Hierarchy key of the object that holds the script.</summary>
    public string ObjectKey { get; set; } = "";

    /// <summary>Scene of a placed object. Null for a prefab asset.</summary>
    public string? Scene { get; set; }

    /// <summary>Character on the object that holds the script, when there is one.</summary>
    public string? CharacterStableKey { get; set; }

    /// <summary>Game type that declares the text field.</summary>
    public string Script { get; set; } = "";

    /// <summary>Index of the script among the same-type components on its object.</summary>
    public int ComponentIndex { get; set; }

    public string Field { get; set; } = "";

    /// <summary>Position of the line in the script's list, or 0 for a single text.</summary>
    public int LineIndex { get; set; }

    public string Text { get; set; } = "";
}
