namespace MapTileCapture.Protocol;

/// <summary>
/// One new character and the steps it performs, in order. A step either acts, as a player
/// would, or takes a picture. The client crops the pictures and compares the facts.
/// </summary>
public sealed class CaptureStageRequest
{
    public CharacterSpec? Character { get; set; }
    public StageStep[] Steps { get; set; } = Array.Empty<StageStep>();

    /// <summary>Why the mod cannot run the request, or null when it can.</summary>
    public string? Problem()
    {
        if (Character == null)
            return "A stage needs a character.";
        if (Character.Problem() is string character)
            return character;
        if (Steps is not { Length: > 0 and <= 400 })
            return "Supply 1 to 400 steps.";
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        for (int i = 0; i < Steps.Length; i++)
        {
            if (Steps[i]?.Problem() is string problem)
                return $"Step {i + 1}: {problem}";
            if (Steps[i].Do == "picture" && !paths.Add(Steps[i].OutputPath))
                return $"Step {i + 1}: two pictures share the path {Steps[i].OutputPath}.";
        }
        return null;
    }
}

/// <summary>
/// The character that the game's own creation screen makes. The game rolls hair and skin at
/// random, so both are given here, as positions in the game's lists of colors.
/// </summary>
public sealed class CharacterSpec
{
    public static readonly string[] Classes =
    {
        "Arcanist",
        "Bard",
        "Druid",
        "Paladin",
        "Reaver",
        "Stormcaller",
        "Windblade",
    };

    public string Name { get; set; } = "";
    public string Class { get; set; } = "";
    public string Start { get; set; } = "Stowaway's Step";
    public string Hair { get; set; } = "";
    public int HairColor { get; set; }
    public int SkinColor { get; set; }

    public string? Problem()
    {
        if (Name.Length is 0 or > 16 || !Name.All(char.IsLetterOrDigit))
            return "A character name has 1 to 16 letters or digits.";
        if (!Classes.Contains(Class))
            return $"Unknown class {Class}.";
        if (Start is not ("Stowaway's Step" or "Willowwatch Ridge"))
            return $"A character starts in Stowaway's Step or Willowwatch Ridge, not {Start}.";
        if (HairColor < 0 || SkinColor < 0)
            return "Hair and skin colors are positions in the game's lists, starting at 0.";
        return null;
    }
}

/// <summary>A camera beside the player, in metres along the player's own directions.</summary>
public sealed class StageCamera
{
    public float Forward { get; set; }
    public float Side { get; set; }
    public float Up { get; set; } = 1.8f;

    /// <summary>How far in front of the player and how high the camera looks.</summary>
    public float LookForward { get; set; } = 1f;
    public float LookUp { get; set; } = 1f;
    public float LookSide { get; set; }
    public float Fov { get; set; } = 45f;

    public bool Valid() =>
        new[] { Forward, Side, Up, LookForward, LookUp, LookSide }.All(v =>
            float.IsFinite(v) && Math.Abs(v) <= 100
        ) && Fov is >= 15 and <= 95;
}

/// <summary>A window that a picture shows, optionally dragged to a place as a player can.</summary>
public sealed class StageWindow
{
    public static readonly string[] Names =
    {
        "conversation",
        "inventory",
        "trade",
        "spells",
        "hotbar",
        "target",
        "group builder",
        "group commands",
        "roles",
        "inspect",
        "item",
        "song",
        "smithing",
        "auction",
        "bank",
        "listings",
        "price",
        "treasure",
    };

    public string Name { get; set; } = "";

    /// <summary>The window's top left corner as fractions of the screen's width and height.</summary>
    public float[]? At { get; set; }

    public string? Problem()
    {
        if (!Names.Contains(Name))
            return $"Unknown window {Name}.";
        if (
            At != null
            && (At.Length != 2 || !At.All(v => float.IsFinite(v) && v is >= -0.5f and <= 1.5f))
        )
            return $"The place of the window {Name} is two fractions of the screen.";
        return null;
    }
}

public sealed class StagePose
{
    public string Animation { get; set; } = "";

    /// <summary>Seconds after the animation starts.</summary>
    public float At { get; set; }
}

public sealed class StageCast
{
    public string Spell { get; set; } = "";
    public bool OnSelf { get; set; }

    /// <summary>Seconds after the cast starts.</summary>
    public float At { get; set; }
}

