# Roadmap

This is the one list of what the wiki, the interactive map, the Google Sheet and the Adventure Guide still need. Work through it from the top. Remove an entry when it is live, and add what you find on the way. Specified work links to its OpenSpec change, which holds the details.

The order follows the questions that players ask on Discord. When a page is finished, check it against [How a page earns its place](#how-a-page-earns-its-place).

## 1. Current data everywhere

- Adventure Guide: [share-quest-facts-with-the-guide](../../openspec/changes/share-quest-facts-with-the-guide/proposal.md) corrects the rewards of 28 quests. It needs a mod release.

## 2. Mechanics pages

Verify every number in the code or the clean database, put the answer to the common question first, and carry out the merges in the [page plan](#page-plan) with each page. The lists of forges, ore, wells and fish come from [publish-game-lists](../../openspec/changes/publish-game-lists/proposal.md).

1. Publish the merged pages in the [page plan](#page-plan) together with their redirects.
2. Replace the old `thumb` picture frames that are left on the zone pages. They go with the new layout of each zone. On phones, the captions slide under the pictures.

### Answers that players still ask for on Discord

Compared with all pages on 28 December 2026. Check each fact in the code before you write it. Before you write a page, search Discord again for the questions players ask, such as "how do I get back to Azure", not only for item names, and read the answers and what the developer said. Frequent questions come first.

- *Combat*: that the combat log names the damage type, and that fleeing or feared enemies come back with others.
- *Simulated Players*: how to call the party off.
- *Player Guide* or *Combat*: why your damage is low.
- *Status Effects*: how to read your buffs, and why effects end early on enemies above your level.
- *Controls*: how to set up chat tabs and colors.
- *Item Quality*, *Planar Stone* and *Planar Stone Shards*: the two characters who turn 10 or 12 shards into a stone. *Sivakrux* and *Planar Stone*: where to get many.
- *Loot*: when more than one guaranteed drop falls.
- *Guild*: that players call the Reliquary their guild hall.
- *Bard*: song range, and the highest enemy level for each sleep song.
- Pre-raid bosses: resistances and kill order for Siraethe, the Azynthian Keeper, the Shadows and Pamia.
- Items: *Bag of Offering Stones* never runs out, *Mold: Ethereal Vault* can't be obtained, and *Tempestalia* is needed until Evadne is dead.

### Statements to correct

- *Recommended Gear* describes an older version in several places, so ask its editors first.

## 3. Zones

8 zone pages still have the old layout: Secluded Sanctuary, Vitheo's Plane of Valor, Soluna's Celestial Plane and Prison, then Ripper's Keep, Fallen Braxonia and Brax's Plane of Elements after an exchange with their editors. Bellwain Island stays as its editors made it. Replace them in the order in which players reach the zones. Zones come before characters, because players open them more often and there are far fewer of them. The [scene queue](zone-inventory.md) holds the notes for each scene. Some text on them is smaller than the page, such as the facts, the services and the notes on residents. Give it the normal size with the new layout.

- Fill the missing inhabitants from game data first: [publish-wiki-data-views](../../openspec/changes/publish-wiki-data-views/proposal.md).
- A zone page is a walk through the zone, as the `wiki-templates` skill describes. Soluna's Landing is the example to follow. 35 pages have one, and *Reliquary Hall* is a guide to the player's own hall. Weak pictures without a better one so far: Gort in Hidden Hills, Vevillo on Stowaway's Step, Ragewhip in Rottenfoot, the ring of stones in The Blight, the volcano in Rockshade Hold and the Spiritist in Old Krakengard. The Bonepits and Lost Cellar need better covers. `zone-takes.json` records the camera of each picture.
- Add what a zone's enemies are weak to and can be put to sleep by, for the planes.
- Leave very rare spawns out of the level range at the top of a zone page. *Shivering Step* says 5 to 25 because a Golden Spirit replaces a Shiverman once in 10,000 spawns. Leave out summoned helpers too, because *Jaws of Sivakaya* says 4 to 40 on account of the Ward of Siraethe. `build_zone_overview_rows` in `zones.py` ignores the chance.
- Mark the Ancient Canine in Azynthi's Garden as never met in `mapping.json`, after a test in the game: kill the five Wild Ancestral Dogs and see that nothing spawns. In the scene, `AstraListener.Astra` points to the prefab, so the check for an empty field never succeeds. The map, the sheet and the page *Ancient Canine* show it as a boss. Then remove `NEVER_SPAWNS` from `check_zone_coverage.py`.
- Check where the SimPlayer quotes on the zone pages come from. The pages say "in guild chat", but some lines are shouts or small talk, such as those in `GenericLines` and `ZoneComments`.
- Correct `AltSpawnChance` in `SpawnPointTriggerListener.cs` before the next export. It is in percent, so 1 in 10,000 is 0.01, not 0.0001.
- Leave Bellwain Island alone. Fallen Braxonia, Brax's Plane of Elements and Ripper's Keep have text by other editors, so show them the change first.
- Settle these facts on the way: six pages disagree with the game about being a dungeon, and *Prison* is empty.

## 4. Enemies, characters and items

[read-infoboxes-from-game-data](../../openspec/changes/read-infoboxes-from-game-data/proposal.md) gives every page an infobox that reads the game data. Start with the characters, because 14 of 942 have the new profile and it answers the most questions: where they are, what they drop, what they say. On phones, the first sentence comes before the infobox.

Then write how to fight the bosses whose pages have almost no text, about 99 of 200. Start with the ones before the raids: Aeiros, Vessel Siraethe, Azynthian Keeper, the four Shadows and Pamia the Coward.

On item pages, say what an item is for when the infobox doesn't, such as Sivakrux and Planar Stone. Design a table of item sources for the page body, with the source, zone, chance and conditions.

## 5. Gear

Players ask which gear to look for at their level. Rankings would need testing that nobody has done, and Martin's raid guide already covers raid gear. So the wiki helps them find gear and leaves the choice to them:

- A new page *Gear* shows the pieces that a class can wear around a chosen level, slot by slot, with their stats and where they come from. It reads the game data, so it stays current. It doesn't rank pieces.
- A short text above the list says which stats matter for each role and links to the class page.
- Class pages, *Where to go next* and zone pages link to it with the class or the level already chosen.
- *Recommended Gear* stays until *Gear* is live. Then decide with its editors which hand-made lists remain. LettersWords may still have an unfinished update.

Write an OpenSpec change for the page before building it. Show the layout first.

## 6. Finish what is started

- A full `images publish` run deletes seven old files that no page shows: five maps of single zones and the icons *Pocket Rift* and *Pyre of the Cleansed*. It needs approval. Until the next data build, it would also upload a render of Bazxzoth, whose page is deleted, so publish with `--title` until then.
- About 140 old uploads are on no page. Ask their uploaders before deleting them.
- [publish-wiki-progression-graph](../../openspec/changes/publish-wiki-progression-graph/tasks.md): one wrong order, then the page and its link.
- [make-article-pictures-reproducible](../../openspec/changes/make-article-pictures-reproducible/tasks.md): the check on an external display.
- *Yarren Mathers* is written in the old character layout. Finish it with [read-infoboxes-from-game-data](../../openspec/changes/read-infoboxes-from-game-data/proposal.md), and say in plain words who he is.
- `Module:Erenshor/Data/Standing` comes from `wiki-dev/standing.py`, not from `wiki generate-lua`, so a game update does not refresh it. Move the generator into `src/erenshor/application/wiki_lua`.
- Replace *Wiki rules*, which is Fandom's template from 2023.

## Waiting

- Mod install pages: the Erenshor Vault closes on 30 December, and Mizuki may be working on a replacement. Change nothing until that is known. If there is none, Thunderstore with BepInEx comes first, and each release also puts the Lunaris files on GitHub.
- The travel map with routes and levels on *Zones* and *World Map* belongs to DiavoJinx, who enjoys working on it. Show it unchanged and don't make another one.
- *Class Roles*, *Stats*, *Proficiencies*, *Charms* and the raid gear guide belong to Martin. Leave them to him.

## How a page earns its place

A page answers a question that someone arrives with. Before you write or keep one, name that question and where the reader goes next.

| Someone wants to know | They start at | Then they need |
| --- | --- | --- |
| Where do I get this item? | the item | the enemy, vendor or quest, then its place on the map |
| How do I beat this enemy? | the enemy | the zone, crowd control and resistances, its drops |
| Where do I go now? | *Where to go next* | the zone, its quests, gear for that level |
| What should I wear? | the class page, *Gear* | the item's source, *Item Quality* |
| How does this work? | a mechanics page | the page for the next decision, such as *Resonance* from *Stats* |
| What am I supposed to do? | the quest | the next quest in the chain, the zone |

- Merge two pages when a reader of one needs the other to finish. A page with one fact becomes a section.
- Turn a merged title into a redirect, so links and search keep working.
- Every page ends with links to the likely next pages, not to everything related.
- A new page needs a place in the menu, on the main page or on a page that readers already visit.

## Page plan

What happens to the pages that explain something. Items, enemies, quests and zones follow the sections above. Pages that aren't listed stay as they are.

| Page | Plan |
| --- | --- |
| *Recommended Gear List By Level* | It redirects to *Recommended Gear*. Point it to *Gear* once that is live. |
| *Forge*, *Mineral Deposit* | Merge into *Crafting*. |
| *Ascension Skills* | Keep. It holds the only copy of the class tables. |
| *World Map* | Keep. It shows DiavoJinx's travel map in full size. |
| *Zone Maps* | Redirect to *Zones*, once every drawn map is on its zone's page. |
| *Category:Lore Items* | It holds only some of the texts that *Lore* lists. Fill it from game data or remove it. |
| *Gear* | Create. |

## Keep it current

The item, spell and enemy level lists on *Haste* and *Status Effects* are written by hand, and so are the levels in *Where to go next* and `Template:Zone directory`, the spots, chances and loot on *Treasure Hunting*, and the best waters on *Fishing*. Check them after a game update until [publish-game-lists](../../openspec/changes/publish-game-lists/proposal.md) can generate them.

After every game update, follow the [refresh workflow](../../.agents/skills/refreshing-game-data/SKILL.md) and publish to the wiki, the map, the sheet and the guide together. Repeat the comparison of all pages with the game data once a section above is finished.
