# Full wiki deployment

Use the [review checklist](full-release.md) to rebuild the inventory, reader report, review, verified sources, access report and release lock check in a new private directory. Keep wiki-dev on 8088. All examples assume the repository root and its project Python environment.

## Read-only production plan

```sh
python wiki-dev/release_bundle.py "$RUN/bundle" "$RUN/inventory.json" "$RUN/review.json" "$RUN/sources.json"
python wiki-dev/deploy_release.py plan "$RUN/bundle" "$RUN/hosted.json" --hosted
python wiki-dev/deploy_release.py check "$RUN/bundle" "$RUN/hosted.json" --hosted
```

These commands read hosted content and write private local files. The bundle contains the exact previous text, proposals, source credits and the reviewed binaries. Its plan lists titles, order, roles, public revision IDs, file hashes and the signature of the ordered changes. Store the bundle and both journals outside the checkout with restricted access. Never put credentials or browser session data in a bundle. Review the diff again if a single base changes. Keep the first release lock and journals as historical evidence. Build each new review from the current public state. Verify previous receipts against fresh revision IDs before advancing a review base. Inspect any intervening edits and preserve contributor work.

The access report should show only the two known cascading restrictions. Inspect any other denial before proceeding. Recheck Steam's public build, the export and the database. Repeat the inventory and lock check just before approval. The production plan checks all affected titles against their expected public revisions and all upload names for absence. A successfully generated plan gives no authority to publish.

## Private integrated rehearsal

Seed a disposable loopback wiki from the public revisions of every edited title. All additions must be absent, including both file descriptions and binaries. Include existing media, runtime dependencies, public Hatnote behavior or documented local compatibility modules, and both MarginNote resources. Verify the image volume is private and writable by the web server. Never seed by deleting anything from wiki-dev or the public wiki.

```sh
set -eu
export WIKI_READER_PORT=18781
stage_release() {
    python wiki-dev/deploy_release.py "$1" "$RUN/bundle" "$RUN/stage.json" --port "$WIKI_READER_PORT" "${@:2}"
}
stage_release plan
for batch in media data components gadgets articles directories homepage sidebar; do
    stage_release apply --batch "$batch"
    if [ "$batch" = components ]; then
        python wiki-dev/check_release_consumers.py "$WIKI_READER_PORT" "$RUN/bundle"
    fi
done
stage_release check
```

Run the rehearsal blocks in one Bash script. Failures must stop the script. Check the last receipt before resuming with the unfinished batch. The first legacy check runs while the original articles and navigation are still live. The second runs after the complete rollout. Within the component batch, load common Lua dependencies before the entry points, then template helpers before their consumers. For example, Character needs Directory link and Zone Navbox needs Zone directory. Review these dependencies whenever the scope changes. Reverse the order during rollback.

Require one verified receipt for each operation in the reviewed plan and no pending write before reader acceptance. The disposable mirror may already have the same files in deleted history. Only the local adapter can confirm warnings limited to deleted history after rechecking absence. Any hosted warning stops the upload.

```sh
stage_release refresh
python wiki-dev/check_hub_dependencies.py --port "$WIKI_READER_PORT" --report "$RUN/stage-readers.json" --compare "$RUN/reader.json"
python wiki-dev/check_quest_areas.py --port "$WIKI_READER_PORT"
python wiki-dev/check_hubs.py --port "$WIKI_READER_PORT"
python wiki-dev/check_people.py
python wiki-dev/check_zone_touch.py
python wiki-dev/check_profiles.py
python wiki-dev/check_article_paths.py
python wiki-dev/check_release_consumers.py "$WIKI_READER_PORT" "$RUN/bundle"
```

Record failures and stop forward progress. Reverse a complete rehearsal in this order. For partial runs start with the last batch containing a verified write.

```sh
for batch in sidebar homepage directories articles gadgets components data media; do
    stage_release rollback --batch "$batch"
done
stage_release refresh
stage_release check
```

Require equal applied and restored counts. Rollback restores previous source with new revision IDs and removes the additions from current pages and file listings. The server retains logs and deleted history. Stop the disposable stack after verification.

## Hosted release only after explicit approval

Use the exact signature from the reviewed private plan. Pass one batch per invocation. Never loop through the production batches unattended.

```sh
python wiki-dev/deploy_release.py apply "$RUN/bundle" "$RUN/hosted.json" --hosted --batch "$BATCH" --approved-manifest "$APPROVED_SIGNATURE"
```

The counts below describe the first release. Take batch sizes, directory counts and checks for later releases from their own plans and reader reports. Skip absent batches.

| Batch | First release | Verify before advancing |
| --- | ---: | --- |
| media | 150 | Check original hashes, credits, terrain, portraits and JPEG thumbnails. No replacements. |
| data | 22 | Check the build module, cross-links, quest and item data. |
| components | 69 | Confirm shared styles, Lua and templates on older pages, tooltips, class links and infoboxes. |
| gadgets | 6 | Check five scripts before registration, signed-in and signed-out loading, keyboard and no-script behavior. |
| articles | 89 | Follow the Mathers chain, check boss locations, entrances, vendor inventories and service links. |
| directories | 17 | Check 201 Journal listings, alternative rewards, Explorer markers and zone filters on phones and desktop. |
| homepage | 2 | Handle the stylesheet first and the homepage second through the browser checkpoints below. |
| sidebar | 1 | Check the landing page, navigation and contributor links as a signed-out reader. |

