# Reader experience rollout

Archived after the first release on 21 December 2026. Earlier open items and rehearsal instructions reflect their original dates. See the [active roadmap](../../ROADMAP.md).

See the [full release review](full-release.md) for published scope, live checks, recovery records and exclusions.

Journal verified against Steam public build 27450925. Earlier article reviews used 27322019. The [review history](review-history.md) records earlier counts, migration decisions and rollback exercises. Keep the [release checklist](README.md#before-any-live-rollout) separate from local acceptance.

## Full wiki release

All eight batches were published on 20–21 December 2026. The [live release log](full-release.md#hosted-rollout) records the verified changes, including the two protected browser saves, the host-specific style corrections and completed cache checks. Use the [deployment workflow](release-operations.md) with a new comparison and separate journals for future updates. Keep the three original rollback exercises as historical evidence.

The release covers saved pages and reviewed media. The earlier Journal-only boundary and private candidates below are historical. The two Mathers quests use the new article design. Other quest and item designs remain pilots unless explicitly listed in the published scope. Preserve the following checks for future releases.

1. Compare articles, project pages, help, categories, files, templates, modules and interface pages using `mirror_audit.py --release`. Keep contributor revisions, redirects and media credits. Exclude local infrastructure, review galleries and experiments from public edits. Keep Bellwain unchanged.
2. Reconcile generated data and shared templates, links, maps, tooltips, navigation and gadget registrations. Check consumers on older articles too. Review the homepage, sidebar, classes, item index, contributor resources, Journal, Explorer, people and faction directories, mechanics and service pages, twelve illustrated zones, character profiles and connected Mathers articles. Account separately for draft-only item and quest designs.
3. Build from public originals with explicit content and media provenance. Resolve divergent edits individually. Exercise each reader path, caches and rollback on the integrated candidate. Check the current game build and repeat rights, revision and file checks before any approved release. Do not use the narrower Journal package as the full release.

## Homepage major updates (published 21 December 2026)

The four credited images were published and verified in revisions 78545–78548 (Call of the Storm, Early Access, Rising Shadows, The Planar March). The Planar March image matched a deleted, previously unused upload. Verified its deletion log and absence before confirming the archived duplicate. Template:Major update is live at 78549. WoWMuch saved the protected [stylesheet](https://erenshor.wiki.gg/wiki/Template:Main_page/styles.css?diff=78550&oldid=78542) and [homepage](https://erenshor.wiki.gg/wiki/Erenshor_Wiki?diff=78551&oldid=78543) after preview. Verified all seven revisions, source and binary identities. The separate homepage journal has no pending writes.

Both signed-out homepage URLs returned 78551 with one Major updates anchor and five cards. Checked the live signed-in desktop layout. Automated Chromium received HTTP 403 and the in-app browser remained at desktop width. Tested the signed-out HTML snapshot with the hosted stylesheets and five thumbnails at 320, 390, 768, 1024 and 1440 px. No card overflow, missing images or broken internal article links. All announcement and notes destinations matched the approved source.

[Preview the five milestones](http://localhost:8088/index.php/Erenshor_Wiki#Major_updates) above Community. Keep named major releases newest first using one `Template:Major update` call each. Give each a date, official 16:9 art, a short summary linking to relevant articles, patch notes and the release announcement. Leave smaller patches to All updates. The [Planar March notes](https://steamcommunity.com/games/2382520/announcements/detail/704398048038486301) explain the jump from 0.3 to 0.7.

Reuse Verses of Adventure.png. The four additional Burgee Media originals have Game attribution in wiki-dev and on the hosted wiki. Keep the published release manifest unchanged.

| Wiki file | Original Steam artwork (SHA-1) |
| --- | --- |
| The Planar March.png | [a254d80bf12def2fd29e00f50f6ec7a644e16cbc](https://clan.fastly.steamstatic.com/images/43905293/a254d80bf12def2fd29e00f50f6ec7a644e16cbc.png) |
| Rising Shadows.png | [17182005032b67326b95776bd66e301dfd2aa5b7](https://clan.fastly.steamstatic.com/images/43905293/17182005032b67326b95776bd66e301dfd2aa5b7.png) |
| Call of the Storm.png | [e4374bd15770f78d21ce8bce847ed6850656b3d1](https://clan.fastly.steamstatic.com/images/43905293/e4374bd15770f78d21ce8bce847ed6850656b3d1.png) |
| Erenshor Early Access.png | [484f46d27f0195c1d61eb767dc1727f6baeb72c9](https://clan.fastly.steamstatic.com/images/43905293/484f46d27f0195c1d61eb767dc1727f6baeb72c9.png) |

Keep the [14 April 2025 launch](https://steamcommunity.com/games/2382520/announcements/detail/521959141351097402) last. Omit the version on that card so the same template labels it Launch and links to the [first patch notes](https://steamcommunity.com/games/2382520/announcements/detail/497192590186120494).

Use the [launch-day press release](https://www.gamespress.com/Erenshor-The-Single-Player-Simulated-MMO-Available-NOW) for historical counts. The 35+ figure covers zones and dungeons together. Keep the original Duelist name at launch and explain the rename in Rising Shadows. Favor changes a player can place in the game's history, such as the fifth party slot and the first raids.

Update the expected release order in `check_hubs.py` when adding a card. Check artwork, wrapping and the transition to Community on narrow phones, tablets and desktop. The initial local review covered 320, 390, 768, 1024 and 1440 px, plus the hub and dependency checks.

## Directory review for the full release

All 201 Journal listings fit at 320, 390, 1024, 1280 and 1440 pixels. Keep the start, requirements, rewards and follow-ups in reading order on phones. Distinguish required collections from alternative endings. Show a completion action when a reward alone would leave the route unclear. Test Whispers of Wyland, A Way To Erenshor, Aragath's Imprisonment and the Mathers chain.

Keep search and scroll position on Back across Quests, Zones, NPCs and Enemies. Check direct links, natural title ordering, keyboard navigation and narrow screens with real data. Avoid sticky controls covering the current row. The browser checks passed on wiki-dev after the data refresh. The updated Journal-only rehearsal decoded 667 placements including 370 deferred icons before the latest data and sorting changes. The combined text rehearsal now covers those changes.

## Earlier Journal release rehearsals

Use the [local rehearsal and recovery procedure](journal-release.md). Keep the review directory private.

**Private candidate, 20 December 2026.** The installed, extracted and clean database builds all match [Steam public 27450925](https://steamdb.info/app/2382520/depots/). Retained the previous 27322019 snapshot. After three native exporter crashes at different textures, a complete staged rip with concurrent GC disabled succeeded. All 50 scenes exported, 402 code facts extracted, 237 data tests passed, 3,066 pages validated and 599 Lua modules compiled. The spawn and exclusion reports match the earlier build. Source tracing identified three Ancient chained spawns and an unused Trick Target.

The regenerated Quests, Zones and both prerequisite modules match the public versions apart from final newlines. The link catalog gained a map selection for Transcendent Presence. The public catalog also retains the earlier Mathers corpse classifications. TemplateSandbox showed no change to the Journal with the new catalog apart from trailing blank lines and parser comments. Keep the public data modules. Review Fernalla's new drop and revised rates, Flaming Staff delay, stance and chord descriptions, Waste spell line and existing cast-time rounding changes in the separate data rollout.

**Earlier rehearsal.** Against Quests revision 69217 the first nine edits triggered 355 desktop image requests. Adding opt-in deferred rendering in Icon and Link reduced that to 68. Keep unrelated map functions unchanged. The packaged eleven changes passed two local applications and reversals. The stale revision test stopped before any write. Verified 508 baseline titles including runtime dependencies, 634 public link targets, 437 Journal images and five supporting files. All 201 rows and 48 area entries matched wiki-dev. Desktop and phone loaded 368 deferred icons and decoded all 665 placements. The 320px script-free view retained links. Signed-in local search passed. The isolated project is stopped.

**Revised Journal lists.** This candidate supersedes the earlier private archive. Zone lists, All quests and search results share the same rows. Keep quest names and follow-ups together, show starting steps and required items in the middle, and reserve the last column for rewards. Use the same reading order on phones with a local Rewards label. Check both the four Mathers passages and alternative turn-ins when changing the layout. Keep the distinction between items required together and separate options.

All 201 listings fit at 320, 390, 1024, 1280 and 1440 pixels. The desktop and phone browser tests cover column alignment, search, collection rows, empty results and 46 links from Zones. The updated eleven changes were applied and rolled back on the isolated wiki. All 665 image placements decoded at both widths. The rehearsal stack is stopped and wiki-dev retains the revised lists.

**Earlier Journal scope only.** Revised local expansion was 876,266 of 4,194,304 bytes. Earlier hosted checks covered the public baseline. Headless Chromium received a Cloudflare challenge (403 with cf-mitigated set to challenge). WebKit read the published directory at both widths. A local preview with the three host ResourceLoader stylesheets and the platform layout shim matched the 898px live desktop content width. Search and all 201 rows passed at desktop and phone widths. The candidate itself has only run locally.

Read-only authenticated rights and title checks passed for the ordinary account on nine content targets and seventeen files, the interface account on both gadget targets and the administrator on all 22 new titles for rollback. Recheck grants and revision drift immediately before an authorized rollout. Verify the actual host gadget registration, cache and file delivery during that rollout. No public writes. The ZIP is a private review snapshot, never an import or deployment mechanism. Earlier rehearsals below are historical.

Run `python wiki-dev/journal_package.py BASELINE CANDIDATE AUDIT IMAGES NEW_DIRECTORY` for private review. Use the same input snapshots as the rehearsal. The tool rechecks the proposed edits, preserves their originals, and includes only new images and their proposed descriptions. Check `shasum -a 256 -c SHA256SUMS` inside the directory before review. Rebuild the baseline before any future publication and compare all dependencies.

## Release and design in parallel

**Historical Journal-only plan**. Freeze one useful, reversible reading path before widening coverage. Start with the Quest Journal and return navigation on existing quest articles. Inventory its modules, generated data, shared link and tooltip prerequisites, styles, assets and gadget registration against public revisions. If a dependency is shared, compare existing consumers and preserve unrelated registrations. Stage dependencies first, then the directory, then return links. Keep the homepage, new article layouts, unreviewed scenes and contributor guides outside this batch.

Test search, all quests, zone anchors, rewards, keyboard, touch and script-free links on a fresh instance with candidate media. Compare parse budgets and request counts with the host. Verify edits and recovery in reverse order. Record exact baselines, credits, outstanding conflicts and the operator decision before publication. A blocker on one page should hold only its dependents. Rehearse the next self-contained batch while that issue is resolved.

Follow the [article design guide](article-design.md) for shared components and colour roles. The [full-page review](drafts/README.md) covers twelve items and eleven quests at three widths, with ten alternative layouts. Keep mobile rewards visible and compare the recipe alternatives with the original. Keep vendors and drops in the article body at every list length. Keep activation effects attached to their items and integrate quest dependencies into the steps or chain. No article migration is part of the Journal release.

### First candidate inventory

Run `python wiki-dev/journal_baseline.py NEW_REPORT.json` with wiki-dev running. It reads the local Journal, including deferred media, then compares local and public revision IDs and hashes. The report is a review list, never a deployment manifest. The initial comparison covered 459 titles.

- Nine identical code or data pages can stay on the host. Review eight differences including Quests itself, gadget registration, QuestList, GameData, Icon, Link, Data/Links and Quest data/Infobox. Compare all consumers of shared changes. Keep the existing registration and merge the required entry only.
- Five new components are Directory link, Quest areas, Zone photograph, Reader navigation/styles.css and the reader-navigation gadget. Review the gadget's other consumers before enabling it. Check runtime requests beyond parser dependencies. Limit return navigation to Quest data articles. Leave the legacy Quest template and the Bellwain article untouched.
- Seventeen new media titles have verified project sources and proposed descriptions. Preserve the 192 public descriptions where file hashes already match. Test the public binaries for the 228 differences first. Identify a specific defect before proposing any replacement. Compare the output against the local parser baseline and check the actual host limits separately.
- The [isolated rehearsal](#isolated-journal-rehearsal-against-quests-revision-69217) narrowed this to nine text changes. Recheck the contributor diff, anchors and dependencies against fresh revisions before repeating the deployment and rollback with the final media.

## Decisions for the next pass

1. Keep the returning-reader check after startup cache expiry for future releases. Check both file link formats and the default skin on a phone. Keep existing media and attribution intact. Review The King and Aquilimar Guild as separate editorial gaps.
2. Extend the sandboxed key refresh to a full export change on the connected Mathers route. Change a generated fact and a hand-written direction independently. Check both survive together, a conflicting edit stops the update, and reversal preserves contributor text. Check the original game tooltip and the new card against the same export.
3. Review the walkthrough selection policy with The Life Flame and the multi-outcome and collection examples. A nearby quest source and the highest global rate can answer different questions. Keep the route context and a link to the complete item list. Audit item uses in both directions before generating them.
4. Resume wider coverage after these checks. Prioritize routes readers already follow into unfinished pages. Record map exceptions, alternate phases, encounter evidence and unmatched links in the existing queues.

## Next review

The character and service directories are integrated in wiki-dev. See [evidence and exceptions](character-sources.md). Seven linked routes passed local review. The [character article review](character-articles.md) covers fourteen saved pilots. Keep the phone checks for Lucian's later dialogue. See [connected article findings](connected-review.md) for map checks and paired item and quest previews. Resolve ownership and the remaining encounter cases below before broad character migration. Then resume the [scene queue](zone-inventory.md) with Fernalla's Revival Plains, Vitheo's Watch and the Elderstone Mines. Keep the three history holds separate from scouting.

## What readers can use

- Zones, Quests, NPCs and Enemies are the canonical directories. Keep old anchors, including the island and tomb maps, and ordinary links when scripts fail. Items, both quest layouts, characters and zones have a way back near the opening.
- Twelve illustrated scenes have 47 boss stops, 11 other stops, 37 exits and 243 resident entries. Port Azure includes both roads, the bank wagon and auction house. The remaining articles use the shared navigation where available. Shared destinations must not imply a particular phase.
- The Journal covers 201 keys, 327 quest and scene pairs and 90 multi-scene quests. Keep one listing per key. Use [location evidence](quest-locations.md) to review secondary locations. Explorer links to 46 scenes with quests.
- Search for Eye of Plaxitheris in Explorer and Enemies. Both should find Plaxitheris. Count actual character acquisitions by source copy. Equipment visibility is unrelated to drop eligibility. The current index has 1,524 zone, character and item combinations.
- NPCs (350) and Enemies (536) share one roster with the illustrated guides. Vendors groups services by zone. Consider owns the difficulty table. Enemy mechanics explains aggression, levels and respawns. The Enemies opening illustrates target rings and glowing loot. Global drops owns the shared table. Factions lists the 22 default standings and links to the available articles. The two /Directory trials redirect and category pages remain indexes.

## Issues and next checks

| Priority | Finding | Action and evidence needed |
| --- | --- | --- |
| Before replacement | Fallen Braxonia, Brax's Plane of Elements and Ripper's Keep have divergent revisions or local history. | Hold all three. Review attributed diffs with the editors and obtain explicit approval before replacement. Never refresh by title alone. |
| Before expanding | Dark thumbnails, alternate Island Tomb approaches and the underground Brake trigger need confirmation. | Review Fearantula and Ilyth on a physical screen. Walk both approaches in game. Keep the second Hidden Hills trigger off the map until reachable. Retain the old entrance shot for comparison. |
| Before expanding | Some bosses share spawn positions. | Review the [scene queue](zone-inventory.md). Match the visible actor to its spawn, phase and name. An empty approach or a different occupant does not count as a photograph. |
| Reader performance | Native image deferral plus on-demand Journal icons reduced initial requests from 453–454 to 55 at 390 px and 64 at 1440 px. Decoded HTML fell from about 770 to 632 KiB. | Repeat on staging under network throttling. Count started requests as well as completed transfers. Check delayed or failed thumbnail requests and keyboard access. |
| Character navigation | All placed entries appear in the respective local categories. The service guide retains all 50 links from the earlier table. Search can combine a zone with a quest or item. | Review category-only titles separately. Verify stock and drops per spawn before claiming that every copy sells or drops an item. Recheck service roles against game behavior with each build. |
| Content | Six portal unlocks lack standalone walkthroughs. One record has no supported location. Aquilimar Guild is unresolved. | Verify the Verdant Energy keyword in play. Seek dialogue or quest records before assigning locations or creating pages. |
| Mirror | The audit found all 3,523 public main and 161 category titles locally. Of those, 249 had different revision hashes at the latest comparison. Presence is not parity. | Re-audit before each release. Keep local drafts. Review 232 differing binaries separately from 777 uploads at titles without a public binary, three description-only collisions and three missing files. Preserve original credits. |
| Release | The populated clone and a fresh text-only character installation passed interrupted updates and rollback. Full media import and host limits remain open. | Rehearse exact revisions, interface changes, signed-in editing, logged-out reading and rollback. Check timeouts manually before retrying. Keep dependencies until their consumers are reverted. |

## Review each batch

1. Read the opening before using search. Can a player discover a useful mechanic from the picture and caption alone? Keep related reference material above long lists or on a linked page with a clear way back. Compare existing prose, photos and revision history. Read dialogue, books and quest records. Explain what happens here and why a player might care. Cut restatements of the picture, unsupported names for buildings and directions based only on camera angle.
2. Run the [coverage checks](README.md) against the current export and compare [reviewed stops](reviewed-stops.json). Check each usable exit before cropping, including separate doors into the same zone. Review unlock conditions independently. Keep markers for useful decisions and destinations.
3. Review the entire rendered page at phone, intermediate and desktop widths. Check contrast, front views, unobstructed framing, redundant imagery, first useful links and numbered drops. Follow a quest to a character, place and reward and back. Test the map by touch and keyboard and confirm the static alternative.
4. Recheck dependencies and parser limits, including Journal Lua memory (about 40% in the last sample). Save the reviewed revision plan and rerun after applying. Record unresolved issues here before moving on. Equipment guides remain with their contributors.

## Character reference review

- Consider names the ring color and level difference in the caption. Keep the comparison legible without color. Enemy mechanics shows the shared spawns for Acceptor and Tinkles.
- All 20 existing faction articles now include starting standing. Eighteen also have confirmed changes. Verify new modifiers with [the source checks](character-sources.md) before extending coverage.
- Acceptor, Tinkles, Plaxitheris, Timothy Allorn, Alyssia Fearnon and Thella Steepleton link to stops in their zones. On phones the article shortcut skips stacked stats. Check that the entire note clears the infobox and tap the destination. A width check alone missed an overlap.
- Thirteen illustrated profiles now use one portrait. Keep alternate appearances and irreplaceable contributor images available for review. Keep existing directions where they work. Review each location before adding a photograph.
- Resolve the two links to The King on the Citizens of Erenshor and Citizens of Port Azure pages once a source identifies the leader. A Key to Vitheo's Rest links to Aquilimar Guild. Both that faction and The Ancients still need sourced articles. Preserve the existing links until then.

## Character rollout checklist

Update the status after each local review. A saved pilot is a test case. Production deployment needs a separate review.

1. [x] Followed direct fragments, marker taps, legend links and Back/Forward. Entry and return links retain marker selection. Twelve zones passed touch navigation. Six pilot locators open the corresponding zone entry with a separate interactive map destination.
2. [x] Removed duplicate controls from four illustrated profiles. Folded friendly combat stats. Encounter levels use the roster rules with gaps and scaling preserved. Keep base levels as fallback for unknown placements.
3. [x] Reviewed the original nine pages. Checked quest keywords, corrected the eye locations, linked Kilkay's hand-ins and documented both braziers. See the [evidence checks](character-articles.md). Continue checking reverse links when extending quests and abilities.
4. [x] Added conditional quantities and inventory notes to per-kill drops. Compared the giant's two spells with its attack list. Checked Soluna's thresholds and tested north-up maps for all fourteen giant spawn sites.
5. [x] Saved Lucian Revald, Joan Jetty, the Pocket Vendor, A Brittle Skeleton and Loomingwood Minotaur Legionnaire. Checked the fourteen pilots at seven widths, including short pages, long titles, spoilers, sorted offers and multiple copies.
6. [x] Defined ownership, regeneration and recovery checks for the local pilot. A rebuild against the consolidated history produces zero edits. Do not schedule bot publication from these local sources.

### Still open before wider character rollout

- [ ] Verify Soluna's timing and player advice in a real raid. Distinguish tactics from script thresholds. Check summons, immunities, cast conditions, triggers and special attacks before extending ability summaries. Retain the shared AbilityLink table convention until a second verified case justifies another component.
- [ ] Investigate Ghost of Plaxitheris after Find The Hider, Kio the Darkbringer after Changing the Lighthouse, and the three Azure Guard identities across two factions. Verify access, changes of appearance and actual changes in hostility independently. Exercise a genuinely missing portrait and a nonstandard quest trigger. Compare phone, keyboard and desktop behavior.
- [ ] Check patrol paths, elevation and zoomed map behavior before adding terrain to more enemies. Compare with the eight-zone skeleton list and check whether multiple maps add navigation value. Check conditional loot by copy and game state before sharing results between identities.
- [ ] Verify reverse quest, faction, ability and recipe relationships in both directions. Reconcile local pilot templates with the managed generator, test a changed game export and repeat recovery with media before any live deployment. Keep contributor guides outside bot management.

### Character reference collection

- [x] Inventory 969 export identities by stable key. Audit rendered return links, including item and quest intermediaries. See [review instructions and evidence](character-articles.md#reference-collection-review-build-27322019).
- [x] Check nine locators, four sets of maps and a player-placed vendor. Validate all 307 grouped sites against the four tables. Exercise the eight-zone selector, keyboard input, image fallback, no-image card and script-free layout.
- [x] Review all fourteen layouts at desktop and phone sizes. Add nine reviewed in-game photos to the original four. Check full-party timer labels and the two quest gates against the export.
- [ ] Photograph the Pocket Vendor in a genuinely furnished room. Check both sets and the five extra offers. Keep the placement explanation instead of a fixed map pin.
- [ ] Recheck the arena in play and verify the external map client after deployment. Confirm patrols and elevation before extending the projection. Double-check variant hostility in play.
- [ ] Continue the individual lore and combat review. Prioritize conditional loot, shared spawns and useful return paths over generic directory backlinks. Check the key and church route from The Mathers' Demise. Keep the raid, ownership and recovery work above open until independently verified.

## From pilots to connected articles

Work in dependency order within each track. A successful preview does not authorize publication.

1. **Finish character reading paths.** Heading, map camera, dense pin and arena layout checks are recorded in [the review](connected-review.md). Prioritize loot grouping, ability effects, Pocket Vendor placement photography and Soluna in play. Keep unresolved encounter cases above.
2. **Protect authorship.** The scalar stat rehearsal preserved a signed-in edit on a fresh instance. Separate reusable game facts from editorial decisions and prose. Integrate with managed generation, test independent contributor edits, stale data and rollback. Document shared components and test relationship lookups with actual journeys through quests, vendors, drops, abilities, crafting and factions.
3. **Review a connected batch.** Start in Fernalla's Revival Plains. Follow the giant to related creatures, quests, blood, wax and faction context. Continue through Vitheo's Watch and the Elderstone Mines. Check environmental photos, floors, access, return trips and phase changes. Keep the revision holds above.
4. **Review the article comparisons.** The seven excerpts are historical. Review the saved Mathers route before expanding it. Preserve player walkthroughs and credits, quality variants, coordinates, old anchors and hover behaviour. Check changes to the common styles against character pages. Leave contributor equipment guides alone.
5. **Rehearse release.** Repeat the mirror comparison at release, reconcile credits and local edits, test clean installation and recovery on a disposable clone, signed-in editing, anonymous reading, host limits, performance and small reversible batches. Live changes require a separate decision.

## Work sequence after the ranked source review

1. Reconcile the Journal inventory above. Track runtime calls, public-only content, file credits and rollback separately from visual sign-off. Rehearse on an isolated wiki before proposing a release.
2. Review The Life Flame, The Lost Soul and the oven exchange as different shapes of quest. Distinguish prerequisites, unordered collections, journeys, alternative outcomes and repeatable trades. Preserve the journal wording, map links, dialogue and contributor instructions. Never infer a mandatory order from a numbered list.
3. Reuse acquisition rows in walkthroughs. Rank comparable rates before folding. Preserve restrictions and link the full list. Audit reverse relationships for ingredients, trades, upgrades, quest objectives, keys, activation and housing before generating Uses. Verify consumption, quantities, buy prices and access separately.
4. Check phone rewards and repeatability before opening details, universal class eligibility, repeated conditions, dialogue controls and map labels. Review dense maps with keyboard and touch, including the 87-site case. Record shared component rules alongside the drafts.
5. Exercise a complete path from the Journal through a quest, an item, a character and a zone and back. Verify editorial changes survive refresh. Keep lore grounded in dialogue, books, item descriptions and scene evidence. Resume the scene queue and character exceptions above only after their review gates.

### Isolated Journal rehearsal against Quests revision 69217

The second 459-title inventory matched the initial counts. A fresh local MediaWiki on loopback port 18765 started with 17 pinned public text revisions. The trial added the five new components above, replaced QuestList, Quests and Quest data/Infobox, and appended just reader-navigation to the public gadget list. Keep the four shared modules Links data, GameData, Icon and Link at public revisions for further testing. Neither additional local gadget registrations nor a data refresh was necessary for the tested Journal content.

Run `python wiki-dev/check_journal_stage.py PORT ORIGINAL_WIKITEXT REPORT.json` with that isolated stage and wiki-dev running. This read-only check compares normalized names, actions, rewards and zone labels and reports possible lost anchors and quest names. It checks keyboard and touch area selection, broadening a search, and script-free links. All three widths returned 201 rows and 48 area entries. Purge Quests after media import. The first cached parse still had missing thumbnails.

The rehearsal reversed the text changes and checked all 22 original texts or missing titles. The 437 images were test fixtures in an isolated volume. Public media requests returned different bytes for some files and hit rate limits. Local copies filled gaps. Do not publish these test files. Stop the isolated project after testing.

### Second rehearsal and release holds

Run `python wiki-dev/journal_candidate.py FRESH_BASELINE.json NEW_BUNDLE.json` after the baseline check. It verifies the target revisions, reads pinned originals and appends only the reader-navigation entry. Keep the bundle private for review and rollback. Recheck all dependencies and media before use.

The second isolated install and reversal covered five creations and four edits. The candidate kept both categories and the Arc_Quests jump to Arc Quests. The 201 rows, 48 area entries and section targets survived. Expansion was 836,284 of 4,194,304 bytes. Chromium desktop and WebKit phone reached the Mathers walkthrough from search, returned to the Journal and opened Braided Belt's tooltip. Include the public ItemTooltip dependencies when constructing the fixture. Verify actual image decoding after import. A fresh server render cleared stale broken image markup. The disposable instance is stopped.

A Dying Wish uses four numbered articles. The Valarro spelling points to Valorro. Soluna's Flameblade redirects to Soluna's Celestial Blade. The unnumbered Sivakayan Intel for Kilkay distinguishes the spymaster, marching orders and Ealdred's journal. Keep the ambiguous Securing Port Azure label out until a contributor identifies its objective. Preserve Bellwain unchanged.

### Journal review after the copy changes

The Journal and both Mathers quests omit generic spoiler warnings. The landing page and optional character story sections are separate editorial decisions. Keep straight quotes and apostrophes in all new reader copy.

The refreshed nine-page text candidate passed the isolated stage at 1440, 390 and script-free 320. The 201 rows, 48 areas, two categories and old section targets survived. Expansion was 836,244 of 4,194,304 bytes locally. The check now follows the Mathers result back to the Journal and focuses the Braided Belt text link for its tooltip. The icon wrapper uses display:contents. Reversal restored all nine prior texts or absent titles and the isolated instance was stopped.

Run `python wiki-dev/journal_media.py CANDIDATE PILOT FIELD RETAKES RESPONSES NEW_REPORT` with the capture directories from the asset checklist. RESPONSES holds the public downloads under file titles with spaces replaced by underscores. Keep downloads and the report outside the repository. Review the report for missing responses.

- All 17 local files matched the reviewed sources. Eleven are in-game captures, five are exported map textures and one comes from the interactive map gallery. The gallery overhead was generated in project commit cf18e74b0. Include source descriptions with uploads. No separate third-party contributor or outstanding permission request was identified.
- Keep the 192 matching public files and descriptions. All 228 other public responses decoded at the reported dimensions. Only 34 matched the published SHA-1. All 194 other downloads were smaller than the stored files. Sampled responses reported Cloudflare Polish with the corresponding original byte counts. Treat delivery hashes separately from archive hashes. Keep public files and descriptions in place. No hash reconciliation is required to reference them.

Across the 228, 174 responses matched wiki-dev byte for byte and 16 more matched after decoding. A visual comparison of the other 38 icon pairs found the same subjects, with differences including baked-in frames and image dimensions. Check framing in the final host skin. Never use an optimized response as a byte-exact rollback copy.
- The isolated stage still used fixture images. Test the final media mix on the intended host, including image decoding, deferred loading, accessibility, parser and request limits. Refresh the baseline and repeat rollback before proposing publication.

### Connected review status

The [design guide](article-design.md) and [component contract](drafts/README.md) separate shared decisions from experiments. The four saved Mathers pages are local editorial pilots. Use `python wiki-dev/preview_hubs.py --mathers plan SNAPSHOT`, then apply or rollback with the same snapshot. Install character profiles first. Reverse dependent changes in reverse order. The plan checks local source hashes. [Review metadata](mathers/review.json) identifies the public contributor revisions used for comparison and walkthrough text. Preserve their edit history and attribution. An unexpected local edit requires reconciliation.

Eight paths in `python wiki-dev/check_article_paths.py` cover desktop and phone, including Journal → quest → letter → Brice → Blacksalt → Journal and key → Part 2 → Acceptor → key. The four pages also have 320px checks for clipped infoboxes and steps. Both Mathers quests use Template:Quest profile. Gallery proposals call the same component, with the same TemplateStyles and mobile disclosure. The four saved pages are captured directly. The profile keeps progression links and shows rewards and repeatability before expansion. Test with scripts disabled as well. The pilot uses the existing profile gadget registration. Keep this bundle out of the Journal release. Both saved items and the ten other item proposals now use Template:Item profile. Template:Item sources owns the item-page vendor, drop and container lists. The Mathers Note supplies a reviewed landmark link. Keep walkthrough excerpts separate until QuestData can pass structured records to the renderer without losing its selection rules.

The pilot preserves the game tooltips and uses existing data helpers for drops, coordinates, spawn and respawn values. The named source, card fields and editorial directions still need review after export changes. Both Mathers tooltips now read the same item record as their cards. Run `python wiki-dev/check_item_refresh.py` against wiki-dev to change and restore the Old Church Key description in the parser sandbox with an independent edit to the directions. No revisions are saved. The local unit suite also checks conflicts at plan, apply and rollback. Before wider use, compare complete source sets against a changed build, check new kinds of items and verify fallback behaviour. Keep this independent of Journal release. The [scene queue](zone-inventory.md) remains at twelve illustrated scenes and fourteen character pilots.
