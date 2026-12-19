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
- Nine articles have annotated maps. The local selection and PNG hashes are in [capture review](../../openspec/changes/capture-zone-pictures/tasks.md). Keep the original route and phase maps available.
- The desktop and phone checks follow the island through Alice’s quest and character back to the island, then Plaxitheris to Eye of Plaxitheris. A separate path follows the Journal to Braided Belt and the Items search. Static navigation also passes. Keep contributor equipment guides outside this work.
- The local signed-in section editors opened for Zones, Quests and Stowaway’s Step without saving. The parity sample covers seven pages and 24 targets. It cannot certify every skin state. The final preview plan contained no remaining edits.

## Next review

Recheck public revisions for intervening edits and confirm image decisions with editors. Review packed marker groups on a physical phone, signed-in mobile editing, parser budgets and a rollback rehearsal on a disposable mirror before public rollout. Keep quest step photos pending an approved entrance view. Verify the zone conversion before closing its parent task 8.4. Archive the parent before archiving the child. No production deployment is part of this preview.


## Multi-zone quest review

The December preview covers 201 game keys, 327 distinct quest and scene pairs, 46 scenes with quests and 44 zone articles. Ninety quests span multiple scenes. The pilot has six portal unlocks without standalone walkthroughs. One record has no supported location. See [location evidence and review procedure](quest-locations.md).

All 46 Explorer counts were checked against actual visible Journal entries at 1440 and 390 pixels. The article sweep covered all 44 page titles, including shared pages. A trial with full cards per visit produced about 1.2 MB of parsed HTML. The shared-card approach reduced that to about 750 KB before compression. Check the rendered size and Lua memory after future exports, especially on articles that use additional modules.

Next, review disputed objectives in their walkthroughs. Add a location only when it changes what a player can do there. Keep the existing area selector and search. No new location filters or separate quest lists are planned.

## Nine-zone review

The [reader navigation change](../../openspec/changes/unify-wiki-reader-navigation/tasks.md) tracks the cross-page work. Local photographs are selected pending editorial approval. Compare existing images and record exact takes before expanding the six articles. The Bonepits now has three encounter photos, a north-up map and both exit links. Its Skeleton Captain has one eligible spawn at X 36, Z 435. The three other records have zero probability. Check this again after a patch. The front-facing Captain retake keeps the torch and both guards in frame. Check facing as well as subject visibility before selecting NPC shots. The Apparition retake shows the lit brazier, statue and surrounding floor. Compare both retakes with the originals before publication.

The six originals plus Vitheo’s Rest, Plane of the Willow and Shivering Step have 36 boss stops, eight places and 26 entrance markers. Check the same shapes and numbering in keys and captions. Keep the optional opening without a map for scenes lacking verified terrain.

The second browser journey goes from Hidden Hills through The Bonepits, Clearing the Bonepits, An Apparition of Sivakaya, Ritual Stone, William Cardigo and Sivakrux to A Key to Vitheo's Rest and the tomb. This tests navigation. Players can obtain a Sivakrux elsewhere. The key quest still links to Aquilimar Guild through game data. No matching public article was found. Review the faction identity with editors before creating a page or redirect.

The current local check covers 133 assets, 31 pages, 118 transclusions and 726 image references. Recheck after each export. Chromium passed the layout, journey and static checks. WebKit with the iPhone 13 profile opened all numbered stops at device width. A second preview plan was empty. These checks cover an existing populated mirror.

## Next batch

Review all 20 new boss photographs and 38 inhabitant portraits in the three pilots before expanding. Check the visibility of Fearantula and Ilyth on a physical screen and verify the Verdant Energy keyword in play. Keep wing grouping for multi-level dungeons, phase cues for events and role groups for raids. Use check_zone_coverage.py --inventory to track the remaining 39 scenes. Scene counts include variants that can share a page. Start with Faerie’s Brake, Blacksalt Strand and Lost Cellar to follow the roads and dungeon entrance from Port Azure. Verify the exits in both directions. Continue in connected groups, reviewing phase changes, separate floors and off-map routes individually. Keep the original community material where it gives better directions. Recheck the Journal and Explorer links at each batch boundary.
