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
- The six selected overviews are available locally. All six pilot articles have annotated maps. Keep variable marker counts, a north indicator and a shared tooltip layout. Review the dark terrain margins around Glowmere and the new approach photographs before requesting another batch. Pilot filenames and selection order are recorded in seed_landscapes.py. Retain the matching capture directories separately.
- The desktop and phone checks follow the island through Alice’s quest and character back to the island, then Plaxitheris to Eye of Plaxitheris. A separate path follows the Journal to Braided Belt and the Items search. Static navigation also passes. Keep contributor equipment guides outside this work.
- The local signed-in section editors opened for Zones, Quests and Stowaway’s Step without saving. The parity sample covers seven pages and 24 targets. It cannot certify every skin state. The final preview plan contained no remaining edits.

## Next review

Check the six articles against current editor versions and compare the pictures side by side. Keep the current files until the corresponding decisions are recorded. Review packed marker groups on a physical phone, signed-in mobile editing, parser budgets and a rollback rehearsal on a disposable mirror before public rollout. Keep quest step photos pending an approved entrance view. Verify the zone conversion before closing its parent task 8.4. Archive the parent before archiving the child. No production deployment is part of this preview.


## Multi-zone quest review

The December preview covers 201 game keys, 327 distinct quest and scene pairs, 46 scenes with quests and 44 zone articles. Ninety quests span multiple scenes. The pilot has six portal unlocks without standalone walkthroughs. One record has no supported location. See [location evidence and review procedure](quest-locations.md).

All 46 Explorer counts were checked against actual visible Journal entries at 1440 and 390 pixels. The article sweep covered all 44 page titles, including shared pages. A trial with full cards per visit produced about 1.2 MB of parsed HTML. The shared-card approach reduced that to about 750 KB before compression. Check the rendered size and Lua memory after future exports, especially on articles that use additional modules.

Next, review disputed objectives in their walkthroughs. Add a location only when it changes what a player can do there. Keep the existing area selector and search. No new location filters or separate quest lists are planned.

## Reader review after the Bonepits pilot

The [reader navigation change](../../openspec/changes/unify-wiki-reader-navigation/tasks.md) tracks the cross-page work. The next editorial decision is which photographs to keep. Compare existing images and record exact takes before expanding the six articles. The Bonepits now has three encounter photos, a north-up map and both exit links. Its Skeleton Captain has one eligible spawn at X 36, Z 435. The three other records have zero probability. Check this again after a patch. The front-facing Captain retake keeps the torch and both guards in frame. Check facing as well as subject visibility before selecting NPC shots. The Apparition retake shows the lit brazier, statue and surrounding floor. Compare both retakes with the originals before publication.

All six annotated maps now share red shields for 11 bosses, gold circles for six places and teal squares for entrances. Port Azure has no boss stops. Check the same shapes and numbering in keys and photo captions when adding a zone. The local asset check covers 99 files across maps and six photographic batches. Keep the optional no-map opening for future articles without verified terrain.

The second browser journey goes from Hidden Hills through The Bonepits, Clearing the Bonepits, An Apparition of Sivakaya, Ritual Stone, William Cardigo and Sivakrux to A Key to Vitheo's Rest and the tomb. This tests navigation. Players can obtain a Sivakrux elsewhere. The key quest still links to Aquilimar Guild through game data. No matching public article was found. Review the faction identity with editors before creating a page or redirect.

The original local audit checked 97 derived assets and 29 rendered pages with 117 distinct transclusions and 663 image references. Six optional screenshot probes used existing renders or icons. The Journal used 39.8% of local Lua memory and 19.9% of post-expand include size. Explorer used 28.6% and 11.8%. Recheck with every export. Missing public pages were imported only into empty slots. The Dazzle file redirect needs its Coma icon target. Refresh link tables for imported redirects before testing.

The Captain retake brought the asset set to 98. The browser runs passed at 390 and 1440 pixels, layout at seven widths, and static navigation with scripts disabled. The seven-page parity sample passed. A second plan was empty. These checks cover an existing populated mirror. Rebuilding a disposable mirror, deliberately interrupting and rolling back writes, comparing public revisions and testing real phones are still outstanding.
