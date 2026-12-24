# Design

## Decisions

### Use the existing deploy

The article deploy already guards each page by revision, parses the new text before writing it and keeps a rollback manifest. The merge maps an old infobox to the new call by stable key and keeps the parameters that editors own. A separate migration engine is not needed. The branch `wip/convert-item-pages-to-data` holds an earlier one and is not merged.

### One item infobox

Start from the look of `Item profile` and take the complete source handling and quality cards of `ItemData`. `ItemData` stops on items with a loot-rate parameter (`Unsupported ItemData formula: server_loot_rate`), and `Item sources` leaves out mining, fishing, crafting and item bags. Show a chance at the default loot rate, as the world drop table does.

### Parameters that editors own

- Item: `othersource`. Remove the notes whose source the data already shows.
- Character: `imagecaption` and `location`.
- Ability and stance: `imagecaption`.

### Order

Items come first because they cause most edits. Abilities and stances follow, since their data is live. Characters come last because they need a new dataset.

### Review

Render a sample of each kind on the local wiki, plus every page with an editor's note. Ask once per batch.

## Facts to keep

- `Template:Character` never fills Class or Base Experience and hides mana.
- `Data/StanceRelations` and `Data/EntityLifecycle` are generated, but no module reads them. `Stance.lua` scans all skills instead. Use them or stop generating them.
- `Category:Spells` and `Category:Skills` do not exist yet.
- The item ID that `/additem` uses belongs in the item infobox.
- 361 character keys contain coordinates, so a moved spawn changes its key. Generation must then replace the call on that page.
