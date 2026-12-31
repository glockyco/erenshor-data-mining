# Tasks

## 1. Data

- [x] 1.1 Export rewards only from routes that grant them, and add the scripted completions. Verify: guide tests cover Awakening Azynthi without experience, A Hermit's Request with its experience, She Sees You and Bellwain Isle.
- [x] 1.2 Export the quests that come first, the closed starts and the quests that cannot be completed. Verify: guide tests cover A Dying Wish, Part 3, Kio's Papers and Sivakayan Intel for Kilkay (3), and the export no longer names `leyor m'chante bkp`.

## 2. Mod

- [x] 2.1 Show quest-giver markers by the conditions of the start. Verify: tests cover a giver that disappears while the item is carried, and a giver who still offers a quest with an open prerequisite.
- [x] 2.2 Resolve navigation once per tick after inventory changes. Verify: a test gains several items in one tick and counts one resolve.

## 3. Release

- [x] 3.1 Regenerate the guide and compare it with the old one by meaning.
- [x] 3.2 Check the build in the game. Checked in the capture copy with BepInEx, against 2026.1231.0:
  - Arena: the arrow leads to the arena with the fee in the bag, then to the gladiator and after the round to the Vithean Chest. After the mod is reloaded during the fight it no longer knows the two gladiators of the round and leads elsewhere until the chest appears.
  - Chessboard: The Faceless leads to the game board, then to the opponent that appears.
  - NAV for Eldoth Molorai names the Intricate Key and leads to the way there.
  - The Angler's Ring leads to a creature that drops its Luminstone.
  - Corporal Slate has a marker without Kio's Leave Order and none with it. The tracker then leads to Kio.
  - A Dying Wish, Part 3 changes from "Elwio" to "sadness" with the Key to Traitor's Halls.
  - The pages of Aragath's Imprisonment, Sivakayan Intel for Kilkay (3), The Tragedy at Goodsoil, She Sees You, Bellwain Isle, The Mathers' Demise, Part 3 and Picnic Lunch read as intended.
  - Repeatable hand-ins, the two kinds of Stoneman, the way out of a plane and of the dark side of Azynthi's Garden, items moved to the bank, a read-only settings file and the torches of Bellwain Isle by the compass are right.
  - Not settled: that the arrow goes to the soonest respawn when every creature is dead.

  | Port Azure, NAV on for Kio's Papers, average | 2026.1231.0 | Build |
  |---|---|---|
  | Tick without a change | 0.16 ms | 0.21 ms |
  | Item added and tick | 2,007 ms | 36 ms |
  | Five items added and tick | 12,794 ms | 37 ms |
  | Quest finished and tick | 1,877 ms | 27 ms |
  | Marker rebuild | 3.3 ms, 33 markers | 4.0 ms, 46 markers |
- [ ] 3.3 Ask for approval and release. Then close issues #298 and #309 if the checks confirm them.
