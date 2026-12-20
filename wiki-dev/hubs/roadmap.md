# Reader experience rollout

Local review on build 27322019. The [review history](review-history.md) records earlier counts, migration decisions and rollback exercises. Keep the [release checklist](README.md#before-any-live-rollout) separate from local acceptance.

## Next review

The character and service directories are integrated in wiki-dev. See [evidence and exceptions](character-sources.md). The first six character routes passed local review. Before resuming zone work, audit character relationships and map selections against the export. Review isolated previews of the five initial articles, Sylvan Giant, The Abomination and a raid encounter. Compare grouped and sortable loot, map context, mobile order, dialogue, conditional stock and combat. Keep contributor text intact and defer broad deployment until review. Then resume the [scene queue](zone-inventory.md) with Vitheo’s Watch, Fernalla’s Revival Plains and the Elderstone Mines. Keep the three history holds separate from scouting.

## What readers can use

- Zones, Quests, NPCs and Enemies are the canonical directories. Keep old anchors, including the island and tomb maps, and ordinary links when scripts fail. Items, both quest layouts, characters and zones have a way back near the opening.
- Twelve illustrated scenes have 47 boss stops, 11 other stops, 37 exits and 243 resident entries. Port Azure includes both roads, the bank wagon and auction house. The remaining articles use the shared navigation where available. Shared destinations must not imply a particular phase.
- The Journal covers 201 keys, 327 quest and scene pairs and 90 multi-scene quests. Keep one listing per key. Use [location evidence](quest-locations.md) to review secondary locations. Explorer links to 46 scenes with quests.
- Search for Eye of Plaxitheris in Explorer and Enemies. Both should find Plaxitheris. Count actual character acquisitions by source copy. Equipment visibility is unrelated to drop eligibility. The current index has 1,524 zone, character and item combinations.
- NPCs (350) and Enemies (536) share one roster with the illustrated guides. Vendors groups services by zone. Consider owns the difficulty table. Enemy mechanics explains aggression, levels and respawns. The Enemies opening illustrates target rings and glowing loot. Global drops owns the shared table. Factions lists the 22 default standings and links to the available articles. The two /Directory trials redirect and category pages remain indexes.

## Issues and next checks

| Priority | Finding | Action and evidence needed |
| --- | --- | --- |
| Before replacement | Fallen Braxonia, Brax’s Plane of Elements and Ripper’s Keep have divergent revisions or local history. | Hold all three. Review attributed diffs with the editors and obtain explicit approval before replacement. Never refresh by title alone. |
| Before expanding | Dark thumbnails, alternate Island Tomb approaches and the underground Brake trigger need confirmation. | Review Fearantula and Ilyth on a physical screen. Walk both approaches in game. Keep the second Hidden Hills trigger off the map until reachable. Retain the old entrance shot for comparison. |
| Before expanding | Some bosses share spawn positions. | Review the [scene queue](zone-inventory.md). Match the visible actor to its spawn, phase and name. An empty approach or a different occupant does not count as a photograph. |
| Reader performance | Native image deferral plus on-demand Journal icons reduced initial requests from 453–454 to 55 at 390 px and 64 at 1440 px. Decoded HTML fell from about 770 to 632 KiB. | Repeat on staging under network throttling. Count started requests as well as completed transfers. Check delayed or failed thumbnail requests and keyboard access. |
| Character navigation | All placed entries appear in the respective local categories. The service guide retains all 50 links from the earlier table. Search can combine a zone with a quest or item. | Review category-only titles separately. Verify stock and drops per spawn before claiming that every copy sells or drops an item. Recheck service roles against game behavior with each build. |
| Content | Six portal unlocks lack standalone walkthroughs. One record has no supported location. Aquilimar Guild is unresolved. | Verify the Verdant Energy keyword in play. Seek dialogue or quest records before assigning locations or creating pages. |
| Mirror | The audit found all 3,523 public main and 161 category titles locally. Of those, 202 had different text. Presence is not parity. | Re-audit before each release. Keep local drafts. Review 232 differing binaries separately from alias conflicts, three description-only collisions and three unsupported formats. Preserve original credits. |
| Release | A populated clone passed an interrupted update and rollback exercise. Host limits and a clean import remain open. | Rehearse exact revisions, interface changes, signed-in editing, logged-out reading and rollback. Check timeouts manually before retrying. Keep dependencies until their consumers are reverted. |

## Review each batch

1. Read the opening before using search. Can a player discover a useful mechanic from the picture and caption alone? Keep related reference material above long lists or on a linked page with a clear way back. Compare existing prose, photos and revision history. Read dialogue, books and quest records. Explain what happens here and why a player might care. Cut restatements of the picture, unsupported names for buildings and directions based only on camera angle.
2. Run the [coverage checks](README.md) against the current export and compare [reviewed stops](reviewed-stops.json). Check each usable exit before cropping, including separate doors into the same zone. Review unlock conditions independently. Keep markers for useful decisions and destinations.
3. Review the entire rendered page at phone, intermediate and desktop widths. Check contrast, front views, unobstructed framing, redundant imagery, first useful links and numbered drops. Follow a quest to a character, place and reward and back. Test the map by touch and keyboard and confirm the static alternative.
4. Recheck dependencies and parser limits, including Journal Lua memory (about 40% in the last sample). Save the reviewed revision plan and rerun after applying. Record unresolved issues here before moving on. Equipment guides remain with their contributors.

## Character reference review

- Consider names the ring color and level difference in the caption. Keep the comparison legible without color. Enemy mechanics shows the shared spawns for Acceptor and Tinkles.
- All 20 existing faction articles now include starting standing. Eighteen also have confirmed changes. Verify new modifiers with [the source checks](character-sources.md) before extending coverage.
- Acceptor, Tinkles, Plaxitheris, Timothy Allorn, Alyssia Fearnon and Thella Steepleton link to stops in their zones. On phones the article shortcut skips stacked stats. Check that the entire note clears the infobox and tap the destination. A width check alone missed an overlap.
- Review character page image drafts before changing templates or adding more field notes. Compare a merchant with a shared-spawn enemy. Keep existing directions where they work. Review each location before adding a photograph.
- Resolve the two links to The King on the Citizens of Erenshor and Citizens of Port Azure pages once a source identifies the leader. A Key to Vitheo's Rest links to Aquilimar Guild. Both that faction and The Ancients still need sourced articles. Preserve the existing links until then.
