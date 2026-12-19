# Reader experience rollout

Review local changes in small batches. Keep page history, contributor prose and attribution. A successful preview is not permission to publish.

## Decisions and acceptance checks

1. **One directory per subject.** The home tiles lead to Zones and Quests while illustrated articles link to drafts. Promote Explorer and the Journal at the established titles. Preserve section links and redirect the four review URLs. Retire the duplicate implementations and generic guides index link. Test from the homepage, sidebar and articles.
2. **Shared foundations.** Generate Explorer data in the game export. Separate editorial content from generated facts. Share photographs, navigation and map behavior across pages. Allow different landmark and entrance counts. Check placement, clipping, touch, keyboard and plain links.
3. **Test different places.** Review Island Tomb for enclosed routes, Hidden Hills for outdoor orientation and Glowmere Grotto for dark terrain. Select a primary photograph for each, then add only distinct, useful views. Compare existing images before replacement. Stop for review before scaling up.
4. **Follow one journey.** Start on Stowaway's Step. Follow a quest to a character, the location and a reward. Check how a player returns to the directory. Test a boss and its drops independently. Improve shared article components where this reveals problems. Leave contributor equipment guides alone.
5. **Prepare a release.** Reconcile missing mirror pages with public revisions. Check generated dependencies, parser limits, signed-in editing, logged-out desktop and mobile, keyboard, cold search, static links and rollback. Review interface changes separately. See the [release checklist](README.md#before-any-live-rollout).

Record evidence and unresolved issues here as each slice is tested. Treat coverage of one game build as a snapshot. Recheck after a patch.

## Directory migration

The two canonical directories are active locally. Static HTML retains all IDs from both previous versions. The original audits found 38 distinct missing targets across the homepage, Items and Classes. All existed publicly. Importing only those missing revisions via XML resolved the red links without changing contributors’ guides. Desktop and mobile reader checks passed, including counts for 30 Journal destinations. The preview registers reader-navigation using the same gadget manifest as the normal interface workflow.

The Explorer index now belongs to the Lua export. Its placement in the generated module list must match the writer order. The unit suite caught a discrepancy here during migration. Keep this check when extending generation.

## Journal navigation

The area picker and the complete list serve different reading tasks. Keep By zone (#By_zone) and All quests (#List_of_Quests) prominent. Drop the three category shortcuts. Existing event and raid fragments still work. Both views use the same rendered rows, filters and search. Confirm the full 202 listings in the pilot snapshot survive reload and Reset. Count listings dynamically after export changes.

Following Alice Hewer’s Necklace to Braided Belt exposed a malformed outer condition in the item infobox. Assert that the rendered result has no raw parser expression as well as a usable link. Purge representative transclusions after a template update.
