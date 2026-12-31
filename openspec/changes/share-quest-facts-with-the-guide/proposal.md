# Proposal

## Why

The Adventure Guide mod shows quest facts that the game contradicts, measured on build 27574246:

- 28 quests show experience, gold or an item that the game never pays, such as 1,000 experience for Bellwain Isle. Only a trade-window turn-in grants a quest's rewards.
- She Sees You and Bellwain Isle show no way to finish, although scene scripts complete them.
- Quests that need an earlier quest often do not name it, such as each part of A Dying Wish.
- 15 starts close while the player carries an item, such as Kio's Papers with the Deportation Papers, but the guide still points to the giver.
- Six quests in the guide cannot be completed, such as Sivakayan Intel for Kilkay (3), and the guide does not say so.

The clean database already holds the right facts, and the wiki reads them.

## What Changes

- The guide export takes rewards and scripted completions from `quest_routes`, and the quests that come first from `progression_prerequisites`.
- The mod points to a quest giver only while a start is open, and says when a quest cannot be completed.
- The mod updates navigation once per tick after inventory changes.

Not included: quest chains with forks, lists of what a quest opens, quoted event lines and multi-quest navigation.

## Impact

- `src/erenshor/application/guide/` and `quest_guides/quest-guide.json`, owned by the guide export. The wiki's `QuestRepository` gains the two reads that both use.
- `src/mods/AdventureGuide/`. A release needs approval. The previous release stays available as the rollback.
