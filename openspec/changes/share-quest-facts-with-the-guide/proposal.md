# Proposal

## Why

The wiki's quest pages now read their facts from the clean database's canonical quest routes and progression data, but the Adventure Guide still derives the same facts on its own path from older tables and heuristics. Measured on game build 27322019, the two disagree in ways that players see in the mod:

- The guide's start and completion sources come from `quest_acquisition_sources`, `quest_completion_sources` and a fallback over `quest_character_roles`, not from `quest_routes`. It names character copies that players never meet, such as `leyor m'chante bkp` for Soluna's Celestial Blade, and it shows no way to finish She Sees You or Bellwain Isle, which scene scripts complete. It has no condition for an item that the player must not carry, so 13 starts and 3 completions that close while the player carries an item, such as Kio's Papers with the Deportation Papers, look open.
- The guide shows the experience of the quest resource for 28 quests that no route rewards, because only a trade-window turn-in grants rewards. Awakening Azynthi shows 250 experience that the game never gives.
- The guide's prerequisites disagree with the wiki's on 37 of its 195 quests. It misses the quest that comes first for 33, for example each part of A Dying Wish before the next, and names one the wiki does not for 6. It knows no locked areas and does not say what a quest opens.
- The guide shows the neighbouring quests of a chain, and the wiki the whole way to a quest with its forks.
- The guide gives only the keyword that hands out a quest. For 37 starts the player learns that keyword through a conversation of several steps, and for 7 of them through a hint that the wiki shows.
- The guide does not quote the lines that a scene script writes for a quest, which the wiki shows for Bellwain Isle, The Flame Warder, The Ice Warder, The Dark Flame and The Life Flame.
- The guide lists Sivakayan Intel for Kilkay (3) without steps, and the wiki says that it cannot be completed.

Two derivations of one fact drift apart with every update. The mod should read the facts that the wiki reads.

## What Changes

- **BREAKING** (embedded guide schema): the guide export reads each quest's starts and completions from `quest_routes` and their conditions from `quest_route_conditions`. It drops its reads of `quest_acquisition_sources`, `quest_completion_sources` and the `quest_character_roles` giver fallback. Route conditions become guide conditions, with a new atom for an item that the player must not carry.
- The guide carries only the rewards that a route grants, with the method that grants them.
- The guide carries what each quest requires, which alternatives it has, and what it opens, with the reasons that connect them, from the progression data that the wiki's `Prerequisites` dataset reads. Locked areas appear as requirements. Quest-giver markers follow the conditions of the start routes, not the prerequisite list.
- The guide carries the chain that leads to each quest with its fork.
- The guide carries each dialog start's conversation path: the keywords in order, the replies and the reviewed hint. The quest panel shows how to reach the keyword.
- The guide carries a quest's scripted event lines, and the quest panel quotes them.
- The guide marks a quest that cannot be completed, and the quest panel says so.
- The mod's quest panel, tracker and markers read these fields. The superseded guide derivations, their fields and their C# readers are removed.
- The guide keeps its performance in the running game, measured against the build before this change: the per-frame, event and scene-load budgets of `guide-gated-navigation`, and new budgets for loading the guide data and for the quest panel. Each step of the mod work is measured in the game before the next one starts, because a cost that looks harmless in code, such as building a label in a draw call, can make the guide unusable.
- A guide release ships the result once the host checks pass.

Non-goals: item sources and their selection (`model-guide-gates` task 9.5), gates of doors, barriers, placements and zone lines (`model-guide-gates`), level estimates (`model-guide-gates` task 10.10), the walkthrough prose of the wiki pages, and the six Reliquary portal quests that `mapping.json` excludes because no player can start or finish them.

Migration boundary: work starts after `model-guide-gates` archives, because it is mid-cutover of the embedded schema and owns the guide's condition model, and after `show-what-comes-before-and-after` archives, because its progression requirements become the main spec that this change reads.

## Capabilities

### New Capabilities

- `guide-quest-details`: what the Adventure Guide shows about one quest, from its starts and completions to what it requires and opens, the data that the guide export carries for it, and the performance the mod keeps while showing it.

### Modified Capabilities

- `quest-routes`: the Adventure Guide reads the canonical routes and their conditions, as the wiki quest panel does.

## Impact

- Guide export: `src/erenshor/application/guide/` (`edge_builder.py`, `node_builder.py`, `mod_writer.py`, `schema.py`, `wire.py`) and `quest_guides/quest-guide.json`.
- Shared reads: `src/erenshor/infrastructure/database/repositories/quests.py` and `progression.py`, which the wiki generation also uses.
- Mod: `src/mods/AdventureGuide/src/Data/`, `State/`, `UI/QuestDetailPanel.cs`, `UI/TrackerWindow.cs`, `Navigation/WorldMarkerSystem.cs`, and their tests.
- Release: a new AdventureGuide version on Thunderstore and the Erenshor Vault.
