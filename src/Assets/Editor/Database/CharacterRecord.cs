#nullable enable

using SQLite;

[Table("Characters")]
public class CharacterRecord
{
    public const string TableName = "Characters";

    [PrimaryKey]
    public string StableKey { get; set; } = string.Empty; // Stable identifier: "character:object_name" or "character:object_name:scene:x:y:z"
    public string ObjectKey { get; set; } = string.Empty;
    public bool ComponentIsEnabled { get; set; }

    public string? Scene { get; set; }
    public float? X { get; set; }
    public float? Y { get; set; }
    public float? Z { get; set; }

    public string Guid { get; set; } = string.Empty; // Unity GUID (internal use only)

    // The path that Resources.Load takes for a prefab under a Resources folder,
    // such as "npcs/A Grizzly Bear". Null for scene objects and other prefabs.
    public string? ResourcesPath { get; set; }
    public string? ObjectName { get; set; } = string.Empty;
    public string NPCName { get; set; } = string.Empty;

    // The model the character shows: a SHA-256 over the meshes and materials of
    // the renderers that are on in its hierarchy. Equal keys show the same model.
    public string ModelKey { get; set; } = string.Empty;

    public string? MyWorldFactionStableKey { get; set; } = string.Empty;
    public string MyFaction { get; set; } = string.Empty;
    public float AggroRange { get; set; }
    public float AttackRange { get; set; }
    public string? AggressiveTowards { get; set; } = string.Empty;
    public string? Allies { get; set; } = string.Empty;

    public bool IsPrefab { get; set; }
    public bool IsFriendly { get; set; }
    public bool IsNPC { get; set; }
    public bool IsSimPlayer { get; set; }
    public bool IsVendor { get; set; }
    public bool IsMiningNode { get; set; }
    public bool HasStats { get; set; }
    public bool HasDialog { get; set; }
    public string? GreetingClasses { get; set; } // Classes that NPCDialogManager greets, comma-separated. Null greets every class.
    public string? GreetingRejection { get; set; } // What NPCDialogManager says instead to a class it does not greet
    public bool HasModifyFaction { get; set; }

    public bool IsEnabled { get; set; }
    public bool Invulnerable { get; set; }
    public bool CanNeverSeeInvis { get; set; }
    public bool DPSDummy { get; set; }
    public bool IsWyrm { get; set; }
    public bool NoRun { get; set; }
    public bool NeverAggro { get; set; }
    public bool NoDmgCap { get; set; }
    public bool CanPhantomStrike { get; set; }
    public bool NoSelfHeal { get; set; }
    public bool AggroRegardlessofLOS { get; set; }
    public bool IgnoreLOSForAggro { get; set; }
    public bool SimPlayersIgnoreUntilOrdered { get; set; }
    public float Enrage { get; set; }
    public string? ShoutOnDeath { get; set; } = string.Empty;

    [ForeignKey(typeof(QuestRecord), "StableKey")]
    public string? QuestCompleteOnDeath { get; set; } = string.Empty;

    [ForeignKey(typeof(QuestRecord), "StableKey")]
    public string? ShoutTriggerQuestStableKey { get; set; } = string.Empty;
    public string? ShoutTriggerKeyword { get; set; } = string.Empty;
    public bool DestroyOnDeath { get; set; }

    // Stats properties
    public int Level { get; set; }
    public float BaseXpMin { get; set; }
    public float BaseXpMax { get; set; }
    public float BossXpMultiplier { get; set; }
    public int BaseHP { get; set; }
    public int BaseAC { get; set; }
    public int BaseMana { get; set; }
    public int BaseStr { get; set; }
    public int BaseEnd { get; set; }
    public int BaseDex { get; set; }
    public int BaseAgi { get; set; }
    public int BaseInt { get; set; }
    public int BaseWis { get; set; }
    public int BaseCha { get; set; }
    public int BaseRes { get; set; }
    public int BaseMR { get; set; }
    public int BaseER { get; set; }
    public int BasePR { get; set; }
    public int BaseVR { get; set; }
    public float RunSpeed { get; set; }
    public float BaseLifeSteal { get; set; }
    public float BaseMHAtkDelay { get; set; }
    public float BaseOHAtkDelay { get; set; }
    public float BaseArmorPenPercentage { get; set; }
    public int BaseAttackRollModifier { get; set; }
    public bool CannotBeSnared { get; set; }

    // Asset name of Stats.CharacterClass, or null when unset. Stats.Start
    // then uses EffectDB.DefaultClass.
    public string? ClassResourceName { get; set; }

    // TestDummy.HandSetAC, or null without a TestDummy component. The clean
    // build computes every effective stat from these facts.
    public int? TestDummyHandSetAC { get; set; }

    // NPC properties
    // Spells and skills are stored in junction tables:
    // - CharacterAttackSkillRecord
    // - CharacterAttackSpellRecord, CharacterBuffSpellRecord, CharacterHealSpellRecord
    // - CharacterGroupHealSpellRecord, CharacterCCSpellRecord, CharacterTauntSpellRecord

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? PetSpellStableKey { get; set; }

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? SpawnWithStatusStableKey { get; set; }

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? GroupHotSpellStableKey { get; set; }

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? EmitVitaeSpellStableKey { get; set; }

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? HotSpellStableKey { get; set; }

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? AeTauntSpellStableKey { get; set; }

    [ForeignKey(typeof(SpellRecord), "StableKey")]
    public string? ProcOnHitStableKey { get; set; }
    public float ProcOnHitChance { get; set; }

    // NPC Combat Mechanics
    public bool HandSetResistances { get; set; }

    // The facts that decide the order in which Unity runs Start on the NPC,
    // Stats, and TestDummy components (design D16 of adopt-data-backed-wiki):
    // their names in component list order, in local file ID order for a
    // scene character, and whether a scene character is active at load.
    public string? StartComponentsListed { get; set; }
    public string? StartComponentsByFileId { get; set; }
    public bool? IsActiveAtLoad { get; set; }
    public int HardSetAC { get; set; }
    public int BaseAtkDmg { get; set; }
    public int OHAtkDmg { get; set; }
    public int MinAtkDmg { get; set; }
    public float DamageRangeMin { get; set; }
    public float DamageRangeMax { get; set; }
    public float DamageMult { get; set; }
    public float ArmorPenMult { get; set; }

    // Special Abilities
    public int PowerAttackBaseDmg { get; set; }
    public float PowerAttackFreq { get; set; }
    public float HealTolerance { get; set; }

    // AI Behavior
    public float LeashRange { get; set; }
    public bool AggroRegardlessOfLevel { get; set; }
    public bool Mobile { get; set; }
    public bool GroupEncounter { get; set; }

    // Loot/Corpse
    public bool TreasureChest { get; set; }
    public bool DoNotLeaveCorpse { get; set; }

    // Achievements
    public string SetAchievementOnDefeat { get; set; } = string.Empty;
    public string SetAchievementOnSpawn { get; set; } = string.Empty;

    // Flavor Text
    public string AggroMsg { get; set; } = string.Empty;
    public string AggroEmote { get; set; } = string.Empty;
    public string SpawnEmote { get; set; } = string.Empty;
    public string GuildName { get; set; } = string.Empty;

    // ModifyFaction properties
    public string ModifyFactions { get; set; } = string.Empty;

    // VendorInventory properties
    public string VendorDesc { get; set; } = string.Empty;
    public string? ItemsForSale { get; set; } = string.Empty;

    // QuestManager properties
    public bool QuestManagerSimUsable { get; set; }
}
