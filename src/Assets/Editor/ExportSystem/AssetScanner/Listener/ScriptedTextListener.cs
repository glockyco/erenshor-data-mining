#nullable enable

using System;
using System.Collections.Generic;
using System.Globalization;
using SQLite;
using UnityEditor;
using UnityEngine;

/// <summary>
/// Records the text that scene and character scripts write to the chat, line by line
/// in the order the script keeps. The clean build gives each line its speaker, way,
/// quest and zone.
/// </summary>
public sealed class ScriptedTextListener : IAssetScanListener<MonoBehaviour>
{
    private readonly SQLiteConnection _db;
    private readonly CharacterStableKeyResolver _characters;
    private readonly ObjectHierarchyCollector _hierarchy;
    private readonly Dictionary<string, ScriptedTextRecord> _records = new();

    public ScriptedTextListener(
        SQLiteConnection db,
        CharacterStableKeyResolver characters,
        ObjectHierarchyCollector hierarchy
    )
    {
        _db = db;
        _characters = characters;
        _hierarchy = hierarchy;
    }

    public void OnAssetFound(MonoBehaviour asset)
    {
        switch (asset)
        {
            case AngelScript angel:
                AddLines(angel, "Shouts", angel.Shouts);
                break;
            case MultiQuestListener listener:
                AddLine(listener, "Emote", 0, listener.Emote);
                break;
            case ReliquaryFiend fiend:
                AddLines(fiend, "Shouts", fiend.Shouts);
                break;
            case NPCPhaseShiftManager manager when manager.Phases != null:
                for (int index = 0; index < manager.Phases.Count; index++)
                    if (manager.Phases[index] != null)
                        AddLine(
                            manager,
                            nameof(NPCPhaseShift),
                            "ShoutLine",
                            index,
                            manager.Phases[index].ShoutLine
                        );
                break;
            case NPCFightEvent fight:
                AddLine(fight, "PromptOnSpawn", 0, fight.PromptOnSpawn);
                AddLine(fight, "PromptOnCast", 0, fight.PromptOnCast);
                break;
            case AstraListener astra:
                AddLine(astra, "SpawnText", 0, astra.SpawnText);
                AddLine(astra, "AlertMsg", 0, astra.AlertMsg);
                break;
            case RewardListener reward:
                AddLines(reward, "AngerLines", reward.AngerLines);
                break;
            case NPCShoutListener shout:
                AddLine(shout, "KeyWord", 0, shout.KeyWord);
                AddLines(shout, "Responses", shout.Responses);
                break;
            case MemorySphere sphere:
                AddLine(sphere, "Lore", 0, sphere.Lore);
                break;
        }
    }

    public void OnScanFinished()
    {
        _db.CreateTable<ScriptedTextRecord>();
        _db.RunInTransaction(() =>
        {
            _db.DeleteAll<ScriptedTextRecord>();
            _db.InsertAll(_records.Values);
        });
        _records.Clear();
    }

    private void AddLines(MonoBehaviour script, string field, List<string>? lines)
    {
        if (lines == null)
            return;
        for (int index = 0; index < lines.Count; index++)
            AddLine(script, field, index, lines[index]);
    }

    private void AddLine(MonoBehaviour script, string field, int lineIndex, string? text) =>
        AddLine(script, script.GetType().Name, field, lineIndex, text);

    private void AddLine(
        MonoBehaviour script,
        string scriptName,
        string field,
        int lineIndex,
        string? text
    )
    {
        // An empty field prints nothing the player can read.
        if (string.IsNullOrWhiteSpace(text))
            return;
        GameObject target = script.gameObject;
        bool placed = target.scene.IsValid() && !PrefabUtility.IsPartOfPrefabAsset(target);
        string objectKey = placed
            ? _hierarchy.Capture(target)
            : ActivationTargetResolver.ObjectKey(target);
        int componentIndex = Array.IndexOf(script.GetComponents(script.GetType()), script);
        string textKey = string.Join(
            ":",
            objectKey,
            "script",
            scriptName,
            componentIndex.ToString(CultureInfo.InvariantCulture),
            field,
            lineIndex.ToString(CultureInfo.InvariantCulture)
        );
        Character? host = script.GetComponent<Character>();
        _records[textKey] = new ScriptedTextRecord
        {
            TextKey = textKey,
            ObjectKey = objectKey,
            Scene = placed ? target.scene.name : null,
            CharacterStableKey = host != null ? _characters.GetStableKey(host) : null,
            Script = scriptName,
            ComponentIndex = componentIndex,
            Field = field,
            LineIndex = lineIndex,
            Text = text!,
        };
    }
}
