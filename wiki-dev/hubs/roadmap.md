# Roadmap

This is the one list of what the wiki, the interactive map, the Google Sheet and the Adventure Guide still need. Work through it from the top. Remove an entry when it is live, and add what you find on the way. Specified work links to its OpenSpec change, which holds the details.

The order follows the questions that players ask on Discord. When a page is finished, check it against [How a page earns its place](#how-a-page-earns-its-place).

## 1. Current data everywhere

- Publish the pending wiki corrections, the build number, the phone rule for wide pictures and the redirects from words that players search for.
- Deploy the map and the Google Sheet from the current build.
- Adventure Guide: [share-quest-facts-with-the-guide](../../openspec/changes/share-quest-facts-with-the-guide/proposal.md) corrects the rewards of 28 quests. It needs a mod release.

## 2. Mechanics pages

Verify every number in the code or the clean database, put the answer to the common question first, and carry out the merges in the [page plan](#page-plan) with each page. The lists of forges, ore, wells and fish come from [publish-game-lists](../../openspec/changes/publish-game-lists/proposal.md).

1. *Haste* and *Status Effects*. Haste has a wrong slow limit and a wrong value for Possession, and lacks Galeforce and the Bard chord that raises the limit. Status Effects lists 7 effects and doesn't explain stacking or crowd control.
2. *Item Quality*: which upgrade to make, before the formulas.
3. *Loot*, a new page from *Global drops*, *Rarity* and *Relic*: when loot is decided, how likely each kind is, and what the server settings change.
4. *Crafting*, with *Forge* and *Mineral Deposit*. A pickaxe in the bags is enough. Ore has 102 places in 5 zones.
5. *Auction House*: what sells and at which price, before the description of the window.
6. *Factions*: how to repair your standing. Then the 19 faction pages, whose text is often one sentence with "allegedly".
7. *Treasure Hunting*: all 56 places, and a warning that logging out loses the treasure.
8. *Fishing*: three missing zones, and no Duelist.
9. *Teleportation*: every way to travel with its destination and source.
10. *Auras*, *Ascension Skills* (remove the "Unused Slot" rows), *Inventory* (from 2023), *Server Admin Panel* (one table instead of five), *Enemy mechanics* (fleeing, bodies, night).
11. A page about Steam Deck and controllers, once the facts are checked.

## 3. Zones

32 of 44 zone pages have the old layout. Replace them in the order in which players reach the zones. Zones come before characters, because players open them more often and there are far fewer of them. The [scene queue](zone-inventory.md) holds the notes for each scene.

- Fill the missing inhabitants from game data first: [publish-wiki-data-views](../../openspec/changes/publish-wiki-data-views/proposal.md).
- Start with Vitheo's Watch, which has a finished design, then Willowwatch Ridge, Old Krakengard, Rottenfoot and The Duskenlight Coast.
- Add what a zone's enemies are weak to and can be put to sleep by, for the planes.
- Leave Bellwain Island alone. Fallen Braxonia, Brax's Plane of Elements and Ripper's Keep have text by other editors, so show them the change first.
- Settle these facts on the way: six pages disagree with the game about being a dungeon, *Mysterious Portal* covers three scenes, and *Prison* is empty.

## 4. Enemies, characters and items

[read-infoboxes-from-game-data](../../openspec/changes/read-infoboxes-from-game-data/proposal.md) gives every page an infobox that reads the game data. Start with the characters, because 14 of 942 have the new profile and it answers the most questions: where they are, what they drop, what they say. On phones, the first sentence comes before the infobox.

Then write how to fight the bosses whose pages have almost no text, about 99 of 200. Start with the ones before the raids: Aeiros, Vessel Siraethe, Azynthian Keeper, the four Shadows, Pamia the Coward and the Reliquary Fiend.

On item pages, say what an item is for when the infobox doesn't, such as Sivakrux and Planar Stone. Design a table of item sources for the page body, with the source, zone, chance and conditions.

## 5. Gear

Players ask which gear to look for at their level. Rankings would need testing that nobody has done, and Martin's raid guide already covers raid gear. So the wiki helps them find gear and leaves the choice to them:

- A new page *Gear* shows the pieces that a class can wear around a chosen level, slot by slot, with their stats and where they come from. It reads the game data, so it stays current. It doesn't rank pieces.
- A short text above the list says which stats matter for each role and links to the class page.
- Class pages, *Where to go next* and zone pages link to it with the class or the level already chosen.
- *Recommended Gear* stays until *Gear* is live. Then decide with its editors which hand-made lists remain. LettersWords may still have an unfinished update.

Write an OpenSpec change for the page before building it. Show the layout first.

## 6. Finish what is started

- [publish-wiki-progression-graph](../../openspec/changes/publish-wiki-progression-graph/tasks.md): one wrong order, then the page and its link.
- [make-article-pictures-reproducible](../../openspec/changes/make-article-pictures-reproducible/tasks.md): the check on an external display.
- Yarren Mathers, his eight book pages and *Aquilimar Guild* are written and wait for a review.
- *The King* on two faction pages has no known identity.
- Replace *Wiki rules*, which is Fandom's template from 2023.

## Waiting

- Mod install pages: the Erenshor Vault closes on 30 December, and Mizuki may be working on a replacement. Change nothing until that is known. If there is none, Thunderstore with BepInEx comes first, and each release also puts the Lunaris files on GitHub.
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
| *Recommended Gear List By Level* | Redirect to *Recommended Gear*, later to *Gear*. It was never finished. |
| *Rarity*, *Relic*, *Global drops* | Merge into *Loot*. |
| *Forge*, *Mineral Deposit* | Merge into *Crafting*. |
| *Masks* | Merge into *Cosmetic Items*. |
| *World Map*, *Zone Maps* | Redirect to *Zones*, once every drawn map is on its zone's page. |
| *Docks*, *Wickliff* | Merge into *Stowaway's Step*. |
| *Arc Quests* | Redirect to the quest chains on *Quests*, once those cover every chain. |
| *Erenshor*, *Amarion*, *Merosavilla*, *The Deities* | Merge into a page *Lore* that leads to *History of Erenshor* and *Lore Items*. |
| *Erenshor (Continent)*, *Solunarian Brotherhood*, *Classes/Directory*, *Corrupt Fungal Bear*, *Skill Book:Blunted Arrow* | Redirect to the page of the same thing. |
| *Venom Soaked Cuff*, *Captured Malaroth*, *Molorai Militia Archmage*, *Lesser Aetherialist* | Not in the current game data. Check whether they were removed, then mark or delete them. |
| *Template testing* | Delete. |
| *Loot*, *Gear*, *Lore*, Steam Deck and controllers | Create. |

## Keep it current

After every game update, follow the [refresh workflow](../../.agents/skills/refreshing-game-data/SKILL.md) and publish to the wiki, the map, the sheet and the guide together. Repeat the comparison of all pages with the game data once a section above is finished.
