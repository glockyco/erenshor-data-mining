# Tasks

## 1. feat(progression): derive the nearest prerequisites

- [x] 1.1 Review the 15 locked areas of design D2 against the game. Verify: each is a zone that a new character cannot enter without meeting a need, and a zone that fails this is corrected in the graph first. Result: every way of each needs a completed quest, a barrier or a planning slot, except the ways back from a zone that is entered only through it.
- [x] 1.2 Derive the prerequisites of design D2 to D4 in `progression.py` and write `progression_prerequisites` and `progression_prerequisite_links` in the clean build, with `ProgressionRepository` reading both directions. Verify: unit tests cover an item connection, a created item, a game-assigned link, a locked area that stops the walk, a barrier as a connection, alternatives of one group, a source that needs no anchor, the direct-only rule, a path that leads back, an anchor without a usable way, and the expansion limit.
- [x] 1.3 Rebuild the clean database and review the result. Verify: Wishlan's Hope Pt. 2 requires Wishlan's Hope through the Offering Stone, and each of the game's links is accounted for. Result for build 27063703: 204 anchors with a usable way, 107 with a required prerequisite (143 rows, 69 of them quest to quest), 9 with a group (25 rows), 256 connections. Of the game's 33 "assign next" pairs, 24 are required, 3 are alternatives, 3 belong to quests without a usable way (Ending the Corruption of the Gods, `quest:kilkayquestline1`, `quest:solunascelestialblade2`), and 3 belong to quests that another way starts without the earlier quest (`quest:aragath2`, `quest:whereswyland`, `quest:wishlanshopehint`). Task 3.2 lists what these six change on their pages.
- [x] 1.4 Add `erenshor progression show` output for an anchor's prerequisites. Verify: the command prints what a quest requires and opens.

## 2. feat(wiki): publish prerequisites and word requirements once

- [x] 2.1 Declare the `Prerequisites` dataset in `wiki_lua/schema.py`, generate it, and add `requires`, `requiresOneOf` and `opens` to `Module:Erenshor/GameData` with fixtures. Verify: the data guide lists the dataset, and the one-fact test of `adopt-data-backed-wiki` D8 passes for it. The Lua testcases come with the first module that calls the functions, in task 3.1.
- [x] 2.2 Add `Module:Erenshor/Requirement` with the wording tables and move the general condition wording of `ItemData/Provenance` into it. Verify: the `ItemData` testcases pass unchanged, and `Provenance` words only the conditions that item facts alone have.
- [x] 2.3 Fail generation on a relation that `Requirement` has no reason for, and add the test that compares the generator's list with the Lua table. Verify: removing a relation on one side fails it.

## 3. feat(wiki): show what a quest requires and opens

- [x] 3.1 Render the rows of design D7 in `QuestData` and `Quest data/Infobox` through `Requirement`, derive the series in the build, and draw `Quest chain` from it. Remove the chain reading of the acquisition rows and the Previous and Next rows, and word the conditions of a route through `Requirement`. Mark a quest that no way completes. Verify: `QuestData` testcases cover a required quest with its reason, a group, what a quest opens, a quest that only the turn-in starts, a series connected by an item, a quest outside every series, a quest without prerequisites, and a quest that cannot be completed.
- [x] 3.2 Render the published quest pages in the local wiki with full data and compare with the live pages. Verify: no page loses a connection that it shows today, and each difference is listed for review. Result: the three parts of The Mathers' Demise trade Previous and Next for Requires and Opens and keep their chain. Part 3 newly requires She Sees You. The two Wishlan pages name each other and gain a chain. The Life Flame newly requires A Dying Wish, Part 3 and Fallen Braxonia and opens two quests. Kio's Papers opens four quests. The other three pages show no prerequisites.
- [x] 3.3 Compare the rows and the notice on screenshots of the local wiki in Plannotator. Verify: the choice is recorded in design D7.
- [x] 3.4 Update the data guide and the `quest-articles` skill: dependencies come from data, and an article states none. Prepare the chain section for the published walkthrough pages that gain a series: Wishlan's Hope (Quest), Wishlan's Hope Pt. 2 and The Life Flame. The edits go out with the publication of task 4.1. Verify: the guide's contract tests pass.

## 4. chore(wiki): publish

- [x] 4.1 Prepare one ordered publication with the dataset, `GameData`, `Requirement`, `QuestData`, the templates, the guide and the page edits. Read the whole dry run and ask for approval of its digest. Verify: the run reports every operation as succeeded.
- [x] 4.2 Check the changed quest pages on the live wiki in a browser. Verify: no script error, missing data or broken picture, and Wishlan's Hope shows its chain of two. Result: the run of 33 pages succeeded. All 63 live pages that use `Quest data` render without a script error, a missing template or a Previous or Next row. Kilkay's Questline shows the box and is in the category, and two Historical Content pages show their box as before.
- [x] 4.3 Add the chain section to the other live pages whose quest is part of a series: Meet the Fisherman, Passage off the Island, A Solunarian Rune, A Fernallan Rune, Meet Shivering Step and Stand, Angel!. Verify: each page shows its chain on the live wiki. Result: all six pages show their chain with the current quest marked.
- [x] 4.4 Tell the two quests of Ripper's Questline apart in the chain, which names both parts alike because they share a page, then add the chain section to that page. Verify: the chain names part 1 and part 2 and marks the right one. Result: the live page names "Ripper's Questline (1)" and "Ripper's Questline (2)".
- [x] 4.5 Replace the series with the chain of design D7: the way to each quest and the line after it, with summaries and pictures named by quest. Verify: the unit and data tests cover a join, a branch and a part that requires another story, and the `QuestData` testcases pass on the local wiki. Result: 83 quests have a chain, and the longest has 13 quests.
- [x] 4.6 Publish the chain of task 4.5 with the dataset, `GameData`, `QuestData`, the `Quest chain` template, the guide and the page edits: the eight pages whose summaries name a position, and the nine live pages that gain a chain. Read the whole dry run and ask for approval of its digest. Verify: The Life Flame starts its chain at A Dying Wish, Part 1 on the live wiki, and no live quest page shows a script error. Result: the first run wrote the data and stopped at `GameData`, because the publication checks each module alone and the live `QuestData` still called `series`. A second run wrote `GameData` with `series` as a second name for `chain`, then `QuestData`, the template, the guide and the 17 page edits. A third run removed the second name. All 63 live quest pages render without a script error, 22 show a chain, and the live `GameData` equals the repository's.

## 5. Other page kinds and views

These tasks move to the changes that own the pages. They are plain bullets here because this change does not complete them.

- `convert-zone-pages-to-data`: show what an area requires and opens with `Requirement`.
- `convert-character-pages-to-data` and `convert-item-pages-to-data`: show what a boss or a key item opens.
- `publish-wiki-data-views`: move `ZoneRoster` and `VendorStock` to `Requirement` when their datasets take the declared format.
- `publish-wiki-progression-graph`: decide whether the view's sentences and `Requirement` share one source, and link the route of an entity from its rows once the view is published.
