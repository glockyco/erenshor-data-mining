## Context

See `proposal.md` for the motivation. The facts below were observed on 2026-12-04 against the live wiki and the clean database of build 27121488.

- Two systems declare generated data. `wiki_lua/views.py` (`DataView`) declares the nine views `ClassAbilities`, `Dialogs`, `GameBoard`, `Progression`, `Quests`, `VendorStock`, `WorldDrops`, `ZoneRosters` and `Zones`, checks keys, markup and types, and writes each field's meaning as the module's opening comment. `wiki_lua/schema.py` declares `ItemsV2`, `ItemProvenanceV2`, `Places` and `Prerequisites` with nesting, defaults, versions and hash-split parts, and `Module:Erenshor/GameData` is their only reader (`adopt-data-backed-wiki` D19). Every view module calls `mw.loadData` itself.
- Live: `VendorStock`, `WorldDrops`, `Quests`, `Zones`, `Dialogs`, `TreasureGuardians`, the item datasets, `Places` and `Prerequisites`. Not live: `ZoneRosters`, `ClassAbilities`, `GameBoard`, `Progression`, and the modules `ZoneRoster`, `ClassAbilities`, `GameBoard`, `QuestList` and `ZoneList`.
- `ItemsV2` holds 256 parts with 7.4 MB in total. A list of every armor item would load nearly all of them through `GameData.item`.
- The legacy `Data/Items` index and its ten kind shards hold 6.5 MB (`Armor` 3.5 MB, `Weapons` 1.4 MB), because they write every default value. No live page transcludes them. Their only reader is `Link.itemRecord`, which no module calls. `items_v2.py` imports `_item_kind` and `_item_record` from `items.py`.
- Item links do not embed hover cards. `item-tooltips.js` fetches the card from the target page on hover. A link needs only the catalog entry of `Data/Links` (1.8 MB).
- Parse limit reports of the static tables: Weapons 0.44 s Lua, 11.2 MB Lua memory, 0.64 MB post-expand. Armor 1.52 s, 11.3 MB, 1.71 MB. The limits are 15 s, 50 MB and 4 MB.
- Seven view modules write their own `{| class="wikitable sortable"`. The Python overviews write `datatable compact hover`, which the default `datatables` gadget turns into a table with search, SearchBuilder filters and a fixed header.
- `classify_item_kind` already makes every `Primary`, `Secondary` or `PrimaryOrSecondary` item a weapon. No shield has another slot, so Old Buckler is a weapon.
- The clean database holds the rows of most new lists: `water_fishables` (473 rows, 25 waters, day and night pools) and `fishing_bonus_catches`, `forges` (22), `wishing_wells` (32), `mining_nodes` (102) with `mining_node_items`, `treasure_locations` (56) and `treasure_hunting`, `doors` (42 locked by 28 keys), `ascensions` (43, used by seven classes and General), `class_starting_items`, `classes` with the proficiency benefits, `authored_sims` (28), `auction_house_brokers`, `characters.set_achievement_on_defeat` and `set_achievement_on_spawn`, `achievement_triggers`, the code fact `character.base_xp_per_level`, and `progression_quest_chains`. A blueprint is the required item of a quest whose reward is its furniture set.
- The shipped code holds what the database lacks: `Quest.SetAchievementOnGet` and `SetAchievementOnFinish`, 26 literal `SetAchievement.Unlock` calls, the greed of an authored simulated player's avatar (`AuctionHouse`), and the base HP, AC and mana of `Stats`. Achievement names are Steam's display attribute and are not in the game files.

## Goals / Non-Goals

**Goals:**

- One way to declare, check, read and render every generated list and view.
- Each list page loads a bounded amount of data, independent of the number of entity records.
- Every list from the inventory in `proposal.md` renders from data, and each hand table it covers is replaced after review.
- Nothing generates or deploys data that no page reads.

**Non-Goals:**

- Editing tables on explanation and guide pages that the proposal excludes.
- Queries on the wiki. A list's rows are decided in Python.
- Changing the entity datasets `ItemsV2`, `ItemProvenanceV2`, `Places` or `Prerequisites`.

## Decisions

### D1. One declaration for every generated dataset

`schema.py` declares every generated dataset: views, lists and entity data. It takes over what `views.py` checks and documents:

