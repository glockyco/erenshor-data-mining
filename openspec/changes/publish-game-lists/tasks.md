## Publication permission

Do not write to the live wiki without explicit approval of the reviewed dry run. Local Scribunto verification does not authorize publication.

## 1. Foundation

- [x] 1.1 `refactor(wiki): check and describe every dataset in one declaration`: give each field in `wiki_lua/schema.py` a required meaning and each dataset a description, add the markup, line-break and key-resolution checks of `views.py`, the `game text` and `identity` types, and write the index's opening comment from the declaration (design D1). Add a test for each failure and one for the header. Verify: the new tests and `tests/unit/application/wiki_lua/` pass, and each failure names the dataset, record and field.
- [x] 1.2 `feat(wiki): read any declared dataset through GameData`: add `GameData.record(dataset, key)` and `GameData.keys(dataset)`, keep the typed wrappers, and list every declared dataset in `Data/Schema` (design D2). Add `wiki/modules/Erenshor/GameData/testcases.lua`. Verify: the testcases pass in the local stack, and a version mismatch names the dataset and the version.
- [x] 1.3 `feat(wiki): render list tables with one module`: add `Module:Erenshor/Table` with column specs, numeric sort values, empty cells, the DataTables class from 25 rows, declared filters with validation, the Notes column, and the tracking categories `Pages with unknown Erenshor list filters` and `Pages with unknown Erenshor list notes` with their category pages (design D4, D6). Check that the names are free live. Add testcases and smoke rows. Verify: the testcases pass, and a smoke page shows 9 sorting before 10, an unknown filter message and an unknown note category.
- [x] 1.4 `refactor(wiki): stop generating the unused item data modules`: keep the item record, kind and label in `wiki_lua/item_records.py`, delete the `Data/Items` index and shard generation and its tests and fixtures, and remove the `Data/Items` loader and `itemRecord` from `Link.lua` (design D9). Verify: no code or fixture reads `Data/Items` or `itemRecord`, `wiki generate-lua` writes no `Data/Items` module, and the wiki Lua tests pass.
- [x] 1.5 Deploy `GameData`, `Table`, `Link` and `Data/Schema` after a dry run with `--render-check` and approval. Then list `Module:Erenshor/Data/Items` and its ten shards for an administrator, after `list=embeddedin` shows no page for each. Verify: a live parse of a page with item links shows no script error, and the deletion list is recorded under task group 9 of `adopt-data-backed-wiki`.
  - Deployed on 2026-12-05 with approval (`repo-page-deploys/20261205T081104Z-5206a358`): 3 pages created and 8 edited. The render check found no visible change on 144 of 3,126 Link users and 9 of 64 GameData users. The dataset indexes changed only in their opening comment, and all 544 parts matched live. A live parse of an item link and the data guide shows no script error. The deletion list is task 9.10 of `adopt-data-backed-wiki`.

## 2. Weapons and armor

- [x] 2.1 `feat(wiki): build the weapon and armor lists`: declare the `ItemLists` dataset keyed by list and slot group, move the item kind and use labels of `vendor_stock.py` into `item_records.py`, which both use, and build the weapons and armor rows with the columns of design D7, Harmony and Dissonance included. Add tests: Old Buckler is in weapons and not in armor, a weapon without harmony has no field, and each row copies its `ItemsV2` record. Verify: the tests pass, and every group fits one part.
- [x] 2.2 `feat(wiki): render item lists`: add `Module:Erenshor/ItemList` and `Template:Item list` with the filters `class`, `slot`, `type` and `level`, documentation and an example (design D5). Check that the names are free live. Add testcases and smoke rows. Verify: the testcases pass, `{{Item list|weapons|class=Bard}}` lists only weapons a Bard can equip, and a local real-data render of both lists stays within 75 percent of each limit in the parse report (design D12). Show screenshots of both lists for review.
  - Local real-data renders of build 27121488 on 2026-12-05: Weapons 236 rows, 12.9 MB Lua memory, 0.11 s Lua time and 0.88 MB post-expand include size. Armor 592 rows, 21.0 MB, 0.21 s and 2.26 MB. Against the limits of 50 MB and 4 MB, Armor uses 42 and 54 percent. A table with DataTables does not also get MediaWiki's sortable class, which drew a second set of sort arrows over the headers, and numeric cells carry `data-order` for DataTables beside `data-sort-value`.
