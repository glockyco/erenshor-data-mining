# Reader experience rollout

Review local changes in small batches. Keep page history, contributor prose and attribution. A successful preview is not permission to publish.

## Decisions and acceptance checks

1. **One directory per subject.** Keep home tiles and illustrated articles pointed at the canonical Zones and Quests pages. Preserve section links and redirect the four review URLs. Retire the duplicate implementations and generic guides index link. Test from the homepage, sidebar and articles.
2. **Shared foundations.** Generate Explorer data in the game export. Separate editorial content from generated facts. Share photographs, navigation and map behavior across pages. Allow different landmark and entrance counts. Check placement, clipping, touch, keyboard and plain links.
3. **Test different places.** Review Island Tomb for enclosed routes, Hidden Hills for outdoor orientation and Glowmere Grotto for dark terrain. Select a primary photograph for each, then add only distinct, useful views. Compare existing images before replacement. Stop for review before scaling up.
4. **Follow one journey.** Start on Stowaway's Step. Follow a quest to a character, the location and a reward. Check how a player returns to the directory. Test a boss and its drops independently. Improve shared article components where this reveals problems. Leave contributor equipment guides alone.
5. **Prepare a release.** Reconcile missing mirror pages with public revisions. Check generated dependencies, parser limits, signed-in editing, logged-out desktop and mobile, keyboard, cold search, static links and rollback. Review interface changes separately. See the [release checklist](README.md#before-any-live-rollout).

Record evidence and unresolved issues here as each slice is tested. Treat coverage of one game build as a snapshot. Recheck after a patch.

## Directory migration

The two canonical directories are active locally. Static HTML retains all IDs from both previous versions. The original audits found 38 distinct missing targets across the homepage, Items and Classes. All existed publicly. Importing only those missing revisions via XML resolved the red links without changing contributors’ guides. Desktop and mobile reader checks passed, including counts for 30 Journal destinations. The preview registers reader-navigation using the same gadget manifest as the normal interface workflow.

The Explorer index now belongs to the Lua export. Its placement in the generated module list must match the writer order. The unit suite caught a discrepancy here during migration. Keep this check when extending generation.

## Journal navigation

The area picker and the complete list serve different reading tasks. Keep By zone (#By_zone) and All quests (#List_of_Quests) prominent. Drop the three category shortcuts. Existing event and raid fragments still work. Both views use the same rendered rows, filters and search. The original 202 listings included a repeated quest. Confirm all unique game keys survive reload and Reset. Update the test snapshot after export changes.

Following Alice Hewer’s Necklace to Braided Belt exposed a malformed outer condition in the item infobox. Assert that the rendered result has no raw parser expression as well as a usable link. Purge representative transclusions after a template update.

## Review checkpoint

- Explorer now uses one type filter shared with the legend. Locate moves focus to the marker. Each marker opens its article. Keep off-map links below the artwork. In the reviewed export 41 positions and seven additional links account for 48 rows. Verify dark marker backgrounds after updating styles and scripts together.
- Twelve articles have annotated maps. The local selection and PNG hashes are in [capture review](../../openspec/changes/capture-zone-pictures/tasks.md). Keep the original route and phase maps available.
- The desktop and phone checks follow the island through Alice’s quest and character back to the island, then Plaxitheris to Eye of Plaxitheris. A separate path follows the Journal to Braided Belt and the Items search. Static navigation also passes. Keep contributor equipment guides outside this work.
- The local signed-in section editors opened for Zones, Quests and Stowaway’s Step without saving. The parity sample covers seven pages and 24 targets. It cannot certify every skin state. The final preview plan contained no remaining edits.

## Publication gates

Recheck public revisions for intervening edits and confirm image decisions with editors. Check packed markers on physical phones, production parser budgets and the actual release bundle on a separate staging wiki. Keep quest step photos pending an approved entrance view. Verify the zone conversion before closing its parent task 8.4. Archive the parent before archiving the child. No production deployment is part of this preview.


## Multi-zone quest review

The December preview covers 201 game keys, 327 distinct quest and scene pairs, 46 scenes with quests and 44 zone articles. Ninety quests span multiple scenes. The pilot has six portal unlocks without standalone walkthroughs. One record has no supported location. See [location evidence and review procedure](quest-locations.md).

All 46 Explorer counts were checked against actual visible Journal entries at 1440 and 390 pixels. The article sweep covered all 44 page titles, including shared pages. A trial with full cards per visit produced about 1.2 MB of parsed HTML. The shared-card approach reduced that to about 750 KB before compression. Check the rendered size and Lua memory after future exports, especially on articles that use additional modules.

Next, review disputed objectives in their walkthroughs. Add a location only when it changes what a player can do there. Keep the existing area selector and search. No new location filters or separate quest lists are planned.

## Earlier nine-zone checkpoint

The [reader navigation change](../../openspec/changes/unify-wiki-reader-navigation/tasks.md) tracks the cross-page work. Local photographs are selected pending editorial approval. Compare existing images and record exact takes before expanding the six articles. The Bonepits now has three encounter photos, a north-up map and both exit links. Its Skeleton Captain has one eligible spawn at X 36, Z 435. The three other records have zero probability. Check this again after a patch. The front-facing Captain retake keeps the torch and both guards in frame. Check facing as well as subject visibility before selecting NPC shots. The Apparition retake shows the lit brazier, statue and surrounding floor. Compare both retakes with the originals before publication.

The six originals plus Vitheo’s Rest, Plane of the Willow and Shivering Step have 36 boss stops, eight places and 26 entrance markers. Check the same shapes and numbering in keys and captions. Keep the optional opening without a map for scenes lacking verified terrain.

The second browser journey goes from Hidden Hills through The Bonepits, Clearing the Bonepits, An Apparition of Sivakaya, Ritual Stone, William Cardigo and Sivakrux to A Key to Vitheo's Rest and the tomb. This tests navigation. Players can obtain a Sivakrux elsewhere. The key quest still links to Aquilimar Guild through game data. No matching public article was found. Review the faction identity with editors before creating a page or redirect.

## Current review on build 27322019

- Twelve illustrated scenes have 47 boss markers, eleven other stops and 37 entrance markers. Their 243 curated resident entries match eligible spawns and portrait names. Use [the snapshot](reviewed-stops.json) for the scene list. The inventory still has 36 scenes to review, including variants that can share a page.
- Of 58 numbered stops, 56 have individual views. Two service pins link straight to Port Azure’s bank and auction house entries. Review the [rendered article](README.md#read-the-rendered-article-before-accepting-a-scene) before accepting another scene. The Mathers share a coastal house landmark, separate from the hidden church. Both remain ordinary enemies.
- Classes always shows all seven entries. Keep the homepage label “All classes”. Use the existing icons and anchors. Keep comparison controls out of the directory.
- Follow the pier through Alice Hewer and Alice Hewer's Necklace, the Plane of the Willow through Xjeris to Ethereal Shell, and Vitheo’s Rest through The Crypt Guardian to A Dying Wish. Four short field notes and a linked quest opening leave bot fields, dialogue and walkthrough steps in place. [Source notes](zone-sources.md) record departures from older rosters.
- The new connected group covers Faerie’s Brake, Blacksalt Strand and Lost Cellar. The wider Port Azure map shows all seven transitions, including the roads to Blacksalt Strand and Faerie’s Brake. The cellar exit returns to the city. Keep the second underground Hidden Hills trigger off the forest map until someone can reach it in play.
- All 152 reviewed assets matched local uploads. The dependency sample covered 39 pages, 124 transclusions and 921 image references. The highest observed Lua memory share was about 41% on Quests. Aquilimar Guild remains unresolved. A fresh plan contained zero changes.

- Zone, item and quest openings link to their directories through Template:Directory link. Keep the existing footer and Browse links for readers who finish the page. Check the current and legacy quest layouts on fresh mirrors.
- The [link review](README.md#check-the-links-a-reader-will-need) covers twelve articles and 57 distinct item destinations. All 57 rendered a card locally. Hover and focus opened the correct third and fourth passages. A fresh mirror needs the generated Yarren Mathers and Warming Flame articles. Both were missing from this local import and were added from the matching export.
- Compare thumbnail contrast on a physical screen. The latest review kept five new interiors. The repeat Shivering Step session showed an empty hill. Keep the existing Fearantula frame until a phase-correct capture is clearer.

## Release evidence and limits

Chromium checked seven widths from 320 to 1440 pixels, both journeys, 201 Journal listings, 46 Explorer links and static navigation. WebKit tested all twelve maps with touch emulation and expanded the longer rosters. Signed-in source editors opened without saving at 390 pixels on Port Azure, Lost Cellar, Xjeris, Classes, Quests and Zones. The fresh skin comparison passed seven pages and 24 targets. This samples specific styles. It cannot certify every wiki.gg skin state.

A fresh isolated installation on a separate port received a copy of the populated developer database and original files. The search index was rebuilt from articles after the source table failed an integrity check. The working developer index was repaired, rebuilt and checked independently. Searching for Xjeris returned the article.

The seven-change field note plan was interrupted after the first persisted revision checkpoint. Resume completed the plan. The API returned all seven expected texts. Reverse rollback restored six originals and removed the new template. This covers a populated clone and a saved checkpoint only. A timeout between a server write and its checkpoint requires revision inspection. No production recovery or clean-room content import is implied.

## Next steps and ownership

1. Have editors compare current revisions, images, spelling changes, local history and quest objectives. Verify the Verdant Energy keyword in play, the possible second forest exit and the visibility of Fearantula and Ilyth on physical screens. Keep the separate Island Tomb entrance photograph pending.
2. Run the existing conversion inventory separately from the reader preview. Keep the editor-owned openings and the canonical Explorer and Journal. Record the fate of each old field, section and link before replacing anything. Check host limits, the data contract and the interface queue. Obtain approval for exact files and revisions. Rehearse the full candidate with backups and rollback before any canary.
3. Review dependencies first, then the five article passages, then the three linked zones, then the directories and homepage. Stop on changed revisions or failed links. Keep deployed dependencies available while reverting consumers. The [release checklist](README.md#before-any-live-rollout) governs staging. Equipment guides remain with their contributors.
4. Before expanding, check the dark tomb shots at normal thumbnail size on a physical display. Walk the alternate tomb approaches in game to confirm the map-based review in zone-sources.md. For further local work follow the road to Vitheo’s Watch and Fernalla’s Revival Plains, then the Elderstone Mines. Check access conditions and separate levels individually. Keep variants together during review. Repeat the inventory after each batch.
