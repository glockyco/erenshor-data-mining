# Tasks

## 1. Preconditions

- [ ] 1.1 Confirm that `model-guide-gates` and `show-what-comes-before-and-after` have archived and that their outputs are available. Rebuild the clean database and keep the guide export from `main` as the baseline for task 4.1. Verify `openspec list` shows neither change and `uv run erenshor -V main guide export-mod` succeeds.
- [ ] 1.2 Measure the baseline of design D10 on the mod built from `main`: every sample on BepInEx in Stowaway's Step and Shivering Step, and the tick and inventory-change samples on Lunaris in Stowaway's Step, as `in-game-performance-profiling` describes. Verify: the average, minimum and maximum of each sample, the test character's quest state and the commit are recorded under this task, and the game has exited.

## 2. refactor(quests): read routes once for the wiki and the guide

- [ ] 2.1 Add typed reads of a quest's routes, route conditions, conversation path with hint, and scripted event lines to the quest repository (design D1), and build `get_quest_panel_rows` from them. Verify: the repository tests cover a dialog start with a path of several keywords, a hint with a source, a start that closes while an item is carried, a scripted completion with event lines, a furnished-room completion and a route that grants no rewards, and `Module:Erenshor/Data/Quests` generates byte for byte as before.
- [ ] 2.2 Read the progression record of one anchor, `requires`, `oneOf` with reasons, `opens`, `chain`, `chainFork` and `unreachable`, through `ProgressionRepository`, and build the `Prerequisites` dataset from that read. Verify: the `Prerequisites` dataset generates byte for byte as before, and the repository tests cover a quest with a group, a locked area and an unreachable quest.

## 3. feat(adventure-guide)!: read the canonical quest facts

- [ ] 3.1 Build the guide's starts and completions from the route reads of task 2.1 with their exact copies and source groups (design D3), and their conditions as guide conditions with the new `item_not_held` atom (D2). Remove the reads of `quest_acquisition_sources`, `quest_completion_sources` and the `giver` fallback. Verify: guide tests cover Kio's Papers with its two start conditions, Soluna's Celestial Blade without the backup copy, She Sees You and Bellwain Isle with their scripted completion, and the Reliquary routes of Lighting the Nighthollow Candle grouped as one Flame Well.
- [ ] 3.2 Carry rewards per route from `grants_resource_rewards` (D4). Verify: Awakening Azynthi carries no experience, and A Hermit's Request carries its experience on the turn-in to A Hermit.
- [ ] 3.3 Carry requires, alternatives, opens, chain, fork and unreachable from the read of task 2.2, with relation codes from a closed set in the guide schema (D5, D6). Remove `_prerequisites`, the `_implicit_*_prerequisites` derivations and the neighbour chain. Verify: guide tests cover A Dying Wish, Part 3, A Portal to Vitheo's Rest, Completing the Ritual, the chain of Lighting the Nighthollow Candle and Sivakayan Intel for Kilkay (3), and the export fails on a relation outside the set.
- [ ] 3.4 Carry conversation paths and event lines (D7). Verify: guide tests cover Aragath's Imprisonment, The Loss Stone and The Dark Flame.
- [ ] 3.5 Raise the schema version to 12 in the export and in `GuideData.SchemaVersion`, and update the C# data classes, removing the superseded fields (D8). Verify: `GuideContractTests` load a real export, no C# reader of a removed field remains, and the guide data load of design D10 stays within its budget against task 1.2, recorded under this task.
- [ ] 3.6 Evaluate `item_not_held` in the condition evaluator, and drive quest-giver markers from the conditions of the start routes instead of the prerequisite list (D9). Verify: C# tests cover a giver that disappears while the item is carried and a giver whose quest needs a locked area only to complete, and the tick, inventory-change and quest-completion samples of design D10 stay within their budgets against task 1.2, recorded under this task.
- [ ] 3.7 Show requires, alternatives, opens and the chain with its fork in the quest panel, the first required quest that the player has not completed in the tracker, the conversation path with its replies and hint, event lines under the scripted step, rewards per route, and "This quest cannot be completed" for an unreachable quest, with every label built at cache rebuild (D9). Verify: C# tests cover the wording of every relation code, both loaders build without warnings, and the panel openings and repaints of design D10 stay within their budgets against task 1.2, recorded under this task.
- [ ] 3.8 Update the mod's README and the `mod-development` skill where they describe prerequisites, chains or rewards. Verify: neither names a removed field.

## 4. Review and host checks

- [ ] 4.1 Export the guide and compare it with the baseline of task 1.1 for every quest: starts, completions, conditions, rewards, requirements, chain and the first navigation target. Verify: each changed quest is explained by a requirement of this change, and the review is recorded under this task.
- [ ] 4.2 Run both loaders in the game. Check that the tracker names the missing Part 2 for A Dying Wish, Part 3, and that carrying the Deportation Papers removes the giver marker for Kio's Papers and explains why in the panel. Check the ordered conversation for Aragath's Imprisonment, the Jaws action for She Sees You, no experience for Awakening Azynthi, the marked current quest and fork for Lighting the Nighthollow Candle, and the notice instead of steps for Sivakayan Intel for Kilkay (3). Record the results and verify the game exits.
- [ ] 4.3 Repeat D10 on the release build: all samples on BepInEx in both scenes, and ticks and inventory changes on Lunaris in Stowaway's Step. Verify all D10 limits against task 1.2, record the results and verify the game exits.

## 5. chore(adventure-guide): release

- [ ] 5.1 Prepare the release of `mod-pipeline` with the changelog of what players notice, and ask for approval before publishing. Verify: the new version is live on Thunderstore and the Erenshor Vault, and the handoff names it.

## Workflow follow-up

- Archive this plan after the release.
