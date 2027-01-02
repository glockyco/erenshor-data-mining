# Changelog

## Unreleased

- Fix most of the freezes after you loot an item that a quest needs.
- Fix most of the freezes when you gain a level.
- Fix a short freeze when you open the page of some quests.

## Unreleased

- Fix many of the short freezes while you fight and loot.
- Fix the arrow leading to the same enemies after you gain levels.
- Fix the arrow leaving the way that you chose on the quest page.
- Fix the arrow returning to a quest that you hand in during a treasure hunt.
- Fix the arrow asking you to win a fight that you have already won.
- Fix the distance showing 0 m after you click [NAV].
- Fix the last quests in the tracker showing an old way while you loot.
- Fix the quest page showing an old way after you walk somewhere else.
- Fix markers staying on characters that have died or left.
- Fix missing markers on bosses and chests that appear in fights or events.
- Fix respawn times at places where nothing can respawn for now.
- Fix the tracker not saying what to do after you dig up a treasure.

## 2027.101.0

- Make the tracker, the guide window and the markers easier to read.
- Show a quest as a plain list of steps, with the current step open.
- Shorten the tracker to what you do next. Hover over a quest for the details.
- Make the tracker's background darker, unless you have changed it.
- Fix repeatable quests staying completed after the first time.
- Fix the guide getting stuck in quests, such as Completing the Ritual.
- Fix the arrow staying at the spawn point when an enemy walks away.
- Fix the arrow leading to spawn points where nothing spawns.
- Fix the arrow leading to peaceful characters when enemies drop the item too.
- Fix the arrow leading to a 1,000,000 gold fossil for a small chance.
- Fix the level, rewards or name of many quests.
- Fix bodies with a quest item not being marked.
- Add the torch colors for Bellwain Isle.
- Add where to find the notes that start a quest.
- Add the mold, fuel and ingredients for items you have to craft.
- Show which quests can't be completed in the current version of the game.
- Remove the Auction House as a source for items.

## 2026.1231.1

- Fix freezes when you loot an item while [NAV] is on.

## 2026.1231.0

- Fix quests that listed a reward you don't get, such as the Loss Stone.
- Tell quests with the same name apart, such as the parts of The Mathers' Demise.
- Stop listing the Ancient Canine, which never spawns.
- The BepInEx and Lunaris versions now have the same version number. The new Lunaris files are on erenshor.compendiums.org/mod, because the Erenshor Vault is closing.

## 2026.1201.0

- Support Erenshor 0.8 (Verses of Adventure).

## 2026.1017.0

- Word quest, item, room and encounter requirements as the interactive map and the wiki do, such as "Requires Claiming the Reliquary".
- Show fishing hours and the current time on the game's 12-hour clock, and say when a night spawn appears and when it leaves.
- Show the top treasure chest as "Dig at level 30 or higher".
- When a quest target is locked, point the arrow at what you need first, such as a key, another quest or a boss.
- Show which fee, feed or figurine summons arena fights, Malaroth bosses and chessboard pieces.
- Lead the arrow to where you use a fee, feed or figurine.
- Lead you to missing crafting ingredients, then back to the recipe.
- Show what an enemy needs before you can hurt it, such as rain for Evadne.
- Stop sending you to the Reliquary fight on accounts that already claimed it.
- Only route you through a locked door once you have its key.
- Only route you through a planning table portal once its stone or rune is in place.
- Only route you past a wall, ward or cliff once it is gone, such as the wall behind the gaze statue in the Jaws of Sivakaya.
- Stop requiring the Nighthollow Candle or She Sees You to enter the Jaws of Sivakaya.
- Only list goods and drops from NPCs behind locked doors or walls, or in Reliquary rooms you have not furnished, once you can reach them.
- Rank drops in Azynthi's Garden (Dimensional Rift), which the Azynthian Riftstone takes you to, instead of always listing them last.
- Rank sources in Shivering Step and the Reliquary Hall after the door that leads in.
- Rank drops of summoned enemies after the fight that summons them, such as Vitheo's legions.
- Rank treasure chest drops by when you can dig the chest up, instead of always listing them last.
- Rank Sivakayan spectre drops by when the Watcher's Lens lets the spectres appear, instead of always listing them last.
- Send you to light the Bellwain Island torches before the notes that the statue hides.
- Send you for the Bellwain Study Key before the Rainbow Flint in the locked study.
- Stop listing the Auction House as an item source, since its stock is random.
- Stop listing faction changes for quests that change no faction, such as Ripper's Questline (1).
- Use the Stowaway's Step lighthouse entrance to reach Occuphage.
- Stop routing through zone exits that players cannot reach, such as the Shivering Tomb exit to Stowaway's Step.
- Stop listing exits that never open as quest unlocks, such as the Shivering Step exit to Hidden Hills for A Way To Erenshor.
- Stop locking the odd statue, its catnip and the exits of Mysterious Portal (3) behind Catnip for a statue, which you finish at the statue.
- Base quest levels on the easiest way to finish, so The Island Tomb shows level 4 instead of 24.
- Show the hours when a fish can be caught.
- Show the keyword to say when an NPC hands you an item.
- Show when several enemies must all be defeated together, such as the nine Stardust before Astra appears.
- Show each furnished Reliquary room source with only the room it needs.
- Pick the earliest way to get an item when every source needs something first, such as the Planar Stone trade for the first arena fee.

