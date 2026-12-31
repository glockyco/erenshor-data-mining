using AdventureGuide.Data;

namespace AdventureGuide.State;

/// <summary>
/// The steps that a saved number meant in version 2026.1231.1 and before, which
/// saved nothing else about the step. Lists only the quests whose steps have
/// moved since, each step as its action and target.
/// </summary>
internal static class LegacySteps
{
    /// <summary>What the number meant, or null when the quest's steps haven't moved.</summary>
    internal static string? Identity(QuestEntry quest, int order) =>
        !Moved.TryGetValue(quest.DBName, out var steps) ? null
        : order <= steps.Length ? steps[order - 1]
        : "";

    private static readonly Dictionary<string, string[]> Moved = new(
        StringComparer.OrdinalIgnoreCase
    )
    {
        ["AlterPlane"] =
        [
            "talk character:cerbantias flameward combined",
            "talk character:cerbantias flameward",
            "travel zone:planeoffernalla",
            "travel zone:planeofsoluna",
            "travel zone:planeofbrax",
            "travel zone:planeofvitheo",
        ],
        ["CLAIMRELIQUARY"] =
        [
            "collect item:gen - box of portals",
            "kill character:reliquary fiend",
            "read item:gen - box of portals",
        ],
        ["JAWSPIETY"] =
        [
            "talk character:ward of sivakaya (5):jaws:1450.96:-18.28:97.03",
            "talk character:ward of sivakaya (1):jaws:1478.96:-18.28:109.78",
            "talk character:ward of sivakaya (2):jaws:1478.96:-18.28:122.28",
            "talk character:ward of sivakaya:jaws:1461.71:-18.28:109.78",
            "talk character:ward of sivakaya (4):jaws:1450.96:-18.28:109.78",
            "talk character:ward of sivakaya (6):jaws:1450.96:-18.28:122.28",
            "talk character:ward of sivakaya (3):jaws:1478.96:-18.28:97.03",
        ],
        ["KGTI"] =
        [
            "collect item:gen - shard of light",
            "turn_in character:kio the lightkeeper",
            "turn_in character:kio the lightkeeper:stowaway:799.34:20.07:585.85",
        ],
        ["Kio's Papers"] =
        [
            "talk character:corporal smith",
            "collect item:gen - deportation papers",
            "turn_in character:kio the lightkeeper",
            "turn_in character:kio the lightkeeper:stowaway:799.34:20.07:585.85",
        ],
        ["MissingPersonKrakengard"] =
        [
            "talk character:xander zaxtrough",
            "talk character:cirreus alxanth:1",
            "talk character:cirreus alxanth:krakengard:280.64:-9.61:91.17",
        ],
        ["SEPULCHER3"] =
        [
            "talk character:fernalla's wish - 3",
            "collect item:gen - memory of elwio",
            "turn_in character:fernalla's wish - 3",
        ],
        ["SEPULCHER4"] =
        [
            "talk character:fallen fernalla 1",
            "talk character:fallen fernalla:bloomingsepulcher:788.35:254.99:837.27",
            "collect item:gen - memory of vitheo",
            "turn_in character:fallen fernalla:bloomingsepulcher:788.35:254.99:837.27",
        ],
        ["SHIVER-GLASSES"] = ["collect item:gen - how to see", "read item:gen - how to see"],
        ["SIVAKAYANPLANARPORTAL"] =
        [
            "talk character:restored fernalla:planeoffernalla:1631.02:177.00:1537.14",
            "talk character:soluna restored:planeofsoluna:239.49:415.91:995.65",
            "talk character:restoredvitheo:planeofvitheo:479.15:25.20:441.61",
            "collect item:gen - full sivakayan rune",
            "turn_in character:receptacle-sivak (1)",
        ],
        ["STANDANGEL"] =
        [
            "collect item:gen - awaken the angel",
            "read item:gen - awaken the angel",
        ],
        ["SecretsOfCreationToLarviso"] =
        [
            "talk character:larviso poltir:loomingwood:323.78:29.25:429.23",
            "collect item:gen - cube of creation",
            "turn_in character:larviso poltir:loomingwood:323.78:29.25:429.23",
        ],
        ["SecretsOfCreationToLucian"] =
        [
            "talk character:lucian revald:stowaway:432.19:69.90:532.04",
            "collect item:gen - cube of creation",
            "turn_in character:lucian revald:stowaway:432.19:69.90:532.04",
        ],
        ["SolunasCelestialBlade"] =
        [
            "talk character:leyor m'chante bkp",
            "talk character:leyor m'chante",
            "complete_quest quest:solunascelestialblade1",
        ],
        ["StowawayRitualComplete"] =
        [
            "talk character:lucian revald:stowaway:432.19:69.90:532.04",
            "collect item:gen - a remnant of sivakya",
            "collect item:gen - demented brain",
            "collect item:gen - nightmare crystal",
            "collect item:quest - loss stone",
            "turn_in character:lucian revald:stowaway:432.19:69.90:532.04",
        ],
        ["TempestStone"] =
        [
            "read item:gen - scribbles of a mad priest",
            "collect item:gen - tempest stone",
            "turn_in character:orion mycon",
            "turn_in character:vermic vineweaver",
        ],
        ["TempestStone2"] =
        [
            "collect item:ring - 0 - unsocketed ring",
            "turn_in character:parmalee gemlyn",
            "turn_in character:violetta smithfield",
            "turn_in character:violetta smithfield 1",
        ],
        ["TempestStone3"] =
        [
            "collect item:gen - elderstone shard",
            "collect item:ore - citrine sandsilver",
            "collect item:ring - 0 - unsocketed ring",
            "turn_in character:parmalee gemlyn",
            "turn_in character:violetta smithfield",
            "turn_in character:violetta smithfield 1",
        ],
        ["WheresWyland"] =
        [
            "talk character:revan gavault:stowaway:431.79:69.90:535.47:1",
            "collect item:gen - a torn note",
            "collect item:gen - marching orders",
            "read item:gen - a torn note",
            "read item:gen - marching orders",
        ],
        ["WillowBranch"] =
        [
            "talk character:orion mycon",
            "talk character:vermic vineweaver",
            "talk character:vermic vineweaver:1",
        ],
    };
}