Use the same arguments with mode `refresh` and no batch to verify cache refresh responses when needed. This is a write-side operation. Check fresh loads on the hosted skin. Stop on missing artwork, script errors, broken links introduced by this release, unexpected protection or revision changes. Never lower protection or replace unrelated gadget definitions.

### Protected edits and recovery

The homepage batch pauses before each browser save. Use the signed-in administrator account. Confirm the current revision, compare the exact source in the private review, preview the change, then save only if authorized. Use `before` for rollback and `proposed` for forward changes. Keep the saved revision ID. Reconcile each receipt before requesting the next operation. If the homepage batch has both receipts, continue with the sidebar.

```sh
python wiki-dev/deploy_release.py acknowledge "$RUN/bundle" "$RUN/hosted.json" --hosted --title "$TITLE" --revision "$REVISION"
```

Every operation records intent before sending the request. After a timeout, wait for the server to finish and inspect the history. Never retry a pending change blindly. Acknowledge only a matching author, parent, content, saved revision and file identity. For a confirmed deletion there is no new revision, so omit the revision argument. If the write definitely never landed, use `cancel-pending` with the exact title instead. This checks the old source, hash and revision. Resume the same batch for remaining entries. Stop for manual review if the page changed in the meantime.

For an approved reversal use `rollback` in place of `apply` with the same signed-off scope and journal. Reverse one batch at a time. Browser checkpoints also apply in reverse. Creation rollback uses the administrator session. MediaWiki deletes by title and cannot atomically guarantee that no edit arrives between the final check and deletion. Check current usage before removing files, coordinate the rollback window and stop if any contributor has intervened. Recheck the journal and reader paths after refresh. A reversed release needs a fresh review before reapplication.

### Read-only hosted checks

After installing shared components, parse the existing articles before changing their content. After the last batch, compare the live pages to the private reader report. Use a fresh output filename for each comparison. Both commands take the journal lock and reject pending operations. Run them separately from writes.

```sh
python wiki-dev/check_hosted_release.py "$RUN/bundle" "$RUN/hosted.json"
python wiki-dev/check_hosted_release.py "$RUN/bundle" "$RUN/hosted.json" --compare "$RUN/reader.json" --report "$RUN/hosted-readers.json"
```

Investigate differences before accepting the result. For example, hosted Hatnote dependencies can differ from the mirror's local compatibility layer. Compare the affected pages and rendered links. Never deploy the local substitute to resolve such a difference.

Keep hosted API calls paced across actions. Read requests can back off and retry. Never automatically replay an ambiguous write. If verification fails after an upload, confirm the description revision, uploader and original hash before using the acknowledgement procedure above.

### Hosted reader checks

Check the ordinary logged-out URL as well as a signed-in session. Confirm the page revision, sidebar destinations and labels together. Matching content can still come with an older sidebar. After registration, check both the default startup registry and the served modules. Test keyboard selection in the item directory and the Mathers search on the Journal. A returning browser can have a previous startup registry for up to an hour. Recheck the same session after expiry. Do not edit the gadget definitions to clear a client cache.

Check the two protected sources against the reviewed originals and proposals. MediaWiki's source editor can append a trailing newline. Compare the full digest with the bundle after accounting for that single newline. Preview before saving. For the homepage, ensure the default title is suppressed and only one main heading is visible if the heading filter warns. Restore any editor preferences changed during review.

### Hosted stylesheet compatibility

Inspect the final hosted HTML at desktop and phone widths. MediaWiki can emit either `a.image` or `a.mw-file-description` for the same file. Check both formats in the layout suite, including in-page anchor outlines. Confirm each loaded photograph fits its link and leaves its caption readable.

Wiki-dev and the host use different CSS sanitizer builds. Use `:focus` on links and controls in TemplateStyles. Avoid `:focus-visible` and `:focus-within` there. Check the focus outline in both keyboard and touch layouts. A successful source preview alone does not establish that the stylesheet can be saved.

If the host rejects a stylesheet, stop the batch and check the title and history. Cancel a pending operation only after confirming the old revision or absence. Preserve the old bundle, its lock and its journal. Correct the source and verify the affected pages in wiki-dev. Review the diff, update the release lock, and rebuild the candidate using the original public bases. Keep the old public originals even for titles already saved.

For a reviewed correction limited to unsaved stylesheets, use this read-only preflight with one `--style` argument per corrected title.

```sh
python wiki-dev/amend_release_styles.py "$RUN/bundle" "$RUN/previous-lock.json" "$RUN/hosted.json" "$RUN/corrected-bundle" "$RUN/corrected-hosted.json" --style "$TITLE"
```

The check requires the same order, original content, credits, binaries and receipts. It rejects changes to published titles. After verifying the result use the corrected bundle and journal together for all further operations, including recovery. Archive the superseded journal. Never edit its signature in place.
