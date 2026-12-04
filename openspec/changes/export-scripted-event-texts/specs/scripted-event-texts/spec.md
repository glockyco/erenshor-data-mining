## Purpose

Records the text that scene scripts show the player in the chat, with the scene object, speaker, character, quest and zone it belongs to, so that quest and character pages can quote what the player sees.

## ADDED Requirements

### Requirement: The export records the text of scene scripts

The export SHALL record every player-visible text field of a scene script that the field coverage marks as scripted text, line by line in the order the script keeps, with its scene, scene object, script and field. A script field that the coverage marks as scripted text and that the listener does not read SHALL fail the export.

#### Scenario: The Bellwain statue speaks

- **WHEN** the export scans `SummerEvent`
- **THEN** the raw database holds the nine lines of `AngelScript.Shouts` in their order, each with the statue's scene object

#### Scenario: A coverage entry has no reader

- **WHEN** the field coverage marks `NPCPhaseShift.ShoutLine` as scripted text and no listener reads it
- **THEN** the export fails before Unity scans and names the field

### Requirement: The clean database ties each text to its context

The clean database SHALL give each scripted text its zone, the way the game shows it (shout, emote, battle message or say line), the speaker name the game prints, the character whose object holds the script when there is one, and the quests that trigger or finish the script when the game names them.

#### Scenario: An emote waits for two quests

- **WHEN** a `MultiQuestListener` emote appears once The Dark Flame and The Life Flame are both done
- **THEN** the clean database ties the emote to both quests and to Vitheo's Rest

#### Scenario: A boss shouts

- **WHEN** a `ReliquaryFiend` script on the Reliquary Fiend holds shouts
- **THEN** each shout names the Reliquary Fiend as its character and as its speaker

### Requirement: A quest step can quote the event texts of its quest

A quest step SHALL show the event texts tied to its quest in its foldout, in the game's order and with the speaker the game prints, when the step asks for them. A step that asks for event texts of a quest that has none SHALL show a missing-data message.

#### Scenario: The statue rises

- **WHEN** the Bellwain Isle step that lights the torches asks for event texts
- **THEN** its foldout quotes Captain Bellwain's and Bellsie's lines in order

#### Scenario: A quest has no event texts

- **WHEN** a step of Kio's Papers asks for event texts
- **THEN** the step shows that the quest's event text is missing
