# Reader experience rollout

Local review on build 27322019. The [review history](review-history.md) records earlier counts, migration decisions and rollback exercises. Keep the [release checklist](README.md#before-any-live-rollout) separate from local acceptance.

## Current priority before the next illustrated zones

1. Reconcile exported identities and placements, directory entries, legacy lists, category membership and historical pages. Keep discrepancies visible for review.
2. Check consideration, level rolls, aggression, respawns and shared loot against the game. Preserve explanations and anchors before replacing galleries.
3. Make NPCs and Enemies the reader destinations. Share search, portraits and filters. Keep categories as indexes. Add direct filters for bosses, elites and vendors and match levels to actual placements.
4. Review services and trading. Retain the useful parts of Vendors without a second manually maintained inventory.
5. Connect home, sidebar, categories and detail templates. Retire trial URLs with redirects. Check phones, desktop, keyboard, static browsing and recovery before moving to the [scene queue](zone-inventory.md).

## What readers can use

- Zones and Quests are the canonical directories. Keep old anchors, including the island and tomb maps, and ordinary links when scripts fail. Items, both quest layouts, characters and zones have a way back near the opening.
- Twelve illustrated scenes have 47 boss stops, 11 other stops, 37 exits and 243 resident entries. Port Azure includes both roads, the bank wagon and auction house. The remaining articles use the shared navigation where available. Shared destinations must not imply a particular phase.
- The Journal covers 201 keys, 327 quest and scene pairs and 90 multi-scene quests. Keep one listing per key. Use [location evidence](quest-locations.md) to review secondary locations. Explorer links to 46 scenes with quests.
- Search for Eye of Plaxitheris in Explorer and the enemy draft. Both should find Plaxitheris. Count actual character acquisitions by source copy. Equipment visibility is unrelated to drop eligibility. The current index has 1,524 zone, character and item combinations.
- NPCs/Directory and Enemies/Directory are separate local trials with 350 and 536 entries. The original NPCs page lists Alice Hewer but lacks an exact Breena Carpenter entry. The draft finds both. The enemy draft can find Plaxitheris by the Eye of Plaxitheris, which was absent from the original list. These are lookup checks, not a usability study.

## Issues and next checks

| Priority | Finding | Action and evidence needed |
| --- | --- | --- |
| Before replacement | Fallen Braxonia, Brax’s Plane of Elements and Ripper’s Keep have divergent revisions or local history. | Hold all three. Review attributed diffs with the editors and obtain explicit approval before replacement. Never refresh by title alone. |
| Before expanding | Dark thumbnails, alternate Island Tomb approaches and the underground Brake trigger need confirmation. | Review Fearantula and Ilyth on a physical screen. Walk both approaches in game. Keep the second Hidden Hills trigger off the map until reachable. Retain the old entrance shot for comparison. |
| Before expanding | Some bosses share spawn positions. | Review the [scene queue](zone-inventory.md). Match the visible actor to its spawn, phase and name. An empty approach or a different occupant does not count as a photograph. |
| Reader performance | Native image deferral plus on-demand Journal icons reduced initial requests from 453–454 to 55 at 390 px and 64 at 1440 px. Decoded HTML fell from about 770 to 632 KiB. | Repeat on staging under network throttling. Count started requests as well as completed transfers. Check delayed or failed thumbnail requests and keyboard access. |
| Character navigation | Exact names now precede variants. Search can combine a zone with a single item or quest. The original Enemies page also explains aggression, respawns and global drops. | Keep the explanatory articles. Review a prominent link from each article to its directory with contributors. Verify vendor stock and drops for individual variants before presenting location-specific results. |
| Content | Six portal unlocks lack standalone walkthroughs. One record has no supported location. Aquilimar Guild is unresolved. | Verify the Verdant Energy keyword in play. Seek dialogue or quest records before assigning locations or creating pages. |
| Mirror | The audit found all 3,523 public main and 161 category titles locally. Of those, 202 had different text. Presence is not parity. | Re-audit before each release. Keep local drafts. Review 232 differing binaries separately from alias conflicts, three description-only collisions and three unsupported formats. Preserve original credits. |
| Release | A populated clone passed an interrupted update and rollback exercise. Host limits and a clean import remain open. | Rehearse exact revisions, interface changes, signed-in editing, logged-out reading and rollback. Check timeouts manually before retrying. Keep dependencies until their consumers are reverted. |

## Review each batch

1. Compare existing prose, photos and revision history. Read dialogue, books and quest records. Explain what happens here and why a player might care. Cut restatements of the picture, unsupported names for buildings and directions based only on camera angle.
2. Run the [coverage checks](README.md) against the current export and compare [reviewed stops](reviewed-stops.json). Check each usable exit before cropping, including separate doors into the same zone. Review unlock conditions independently. Keep markers for useful decisions and destinations.
3. Review the entire rendered page at phone, intermediate and desktop widths. Check contrast, front views, unobstructed framing, redundant imagery, first useful links and numbered drops. Follow a quest to a character, place and reward and back. Test the map by touch and keyboard and confirm the static alternative.
4. Recheck dependencies and parser limits, including Journal Lua memory (about 40% in the last sample). Save the reviewed revision plan and rerun after applying. Record unresolved issues here before moving on. Equipment guides remain with their contributors.
