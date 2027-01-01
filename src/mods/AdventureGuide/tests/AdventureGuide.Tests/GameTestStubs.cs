// The parts of the game that the mod reads or patches. The methods do nothing,
// because TestGame plays what they do and runs the mod's patches around it.
using UnityEngine;

public sealed class Item
{
    public string name = "";
    public string ItemName = "";

    public enum SlotType
    {
        General,
        Equipment,
    }

    public SlotType RequiredSlot;
}

public sealed class ItemIcon
{
    public Item? MyItem;
    public int Quantity;

    public void UseConsumable() { }

    private void QuickBank() { }

    private void QuickTrade() { }

    private void QuickSmith() { }
}

public sealed class PlanningTableUI
{
    public ItemIcon L1 = new();
    public ItemIcon L2 = new();
    public ItemIcon L3 = new();
    public ItemIcon L4 = new();
    public ItemIcon R1 = new();
    public ItemIcon R2 = new();
    public ItemIcon R3 = new();
    public ItemIcon R4 = new();
    public ItemIcon PlanarFern = new();
    public ItemIcon PlanarBrax = new();
    public ItemIcon PlanarVith = new();
    public ItemIcon PlanarSol = new();
    public ItemIcon Rune1 = new();
    public ItemIcon Rune2 = new();
    public ItemIcon Rune3 = new();
    public ItemIcon Rune4 = new();
    public ItemIcon Rune5 = new();
    public ItemIcon Rune6 = new();
}

public sealed class Inventory
{
    public Item Empty = new();
    public ItemIcon[] StoredSlots = [];
    public ItemIcon[] EquipmentSlots = [];
    public ItemIcon? AuraSlot;
    public ItemIcon? CharmSlot;
    public ItemIcon[] CosmeticSlots = [];

    public void UpdatePlayerInventory() { }

    public void AddItemToInv(Item item) { }

    public void AddItemToInv(Item item, int quality) { }

    public void ForceItemToInv(Item item) { }

    public void ForceItemToInv(Item item, int quality) { }
}

public sealed class GlobalBank
{
    public void DumpInventory() { }
}

public sealed class AuctionHouseUI
{
    public void CommitItem() { }
}

public static class OutOfZoneProgression
{
    public static int MaxLevel = 35;
}

public static class GameData
{
    public static PlanningTableUI? PlanningUI;
    public static QuestDB? QuestDB;
    public static Inventory? PlayerInv;
    public static bool AccountClaimedReliquary;
    public static string? ReliqDest;
    public static Vector3 ReliqLanding;
    public static HashSet<string>? HasQuest;
    public static HashSet<string>? CompletedQuests;
    public static List<string>? Keyring;
    public static Component? PlayerControl;
    public static Transform? GameCamPos;
    public static GameManager? GM;
    public static CharacterSlot? CurrentCharacterSlot;
    public static Stats? PlayerStats;
    public static GameClock Time = new();

    public static void AssignQuest(string _questName) { }

    public static void FinishQuest(string _questName) { }
}

public sealed class GameManager : Component
{
    public float SpawnTimeMod = 1f;
}

public sealed class GameClock
{
    public int Hour = 12;
    public int min;
    public int hour => Hour;

    public int GetHour() => Hour;
}

public sealed class CharacterSlot
{
    public int index;
    public string CharName = "";
}

public sealed class Character : Component
{
    public bool Alive = true;

    private void DoDeath() { }
}

public sealed class NPC : Component
{
    public string NPCName = "";
    private SpawnPoint? MySpawnPoint;

    public void InitNewNPC(SpawnPoint point) => MySpawnPoint = point;

    private void Start() { }
}

public static class NPCTable
{
    public static List<NPC> LiveNPCs = [];
}

public sealed class Quest
{
    public string DBName = "";
    public string? QuestName;
    public string? QuestDesc;
}

public sealed class QuestDB
{
    public Quest?[]? QuestDatabase;
}

public sealed class SpawnPoint : Component
{
    public List<GameObject> CommonSpawns = [];
    public List<GameObject> RareSpawns = [];
    public string? ID;
    public NPC? SpawnedNPC;
    public bool MyNPCAlive;
    public float actualSpawnDelay = 1f;
    public bool canSpawn = true;
    public bool NightSpawn;
    public List<Quest> StopIfQuestComplete = [];
    public int SpawnIteration;
    public bool SpawnPointIgnoresPastData;

    private void SpawnNPC() { }

    public void ResetSpawnPoint() { }
}

public sealed class SpawnPointSaveData
{
    public string? Identifier;
    public float RespawnTimer;
}

public static class SpawnPointManager
{
    public static List<SpawnPointSaveData> AllSavePoints = [];
    public static List<SpawnPoint> SpawnPointsInScene = [];
}

public sealed class MiningNode : Component
{
    public MeshRenderer MyRender = new();
    private float Respawn;

    /// <summary>Mine the node, or let it grow back with zero.</summary>
    public void SetMined(float ticks)
    {
        Respawn = ticks;
        MyRender.enabled = Respawn <= 0f;
    }

    private void Start() { }
}

public sealed class ItemBag : Component;

public sealed class LootTable : Component
{
    public List<Item> ActualDrops = [];

    public void ReturnLoot() { }
}

public sealed class RotChest : Component;

public sealed class CorpseData
{
    public NPC? MyNPC;
}

public static class CorpseDataManager
{
    public static List<CorpseData> AllCorpseData = [];

    public static void SpawnAllCorpses() { }
}

public sealed class TreasureHunting : Component
{
    public string TreasureZone = "";
    public Vector3 TreasureLoc;
}

public sealed class Class
{
    public string ClassName = "";
}

public sealed class Stats
{
    public int Level = 1;
    public Class? CharacterClass;
}

public sealed class NPCFaction
{
    public string REFNAME = "";
    public float Value;
}

public static class GlobalFactionManager
{
    public static List<NPCFaction> AllFactions = [];
}