- [ ] 2.3 Deploy the data, module and template after a dry run and approval. Render both lists on Weapons and Armor through TemplateSandbox, compare them with the current tables, and record each difference with its cause. Replace each table with one guarded edit after review (design D11), and record the live parse report. Verify: both pages render the lists with Harmony and Dissonance, the rollback manifests list both edits, and each parse report stays within 75 percent of each limit.
- [ ] 2.4 `refactor(wiki): remove the weapon and armor overview generators`: delete `weapons_overview.py`, `armor_overview.py`, `overview_base.py`, their registration and tests, the `_overview` schema kinds in `semantic_validation.py`, and the header-matching paragraph of `.agent/skills/wiki-templates/SKILL.md`. Note in `convert-character-pages-to-data` task 8.1 that no overview caller remains. Verify: `uv run erenshor --dry-run wiki deploy` plans no edit of Weapons or Armor, and `uv run pytest tests/unit/application/wiki` passes.

## 3. Other item lists

- [ ] 3.1 `feat(wiki): build the other item lists`: add auras, consumables, cosmetics, masks, molds, keys, blueprints, lore and quest items with the members and columns of design D7. Add a test for each membership rule, including an item in both the key and quest item lists. Verify: the tests pass, and each list record fits one part.
- [ ] 3.2 Deploy after a dry run and approval. Compare the lists with the tables of Auras, Consumables, Cosmetic Items, Masks, Keys, Blueprints, Lore Items, Quest Items and the Smithing table of Crafting, record each difference, move each hand note into a row note, and replace the tables after review. Document the item lists in `Erenshor Wiki:Game Data`. Verify: each page renders its list, the Keys page no longer says it is outdated, and the rollback manifests list every edit.
- [ ] 3.3 After `unify-item-provenance` completes, `feat(wiki): show how to get each listed item`: add the column from the item provenance to the lists of design D7 that name it, then deploy and replace the Charms tables as in 3.2. Verify: every charm row names its source, and the Charms page renders the list.

## 4. Exports

- [ ] 4.1 `feat(export): record the achievements of quests`: export `SetAchievementOnGet` and `SetAchievementOnFinish` into `quests`. Verify: the export tests pass, and the clean database names the quest achievements that the shipped assets set.
- [ ] 4.2 `feat(code-facts): record the achievements unlocked in code`: add one code fact per literal `SetAchievement.Unlock` call with the condition its site checks. Verify: the facts bind on the current build, and their count equals the 26 call sites.
- [ ] 4.3 `feat(export): record achievement names`: fetch the public Steam achievement schema of the variant's app with the build, store names and descriptions with the fetch time in `achievements`, and fail when an unlocked achievement has no name (design D8). Verify: the export tests pass, including the missing-name failure.
- [ ] 4.4 `feat(export): record the greed of authored simulated players`: export the avatar's `Greed` into `authored_sims.greed`. Verify: the export tests pass, and one value matches a HotRepl read in the game.
- [ ] 4.5 `feat(code-facts): record class base stats, level gains and chest tiers`: export the base HP, AC and mana of `Stats` per class, add code facts for the level-gain formulas of `CalcStats` and the chest tier of `TreasureChestEvent`. Verify: the facts bind, and a fresh character of each class matches the starting and level-2 values in the game (`skill://combat-evaluation`).

## 5. Place lists

- [ ] 5.1 `feat(wiki): build and render fishing lists`: declare fishing records by zone with each water's day and night chances, night pools that fall back to the day pool, and the bonus catches. Add `Module:Erenshor/FishingList` and `Template:Fishing list` with testcases and smoke rows. Verify: the tests pass, and a water without a night pool shows its day chances at night.
- [ ] 5.2 `feat(wiki): build and render place lists`: declare forge, wishing well, mining node and treasure location records by zone with their map marker links, mining ores with chances, and the treasure pool by level. Add `Module:Erenshor/PlaceList` and `Template:Place list` with testcases and smoke rows. Verify: the tests pass, and each row's map link opens its marker in the local map.
- [ ] 5.3 Deploy after a dry run and approval. Compare and replace the tables of Fishing, Forge, Wishing Well, Mineral Deposit, Treasure Hunting and the Mining tables of Crafting after review. Document the lists in the data guide. Verify: each page renders its lists, and the rollback manifests list every edit.