public sealed class StageStep
{
    /// <summary>What each kind of step needs.</summary>
    private static readonly Dictionary<string, Func<StageStep, string?>> Kinds = new()
    {
        ["travel"] = s => s.Scene.Length == 0 ? "travel names a scene." : Point(s.At, "travel"),
        ["stand"] = s =>
            s.Who.Length == 0 ? Point(s.At, "stand")
            : s.At != null ? "stand names either a person or a place."
            : null,
        ["greet"] = s => Named(s.Who, "greet", "a person"),
        ["say"] = s => Named(s.Text, "say", "a text"),
        ["give"] = s => Named(s.Who, "give", "a person") ?? Named(s.Item, "give", "an item"),
        ["accept"] = _ => null,
        ["search"] = s => Named(s.Text, "search", "a word"),
        ["use"] = s => Named(s.Item, "use", "an item"),
        ["open"] = s =>
            s.Window is "inventory" or "spells" or "group builder" or "roles" or "bank"
                ? null
                : $"open does not know the window {s.Window}.",
        ["select"] = s => Named(s.Item, "select", "a spell"),
        ["details"] = s => Named(s.Item, "details", "a worn aura"),
        ["level"] = s => s.Level is >= 2 and <= 35 ? null : "level goes from 2 to 35.",
        ["carry"] = s =>
            s.Items.Length > 0 && s.Count is >= 0 and <= 100_000_000
                ? null
                : "carry names items, and its count is an amount of gold.",
        ["smith"] = s =>
            s.Items.Length is >= 3 and <= 10
                ? null
                : "smith names a mold, a fuel and up to 8 materials.",
        ["price"] = s =>
            s.Count > 0
                ? Named(s.Item, "price", "an item")
                : "price needs an amount of gold as its count.",
        ["wear"] = s => s.Items.Length > 0 ? null : "wear names items.",
        ["enemies"] = s =>
            s.Count is < 0 or > 6 ? "enemies stand in groups of up to 6."
            : s.Count > 0 ? Named(s.Who, "enemies", "a creature")
            : null,
        ["summon"] = s => Named(s.Spell, "summon", "a spell"),
        ["invite"] = s => Named(s.Who, "invite", "a class"),
        ["inspect"] = s => Named(s.Who, "inspect", "a class"),
        ["click"] = s => Named(s.Text, "click", "the label of a button"),
        ["song"] = s =>
            s.Items.Length is > 0 and <= 5 ? null : "song names 1 to 5 notes or chords.",
        ["fight"] = _ => null,
        ["hold"] = s => Named(s.Who, "hold", "a person"),
        ["portals"] = s => s.Items.Length is > 0 and <= 10 ? null : "portals names 1 to 10 runes.",
        ["finish"] = s => Named(s.Quest, "finish", "a quest"),
        ["treasure"] = s => Point(s.At, "treasure"),
        ["dig"] = _ => null,
        ["guardians"] = s =>
            s.Distance is >= 1 and <= 10 ? null : "guardians stand 1 to 10 metres from the chest.",
        ["fish"] = s => Point(s.At, "fish"),
        ["assign"] = s => s.Items.Length > 0 ? null : "assign names quests.",
        ["spawn"] = s => Named(s.Who, "spawn", "a creature"),
        ["kill"] = s => Named(s.Who, "kill", "a creature"),
        ["screen"] = s =>
            s.Size is { Length: 2 } && s.Size.All(v => v is >= 600 and <= 3200)
                ? null
                : "screen needs a width and a height from 600 to 3200 pixels.",
        ["guide"] = _ => null,
        ["close"] = _ => null,
        ["light"] = s => s.Hour is >= 0 and <= 23 ? null : "light needs an hour from 0 to 23.",
        ["wait"] = s => s.Seconds is > 0 and <= 60 ? null : "wait takes up to 60 seconds.",
        ["picture"] = s => s.PictureProblem(),
    };

    public string Do { get; set; } = "";
    public string Who { get; set; } = "";
    public string Text { get; set; } = "";
    public string Item { get; set; } = "";
    public string Quest { get; set; } = "";
    public string Spell { get; set; } = "";
    public string[] Items { get; set; } = Array.Empty<string>();
    public int Level { get; set; }
    public int Count { get; set; }

