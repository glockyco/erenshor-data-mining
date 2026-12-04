# Proposal

## Why

A reader of a quest, area, boss or key item page wants to know what must happen before it and what it opens. The wiki answers this from the game's 26 "assign next quest" links only, so Wishlan's Hope and Wishlan's Hope Pt. 2 show no connection, although the progression graph in the clean database knows that the second needs an item from the first. The same holds for quests behind keys, barriers and locked areas, which the Raid Unlocking Walkthrough explains by hand.

The wiki also words the same requirement in five renderers that each read their own data shape: item sources, zone rosters, vendor stock, quest panels and the progression view. A page kind that gains dependency rows on its own would add a sixth.

## What Changes

- The processor derives, from the progression graph, the nearest prerequisites of every quest and locked area: which of these must come first, whether every way needs it or one of several will do, and what connects the two, such as an item or a barrier.
- The wiki publishes these prerequisites as one dataset in the declared format, read through `Module:Erenshor/GameData`, for any kind of page.
- One wiki module words requirements and prerequisites. Quest pages use it first. The other renderers move to it in listed tasks.
- A quest page shows what it requires and what it opens, each with the reason. These rows replace Previous and Next.
- The quest chain shows the way to the page's quest from the first quest it requires, and the quests that follow one at a time, not only game-assigned links.
- **BREAKING**: `Module:Erenshor/QuestData` stops reading chain links from the quest acquisition rows, and the infobox rows Previous and Next go.

## Capabilities

### New Capabilities

- `wiki-prerequisites`: what wiki pages show about what comes before and after an entity, and how requirements are worded.

### Modified Capabilities

- `progression-requirements`: the graph gains the nearest prerequisites between quests and locked areas.

## Impact

- Processor: `src/erenshor/application/processor/progression.py`, the clean database schema and `ProgressionRepository`.
- Wiki data: a new `Prerequisites` dataset in `src/erenshor/application/wiki_lua/`, and `Module:Erenshor/GameData`.
- Wiki modules: a new requirement renderer, `QuestData`, later `ZoneRoster`, `VendorStock`, `ItemData/Provenance` and `Progression`.
- Templates and pages: `Quest data/Infobox`, `Quest chain`, the data guide, and the ten published walkthrough pages, whose chain sections follow the new data.
- Other changes: `convert-zone-pages-to-data`, `convert-character-pages-to-data` and `convert-item-pages-to-data` each gain a task to show the same rows. `publish-wiki-progression-graph` stays the owner of the route view and its publication.
