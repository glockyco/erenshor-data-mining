#nullable enable

using System.Collections.Generic;
using System.Linq;
using SQLite;
using UnityEditor;
using UnityEngine;

public class CharacterListener : IAssetScanListener<Character>
{
    private readonly SQLiteConnection _db;
    private readonly CharacterStableKeyResolver _characterKeyResolver;
    private readonly ObjectHierarchyCollector _hierarchy;
    private readonly List<CharacterRecord> _characterRecords = new();
    private readonly List<CharacterDialogRecord> _characterDialogRecords = new();
    private readonly List<CharacterAttackSkillRecord> _characterAttackSkillRecords = new();
    private readonly List<CharacterAttackSpellRecord> _characterAttackSpellRecords = new();
    private readonly List<CharacterBuffSpellRecord> _characterBuffSpellRecords = new();
    private readonly List<CharacterHealSpellRecord> _characterHealSpellRecords = new();
    private readonly List<CharacterGroupHealSpellRecord> _characterGroupHealSpellRecords = new();
    private readonly List<CharacterCCSpellRecord> _characterCCSpellRecords = new();
    private readonly List<CharacterTauntSpellRecord> _characterTauntSpellRecords = new();
    private readonly List<CharacterVendorItemRecord> _characterVendorItemRecords = new();
    private readonly List<CharacterAggressiveFactionRecord> _characterAggressiveFactionRecords =
        new();
    private readonly List<CharacterAlliedFactionRecord> _characterAlliedFactionRecords = new();
    private readonly List<CharacterFactionModifierRecord> _characterFactionModifierRecords = new();
    private readonly List<CharacterDeathShoutRecord> _characterDeathShoutRecords = new();
    private readonly List<CharacterVendorQuestUnlockRecord> _characterVendorQuestUnlockRecords =
        new();
    private readonly List<CharacterQuestManagerRecord> _characterQuestManagerRecords = new();
    private readonly List<QuestCharacterRoleRecord> _questCharacterRoleRecords = new();
    private readonly HashSet<(string, string, string)> _seenQuestCharacterRoles = new(); // (QuestStableKey, CharacterStableKey, Role)
    private readonly List<CharacterAEEventRecord> _characterAEEventRecords = new();

    public CharacterListener(
        SQLiteConnection db,
        CharacterStableKeyResolver characterKeyResolver,
        ObjectHierarchyCollector hierarchy
    )
    {
        _db = db;
        _characterKeyResolver = characterKeyResolver;
        _hierarchy = hierarchy;
    }

    public void OnScanFinished()
    {
        _db.CreateTable<CharacterRecord>();
        _db.CreateTable<CharacterDialogRecord>();

        _db.RunInTransaction(() =>
        {
            _db.DeleteAll<CharacterRecord>();
            _db.DeleteAll<CharacterDialogRecord>();

            _db.InsertAll(_characterRecords);
            _db.InsertAll(_characterDialogRecords);
        });

        _characterRecords.Clear();
        _characterDialogRecords.Clear();

        // All junction records have been created during ProcessCharacter() while Unity assets were available

        _db.CreateTable<CharacterAttackSkillRecord>();
        _db.CreateTable<CharacterAttackSpellRecord>();
        _db.CreateTable<CharacterBuffSpellRecord>();
        _db.CreateTable<CharacterHealSpellRecord>();
        _db.CreateTable<CharacterGroupHealSpellRecord>();
        _db.CreateTable<CharacterCCSpellRecord>();
        _db.CreateTable<CharacterTauntSpellRecord>();
        _db.CreateTable<CharacterVendorItemRecord>();
        _db.CreateTable<CharacterAggressiveFactionRecord>();
        _db.CreateTable<CharacterAlliedFactionRecord>();
        _db.CreateTable<CharacterFactionModifierRecord>();
        _db.CreateTable<CharacterDeathShoutRecord>();
        _db.CreateTable<CharacterVendorQuestUnlockRecord>();
        _db.CreateTable<CharacterQuestManagerRecord>();
        _db.CreateTable<QuestCharacterRoleRecord>();
        _db.CreateTable<CharacterAEEventRecord>();

        _db.RunInTransaction(() =>
        {
            _db.DeleteAll<CharacterAttackSkillRecord>();
            _db.DeleteAll<CharacterAttackSpellRecord>();
            _db.DeleteAll<CharacterBuffSpellRecord>();
            _db.DeleteAll<CharacterHealSpellRecord>();
            _db.DeleteAll<CharacterGroupHealSpellRecord>();
            _db.DeleteAll<CharacterCCSpellRecord>();
            _db.DeleteAll<CharacterTauntSpellRecord>();
            _db.DeleteAll<CharacterVendorItemRecord>();
            _db.DeleteAll<CharacterAggressiveFactionRecord>();
            _db.DeleteAll<CharacterAlliedFactionRecord>();
            _db.DeleteAll<CharacterFactionModifierRecord>();
            _db.DeleteAll<CharacterDeathShoutRecord>();
            _db.DeleteAll<CharacterVendorQuestUnlockRecord>();
            _db.DeleteAll<CharacterQuestManagerRecord>();
            _db.DeleteAll<QuestCharacterRoleRecord>();
            _db.DeleteAll<CharacterAEEventRecord>();

            _db.InsertAll(_characterAttackSkillRecords);
            _db.InsertAll(_characterAttackSpellRecords);
            _db.InsertAll(_characterBuffSpellRecords);
            _db.InsertAll(_characterHealSpellRecords);
            _db.InsertAll(_characterGroupHealSpellRecords);
            _db.InsertAll(_characterCCSpellRecords);
            _db.InsertAll(_characterTauntSpellRecords);
            _db.InsertAll(_characterVendorItemRecords);
            _db.InsertAll(_characterAggressiveFactionRecords);
            _db.InsertAll(_characterAlliedFactionRecords);
            _db.InsertAll(_characterFactionModifierRecords);
            _db.InsertAll(_characterDeathShoutRecords);
            _db.InsertAll(_characterVendorQuestUnlockRecords);
            _db.InsertAll(_characterQuestManagerRecords);
            _db.InsertAll(_questCharacterRoleRecords);
            _db.InsertAll(_characterAEEventRecords);
        });

        _characterAttackSkillRecords.Clear();
        _characterAttackSpellRecords.Clear();
        _characterBuffSpellRecords.Clear();
        _characterHealSpellRecords.Clear();
        _characterGroupHealSpellRecords.Clear();
        _characterCCSpellRecords.Clear();
        _characterTauntSpellRecords.Clear();
        _characterVendorItemRecords.Clear();
        _characterAggressiveFactionRecords.Clear();
        _characterAlliedFactionRecords.Clear();
        _characterFactionModifierRecords.Clear();
        _characterDeathShoutRecords.Clear();
        _characterVendorQuestUnlockRecords.Clear();
        _characterQuestManagerRecords.Clear();
        _questCharacterRoleRecords.Clear();
        _seenQuestCharacterRoles.Clear();
        _characterAEEventRecords.Clear();

        // Populate QuestCompletionSources from all exported tables
        // This must run after all other listeners have created their tables
        PopulateQuestCompletionSources();

        // Populate QuestAcquisitionSources from all exported tables
        // This must run after all other listeners have created their tables
        PopulateQuestAcquisitionSources();
    }