    /// <summary>enemies: whether they show the player their back.</summary>
    public bool TurnedAway { get; set; }

    /// <summary>summon: where the companion stands, in metres along the player's directions.</summary>
    public float Forward { get; set; } = 1.3f;
    public float Side { get; set; } = -1.2f;

    /// <summary>picture: the moment that the picture holds, either of an animation or of a cast.</summary>
    public StagePose? Pose { get; set; }
    public StageCast? Cast { get; set; }

    public string Window { get; set; } = "";
    public string Scene { get; set; } = "";
    public float[]? At { get; set; }
    public bool Sun { get; set; } = true;

    /// <summary>stand: metres from the person or place, on the side that the bearing gives.</summary>
    public float Distance { get; set; } = 2.2f;

    /// <summary>stand: degrees around a person from where they face, or around a place from north.</summary>
    public float Bearing { get; set; }

    /// <summary>stand: degrees that the player turns away from the person or place.</summary>
    public float Turn { get; set; }

    /// <summary>screen: the width and height of the game's window in pixels.</summary>
    public int[]? Size { get; set; }

    /// <summary>guide: the quests in the tracker of Adventure Guide.</summary>
    public string[] Track { get; set; } = Array.Empty<string>();

    /// <summary>guide: the quest whose step the arrow leads to, and the number of the step.</summary>
    public string Follow { get; set; } = "";
    public int Number { get; set; } = 1;

    /// <summary>guide: whether the line on the ground shows, and the quest that is open in the window.</summary>
    public bool Path { get; set; }
    public string Page { get; set; } = "";

    public int Hour { get; set; } = 11;
    public float SunAngle { get; set; } = 25f;
    public float Seconds { get; set; } = 1f;

    public string OutputPath { get; set; } = "";
    public StageCamera? Camera { get; set; }
    public StageWindow[] Windows { get; set; } = Array.Empty<StageWindow>();

    /// <summary>picture: how much larger than normal the windows are, so that readers can read them.</summary>
    public float InterfaceScale { get; set; } = 1f;

    /// <summary>picture: whether the ring at the feet of the target shows.</summary>
    public bool Ring { get; set; }

    /// <summary>picture: hide everyone whose name plate doesn't show.</summary>
    public bool Alone { get; set; }

    /// <summary>picture: the people whose name plates show.</summary>
    public string[] Names { get; set; } = Array.Empty<string>();

    /// <summary>
    /// picture: things whose place on the screen the client needs, such as "window:trade",
    /// "button:Give Items", "person:Customs Guard" or "player" and "target".
    /// </summary>
    public string[] Locate { get; set; } = Array.Empty<string>();

    public string? Problem() =>
        !Kinds.TryGetValue(Do, out var check) ? $"unknown step {Do}."
        : !float.IsFinite(Distance + Bearing + Turn) || Distance is < 0 or > 50
            ? "a distance is 0 to 50 metres."
        : check(this);

    private string? PictureProblem()
    {
        if (!OutputPath.EndsWith(".png", StringComparison.OrdinalIgnoreCase))
            return "a picture needs a .png path.";
        if (Camera != null && !Camera.Valid())
            return "the camera is out of range.";
        if (Windows.Select(w => w.Problem()).FirstOrDefault(p => p != null) is string window)
            return window;
        if (InterfaceScale is not (>= 0.5f and <= 3f))
            return "the interface scale is 0.5 to 3.";
        if (Pose != null && Cast != null)
            return "a picture holds either a pose or a cast.";
        if (
            (Pose?.At ?? Cast?.At ?? 0f) is < 0f or > 20f
            || float.IsNaN(Pose?.At ?? Cast?.At ?? 0f)
        )
            return "a moment lies within 20 seconds.";
        foreach (string target in Locate)
        {
            string kind = target.Split(':')[0];
            if (
                target is not ("player" or "weapons" or "target")
                && (
                    kind is not ("window" or "button" or "person" or "party")
                    || target.Length <= kind.Length + 1
                )
            )
                return $"cannot locate {target}.";
        }
        return null;
    }

    private static string? Named(string value, string step, string what) =>
        string.IsNullOrWhiteSpace(value) ? $"{step} names {what}." : null;

    private static string? Point(float[]? p, string step) =>
        p is { Length: 3 } && p.All(float.IsFinite) ? null : $"{step} needs three coordinates.";
}
