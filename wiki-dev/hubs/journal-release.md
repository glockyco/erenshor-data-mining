# Quest Journal release procedure

See the [full release review](full-release.md) for current scope, evidence, access checks and remaining publication holds.

Private review only. No public writes have been authorized. Use the [roadmap](../../ROADMAP.md) for the current build and results.

## Scope

Replace the directory at Quests and provide a way back from articles using Quest data. Keep the existing quest article bodies, legacy Quest template, Bellwain, homepage, sidebar, generated modules and shared map functions. Keep the existing public binaries and descriptions. The eleven text changes include five new pages and six edits. Use the numbered files from the review package. A general repository sync would include unrelated work.

## Rehearse locally

1. Rebuild the [inventory, candidate and media audit](rollout-history.md#earlier-journal-release-rehearsals). Check the public build against the installed Steam build and the clean database. Compare regenerated quest, prerequisite, zone and link data with the pinned modules. Resolve differences affecting the directory before proceeding.
2. Seed a separate loopback MediaWiki with the original texts, retained dependencies and public runtime templates for the linked quest, item and tooltip. Include Common and Vector skin files with the local theme shims. Use the public image responses and verified new files. Confirm file hashes against the fixtures. Purge any cached missing files and the affected pages. Check both rendered media and API metadata.
3. Run `python wiki-dev/rehearse_journal.py MODE PORT PACKAGE SNAPSHOT` with `plan` then `apply`. Keep the snapshot outside the package. Run `python wiki-dev/check_journal_stage.py PORT PACKAGE/before/10-Quests.txt REPORT.json` with the reference wiki running on 8088. Compare cold loads separately before forcing images to decode. Inspect area art, one-off and repeatable rewards, long names, narrow layouts and icon borders. Check signed-in search and ordinary item and quest rendering under TemplateSandbox.
4. Run the same rehearsal command with `rollback`. It checks local revision IDs and verifies the restored texts or absent titles. Check retained modules separately and stop the disposable instance. Never reuse its revision IDs on another wiki.

## After a separate publication decision

- Recheck the public baseline, including media and runtime templates. Stop on drift. Review contributor changes, file descriptions, rights and the current host limits. Verify the operator can upload, edit the affected namespaces, edit interface JavaScript and coordinate removal of newly created pages if needed.
- Verify the package checksums. Upload only the reviewed new files with their matching descriptions if the titles are still absent. Record revision IDs and file hashes. Confirm all thumbnails work.
- Follow the numbered text order. Use create-only for absent pages and the exact reviewed base revision for edits. Use sanitized CSS for the TemplateStyles page. Preserve unrelated gadget registrations. Record every resulting revision ID.
- Check Quests before enabling the final return link. Test logged-out and signed-in desktop and phone, keyboard and touch, no-script anchors, cross-zone search, rewards, filters, tooltip access, map destinations and return navigation. Compare host parser use, image requests and console errors. Purge stale pages and confirm through ordinary reader URLs.
- On regression, stop and reverse completed changes in descending order. Restore only where the current revision is the one just written. Preserve later contributions for manual reconciliation. Remove new pages only if unchanged and unused. Check file history and usage before any administrator removes new uploads. Never overwrite an existing original with a CDN response. Purge affected pages and recheck the restored directory, templates and gadgets.
