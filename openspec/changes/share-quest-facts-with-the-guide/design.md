# Design

## Context

See proposal.md for the gaps. The guide export builds an entity graph in `src/erenshor/application/guide/`. Its quest edges come from `quest_acquisition_sources`, `quest_completion_sources` and the `giver` rows of `quest_character_roles` (`edge_builder.py`). Its rewards come from `quest_variants` (`node_builder.py`). Its prerequisites come from dialog `required_quest` edges, quest rewards of required items and character gates (`mod_writer.py`). Its chain lists the neighbouring quests.

The wiki reads the same facts from tables that the clean build derives once:

| Fact | Table | Wiki reader |
|---|---|---|
| Starts, completions, keywords, grants | `quest_routes` | `QuestRepository.get_quest_panel_rows` |
| Route conditions | `quest_route_conditions` | same |
| Conversation paths and hints | `quest_dialog_path_steps` | same |
| Scripted event lines | `scripted_texts`, `scripted_text_quests` | same |
| Requires, alternatives, opens, reasons | `progression_prerequisites`, `progression_prerequisite_links` | `ProgressionRepository`, `wiki_lua/prerequisites.py` |
| Chains and forks | `progression_quest_chains` | same |
| Quests that no way completes | `progression_nodes` without a tier | same |

The mod (`src/mods/AdventureGuide`) reads `quest_guides/quest-guide.json`, rejects any schema version other than its own (`GuideData.SchemaVersion`, now 11), and evaluates conditions in one evaluator that `model-guide-gates` builds. `GuideContractTests.cs` checks the Python-to-C# serialization.

## Goals / Non-Goals

Goals: the guide reads each fact in the table above through the same repository functions as the wiki, and the mod shows them. Each superseded derivation goes in the same cutover.

Non-goals: the mod does not evaluate whether a locked area is open. It shows area requirements and leaves their navigation to the gates that `model-guide-gates` exports for zone lines.

## Decisions

### D1. One typed read of the routes for both consumers

The infrastructure repository gains typed reads of a quest's routes, conditions, conversation path and event lines. `get_quest_panel_rows` becomes a presentation of those reads for the wiki, and the guide export consumes the same reads.

Alternatives: the guide reads the wiki's panel rows, which ties it to the wiki's presentation fields. Or the guide queries the tables itself, which gives the same facts a second reader that can drift. Both rejected.

### D2. Route conditions become guide conditions

Each route's condition groups become a guide condition over the existing atoms, with one new atom, `item_not_held`, for "returns before assignment while the item is carried". The mod's condition evaluator reads the inventory for it as it does for `item_held`. A route's own `quest_not_done` atom stays a condition like any other instead of the mod's separate completed-quest check for givers.

Alternative: keep conditions as notes for players to read. Rejected because markers would still show a giver who ignores the player.

### D3. Exact copies, grouped as the routes group them

The guide names the character copy of each route and keeps the route's `source_group_key` to group the copies of one character, such as the Flame Wells of the eight Reliquary rooms. The `giver` fallback over `quest_character_roles` goes, because a canonical route covers every start that the shipped code executes. A backup copy that no player meets disappears with it.

### D4. Rewards per route

The guide carries experience, gold and the item reward only on routes whose `grants_resource_rewards` is set, and faction changes and other completed quests on every route that executes them. The quest panel shows rewards with the route that grants them when a quest has routes that differ.

### D5. Requirements from the progression data

The guide carries per quest the record of the wiki's `Prerequisites` dataset: `requires` and `oneOf` with their reasons, `opens`, `chain`, `chainFork` and `unreachable`. It reads them through the repository that `wiki_lua/prerequisites.py` reads. Area anchors carry their zone key, which `_zone_lookup` names.

The quest panel shows requirements, alternatives and what the quest opens. The tracker names the first quest requirement that the player has not completed. Area requirements show in the panel only, because the mod cannot observe whether an area is open (Goals).

Quest-giver markers follow the conditions of the start routes (D2), not the requirement list, because a requirement of the completion does not stop a giver from handing out a quest.

Alternative: keep the guide's own prerequisite derivation and add the missing quests. Rejected because two derivations drift with every update, which is the problem this change solves.

### D6. Relation codes, worded by the mod

The guide carries the relation codes of the progression data, such as `required item` and `started`, and the referenced key. The guide schema declares the closed set of codes. The export fails on a code outside the set, and the mod words each code. The contract test checks that every code in the set has a wording.

Alternative: the export carries sentences. Rejected because the mod builds labels with its own names, colors and links, and a sentence would fix one wording for both.

### D7. Conversation paths and event lines

A dialog start carries its steps in order: keyword, reply, and on the last step a reviewed hint with its source key. A quest carries its scripted event lines with their way, prefix and random flag in the game's order. The quest panel shows the path as "Say 'they', then 'Watchlights', then 'four'" with the replies in a tooltip, and quotes event lines under the step of the scripted route.

### D8. One cutover

