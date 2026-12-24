# Tasks

## 1. Data

- [ ] 1.1 Export rewards only from routes that grant them, and add the scripted completions. Verify: guide tests cover Awakening Azynthi without experience, A Hermit's Request with its experience, She Sees You and Bellwain Isle.
- [ ] 1.2 Export the quests that come first, the closed starts and the quests that cannot be completed. Verify: guide tests cover A Dying Wish, Part 3, Kio's Papers and Sivakayan Intel for Kilkay (3), and the export no longer names `leyor m'chante bkp`.

## 2. Mod

- [ ] 2.1 Show quest-giver markers by the conditions of the start. Verify: tests cover a giver that disappears while the item is carried, and a giver who still offers a quest with an open prerequisite.
- [ ] 2.2 Resolve navigation once per tick after inventory changes. Verify: a test gains several items in one tick and counts one resolve.

## 3. Release

- [ ] 3.1 Regenerate the guide and check the release build in the game: an arena round with a reload during the fight, a chessboard piece, the NAV click for Eldoth Molorai, and one recipe with crafted ingredients. Compare the tick, inventory change and quest completion times with 2026.1201.0 once. Verify: the results are recorded here.
- [ ] 3.2 Ask for approval and release. Then close issues #298 and #309 if the checks confirm them.