- Each `Field` has a `meaning`. The data guide and the module's opening comment both render it, so neither can drift from the other.
- A `text` field holds one line without markup. A `game text` field holds the game's own text, such as item lore, with its line breaks and Unity rich-text tags, and rejects only wiki markup.
- A `stable key` field must resolve in the link catalog, including the character copies that `Module:Erenshor/Link` maps to their page, or in the part's `names`. An `identity` field holds a key that a renderer may word itself, such as `mechanic:auction_house` or `water:<scene>`, and is not checked.
- Every dataset splits with `split_parts`. A small dataset is one index and one part, so readers load every dataset the same way.
- The index opens with the declaration as a comment. Parts carry none, so a change of wording rewrites one page, not every part.

`views.py` and `DataView` go once no builder uses them.

Alternatives considered:

- Extend `DataView` instead. Rejected: it has no nesting, defaults, versions or parts, which the item datasets need.
- Keep both. Rejected: a dataset's checks and documentation would depend on which file declares it.

### D2. `GameData` reads every dataset

`GameData` gains `record(dataset, key)` and `keys(dataset)`. Typed functions such as `item` and `sources` stay as wrappers. Every dataset title is a literal `mw.loadData` in `INDEXES`, so the deploy's dependency check sees it, and every dataset carries its version. Renderers and editors' modules never call `mw.loadData` on generated data. `Module:Erenshor/Data/Schema` lists every dataset for the data guide.

### D3. A list is a view owned by the list or by a page's entity

A list record is keyed by its owner. An overview's owner is the list itself. A list that a page of one entity shows is owned by that entity, such as a zone for its fish. Each row holds the values of its columns, copied from the record that the same Python producer writes for the entity. Names, pages and icons still come from `Data/Links` at render time, and the list module orders the rows.

A large overview is published in groups keyed `<list>/<group>`, and the list module reads every group of its list through `GameData.keys`. Measured on build 27121488, the armor list is about 600 KB of Lua and the weapon list about 255 KB, over the 256 KB part budget. Grouped by slot, the largest group is 129 KB (`weapons/PrimaryOrSecondary`). A page then loads the parts that hold its groups and the link catalog, and never an `ItemsV2` part. A group that cannot fit fails generation (`split_parts`).

Alternatives considered:

- Read each row's entity through `GameData.item`. Rejected: the armor list would load nearly all 256 `ItemsV2` parts.
- Split `ItemsV2` by kind. Rejected: a single item page would load a whole kind's part, and lists by use, such as keys, cut across kinds.
- One unsplit module per list outside the declarations. Rejected: a second convention.

### D4. One table renderer

`Module:Erenshor/Table` renders every list and view table from a column spec. Each column has a key, a header, a cell formatter and a numeric flag. The renderer:

- writes `wikitable sortable`, and adds `datatable compact hover` when the table has at least 25 rows,
- writes `data-sort-value` for numbers so that 9 sorts before 10,
- leaves a missing value empty,
- applies the filters that the list declares and validates their values,
- puts an editor's row note of D6 under the row's first cell,
- renders "no data" messages and tracking categories in one wording.

The list modules hold only their column specs, filters and wording. The existing view modules move onto the renderer in their migration slice (D10), so all tables look and sort alike.

### D5. Templates and modules

| Template | Module | Lists | Filters |
|---|---|---|---|
| `Item list` | `Erenshor/ItemList` | weapons, armor, charms, auras, consumables, cosmetics, molds, keys, blueprints, lore, quest items | each list names its own: `class`, `slot`, `type`, `level` range, and `effect` for consumables and cosmetics, such as `effect=Mask` |
| `Fishing list` | `Erenshor/FishingList` | catches by zone and water, and the bonus catches | `zone` |
| `Place list` | `Erenshor/PlaceList` | forges, wishing wells, mining nodes with their ores, treasure locations | `zone` |
| `Character list` | `Erenshor/CharacterList` | NPCs, vendors, fixed simulated players, auction brokers | `zone`, `class` |
| `Class list` | `Erenshor/ClassList` | starting stats, level-up gains, proficiencies, starting gear, ascensions | `class` |
| `Achievement list` | `Erenshor/AchievementList` | achievements | none |
| `Experience table` | `Erenshor/ExperienceTable` | experience by level | none |

The first positional parameter names the list. A slice checks that its template and module names are free on the wiki before it adds them (`publish-wiki-data-views` D3). Arc Quests needs no new list: it calls the existing `{{Quest chain}}` per arc, which reads `GameData.chain`. The Shrine of Blessings world-drop table becomes `{{World drops|blessing=yes}}`, which adds the chance with the blessing bonus from the `LootBlessBonus` game constant.

### D6. Notes that people own

