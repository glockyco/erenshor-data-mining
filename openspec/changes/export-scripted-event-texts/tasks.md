# Tasks

## 1. Export

- [x] 1.1 Add `ScriptedTextListener` and `ScriptedTextRecord`, register the listener, and mark the scripted text fields as captured by it in `field-coverage.json`. Verify that `uv run erenshor extract export` passes the coverage gate and that the raw `ScriptedTexts` table holds the nine Bellwain statue lines in order.
- [x] 1.2 Add `IgnoresPastData` to `SpawnPointRecord` and `SpawnPointListener`, record the spawn points that `StowawayPortal` resets in `SpawnPointZoneEntryResets`, and mark both fields as captured. Verify in the raw database that the five Secluded Sanctuary event spawn points have it set and an ordinary spawn point does not.

## 2. Clean build

- [x] 2.1 Write `scripted_texts` and `scripted_text_quests` with zone, way, speaker, character and quests, pinned by code facts for each script's print format. Verify with processor tests for a finishing controller, a two-quest emote and a boss shout, and with the clean rows of Bellwain Isle and the Abomination emote.
- [x] 2.2 Write `resets_on_zone_entry` and `zone_entry_delay_seconds` on `character_spawns`, with the `StowawayPortal` delay pinned by a code fact. Verify with a processor test and with the clean rows of the Secluded Sanctuary bosses.

## 3. Wiki

- [x] 3.1 Print event texts in `wiki quest-facts`. Verify with its unit test and with the Bellwain Isle output.
- [x] 3.2 Add `event` rows to the quest data and `dialogue=event` to `Module:Erenshor/QuestData`, with fixtures and testcases for a quest with and without event texts. Document the parameter in the Game Data guide and the `quest-articles` skill. Verify that the `QuestData` testcases pass on the local wiki.
- [x] 3.3 Write the zone-entry respawn wording in the character section. Verify with a generator test and with the generated page of the Shadow of Brax.
- [x] 3.4 Quote the statue lines on Bellwain Isle, the Abomination emote on A Vithean Rune and the fallen Warders emote on The Flame Warder and The Ice Warder in their drafts, and verify the pages on the local wiki with real data.

## 4. Release

- [ ] 4.1 Run the export, code facts and clean build of the main variant, then `uv run erenshor test ci`, and verify that both pass.
- [ ] 4.2 Publish the changed data modules, module and character pages through `publish prepare` after a dry run and an approved digest, and verify the live pages in a browser.