## 6. Character lists

- [ ] 6.1 `feat(wiki): build and render character lists`: declare the NPC list from the zone rosters' NPC rows with level, HP and experience, vendors by zone, fixed simulated players with class, level and greed, and auction brokers. Add `Module:Erenshor/CharacterList` and `Template:Character list` with the filters `zone` and `class`, testcases and smoke rows. Verify: the tests pass, and the NPC list uses the level bounds of the zone rosters.
- [ ] 6.2 Deploy after a dry run and approval. Compare and replace the tables of NPCs, Vendors, Simulated Players, Auction House and the Notable Vendors tables of the class pages after review, keeping vendor descriptions as row notes. Document the lists in the data guide. Verify: each page renders its lists, and the rollback manifests list every edit.

## 7. Class lists and progression

- [ ] 7.1 `feat(wiki): build and render class lists`: declare starting stats, level gains, proficiency benefits, starting gear and ascensions per class, the general ascensions, and the experience by level. Add `Module:Erenshor/ClassList`, `Template:Class list`, `Module:Erenshor/ExperienceTable` and `Template:Experience table` with testcases and smoke rows. Verify: the tests pass, and every playable class of `progression.playable_classes` has rows.
- [ ] 7.2 Deploy after a dry run and approval. Compare and replace the tables of Leveling, Proficiencies, Stats, Ascension Skills, and the starting gear and ascension tables of the class pages after review. Document the lists in the data guide. Verify: Leveling lists all eight classes, and the rollback manifests list every edit.

## 8. Achievements, world drops and quest arcs

- [ ] 8.1 `feat(wiki): build and render the achievement list`: declare achievements with their names, descriptions and every unlock route from tasks 4.1 to 4.3. Add `Module:Erenshor/AchievementList` and `Template:Achievement list` with testcases and smoke rows. Verify: the tests pass, and an achievement on a boss links the boss.
- [ ] 8.2 `feat(wiki): show world drops with the blessing bonus`: add `blessing=yes` to `{{World drops}}` with the chance that `LootTable.InitLootTable` gives with the `LootBlessBonus` constant. Verify: the testcases pass, and the blessed chance of one roll matches a HotRepl read of the loot table in the game.
- [ ] 8.3 Deploy after a dry run and approval. Compare and replace the tables of Achievements, the world drop table of Shrine of Blessings, and the Arc Quests tables with one `{{Quest chain}}` per arc after review. Verify: each page renders from data, and the rollback manifests list every edit.

## 9. Existing views

- [ ] 9.1 `refactor(wiki): move the views that are not live to the declarations`: move `ZoneRosters`, `ClassAbilities`, `GameBoard` and `Progression` to `schema.py`, their modules and `ZoneList` and `QuestList` to `GameData` and `Table`, before their first deploy in `publish-wiki-data-views` or `publish-wiki-progression-graph` (design D10). A view whose deploy goes first moves in 9.2 instead. Verify: their testcases and smoke rows pass, and no module of theirs calls `mw.loadData`.
- [ ] 9.2 `refactor(wiki): publish the live views under versioned titles`: declare `VendorStock`, `WorldDrops`, `Quests`, `Zones`, `Dialogs` and `TreasureGuardians` in `schema.py` under new versioned titles, and move their readers to `GameData` and `Table`. Verify: the testcases pass, and a local render of each view matches its live render.
- [ ] 9.3 Deploy the new titles and readers after a dry run with `--render-check` and approval. Then list each old title for an administrator once `list=embeddedin` shows no page. Verify: the render check shows no visible change on the views' pages, and the deletion list is recorded.
- [ ] 9.4 `refactor(wiki): remove the view declarations`: delete `views.py` and its tests once no builder imports it, and update the data guide and `.agent/skills/wiki-templates/SKILL.md` "Rules" to name `schema.py` and `GameData` as the only path. Verify: no file imports `views`, and `uv run pytest tests/contract/test_document_paths.py` passes.

## 10. Integration

- [ ] 10.1 Run `uv run erenshor test ci` and `uv run erenshor test wiki --warm`. Verify: both pass.
- [ ] 10.2 Parse every page that holds a list on live and record its limit report. Verify: each stays within 75 percent of each limit.

## Workflow follow-up

- Archive the change after every task is done and the live checks pass.