A list takes one parameter per row, named by the row's page title, as `publish-wiki-data-views` D4 does: `{{Item list|keys|Ghostly Key=Opens the Island Tomb door.}}`. The note appears under the row's name, so one note adds height to its row only and takes no width from the other columns. A note that names no row adds `Pages with unknown Erenshor list notes`. Notes are for what the data cannot say, such as a vendor's description or a door's look. A fact that the data should hold goes to the talk page of `Erenshor Wiki:Game Data`, as for every view.

### D7. What each item list holds

Membership and use come from one Python classifier, which the vendor stock view (`publish-wiki-data-views` D9) also uses, so a label never differs between a vendor and a list.

| List | Members | Columns beyond name and icon |
|---|---|---|
| weapons | kind Weapon, shields included | slot, type (Shield when the Standard damage is 0), level, damage, delay, HP, mana, AC, the seven attributes, the five resists, Harmony, Dissonance, effects, classes |
| armor | kind Armor | slot, level, HP, mana, AC, attributes, resists, effects, classes |
| charms | kind Charm | proficiency gains, classes, how to get it |
| auras | kind Aura | the aura spell and its stats, classes |
| consumables | kind Consumable | the click effect and its duration |
| cosmetics, masks | kind Cosmetic, masks by their cosmetic effect | the effect |
| molds | items with a recipe, and items that smithing upgrades other items with | the item it makes and its materials, one line per material with the slots added up |
| keys | items that `doors` names | the zones of its doors, how to get it. Needs the item provenance, see below |
| blueprints | items that a quest requires when the quest rewards a furniture set or makes a vendor sell one | the quest and the furniture sets |
| lore | items with a book title | the book title and where it lies. Needs the item provenance, see below |
| quest items | items that every way of a quest needs, from the progression graph, and items that a quest requires or that start or finish a quest on reading | each quest and how it uses the item, such as Casts Invoke Storm. See below |

Spell scrolls and skill books get no item list. The class abilities view of `publish-wiki-data-views` already lists them by class on the class pages and Ability Books.

Effects come from the effect rows of the item record: the proc with its chance and trigger (on attack, on bash for a shield, on cast for a wand, on attack for a bow), the worn effect and the click effect. A quest item is an item that every way of doing a quest needs, not only a hand-in. The progression graph knows the other uses: a ring that casts the storm that frees the boss who drops a required item, a candle that must be carried to open a memory, a charm that must be worn for a faction to talk. The build walks each quest's needs down to its nearest prerequisites, as the prerequisites do, and keeps the items on every way with the relation and the node of each use. An item that only some ways need, such as a key to one of two routes, and an item that only names a clue are left out, because the list tells readers which items to keep. `Module:Erenshor/Requirement` words each use, beside the reasons of the prerequisites.

"How to get it" uses the item provenance and is added after `unify-item-provenance` completes. The hand tables of Charms and Keys and the Lore Items page, which is grouped by where each book lies, tell readers how to get each item, so they stay until the lists can say it too. A list without it would lose what readers use those pages for.

The Stats of an aura or a consumable are the stat modifiers of its spell, which `Module:Erenshor/Ability/Common` lists for the spell tooltip and the lists alike.

### D8. What the export adds

| Fact | Source | Destination |
|---|---|---|
| Achievements of quests | `Quest.SetAchievementOnGet` and `SetAchievementOnFinish` | `quests` columns |
| Achievements unlocked in code | the 26 literal `SetAchievement.Unlock` calls | code facts, one per call site, with the condition that the site checks |
| Achievement names and descriptions | Steam's public achievement schema of the variant's app (2382520 for `main`) | `achievements` in the clean database, fetched by the export with the build and recorded with its fetch time |
| Greed of authored simulated players | the avatar's `Greed` field | `authored_sims.greed` |
| Base HP, AC and mana, and their level gains | `Stats` base fields and the `CalcStats` formulas | `classes` columns and code facts for the formulas |
| Chest tier by digging level | `TreasureChestEvent` | code facts |

A missing source fails the export or the code-fact extraction, as for every other fact. Each new value is checked once in the game with HotRepl (`skill://combat-evaluation` for stats) before its list deploys.

The Steam schema is the only source of achievement names. Generation fails when an achievement that the game unlocks has no name, and the release check of a game update fetches it again.

### D9. Retiring dead and replaced generation

