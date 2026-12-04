# Proposal

## Why

Players read text that scene scripts write to the chat: Captain Bellwain and Bellsie talk when the Bellwain statue rises, a zone emote announces the Abomination, bosses shout during their fights, and memory spheres speak lore. The export ignores every one of these fields, so quest and character pages cannot show what the player sees, and the quest article for Bellwain Isle has to paraphrase it. The export also ignores the spawn point flag that makes a spawn come back whenever you re-enter its zone, so the wiki cannot say that the Secluded Sanctuary bosses return at once.

## What Changes

- The Unity export records the player-visible text fields of scene scripts with their scene object, script, field and line order: `AngelScript.Shouts`, `MultiQuestListener.Emote`, `ReliquaryFiend.Shouts`, `NPCPhaseShift.ShoutLine`, `NPCFightEvent.PromptOnSpawn` and `PromptOnCast`, `AstraListener.SpawnText` and `AlertMsg`, `RewardListener.AngerLines`, `NPCShoutListener.KeyWord` and `Responses`, and `MemorySphere.Lore`.
- The clean database holds these texts with the speaker, character, quest and zone that the game ties them to, and how the game shows each one: a shout, an emote, a battle message or a say line.
- The Unity export records `SpawnPoint.SpawnPointIgnoresPastData`, and the clean database records for each spawn whether its timer starts again when you enter the zone, with the delay the game then uses.
- `wiki quest-facts` prints the event texts of a quest. A quest step can show them in its foldout, as it shows dialogue, through `dialogue=event`.
- Character pages say when a character spawns again each time you enter its zone.

## Non-goals

- Text that the game builds in code, such as the Brax offering flame lines in `TradeWindow`, stays out. Code facts own string literals in methods, and a later change can add them.
- Sim player chatter, such as `SimPlayerMngr` phrases and `ZoneAnnounce.ZoneComments`, stays out because it is random sim flavor, not authored world text.

## Capabilities

### New Capabilities

- `scripted-event-texts`: the text that scene scripts show the player, with its context, from the export to the wiki.
- `spawn-timers`: when a spawn point spawns its character again, including spawns that start over each time you enter the zone.

### Modified Capabilities

None.

## Impact

- Unity Editor export: a listener and records for the scripted texts, the spawn point record, and `src/tools/ExportSurface/field-coverage.json`.
- Clean build: processor, writer schema and repositories for `scripted_texts` and the new spawn column.
- Wiki: `wiki quest-facts`, `Module:Erenshor/Data/Quests` or a new data module, `Module:Erenshor/QuestData`, the character respawn wording, the Game Data guide and the `quest-articles` skill.
- A full export and clean build of the main variant, and a publication of the changed data modules and templates.
