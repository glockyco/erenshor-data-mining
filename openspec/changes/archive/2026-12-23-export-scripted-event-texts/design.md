# Design

## Context

`src/tools/ExportSurface/field-coverage.json` marks every text field of the scripts in the proposal as ignored. Scene controllers already reach the clean database in two ways that the texts can join: `ScriptedActivators` names each controller's scene object (`ObjectKey`) and rule, and `scripted_events` turns a finishing rule into a quest, as `bellwain_reveal` does for Bellwain Isle. `QuestActivationListener` records the quests of each `MultiQuestListener`. `SpawnPointListener` writes `SpawnPoints` without the flag `SpawnPointIgnoresPastData`, which the game checks in `SpawnPoint.Start` before it restores a saved respawn timer. `StowawayPortal.Start` sets the delay of its `EventSpawnsToReset` to 300 frames. In the running game all five of those spawn points ignore their saved timers.

## Goals / Non-Goals

**Goals:**

- One raw table and one clean table own scripted text. Every consumer reads the clean table.
- A text joins its quest, character and zone through facts the export already records, not through names.

**Non-Goals:**

- Text that code builds, and sim chatter, as the proposal says.
- Rewording or translating the texts. Pages quote them as the game prints them.

## Decisions

### One listener owns scripted text

`ScriptedTextListener` scans the scene components of the scripts in the proposal and writes `ScriptedTexts` rows: scene, `ObjectKey`, script, field, line index and text. The coverage entries of those fields name it as their reader, so a new text field fails the coverage gate until someone classifies it. A listener per script was rejected: the fields share one shape, and one listener keeps the shape in one place.

### The clean build gives each text its context from existing facts

`scripted_texts` in the clean database adds to each raw row the zone of its scene, the way the game shows it (shout, emote, battle message, say), the speaker name the game prints and its character. The script decides the way and the speaker: `ReliquaryFiend`, `NPCShoutListener` and `NPCPhaseShift` print the name of the NPC on their object, `RewardListener` prints Frost or Inferno, `AngelScript` and `AstraListener` print their lines as written. `scripted_text_quests` ties a text to quests through `scripted_events` for finishing controllers and through the quest activation records for `MultiQuestListener`. A text without a known quest keeps its character and zone. The build fails and names the script when a scripted text comes from a script the mapping does not know.

### Quests and pages read the texts through the quest data

The quest rows in `Module:Erenshor/Data/Quests` gain `event` rows that carry each tied text in order with its speaker. `{{Quest step|dialogue=event}}` quotes them, as `turnin` quotes the turn-in dialogue. A separate data module was rejected, because a quest page already loads the quest data and the texts are few.

### Spawn timers live on the spawn

`SpawnPoints` gains `IgnoresPastData`, and `SpawnPointZoneEntryResets` lists the spawn points that `StowawayPortal.EventSpawnsToReset` names. `character_spawns` gains `resets_on_zone_entry` and `zone_entry_delay_seconds`, which the build takes from the spawn point and, for the spawns that `StowawayPortal` resets, from that script's delay, pinned by a code fact. The character section writes "A few seconds after you enter <zone>" as the respawn when every spawn of the character in that zone resets.

## Risks / Trade-offs

- [A script prints a speaker that the build guesses wrong] → The speaker rule per script is pinned by a code fact on the method that prints it, so a game update that changes the format fails the build.
- [Texts make the quest data module larger] → The texts are a few dozen lines, and the module budget check reports any part over its limit.
- [A full export takes a long time] → The change needs one export and one clean build of the main variant. The other variants follow their next refresh.

## Migration Plan

Export, code facts and clean build run once for the main variant. The changed data modules, `Module:Erenshor/QuestData` and the character pages publish through `publish prepare` with a dry run and an approved digest. Rolling back reverts the commits and republishes the previous modules.
