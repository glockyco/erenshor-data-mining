## Why

The wiki's lists of game content are hand-maintained or written by Python as static tables, so they miss columns and fall behind the game. A reader asked on 2026-12-04 for Harmony and Dissonance columns on the Weapons page, which only a change to `weapons_overview.py` and a full article deploy could add. A read-only survey of all 3,398 articles on 2026-12-04 found 512 with wikitables. Many of them list content that the clean database already holds, and several are visibly stale:

| Page | Game data | Page |
|---|---|---|
| Weapons, Armor | 236 weapons, 592 armor items | static tables that Python rewrites, without Harmony or Dissonance |
| Consumables | 33 consumables | 10 listed |
| Auras | 49 auras | 44 listed |
| Cosmetic Items, Masks | 20 cosmetics | 2 and 16 listed |
| Keys | 28 keys for 42 locked doors | marked "THIS LIST IS OUTDATED" |
| Leveling | 8 classes | starting stats for 4 |
| Fishing | 473 catches in 25 waters | 20 hand tables |
| Ascension Skills and class pages | 43 ascensions | 19 hand tables |

The generated data has three problems of its own. Views and item datasets are declared in two systems (`views.py` and `schema.py`), and each view module loads its own data. The item datasets split by key hash, so no page can load all items of a kind cheaply. And `Module:Erenshor/Data/Items` with its ten kind shards (6.5 MB) is still generated and deployed on every update, although no live page transcludes it: its only reader is `Link.itemRecord`, which no module calls.

## What Changes

- Every generated data module, views included, is declared once in `schema.py` and read only through `Module:Erenshor/GameData`. `views.py` goes. The declarations keep the view checks: keys resolve, values hold no markup, every field has a meaning that the module header and the data guide show.
- A list is a view whose owner is the list itself or the entity whose page shows it. Its rows carry the values of its columns, so a list loads one part and never every item record.
- `Module:Erenshor/Table` renders every list and view table: columns, numeric sorting, empty cells, the site's DataTables search and filters, editor note columns, and tracking categories. The existing view modules move onto it.
- New lists, each replacing hand or Python tables after the review of `publish-wiki-data-views` D5: items by kind and use (Weapons with shields, Armor, Charms, Auras, Consumables, Cosmetic Items and Masks, Molds, Keys, Blueprints, Lore Items, Quest Items), fishing by zone, places by zone (forges, wishing wells, mining nodes, treasure locations), the NPC list, vendors by zone, fixed simulated players with their greed, auction brokers, class data (starting stats, level-up gains, proficiencies, starting gear, ascensions), the experience table, achievements, quest arcs from the quest-chain data, and world drops with the blessing bonus.
- The export adds what these lists lack: quest achievement fields, the achievement unlocks in shipped code, achievement names, the greed of authored simulated players, class base stats, and the chest tier by digging level.
- **BREAKING** for bot-owned pages: the live views `VendorStock`, `WorldDrops`, `Quests`, `Zones`, `Dialogs`, and `TreasureGuardians` move to versioned titles in the declared format. Their readers move first, then the old titles go.
- Removed: `weapons_overview.py`, `armor_overview.py`, `overview_base.py`, the Weapons and Armor header matching in generation, `Data/Items` with its shards and generator, and `Link.itemRecord`.

Non-goals: pages that explain mechanics with worked examples (Item Quality, Haste, Resonance, the Shrine of Blessings examples), guides (Recommended Gear), interface pages (Server Admin Panel, Minimap), quest walkthroughs, character dialog tables, and entity infoboxes, which the `convert-*-pages-to-data` changes own.

## Capabilities

### New Capabilities

- `wiki-game-lists`: how lists of game content reach wiki pages from declared generated data, what each list shows, and how editors place, filter and annotate them.

### Modified Capabilities

None. `wiki-data-views` exists only in the unarchived `publish-wiki-data-views`, whose design this change amends directly.

## Impact

- Pipeline: `src/erenshor/application/wiki_lua/` (declarations, list builders, removal of `views.py` and `items.py`), `src/erenshor/application/wiki/generators/pages/` (removal of the overview generators), the export and code facts for the new fields, and their tests.
- Wiki: `Module:Erenshor/GameData`, `Module:Erenshor/Table`, list modules and templates, versioned data modules, `Erenshor Wiki:Game Data`, and guarded replacements on about 60 pages that people own.
- Other changes: `publish-wiki-data-views` D1, D2, D3 and D7 adopt the declared format and the shared renderer before its remaining deploys. `adopt-data-backed-wiki` D19 covers views and lists. `convert-character-pages-to-data` task 8.1 loses its overview callers.
- Migration boundary: a list replaces a table only after its comparison with the live table explains every difference. An old data title goes only after no live page transcludes it.