## 2026.1008.0

- List world drops from any enemy as item sources, with the drop chance.
- List torn map pieces from fishing, treasure map chests, and items you get by using another item as sources.
- Rank vendors and NPCs who hand over an item above random drops at a similar level.
- Fix the arrow and markers for mining nodes, fishing spots, and ground pickups.
- Lead the arrow to the dig spot after you read a treasure map, then back to your quest once you dig.
- Lead the arrow to the nearest zone with the top source when no source is in your zone.
- Keep the arrow on a nearby vendor or quest NPC instead of switching to a creature farther away.
- Stop the arrow and loot markers from pointing at a corpse you already looted.
- Fix several navigation bugs, such as losing the target after a relog.
- Add World Markers.ShowAllRespawnTimers to show respawn timers at every spawn point, not just quest targets.
- Add World Markers.ShowBossRespawnTimers and World Markers.ShowEliteRespawnTimers to show respawn timers only where bosses or elites can spawn.
- Show quest markers over NPCs whose in-game name differs from the guide's, such as Gloopa and Catnip.
- Fix world markers that showed living NPCs as dead or left stray respawn timers.
- Use Reliquary furniture as a quest target or source only once it is built, and name the piece to build.
- Show the area's level for chests and for NPCs you only talk to.
- Fix quest item counts for stacks and for items received while bags are closed.
- Keep completed quests completed when a quest giver offers them again.
- Remove six unused Reliquary portal quests and two quests you can't get.
- Save tracked quests and tracker settings immediately.
- Keep the quest list's filter and sort order on Lunaris after a restart or reload.
- Stop the search box from triggering game hotkeys.
- Let Escape close the game's journal again.
- Improve performance and reduce memory use.

## 2026.718.0

- Fix error spam in the log after returning to the main menu.

## 2026.717.0

- Hide the navigation arrow, ground path, and world markers while Hide UI mode (F7) is active.

## 2026.713.0

- Add Planar March quest data.
- Update NPC and item locations.
- Untrack completed quests more reliably.
- Keep the Untrack button available on completed quests.
- Suppress incorrect respawn markers on quest-gated and scripted spawns.
- Fix a crash on game exit.

## 2026.327.2

- Fixed mod not working if HideManagerGameObject is not set in BepInEx config

## 2026.327.1

- Fixed compatibility issue when installed via Thunderstore (assembly conflict with Unity's built-in types)

## 2026.327.0

- Added keyboard shortcut to toggle the ground path on/off (default: P, configurable in settings)
- Tracker window hides automatically when covered by native game UI panels
- Ground path now connects directly from your position to the target without floating gaps
- Ground path dashes remain stable as you walk — only the short endpoint segments adjust, reducing visual noise
- Navigation path and arrow diamond now render at a consistent height above terrain

## 2026.326.1

- Updated mod icon

## 2026.326.0

- Initial release: 170+ quests with step-by-step walkthroughs, GPS navigation arrow, ground path, floating world markers, and quest tracker
