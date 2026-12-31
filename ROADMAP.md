# Roadmap

What the mods, the wiki, the map and the sheets still need, with the most useful work for players first. Remove an entry when players have it. Ideas for new mod and live map features are [GitHub issues](https://github.com/glockyco/erenshor-data-mining/issues), and the [page plan](wiki-dev/hubs/page-plan.md) says what a wiki page is for.

## 1. Release the corrected Adventure Guide

The branch `guide-audit-mod` fixes wrong quest facts, places where nothing spawns and quests that get stuck. It passed its check in the game. Two steps are missing:

- Check the fixes of the second review in the game, and test the final files with both loaders.
- Release it after approval, and publish the wiki, the map and the sheets from the same data. Then close issues #298 and #309 if they are solved.

## 2. Correct what is wrong today

- For Planar Stone Shards, the Adventure Guide can lead to a fossil that costs 1,000,000 gold and has shards 5% of the time. Putting expensive purchases last sent the arena quests into long detours, so it needs a better rule.
- *Lost Faith (Quest)* says that a Stardust takes only one Lost Faith until it respawns. The game doesn't enforce that.
- The Ancient Canine never spawns. Delete its wiki page and publish the sheets, which still list it.
- The drop rates leave out that a body holds at most 8 items. That changes 11 of 1,569 loot tables slightly, such as the one of Molorai Captain Sigrid. Add it to `LootTableProbabilityCalculator` before the next Unity export.
- Run a Unity export with the code from `guide-audit-mod`. It corrects the Golden Spirit's chance to 0.01% and exports `CanSpawn`, which replaces seven rules in `mapping.json`.
- Ask the editors of *Recommended Gear* about its outdated parts.
- Check which SimPlayer quotes on the zone pages really come from guild chat.
- Correct the category *Dungeons*. Six dungeons lack it, such as Old Krakengard, and Lost Cellar has it by mistake.

## 3. Better pages for enemies and items

- Show every character in the new layout, which reads the game data. 14 of 930 pages have it.
- Write how to fight the bosses. 88 of 200 boss pages have no text. Commit `d97a4a5f2` removed some descriptions from the zone pages that can help.
- Say what an item is for, such as Sivakrux, and list its sources with zone, chance and conditions.
- Then let items, abilities and stances read the game data too.
- On phones, show the first sentence before the infobox.

## 4. A page to find gear

A new page *Gear* shows what a class can wear around a chosen level, with stats and sources. It doesn't rank pieces, because nobody has tested that. Show the layout first. Then link it from the class and zone pages, and decide with the editors what stays on *Recommended Gear*.

## 5. The route to the raids

The template with every step to a raid is live, but no page uses it. It says to kill Chazz Pillot for a mold that his quest gives. Rank killing a friendly character last, then create *Progression Graph* and link it from *Raid Unlocking Walkthrough*.

## 6. Zone pages

- Say what enemies in the planes are weak to and whether they can be put to sleep.
- Retake Gort, Vevillo, Ragewhip, the stones in The Blight, the volcano in Rockshade Hold, the Spiritist in Old Krakengard and the covers of The Bonepits and Lost Cellar.
- Give the facts, services and residents the normal text size.
- Move the maps from *Zone Maps* to their zone pages.

## 7. Less work by hand

- Generate the [lists that are written by hand](wiki-dev/hubs/page-plan.md#after-a-game-update), and the faction standings from `wiki-dev/standing.py`.
- Fill or remove *Category:Lore Items*, and replace *Erenshor Wiki:Wiki rules*, a Fandom template.
- Replace the `thumb` pictures on the last nine pages.
- Remove what nothing uses: the templates `Zone list` and `Zone roster`, the data modules `StanceRelations` and `EntityLifecycle`, and old uploads. Ask before deleting files that other people uploaded.