    private void PopulateQuestCompletionSources()
    {
        _db.CreateTable<QuestCompletionSourceRecord>();
        _db.DeleteAll<QuestCompletionSourceRecord>();

        // 1. Item turnin - from QuestCharacterRoles where role = 'item_turnin'
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT QuestStableKey, 'item_turnin', 'character', CharacterStableKey
            FROM QuestCharacterRoles
            WHERE Role = 'item_turnin'
        "
        );

        // 2. Talk - from CharacterDialogs where CompleteQuestStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT CompleteQuestStableKey, 'talk', 'character', CharacterStableKey
            FROM CharacterDialogs
            WHERE CompleteQuestStableKey IS NOT NULL AND CompleteQuestStableKey != ''
        "
        );

        // 3. Zone entry - from Zones where CompleteQuestOnEnterStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT CompleteQuestOnEnterStableKey, 'zone', 'zone', StableKey
            FROM Zones
            WHERE CompleteQuestOnEnterStableKey IS NOT NULL AND CompleteQuestOnEnterStableKey != ''
        "
        );

        // 3b. Zone entry - from Zones where CompleteSecondQuestOnEnterStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT CompleteSecondQuestOnEnterStableKey, 'zone', 'zone', StableKey
            FROM Zones
            WHERE CompleteSecondQuestOnEnterStableKey IS NOT NULL AND CompleteSecondQuestOnEnterStableKey != ''
        "
        );

        // 4. Item read - from Items where CompleteOnReadStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT CompleteOnReadStableKey, 'read', 'item', StableKey
            FROM Items
            WHERE CompleteOnReadStableKey IS NOT NULL AND CompleteOnReadStableKey != ''
        "
        );

        // 5. Shout - from Characters where ShoutTriggerQuestStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT ShoutTriggerQuestStableKey, 'shout', 'character', StableKey
            FROM Characters
            WHERE ShoutTriggerQuestStableKey IS NOT NULL AND ShoutTriggerQuestStableKey != ''
        "
        );

        // 6. Death - from Characters where QuestCompleteOnDeath is set
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT QuestCompleteOnDeath, 'death', 'character', StableKey
            FROM Characters
            WHERE QuestCompleteOnDeath IS NOT NULL AND QuestCompleteOnDeath != ''
        "
        );

        // Scripted completions are derived by the clean build from the exported
        // controllers and the code facts that name their quests.

        // 7. Chain completions - quests only completed via QuestCompleteOtherQuests
        // Only insert if the quest has no other completion method
        _db.Execute(
            @"
            INSERT INTO QuestCompletionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT qcoq.CompletedQuestStableKey, 'chain', 'quest', qv.QuestStableKey
            FROM QuestCompleteOtherQuests qcoq
            JOIN QuestVariants qv ON qv.ResourceName = qcoq.QuestVariantResourceName
            WHERE qcoq.CompletedQuestStableKey NOT IN (
                SELECT QuestStableKey FROM QuestCompletionSources
            )
        "
        );
    }

    private void PopulateQuestAcquisitionSources()
    {
        _db.CreateTable<QuestAcquisitionSourceRecord>();
        _db.DeleteAll<QuestAcquisitionSourceRecord>();

        // 1. Dialog - from CharacterDialogs where AssignQuestStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestAcquisitionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT AssignQuestStableKey, 'dialog', 'character', CharacterStableKey
            FROM CharacterDialogs
            WHERE AssignQuestStableKey IS NOT NULL AND AssignQuestStableKey != ''
        "
        );

        // 2. Item read - from Items where AssignQuestOnReadStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestAcquisitionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT AssignQuestOnReadStableKey, 'item_read', 'item', StableKey
            FROM Items
            WHERE AssignQuestOnReadStableKey IS NOT NULL AND AssignQuestOnReadStableKey != ''
        "
        );

        // 3. Zone entry - from Zones where AssignQuestOnEnterStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestAcquisitionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT AssignQuestOnEnterStableKey, 'zone_entry', 'zone', StableKey
            FROM Zones
            WHERE AssignQuestOnEnterStableKey IS NOT NULL AND AssignQuestOnEnterStableKey != ''
        "
        );

        // 4. Quest chain - from QuestVariants where AssignNewQuestOnCompleteStableKey is set
        _db.Execute(
            @"
            INSERT INTO QuestAcquisitionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT AssignNewQuestOnCompleteStableKey, 'quest_chain', 'quest', QuestStableKey
            FROM QuestVariants
            WHERE AssignNewQuestOnCompleteStableKey IS NOT NULL AND AssignNewQuestOnCompleteStableKey != ''
        "
        );

        // 5. Partial turn-in - quests that assign themselves on partial item delivery
        // These quests have AssignThisQuestOnPartialComplete = 1 and are linked to NPCs via QuestManager
        _db.Execute(
            @"
            INSERT INTO QuestAcquisitionSources (QuestStableKey, Method, SourceType, SourceStableKey)
            SELECT DISTINCT qv.QuestStableKey, 'partial_turnin', 'character', cqm.CharacterStableKey
            FROM QuestVariants qv
            JOIN CharacterQuestManagerQuests cqm ON cqm.QuestStableKey = qv.QuestStableKey
            WHERE qv.AssignThisQuestOnPartialComplete = 1
        "
        );

        // 6. Scripted acquisitions - hardcoded list with notes
        // These are quests assigned by direct GameData.AssignQuest() calls in event scripts
        InsertScriptedAcquisition(
            "quest:shiver-watchman",
            "ShiverEvent.cs - assigned when event begins"
        );
        InsertScriptedAcquisition(
            "quest:shiver-hider",
            "ShiverEvent.cs - assigned during darkness phase"
        );
        InsertScriptedAcquisition(
            "quest:shiver-torch",
            "ShiverEvent.cs - assigned after meeting keepers"
        );
    }

    private void InsertScriptedAcquisition(string questStableKey, string note)
    {
        _db.Insert(
            new QuestAcquisitionSourceRecord
            {
                QuestStableKey = questStableKey,
                Method = "scripted",
                SourceType = "scripted",
                SourceStableKey = null,
                Note = note,
            }
        );
    }

    public void OnAssetFound(Character asset)
    {
        if (asset.GetComponent<MiningNode>() != null)
        {
            return;
        }

        var stableKey = _characterKeyResolver.GetStableKey(asset);

        var characterRecord = CreateCharacterRecord(asset, stableKey);
        _characterRecords.Add(characterRecord);

        var dialogs = asset
            .GetComponents<NPCDialog>()
            .Where(d => !string.IsNullOrWhiteSpace(d.Dialog))
            .ToList();
        if (dialogs.Count > 0)
        {
            var i = 0;
            var dialogRecords = new List<CharacterDialogRecord>();
            foreach (var dialog in dialogs)
            {
                dialogRecords.Add(CreateDialogRecord(characterRecord.StableKey, i, dialog));
                i++;

                // Extract quest roles from dialogs
                if (
                    dialog.QuestToAssign != null
                    && !string.IsNullOrEmpty(dialog.QuestToAssign.DBName)
                )
                {
                    var questStableKey = StableKeyGenerator.ForQuest(dialog.QuestToAssign);
                    var key = (questStableKey, characterRecord.StableKey, "giver");
                    if (_seenQuestCharacterRoles.Add(key))
                    {
                        _questCharacterRoleRecords.Add(
                            new QuestCharacterRoleRecord
                            {
                                QuestStableKey = questStableKey,
                                CharacterStableKey = characterRecord.StableKey,
                                Role = "giver",
                            }
                        );
                    }
                }
                if (
                    dialog.QuestToComplete != null
                    && !string.IsNullOrEmpty(dialog.QuestToComplete.DBName)
                )
                {
                    var questStableKey = StableKeyGenerator.ForQuest(dialog.QuestToComplete);
                    var key = (questStableKey, characterRecord.StableKey, "completer");
                    if (_seenQuestCharacterRoles.Add(key))
                    {
                        _questCharacterRoleRecords.Add(
                            new QuestCharacterRoleRecord
                            {
                                QuestStableKey = questStableKey,
                                CharacterStableKey = characterRecord.StableKey,
                                Role = "completer",
                            }
                        );
                    }
                }
            }
            _characterDialogRecords.AddRange(dialogRecords);
        }

        var npc = asset.GetComponent<NPC>();
        if (npc != null)
        {
            // Create ability junction records NOW (while Unity assets are loaded)
            _characterAttackSkillRecords.AddRange(
                CreateCharacterAttackSkillRecords(
                    characterRecord.StableKey,
                    npc.MyAttackSkills ?? new List<Skill>()
                )
            );
            _characterAttackSpellRecords.AddRange(
                CreateCharacterAttackSpellRecords(
                    characterRecord.StableKey,
                    npc.MyAttackSpells ?? new List<Spell>()
                )
            );
            _characterBuffSpellRecords.AddRange(
                CreateCharacterBuffSpellRecords(
                    characterRecord.StableKey,
                    npc.MyBuffSpells ?? new List<Spell>()
                )
            );
            _characterHealSpellRecords.AddRange(
                CreateCharacterHealSpellRecords(
                    characterRecord.StableKey,
                    npc.MyHealSpells ?? new List<Spell>()
                )
            );
            _characterGroupHealSpellRecords.AddRange(
                CreateCharacterGroupHealSpellRecords(
                    characterRecord.StableKey,
                    npc.GroupHeals ?? new List<Spell>()
                )
            );
            _characterCCSpellRecords.AddRange(
                CreateCharacterCCSpellRecords(
                    characterRecord.StableKey,
                    npc.MyCCSpells ?? new List<Spell>()
                )
            );
            _characterTauntSpellRecords.AddRange(
                CreateCharacterTauntSpellRecords(
                    characterRecord.StableKey,
                    npc.MyTauntSpell ?? new List<Spell>()
                )
            );
        }

        var vendorInventory = asset.GetComponent<VendorInventory>();
        if (vendorInventory != null)
        {
            _characterVendorItemRecords.AddRange(
                CreateCharacterVendorItemRecords(characterRecord.StableKey, vendorInventory)
            );
            _characterVendorQuestUnlockRecords.AddRange(
                CreateCharacterVendorQuestUnlockRecords(characterRecord.StableKey, vendorInventory)
            );
        }

        // Faction and Death Shout junction tables
        _characterAggressiveFactionRecords.AddRange(
            CreateCharacterAggressiveFactionRecords(characterRecord.StableKey, asset)
        );
        _characterAlliedFactionRecords.AddRange(
            CreateCharacterAlliedFactionRecords(characterRecord.StableKey, asset)
        );

        var modifyFactions = asset.GetComponents<ModifyFaction>();
        foreach (var modifyFaction in modifyFactions)
        {
            _characterFactionModifierRecords.AddRange(
                CreateCharacterFactionModifierRecords(characterRecord.StableKey, modifyFaction)
            );
        }

        _characterDeathShoutRecords.AddRange(
            CreateCharacterDeathShoutRecords(characterRecord.StableKey, asset)
        );

        var questManager = asset.GetComponent<QuestManager>();
        if (questManager != null)
        {
            _characterQuestManagerRecords.AddRange(
                CreateCharacterQuestManagerRecords(characterRecord.StableKey, questManager)
            );
            _questCharacterRoleRecords.AddRange(
                CreateQuestCharacterRoleRecords(characterRecord.StableKey, questManager)
            );
        }

        // AEEvent / AEEvent2 components — area-effect mechanics attached to the character.
        _characterAEEventRecords.AddRange(CreateAEEventRecords(characterRecord.StableKey, asset));
    }

    private static string StartComponentName(Component component) =>
        component switch
        {
            NPC => "NPC",
            Stats => "Stats",
            Character => "Character",
            _ => "TestDummy",
        };

    /// <summary>
    /// A key of the model that a character shows: a SHA-256 over the mesh and the
    /// materials of every mesh and skinned mesh renderer in its hierarchy that is
    /// on, where every object from the renderer up to the character is active.
    /// Particle effects such as the target ring and switched-off helpers such as
    /// the aggro sphere do not count. Each asset is named by its GUID and local
    /// file ID, so two characters with equal keys show the same model.
    /// </summary>
    private static string ModelKey(Character character)
    {
        var parts = new List<string>();
        foreach (var renderer in character.GetComponentsInChildren<Renderer>(true))
        {
            if (!renderer.enabled || !ActiveUpTo(renderer.transform, character.transform))
            {
                continue;
            }
            Mesh? mesh;
            if (renderer is SkinnedMeshRenderer skinned)
            {
                mesh = skinned.sharedMesh;
            }
            else if (renderer is MeshRenderer)
            {
                var filter = renderer.GetComponent<MeshFilter>();
                mesh = filter != null ? filter.sharedMesh : null;
            }
            else
            {
                continue;
            }
            var materials = string.Join(",", renderer.sharedMaterials.Select(AssetId));
            parts.Add($"{AssetId(mesh)}|{materials}");
        }
        parts.Sort(System.StringComparer.Ordinal);
        using var sha = System.Security.Cryptography.SHA256.Create();
        var digest = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(string.Join("\n", parts)));
        return string.Concat(digest.Select(b => b.ToString("x2")));
    }

    private static bool ActiveUpTo(Transform transform, Transform root)
    {
        for (var current = transform; current != root; current = current.parent)
        {
            if (!current.gameObject.activeSelf)
            {
                return false;
            }
        }
        return true;
    }

    private static string AssetId(Object? asset)
    {
        if (asset == null)
        {
            return "none";
        }
        return AssetDatabase.TryGetGUIDAndLocalFileIdentifier(
            asset,
            out var assetGuid,
            out long localId
        )
            ? $"{assetGuid}:{localId}"
            : $"unsaved:{asset.name}";
    }

    /// <summary>
    /// The path that Resources.Load takes for an asset: the part after the last
    /// Resources folder, ending in the prefab's own name. Null outside Resources.
    /// </summary>
    private static string? ResourcesPath(string assetPath)
    {
        const string folder = "/Resources/";
        var start = assetPath.LastIndexOf(folder, System.StringComparison.Ordinal);
        if (start < 0)
        {
            return null;
        }
        var path = assetPath.Substring(start + folder.Length);
        var directory = path.Substring(0, path.LastIndexOf('/') + 1);
        var name =
            SerializedRootName(assetPath) ?? System.IO.Path.GetFileNameWithoutExtension(path);
        return directory + name;
    }

    /// <summary>
    /// The name of a prefab's root object as its file stores it. The game loads
    /// a prefab by this name. AssetRipper names the file after it with some
    /// characters replaced or trimmed, such as the comma of "Astral, Guardian of
    /// Stars", and the editor renames the root after the file, so only the file
    /// text keeps the name. Null when the file holds no root.
    /// </summary>
    private static string? SerializedRootName(string assetPath)
    {
        var names = new Dictionary<string, string>();
        string? rootObject = null;
        string? blockClass = null;
        string? blockId = null;
        string? blockObject = null;
        foreach (var rawLine in System.IO.File.ReadLines(assetPath))
        {
            // A block starts with "--- !u!<class id> &<file id>": 1 is a GameObject,
            // 4 a Transform, 224 a RectTransform.
            if (rawLine.StartsWith("--- !u!", System.StringComparison.Ordinal))
            {
                var header = rawLine.Substring("--- !u!".Length).Split(' ');
                blockClass = header[0];
                blockId = header.Length > 1 ? header[1].TrimStart('&') : null;
                blockObject = null;
                continue;
            }
            var line = rawLine.Trim();
            if (
                blockClass == "1"
                && blockId != null
                && line.StartsWith("m_Name: ", System.StringComparison.Ordinal)
            )
            {
                names[blockId] = YamlScalar(line.Substring("m_Name: ".Length));
            }
            else if (blockClass is "4" or "224")
            {
                if (line.StartsWith("m_GameObject: {fileID: ", System.StringComparison.Ordinal))
                {
                    blockObject = line.Substring("m_GameObject: {fileID: ".Length).TrimEnd('}');
                }
                else if (line == "m_Father: {fileID: 0}")
                {
                    rootObject = blockObject;
                }
            }
        }
        return rootObject != null && names.TryGetValue(rootObject, out var name) ? name : null;
    }

    /// <summary>A YAML scalar without its quotes, as Unity writes names that need them.</summary>
    private static string YamlScalar(string value)
    {
        if (value.Length >= 2 && value[0] == '\'' && value[value.Length - 1] == '\'')
        {
            return value.Substring(1, value.Length - 2).Replace("''", "'");
        }
        if (value.Length >= 2 && value[0] == '"' && value[value.Length - 1] == '"')
        {
            return value.Substring(1, value.Length - 2).Replace("\\\"", "\"").Replace("\\\\", "\\");
        }
        return value;
    }

    private CharacterRecord CreateCharacterRecord(Character character, string stableKey)
    {
        var npc = character.GetComponent<NPC>();
        var vendorInventory = character.GetComponent<VendorInventory>();
        var simPlayer = character.GetComponent<SimPlayer>();
        var stats = character.GetComponent<Stats>();
        var questManager = character.GetComponent<QuestManager>();
        var hasDialog = character
            .GetComponents<NPCDialog>()
            .Any(d => !string.IsNullOrWhiteSpace(d.Dialog));
        var modifyFactions = character.GetComponents<ModifyFaction>();
        // GenericHail greets only these classes. Keywords answer every class.
        var greetingClasses = character
            .GetComponent<NPCDialogManager>()
            ?.SpecificClass?.Where(c => c != null)
            .Select(c => c.ClassName)
            .ToList();
        var greetsOnlySome = greetingClasses != null && greetingClasses.Count > 0;

        string guid;
        string? resourcesPath = null;
        var prefabType = PrefabUtility.GetPrefabAssetType(character.gameObject);
        if (prefabType != PrefabAssetType.NotAPrefab)
        {
            var prefabPath = AssetDatabase.GetAssetPath(character.gameObject);
            guid = AssetDatabase.AssetPathToGUID(prefabPath);
            resourcesPath = ResourcesPath(prefabPath);
        }
        else
        {
            // The local file ID of the object in its scene file stays the same
            // between Unity sessions, unlike GetInstanceID.
            var sceneName = character.gameObject.scene.name;
            var fileId = GlobalObjectId.GetGlobalObjectIdSlow(character.gameObject).targetObjectId;
            guid = $"scene:{sceneName}:{fileId}";
        }

        var record = new CharacterRecord
        {
            StableKey = stableKey,
            ObjectKey = _hierarchy.Capture(character.gameObject),
            ComponentIsEnabled = character.enabled,
            Scene = character.gameObject.scene.name,
            X =
                character.gameObject.scene.name != null
                    ? character.transform.position.x
                    : (float?)null,
            Y =
                character.gameObject.scene.name != null
                    ? character.transform.position.y
                    : (float?)null,
            Z =
                character.gameObject.scene.name != null
                    ? character.transform.position.z
                    : (float?)null,
            Guid = guid,
            ResourcesPath = resourcesPath,
            ObjectName = character.gameObject != null ? character.gameObject.name : null,
            ModelKey = ModelKey(character),
            MyWorldFactionStableKey =
                character.MyWorldFaction != null
                    ? StableKeyGenerator.ForFaction(character.MyWorldFaction)
                    : null,
            MyFaction = character.MyFaction.ToString(),
            AggroRange = character.AggroRange,
            AttackRange = character.AttackRange,
            AggressiveTowards =
                character.AggressiveTowards != null
                    ? string.Join(", ", character.AggressiveTowards)
                    : null,
            Allies = character.Allies != null ? string.Join(", ", character.Allies) : null,
            IsPrefab = prefabType != PrefabAssetType.NotAPrefab,
            // A good-faction character that attacks the player on sight is
            // hostile: NPC.SpawnMapArrow marks it red like any enemy.
            IsFriendly =
                new List<string>
                {
                    "DEBUG",
                    "GoodGuard",
                    "GoodHuman",
                    "OtherGood",
                    "PC",
                    "Player",
                    "Villager",
                }.Contains(character.MyFaction.ToString())
                && (
                    character.AggressiveTowards == null
                    || (
                        !character.AggressiveTowards.Contains(Character.Faction.Player)
                        && !character.AggressiveTowards.Contains(Character.Faction.PC)
                    )
                ),
            IsNPC = npc != null,
            IsSimPlayer = simPlayer != null,
            IsVendor = vendorInventory != null,
            HasStats = stats != null,
            HasDialog = hasDialog,
            GreetingClasses = greetsOnlySome ? string.Join(", ", greetingClasses!) : null,
            GreetingRejection = greetsOnlySome
                ? character.GetComponent<NPCDialogManager>().Rejection?.Trim()
                : null,
            HasModifyFaction = modifyFactions.Length > 0,
            IsEnabled = character.isActiveAndEnabled,
            Invulnerable = character.Invulnerable,
            CanNeverSeeInvis = character.CanNeverSeeInvis,
            DPSDummy = character.DPSDummy,
            IsWyrm = character.IsWyrm,
            NoRun = character.NoRun,
            ShoutOnDeath =
                character.ShoutOnDeath != null ? string.Join(", ", character.ShoutOnDeath) : null,
            QuestCompleteOnDeath =
                character.QuestCompleteOnDeath != null
                    ? StableKeyGenerator.ForQuest(character.QuestCompleteOnDeath)
                    : null,
            DestroyOnDeath = character.DestroyOnDeath,
        };
        var startComponents = character
            .GetComponents<Component>()
            .Where(component =>
                component is Character
                || component is NPC
                || component is Stats
                || component is TestDummy
            )
            .ToList();
        record.StartComponentsListed = string.Join(",", startComponents.Select(StartComponentName));
        if (prefabType == PrefabAssetType.NotAPrefab)
        {
            record.StartComponentsByFileId = string.Join(
                ",",
                startComponents
                    .OrderBy(component =>
                        GlobalObjectId.GetGlobalObjectIdSlow(component).targetObjectId
                    )
                    .Select(StartComponentName)
            );
            record.IsActiveAtLoad = character.gameObject.activeInHierarchy;
        }

        if (npc != null)
        {
            record.NPCName = npc.NPCName;
            record.NeverAggro = npc.NeverAggro;
            record.NoDmgCap = npc.NoDmgCap;
            record.CanPhantomStrike = npc.CanPhantomStrike;
            record.NoSelfHeal = npc.NoSelfHeal;
            record.AggroRegardlessofLOS = npc.AggroRegardlessofLOS;
            record.IgnoreLOSForAggro = npc.IgnoreLOSForAggro;
            record.SimPlayersIgnoreUntilOrdered = npc.SimPlayersIgnoreUntilOrdered;
            record.Enrage = npc.Enrage;
            // Spells and skills are stored in junction tables, not in denormalized fields
            record.PetSpellStableKey =
                npc.MyPetSpell != null ? StableKeyGenerator.ForSpell(npc.MyPetSpell) : null;
            record.SpawnWithStatusStableKey =
                npc.SpawnWithStatus != null
                    ? StableKeyGenerator.ForSpell(npc.SpawnWithStatus)
                    : null;
            record.GroupHotSpellStableKey =
                npc.GroupHOTSpell != null ? StableKeyGenerator.ForSpell(npc.GroupHOTSpell) : null;
            record.EmitVitaeSpellStableKey =
                npc.MyEmitVitaeSpell != null
                    ? StableKeyGenerator.ForSpell(npc.MyEmitVitaeSpell)
                    : null;
            record.HotSpellStableKey =
                npc.MyHOTSpell != null ? StableKeyGenerator.ForSpell(npc.MyHOTSpell) : null;
            record.AeTauntSpellStableKey =
                npc.AETaunt != null ? StableKeyGenerator.ForSpell(npc.AETaunt) : null;
            record.ProcOnHitStableKey =
                npc.NPCProcOnHit != null ? StableKeyGenerator.ForSpell(npc.NPCProcOnHit) : null;
            record.ProcOnHitChance = npc.NPCProcOnHitChance;

            // NPC Combat Mechanics
            record.HandSetResistances = npc.HandSetResistances;
            record.HardSetAC = npc.HardSetAC;
            record.BaseAtkDmg = npc.BaseAtkDmg;
            record.OHAtkDmg = npc.OHAtkDmg;
            record.MinAtkDmg = npc.MinAtkDmg;
            record.DamageRangeMin = npc.DamageRange.x;
            record.DamageRangeMax = npc.DamageRange.y;
            record.DamageMult = npc.DamageMult;
            record.ArmorPenMult = npc.ArmorPenMult;

            // Special Abilities
            record.PowerAttackBaseDmg = npc.PowerAttackBaseDmg;
            record.PowerAttackFreq = npc.PowerAttackFreq;
            record.HealTolerance = npc.HealTolerance;

            // AI Behavior
            record.LeashRange = npc.LeashRange;
            record.AggroRegardlessOfLevel = npc.AggroRegardlessOfLevel;
            record.Mobile = npc.Mobile;
            record.GroupEncounter = npc.GroupEncounter;

            // Loot/Corpse
            record.TreasureChest = npc.TreasureChest;
            record.DoNotLeaveCorpse = npc.DoNotLeaveCorpse;

            // Achievements
            record.SetAchievementOnDefeat = npc.SetAchievementOnDefeat ?? string.Empty;
            record.SetAchievementOnSpawn = npc.SetAchievementOnSpawn ?? string.Empty;

            // Flavor Text
            record.AggroMsg = npc.AggroMsg ?? string.Empty;
            record.AggroEmote = npc.AggroEmote ?? string.Empty;
            record.SpawnEmote = npc.SpawnEmote ?? string.Empty;
            record.GuildName = npc.GuildName ?? string.Empty;
        }

        if (stats != null)
        {
            record.Level = stats.Level;
            record.BaseHP = stats.BaseHP;
            record.BaseAC = stats.BaseAC;
            record.BaseMana = stats.BaseMana;
            record.BaseStr = stats.BaseStr;
            record.BaseEnd = stats.BaseEnd;
            record.BaseDex = stats.BaseDex;
            record.BaseAgi = stats.BaseAgi;
            record.BaseInt = stats.BaseInt;
            record.BaseWis = stats.BaseWis;
            record.BaseCha = stats.BaseCha;
            record.BaseRes = stats.BaseRes;
            record.BaseMR = stats.BaseMR;
            record.BaseER = stats.BaseER;
            record.BasePR = stats.BasePR;
            record.BaseVR = stats.BaseVR;
            record.RunSpeed = stats.RunSpeed;
            record.BaseLifeSteal = stats.BaseLifesteal;
            record.BaseMHAtkDelay = stats.BaseMHAtkDelay;
            record.BaseOHAtkDelay = stats.BaseOHAtkDelay;
            record.BaseArmorPenPercentage = stats.BaseArmorPenPercentage;
            record.BaseAttackRollModifier = stats.BaseAttackRollModifier;
            record.CannotBeSnared = stats.CannotBeSnared;
            record.ClassResourceName =
                stats.CharacterClass != null ? stats.CharacterClass.name : null;
            // code-fact: character.base_xp_per_level
            record.BaseXpMin = stats.Level * 6;
            record.BaseXpMax = record.BaseXpMin + stats.Level * 5;
            record.BossXpMultiplier = character.BossXp;

            var testDummy = character.GetComponent<TestDummy>();
            record.TestDummyHandSetAC = testDummy != null ? (int?)testDummy.HandSetAC : null;
        }

        var factionStrings = new List<string>();
        foreach (ModifyFaction modifyFaction in modifyFactions)
        {
            if (modifyFaction != null && modifyFaction.Factions != null)
            {
                factionStrings.AddRange(
                    modifyFaction.Factions.Select(f =>
                        $"{f.FactionName} ({modifyFaction.Modifier})"
                    )
                );
            }
        }
        record.ModifyFactions = string.Join(", ", factionStrings);

        if (vendorInventory != null)
        {
            record.VendorDesc = vendorInventory.VendorDesc;
            record.ItemsForSale =
                vendorInventory.ItemsForSale != null
                    ? string.Join(", ", vendorInventory.ItemsForSale.Select(i => i.ItemName))
                    : null;
        }

        if (questManager != null)
        {
            record.QuestManagerSimUsable = questManager.SimUsable;
        }

        var npcShoutListener = character.GetComponent<NPCShoutListener>();
        if (npcShoutListener?.TriggerQuest != null)
        {
            record.ShoutTriggerQuestStableKey = StableKeyGenerator.ForQuest(
                npcShoutListener.TriggerQuest
            );
            record.ShoutTriggerKeyword = npcShoutListener.KeyWord;
        }

        return record;
    }

    private CharacterDialogRecord CreateDialogRecord(
        string characterStableKey,
        int dialogIndex,
        NPCDialog dialog
    )
    {
        var keywords =
            dialog.KeywordToActivate == null || dialog.KeywordToActivate.Count == 0
                ? null
                : string.Join(", ", dialog.KeywordToActivate);
        var repeatingQuestDialog =
            dialog.RepeatingQuestDialog == "" ? null : dialog.RepeatingQuestDialog.Trim();

        return new CharacterDialogRecord
        {
            CharacterStableKey = characterStableKey,
            DialogIndex = dialogIndex,
            DialogText = dialog.Dialog.Trim(),
            Keywords = keywords,
            GiveItemStableKey =
                dialog.GiveItem != null ? StableKeyGenerator.ForItem(dialog.GiveItem) : null,
            AssignQuestStableKey =
                dialog.QuestToAssign != null
                    ? StableKeyGenerator.ForQuest(dialog.QuestToAssign)
                    : null,
            AssignQuestVariantResourceName =
                dialog.QuestToAssign != null ? dialog.QuestToAssign.name : null,
            CompleteQuestStableKey =
                dialog.QuestToComplete != null
                    ? StableKeyGenerator.ForQuest(dialog.QuestToComplete)
                    : null,
            RepeatingQuestDialog = repeatingQuestDialog,
            KillSelfOnSay = dialog.KillMeOnSay,
            RequiredQuestStableKey =
                dialog.RequireQuestComplete != null
                    ? StableKeyGenerator.ForQuest(dialog.RequireQuestComplete)
                    : null,
            SpawnCharacterStableKey =
                dialog.Spawn != null
                    ? _characterKeyResolver.GetStableKey(dialog.Spawn.GetComponent<Character>())
                    : null,
        };
    }

    private List<CharacterAEEventRecord> CreateAEEventRecords(
        string characterStableKey,
        Character character
    )
    {
        var records = new List<CharacterAEEventRecord>();

        // AEEvent — full field set
        var aeEvent = character.GetComponent<AEEvent>();
        if (aeEvent != null)
        {
            records.Add(
                new CharacterAEEventRecord
                {
                    CharacterStableKey = characterStableKey,
                    ComponentType = "AEEvent",
                    TickDamage = aeEvent.tickDmg,
                    TickTime = aeEvent.TickTime,
                    TickRange = aeEvent.TickRange,
                    ResistModifier = aeEvent.ResistMod,
                    ResistType = aeEvent.ResistType.ToString(),
                    EventHappens = aeEvent.EventHappens,
                    DamageReason = aeEvent.DamageReason,
                    AddEffectSpellStableKey =
                        aeEvent.addEffect != null
                            ? StableKeyGenerator.ForSpell(aeEvent.addEffect)
                            : null,
                    IsLifetap = aeEvent.isLifetap,
                    LifetapHealMod = aeEvent.lifetapHealMod,
                    TriggerOnly = aeEvent.TriggerOnly,
                }
            );
        }

        // AEEvent2 — reduced field set (no resist/lifetap/trigger fields)
        var aeEvent2 = character.GetComponent<AEEvent2>();
        if (aeEvent2 != null)
        {
            records.Add(
                new CharacterAEEventRecord
                {
                    CharacterStableKey = characterStableKey,
                    ComponentType = "AEEvent2",
                    TickDamage = aeEvent2.tickDmg,
                    TickTime = aeEvent2.TickTime,
                    EventHappens = aeEvent2.EventHappens,
                    DamageReason = aeEvent2.DamageReason,
                }
            );
        }

        return records;
    }

    private List<CharacterAttackSkillRecord> CreateCharacterAttackSkillRecords(
        string characterStableKey,
        List<Skill> skills
    )
    {
        var records = new List<CharacterAttackSkillRecord>();
        var seenSkillStableKeys = new HashSet<string>();

        foreach (var skill in skills)
        {
            if (skill != null && !string.IsNullOrEmpty(skill.name))
            {
                var skillStableKey = StableKeyGenerator.ForSkill(skill);
                if (seenSkillStableKeys.Add(skillStableKey))
                {
                    records.Add(
                        new CharacterAttackSkillRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SkillStableKey = skillStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterAttackSpellRecord> CreateCharacterAttackSpellRecords(
        string characterStableKey,
        List<Spell> spells
    )
    {
        var records = new List<CharacterAttackSpellRecord>();
        var seenSpellStableKeys = new HashSet<string>();

        foreach (var spell in spells)
        {
            if (spell != null && !string.IsNullOrEmpty(spell.name))
            {
                var spellStableKey = StableKeyGenerator.ForSpell(spell);
                if (seenSpellStableKeys.Add(spellStableKey))
                {
                    records.Add(
                        new CharacterAttackSpellRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SpellStableKey = spellStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterBuffSpellRecord> CreateCharacterBuffSpellRecords(
        string characterStableKey,
        List<Spell> spells
    )
    {
        var records = new List<CharacterBuffSpellRecord>();
        var seenSpellStableKeys = new HashSet<string>();

        foreach (var spell in spells)
        {
            if (spell != null && !string.IsNullOrEmpty(spell.name))
            {
                var spellStableKey = StableKeyGenerator.ForSpell(spell);
                if (seenSpellStableKeys.Add(spellStableKey))
                {
                    records.Add(
                        new CharacterBuffSpellRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SpellStableKey = spellStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterHealSpellRecord> CreateCharacterHealSpellRecords(
        string characterStableKey,
        List<Spell> spells
    )
    {
        var records = new List<CharacterHealSpellRecord>();
        var seenSpellStableKeys = new HashSet<string>();

        foreach (var spell in spells)
        {
            if (spell != null && !string.IsNullOrEmpty(spell.name))
            {
                var spellStableKey = StableKeyGenerator.ForSpell(spell);
                if (seenSpellStableKeys.Add(spellStableKey))
                {
                    records.Add(
                        new CharacterHealSpellRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SpellStableKey = spellStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterGroupHealSpellRecord> CreateCharacterGroupHealSpellRecords(
        string characterStableKey,
        List<Spell> spells
    )
    {
        var records = new List<CharacterGroupHealSpellRecord>();
        var seenSpellStableKeys = new HashSet<string>();

        foreach (var spell in spells)
        {
            if (spell != null && !string.IsNullOrEmpty(spell.name))
            {
                var spellStableKey = StableKeyGenerator.ForSpell(spell);
                if (seenSpellStableKeys.Add(spellStableKey))
                {
                    records.Add(
                        new CharacterGroupHealSpellRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SpellStableKey = spellStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterCCSpellRecord> CreateCharacterCCSpellRecords(
        string characterStableKey,
        List<Spell> spells
    )
    {
        var records = new List<CharacterCCSpellRecord>();
        var seenSpellStableKeys = new HashSet<string>();

        foreach (var spell in spells)
        {
            if (spell != null && !string.IsNullOrEmpty(spell.name))
            {
                var spellStableKey = StableKeyGenerator.ForSpell(spell);
                if (seenSpellStableKeys.Add(spellStableKey))
                {
                    records.Add(
                        new CharacterCCSpellRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SpellStableKey = spellStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterTauntSpellRecord> CreateCharacterTauntSpellRecords(
        string characterStableKey,
        List<Spell> spells
    )
    {
        var records = new List<CharacterTauntSpellRecord>();
        var seenSpellStableKeys = new HashSet<string>();

        foreach (var spell in spells)
        {
            if (spell != null && !string.IsNullOrEmpty(spell.name))
            {
                var spellStableKey = StableKeyGenerator.ForSpell(spell);
                if (seenSpellStableKeys.Add(spellStableKey))
                {
                    records.Add(
                        new CharacterTauntSpellRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SpellStableKey = spellStableKey,
                        }
                    );
                }
            }
        }

        return records;
    }

    /// <summary>
    /// Checks if a database table exists for the given record type.
    /// Converts record class name to table name (e.g., "SpellRecord" -> "Spells").
    /// </summary>
    private bool TableExists<T>()
        where T : new()
    {
        var tableName = typeof(T).Name.Replace("Record", "s");
        var result = _db.ExecuteScalar<int>(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name=?",
            tableName
        );
        return result > 0;
    }

    private List<CharacterVendorItemRecord> CreateCharacterVendorItemRecords(
        string characterStableKey,
        VendorInventory vendorInventory
    )
    {
        var records = new List<CharacterVendorItemRecord>();

        if (vendorInventory.ItemsForSale != null && vendorInventory.ItemsForSale.Count > 0)
        {
            for (var index = 0; index < vendorInventory.ItemsForSale.Count; index++)
            {
                var item = vendorInventory.ItemsForSale[index];
                if (item != null && !string.IsNullOrEmpty(item.name))
                {
                    records.Add(
                        new CharacterVendorItemRecord
                        {
                            CharacterStableKey = characterStableKey,
                            ItemSlot = index + 1,
                            ItemStableKey = StableKeyGenerator.ForItem(item),
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterVendorQuestUnlockRecord> CreateCharacterVendorQuestUnlockRecords(
        string characterStableKey,
        VendorInventory vendorInventory
    )
    {
        var records = new List<CharacterVendorQuestUnlockRecord>();

        if (
            vendorInventory.QuestRewardsForSale != null
            && vendorInventory.QuestRewardsForSale.Count > 0
        )
        {
            for (var index = 0; index < vendorInventory.QuestRewardsForSale.Count; index++)
            {
                var quest = vendorInventory.QuestRewardsForSale[index];
                if (quest != null && !string.IsNullOrEmpty(quest.DBName))
                {
                    records.Add(
                        new CharacterVendorQuestUnlockRecord
                        {
                            CharacterStableKey = characterStableKey,
                            QuestSlot = index + 1,
                            QuestVariantResourceName = quest.name,
                            QuestStableKey = StableKeyGenerator.ForQuest(quest),
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterAggressiveFactionRecord> CreateCharacterAggressiveFactionRecords(
        string characterStableKey,
        Character character
    )
    {
        var records = new List<CharacterAggressiveFactionRecord>();
        var seenFactions = new HashSet<string>();

        if (character.AggressiveTowards != null && character.AggressiveTowards.Count > 0)
        {
            foreach (var faction in character.AggressiveTowards)
            {
                var factionName = faction.ToString();
                if (!string.IsNullOrEmpty(factionName) && seenFactions.Add(factionName))
                {
                    records.Add(
                        new CharacterAggressiveFactionRecord
                        {
                            CharacterStableKey = characterStableKey,
                            FactionName = factionName,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterAlliedFactionRecord> CreateCharacterAlliedFactionRecords(
        string characterStableKey,
        Character character
    )
    {
        var records = new List<CharacterAlliedFactionRecord>();
        var seenFactions = new HashSet<string>();

        if (character.Allies != null && character.Allies.Count > 0)
        {
            foreach (var faction in character.Allies)
            {
                var factionName = faction.ToString();
                if (!string.IsNullOrEmpty(factionName) && seenFactions.Add(factionName))
                {
                    records.Add(
                        new CharacterAlliedFactionRecord
                        {
                            CharacterStableKey = characterStableKey,
                            FactionName = factionName,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterFactionModifierRecord> CreateCharacterFactionModifierRecords(
        string characterStableKey,
        ModifyFaction modifyFaction
    )
    {
        var records = new List<CharacterFactionModifierRecord>();
        var seenFactionStableKeys = new HashSet<string>();

        if (
            modifyFaction != null
            && modifyFaction.Factions != null
            && modifyFaction.Factions.Count > 0
        )
        {
            foreach (var faction in modifyFaction.Factions)
            {
                if (faction != null && !string.IsNullOrEmpty(faction.REFNAME))
                {
                    var factionStableKey = StableKeyGenerator.ForFaction(faction);
                    if (seenFactionStableKeys.Add(factionStableKey))
                    {
                        records.Add(
                            new CharacterFactionModifierRecord
                            {
                                CharacterStableKey = characterStableKey,
                                FactionStableKey = factionStableKey,
                                ModifierValue = (int)modifyFaction.Modifier,
                            }
                        );
                    }
                }
            }
        }

        return records;
    }

    private List<CharacterDeathShoutRecord> CreateCharacterDeathShoutRecords(
        string characterStableKey,
        Character character
    )
    {
        var records = new List<CharacterDeathShoutRecord>();

        if (character.ShoutOnDeath != null && character.ShoutOnDeath.Count > 0)
        {
            for (int i = 0; i < character.ShoutOnDeath.Count; i++)
            {
                var shout = character.ShoutOnDeath[i];
                if (!string.IsNullOrEmpty(shout))
                {
                    records.Add(
                        new CharacterDeathShoutRecord
                        {
                            CharacterStableKey = characterStableKey,
                            SequenceIndex = i,
                            ShoutText = shout,
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<CharacterQuestManagerRecord> CreateCharacterQuestManagerRecords(
        string characterStableKey,
        QuestManager questManager
    )
    {
        var records = new List<CharacterQuestManagerRecord>();

        if (questManager.NPCQuests != null && questManager.NPCQuests.Count > 0)
        {
            for (var index = 0; index < questManager.NPCQuests.Count; index++)
            {
                var quest = questManager.NPCQuests[index];
                if (quest != null && !string.IsNullOrEmpty(quest.DBName))
                {
                    records.Add(
                        new CharacterQuestManagerRecord
                        {
                            CharacterStableKey = characterStableKey,
                            QuestSlot = index + 1,
                            QuestVariantResourceName = quest.name,
                            QuestStableKey = StableKeyGenerator.ForQuest(quest),
                        }
                    );
                }
            }
        }

        return records;
    }

    private List<QuestCharacterRoleRecord> CreateQuestCharacterRoleRecords(
        string characterStableKey,
        QuestManager questManager
    )
    {
        var records = new List<QuestCharacterRoleRecord>();

        if (questManager.NPCQuests != null && questManager.NPCQuests.Count > 0)
        {
            foreach (var quest in questManager.NPCQuests)
            {
                if (quest != null && !string.IsNullOrEmpty(quest.DBName))
                {
                    var questStableKey = StableKeyGenerator.ForQuest(quest);
                    var key = (questStableKey, characterStableKey, "item_turnin");
                    if (_seenQuestCharacterRoles.Add(key))
                    {
                        records.Add(
                            new QuestCharacterRoleRecord
                            {
                                QuestStableKey = questStableKey,
                                CharacterStableKey = characterStableKey,
                                Role = "item_turnin",
                            }
                        );
                    }
                }
            }
        }

        return records;
    }
}