The schema version goes to 12. The old fields (`prerequisites` with `item` and `note`, the neighbour `chain`, resource-wide `rewards`), their Python derivations (`_prerequisites`, `_implicit_*_prerequisites`, the legacy edge reads and the giver fallback) and their C# readers go in the same commit as their replacements. No reader of schema 11 remains.

### D9. New costs stay where the guide already pays them

Every label, sentence and list that this change adds to the quest panel and the tracker is built when their display caches rebuild, on a quest selection or a state change, never in a draw call. A draw call emits cached text only, so a repaint does the same work with or without requirements, a conversation path or event lines, and allocates nothing in a steady frame.

The tracker finds the first required quest that the player has not completed when it rebuilds a row, with one stable-key lookup per requirement.

Start-route conditions compile into the guide's condition indices like every other gate. Quest-giver markers evaluate them when the marker system rebuilds on its existing dirty signals. `item_not_held` reads the same inventory state as `item_held`, so an inventory change costs one set lookup per conditioned giver, and nothing polls the inventory.

The guide keeps the rule of `model-guide-gates` that availability results are not cached. If a budget fails, the fix goes to the consumer that evaluates too often.

The new data adds about 37 KB of replies and under 1 KB of hints and event lines to the 2.1 MB guide, plus requirement records for the 259 connections and 381 chain entries of the progression data. Their strings go through the guide's string table like all others.

Alternative: cache requirement labels per frame or per quest lazily during drawing. Rejected because a lazy first draw puts the rebuild cost into a frame, which is the stutter that the budgets exist to prevent.

### D10. Each mod step is measured in the game

The baseline is the mod built from `main` before the cutover, measured with the protocol of the `guide-gated-navigation` budgets: the same test character with twelve tracked quests and one navigated quest, Stowaway's Step and Shivering Step, a warm-up, 600 ticks, ten inventory changes and ten quest completions through their patch handlers plus one tick each, five scene-handler samples, and sampled repaint frames. Both scenes hold a quest giver that a carried item closes: Corporal Slate for Kio's Papers and the Customs Guard for Stowaway Registration in Stowaway's Step, and The Hider for Warming the Isle in Shivering Step. The test character keeps one of these quests unstarted, so that the inventory changes reach a conditioned giver.

This change adds three samples, each taken on both builds:

- the guide data load, five times, with the managed heap after each load
- opening Aragath's Imprisonment, A Dying Wish, Part 4, Lighting the Nighthollow Candle, Kio's Papers and Bellwain Isle in the quest panel, ten times each, which rebuilds the panel's cache
- repaint frames with the panel open on each of these quests

Each mod task measures the paths it changes before the next task starts, and the final check repeats every sample on the release build. Results go under the tasks with average, minimum and maximum. Managed memory comes from `GC.GetTotalMemory` with a positive control and states the limits of that method, as `guide-gated-navigation` requires.

The load budget is relative, because the load runs once at game start and its cost is unknown until the baseline is measured. Ten percent leaves room for the roughly 3 percent of new data and catches a reader whose cost grows faster than its data. The panel budgets reuse the event and per-frame budgets of `guide-gated-navigation`, because opening a quest is a player action like an inventory change and a repaint is a frame.

Alternative: measure once at the end. Rejected because a budget that fails after several steps leaves no step to blame, and the fix then means taking the cutover apart.

## Risks / Trade-offs

- Risk: a change that looks harmless in code, such as building a string in a draw call or re-evaluating every giver on each inventory change, makes the guide stutter. Mitigation: D9 places each new cost, and D10 measures each step in the game against the baseline before the next one starts.
- Risk: navigation follows the acquisition and completion edges, so new routes can change where NAV leads. Mitigation: diff the export before and after for every quest's starts, completions and first navigation target, and review each change before the host check.
- Risk: canonical routes name exact Reliquary copies where the guide used one grouped key. Mitigation: D3 keeps the route's group, and the host check covers Lighting the Nighthollow Candle and Journeyman: Shards to Stones.
- Risk: the tracker and markers change behavior for quests whose requirements were missing. Mitigation: the host check covers A Dying Wish, Part 3, Kio's Papers with the Deportation Papers, and a quest whose completion needs a locked area.
- Risk: `model-guide-gates` changes the same files. Mitigation: work starts after it archives (Migration Plan).

## Migration Plan

1. Start after `model-guide-gates` and `show-what-comes-before-and-after` have archived, so that the guide's condition model and the progression requirements are main specs. Measure the baseline of D10 on the mod built from `main` at that point.
2. Land the shared reads (D1) with the wiki on them and the generated wiki data unchanged.
3. Land the guide export and the mod readers in one cutover (D8), with the before-and-after diff reviewed and each mod step measured (D10).
4. Check both loaders in the game and repeat every measurement on the release build, then release the mod on Thunderstore and the Erenshor Vault.

Rollback: the previous release stays on Thunderstore, and reverting the cutover commit restores schema 11.