- `Data/Items`, its shards, their generator and `Link.itemRecord` go in one commit. The item record, kind and label that `ItemsV2` and the vendor view use stay in `wiki_lua/item_records.py`, and generation stops writing the modules. An administrator deletes the live pages after a check shows no transclusion (task group 9 of `adopt-data-backed-wiki`).
- `weapons_overview.py`, `armor_overview.py`, `overview_base.py`, their registration and tests, the header matching of `wiki-templates` "Generated articles" step 3, and the `{title}_overview` schema kind of `semantic_validation.py` go after the Weapons and Armor pages hold their lists. This removes the overview callers that `convert-character-pages-to-data` task 8.1 waits for.

### D10. Moving the existing views

Views that are not live (`ZoneRosters`, `ClassAbilities`, `GameBoard`, `Progression`, and the renderers `ZoneList` and `QuestList`) move to the declarations, `GameData` and `Table` before their first deploy. A view that `publish-wiki-progression-graph` or another change deploys first moves like a live one.

A live view (`VendorStock`, `WorldDrops`, `Quests`, `Zones`, `Dialogs`, `TreasureGuardians`) is published under a new versioned title, such as `VendorStockV2`. Its readers move to `GameData` in the same deploy, then the old title retires after a transclusion check shows no user. The old structure never changes in place (`adopt-data-backed-wiki` D1).

### D11. Replacing tables

Each list follows `publish-wiki-data-views` D5: announce, render through TemplateSandbox, compare rows with the hand or Python table, explain every difference, review with WoWMuch, and write one guarded edit per page with `wiki apply-page-edits`. Weapons and Armor are bot-written pages, so their first replacement is also a guarded edit, after which D9 stops their generation.

Open each list page with an unheaded lead followed by the list. Start sections at heading level 2 and subsections at level 3. Keep categories at the end and omit horizontal rules.

### D12. Measured budgets

Each list slice records the parse limit report of its heaviest page in the local stack with real data (`wiki-dev/preview_real_data.py`) and again live through TemplateSandbox. A slice that exceeds 75 percent of a limit lowers its part's row width or splits the list by a declared filter, such as armor by slot, before it deploys. The `Data/Links` load is shared by every page and is part of each measurement.

## Ownership and write boundaries

| Artifact | Owner | Write boundary |
|---|---|---|
| `Module:Erenshor/Data/*` lists and views | generation (`wiki generate-lua`) | `wiki deploy-repo-pages --include-generated-data` with exact titles, dependency, render and size checks |
| `Module:Erenshor/Table`, `GameData`, list modules, templates | repository under `wiki/` | `wiki deploy-repo-pages`, after Scribunto testcases and smoke rows pass |
| `Erenshor Wiki:Game Data` | repository content page | `wiki deploy-repo-pages --include-content-pages` |
| Pages that people own, including Weapons and Armor after cutover | editors | `wiki apply-page-edits`, guarded by the reviewed revision |
| Old data pages | administrator | deletion after a transclusion check |

## Failure handling, grouping, and rollback

- Generation fails closed on every declaration check of D1 and on the part budget. It names the dataset, record and field.
- A deploy stops at a missing dependency, a new script error in the render check, or drift, and names the page.
- A list without data or with a bad filter or note says so visibly and joins its tracking category.
- Each slice is grouped as: export or code facts, builder and declaration, list module and template, deploy, comparison, page replacement, retirement. A replacement waits until its list renders live.
- Data and repository pages roll back through their deploy manifests, page replacements through the guarded-edit manifests. An old data title stays live until its users are gone, so rolling back a reader is always possible.

## Risks / Trade-offs

- [Rows copy entity values into list records] → One producer writes both, and a test compares each list row with its entity record.
- [The Steam schema is an outside source] → It is fetched with the build, recorded with its fetch time, and generation fails on a missing name rather than inventing one.
- [About 60 pages that people own change] → Announcement, per-page review and rollback manifests (D11). Slices land one at a time.
- [DataTables changes the look of short tables] → The renderer adds it only from 25 rows.
- [A long list exceeds a limit after a game update] → The size check fails generation, and D12's split by filter is the remedy.
- [Migrating live views doubles their data during the move] → Old titles retire as soon as the transclusion check is empty.

## Migration Plan

1. Foundation: declarations with meanings and checks, `GameData.record`, `Module:Erenshor/Table`, and retirement of `Data/Items`.
2. Item lists: weapons and armor first, which settles the renderer and the budgets, then the other item lists.
3. Exports for achievements, simulated-player greed, class base stats and chest tiers.
4. Place, character, class, achievement and experience lists, and the blessing column of world drops.
5. Migration of the not-yet-live views before their deploys and of the live views to versioned titles.
6. Retirement of the overview generators, `views.py` and the old view titles. Data guide and skills follow each slice.

Rollback: see "Failure handling, grouping, and rollback".
