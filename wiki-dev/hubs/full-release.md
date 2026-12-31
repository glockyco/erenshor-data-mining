# Full wiki release review

The owner approved supervised publication of the rehearsed candidate on 20 December 2026. All eight batches were saved by 21 December 2026. The [roadmap](../../ROADMAP.md) defines scope. The [Journal rehearsal](journal-release.md) covers just one part of this release.

See [release operations](release-operations.md) for the frozen bundle, read-only production plan, private integrated rehearsal, recovery and browser checkpoints. The older text-only rehearsal is useful for focused debugging.

## Hosted rollout

For recovery use the final hosted signature at the article gate below, not the earlier rehearsal signatures. The private hosted journal is authoritative for individual receipts, interruptions and recovery. Preserve all protection settings.

- Preflight on 20 December matched Steam public build 27450925, the extracted build and the clean database. The inventory, release review, file evidence and access report matched rehearsal. Two protected titles required browser checkpoints.
- The host throttled verification after the Bonepits terrain upload. Checked its sole file version, binary, credit text and uploader. Reconciled revision 78209 before resuming the media batch. Use the paced release client and keep writes single-attempt.
- Media passed. All 150 new uploads matched the original hashes, sizes, types and credited descriptions. Decoded 240 px previews for all 11 source groups and checked their hosted description pages. Existing hosted files remain unchanged.
- Data passed on 21 December. Verified all 22 modules and parsed Braided Belt, Alice Hewer's Necklace, Bard, A Skeleton Captain, Quests, Zones, Acceptor and Old Church Key on the host. No data errors or parser limit warnings.
- The host rejected :focus-visible in Article layout before the first component save. Verified absence and cleared that pending operation. Replaced newer focus selectors in six unpublished stylesheets. All seven local suites and twelve keyboard checks passed. Verified 356 targets and retained all 172 prior receipts. The active ordered signature is `sha256:b99d532b48f7f119ee67c6c2352913b78803766af88ab6d80b327bd1464b7e7a`. This supersedes the earlier rehearsal signature.
- The host accepted Article layout, then rejected nested min() in a grid track and overscroll-behavior. Used explicit grid widths, narrow breakpoints, bounded locator sizes and ordinary scrolling. Rechecked affected layouts, phones, touch markers and script-free pages. Confirmed all eleven component styles on the host. The current signature is `sha256:b8fd76f0a0a2395505c652709d0cadcb13922eb0f8e936f8a618187b15261a08`, superseding the earlier signatures. Preserved all 182 existing receipts at the final amendment.
- Batch 3 verified. All 69 shared components matched the release, 166 earlier articles passed hosted parser checks and Braided Belt and Alice Hewer's Necklace rendered in the signed-in browser. The journal now holds 241 receipts.
- Batch 4 verified. Read back the five gadget scripts and registration, checked all 356 targets and validated the public ResourceLoader response with node --check. It contained all five scripts. The existing item category opened without browser errors.
- At the article gate, wiki.gg rendered a.image instead of a.mw-file-description. On Port Azure a 480 px photo covered text beside a 173 px link. Added coverage for both wrappers, reran layout and touch suites and issued a separate guarded correction to Template:Reader navigation/styles.css (78370 to 78524). Verified all targets before and after the edit. The current ordered signature is `sha256:129c7bac383620df4a788f789c2fb56fa27110eca0173f54c87b64be60006d5e`. The original rollback bases are unchanged. Checked all 12 hosted zones and found no remaining photo overflow.
- Batch 5 passed. Verified 89 hosted revisions and parses, Mathers continuation and key, Joan Jetty's stock, Port Azure exits F and G, bank and auction house, and signed-out samples. Alice Hewer's Necklace retains the standard quest layout. The new profile is a Mathers pilot. Enemy mechanics comes in batch 6. The Game Data discussion link starts a new talk page. The King and Aquilimar Guild were already absent in rehearsal. The public startup registry includes all five gadgets, but a returning browser cached the former registry for up to an hour. Fresh English keyboard search selected Old Church Key.
- Batch 6 passed. Checked all 17 hosted parses and six anonymous pages. Rechecked 14 links after Enemy mechanics was created. At desktop and 390 px, verified Journal search (201 listings, three Mathers results), A Way To Erenshor rewards and Explorer (48 zones, 41 mapped, two settlements, four portals). Restored the prior map preference. Default English in a returning browser still had the previous registry. Checked fresh English (UK) startup and the default public registry separately.
- Batch 7 passed. Verified the protected stylesheet 45138 to 78542 and Erenshor Wiki 71787 to 78543 under WoWMuch, in that order. Matched both SHA-256 values before preview and both saved sources, authors and parents afterwards. MediaWiki flagged the custom h1. The homepage suppresses the default title and renders one visible h1. Checked the signed-out revision, desktop preview, artwork, links and 390 px layout. Protection remains in place.

- Batch 8 saved MediaWiki:Sidebar from 45405 to 78544. Verified all 356 targets with zero pending operations. The first signed-out homepage response still contained the previous navigation. After cache refresh, all 36 custom link labels and destinations matched on each of 15 anonymous pages. Retried three anonymous reads at a slower pace after HTTP 429. Verified the new Journal and the equipment index in the returning default English session, including keyboard navigation to Old Church Key. MediaWiki confirmed 2,990 refreshes including 206 direct link updates.

### Live reader audit

Publication complete on 21 December 2026. All 166 older articles passed again after refresh. The final read-back at 01:09 CET matched all 356 current targets, with no pending writes or reversals. Keep the final private journal and matching bundle together with the original bases and the stylesheet correction receipt.

The 122 hosted pages passed parser, image availability and gadget registration checks. The largest expansion used 27.0% on Zones. The highest Lua memory use was 43.1% on Quests. Checked the default English enemy search for Acceptor and opened Vendors, Factions and Classes after refresh. The two missing article targets remain The King and Aquilimar Guild.

The raw cross-environment comparison flagged different image names. Retain the strict comparison and investigate future differences independently.

- Wiki-dev reported 1,683 filenames and the host reported 1,723. Queried the union and resolved 342 redirects. All 2,168 distinct page and canonical file pairs matched. For example, the Solunarian Armguard icon redirect runs in opposite directions, but the file bytes match. Both environments used the same four optional screenshot fallbacks for Braided Belt, Ethereal Shell, Ritual Stone and Sivakrux.
- The host used 154 transclusions against 163 locally. Nine development modules only appeared in the local Hatnote chain on Tinkles, An Apparition of Sivakaya and Zashlyn Bloodbane.
- The Community Portal omits tasks when counts are zero. Verified zero pages for missing Erenshor quest data, script errors and unresolved Erenshor links. All other compared links matched.

## Reviewed scope and exclusions

The 20 December review used Steam build 27450925. The local refresh changed 15 data modules. The second pass found no differences across 599 generated modules. Retain the previous snapshot until rollback has been exercised.

- The broad comparison covered 13,766 titles. The reader audit covered 122 local pages and 163 transclusions. A dependency or smoke test alone does not justify replacing an article.
- The candidate contains 114 edits and 92 additions including 22 generated modules. A second inventory found no public revision changes. Preserve newer public fixes, including Bard. Both Mathers corpses change from Boss to Enemy and lose the Bosses category. All other text on those two pages matches the public revisions. Keep Bellwain, Fallen Braxonia, Brax's Plane of Elements, Ripper's Keep and site-wide Common CSS and JS out of this change set.
- Keep the public versions of all 185 divergent titles outside the candidate, including 166 reader articles, 16 maintenance categories, Common.css, Common.js and Module:Hatnote. Exclude 376 local additions, including experiments, compatibility helpers and legacy spellings. Preserve all 185 public-only titles. The public walkthrough for A Bounty on Guard Captain Kilkay illustrates why copying local pages wholesale loses information.
- The contributor manifest adds 14 maintenance categories, eight documented templates, six Lua modules and two stylesheets. The ten local Hatnote dependencies are compatibility code. Hosted parses of Tinkles, An Apparition of Sivakaya and Zashlyn Bloodbane used the public Hatnote module without script errors. Aquilimar Guild and The King were already missing. Confirm an actual destination before changing those links.
- Of 1,683 image references, four have intentional fallbacks, 1,292 match, 237 differ in stored file hashes and 150 new files match local source bytes. Of the remaining 237, 236 served images decoded to identical pixels and the current optimized Armor.png response matches the local bytes. Keep all hosted originals and credits. The 27 visual decisions are below. Following redirects resolved 337 apparent omissions. The source report proposes descriptions for six game textures, 36 gallery images, 28 terrain views and 80 screenshots. Each new description includes its source in the hosted game template.
- All seven interface targets and 347 of 349 ordinary targets passed the action checks. The administrator session passed deletion preflight for 242 additions. Repeat checks after any change. An action check on a missing title cannot guarantee actual rollback.
- Erenshor Wiki (71787) has cascading protection inherited by Template:Main page/styles.css (45138). The administrator API login has editprotected but lacks protect. Ordinary sysop-protected Main Page is a separate title. The signed-in browser offered preview and save controls on both actual titles. No edits were submitted during preflight. See batch 7 for the later administrator saves. Keep protection intact. See [MediaWiki's permission checks](https://doc.wikimedia.org/mediawiki-core/master/php/PermissionManager_8php_source.html).

## Reproduce the review

Use the project environment, a running local mirror, the clean game export and a new private RUN directory. Set the image directory variables to the corresponding capture collections. Keep credentials, raw snapshots and logs outside the repository. These commands do not publish.

```sh
python wiki-dev/mirror_audit.py --release "$RUN/inventory.json"
python wiki-dev/check_hub_dependencies.py --report "$RUN/reader.json"
python wiki-dev/release_review.py "$RUN/inventory.json" "$RUN/reader.json" "$RUN/review.json"
python wiki-dev/release_sources.py "$RUN/review.json" "$RUN/sources.json" \
  --pilot "$PILOT" --field "$FIELD" --landmarks "$LANDMARKS" --bosses "$BOSSES" \
  --retakes "$RETAKES" --profiles "$PROFILES" --guardian "$GUARDIAN"
python wiki-dev/release_lock.py "$RUN/inventory.json" "$RUN/review.json" "$RUN/sources.json"
python wiki-dev/release_access.py "$RUN/review.json" "$RUN/access.json"
```

The access check exits unsuccessfully on drift or denied actions, even when it records a second session's diagnostic results. Inspect each denial before selecting a deployment path.

## Contributor review

- Keep the route from the demo through Hidden Hills and Faerie's Brake in the Zones travel section. Soluna links to the [earlier guide](https://erenshor.wiki.gg/wiki/Special:PermanentLink/72000#Soluna_Boss_Fight) for the comparison with Vitheo, Brax and Fernalla. Treat relative difficulty as player experience.
- Preserve the Port Azure founding account, the Stowaway return trip, both routes to the key in Vitheo's Rest, Shadowtide, the Shivering Step walkthrough and the pirate ledger clue. Keep Sylvan Giant's shared spawns and the Acceptor statue qualification. For generated rosters and directories, check rendered links as well as source diffs.
- Do not copy wiki-dev's older Bard and song titles over the public corrections. Keep the public Crafting list, quest walkthroughs and newer public revisions outside the candidate. Keep the local Pirate's Ledger route note for a future item review alongside the public article. Do not copy the whole local infobox to transfer one clue.

## Media decisions

The local mirror now uses 26 project catalog originals verified against the hosted archive SHA-1 values, including the resolved targets of five aliases. Local file descriptions stayed intact. The 22 item icons now use native textures with transparency. Brax's Touch and Ethereal Rending use the 128 px artwork. Keep frames and backgrounds in Template:Icon/styles.css and Module:Erenshor/Icon. Do not reintroduce 150 px composites when seeding a mirror. The two character renders are Grizzlepaw and The Skald.

Leave Armor.png alone. An earlier response matched the 39,270 byte archive original. The current optimized response is 36,691 bytes and matches the local image exactly. Never use an optimized response as an archive backup. The private HTML comparisons retain the earlier preview images. Chromium and WebKit displayed the actual refreshed local thumbnails at 24 and 48 px on 390 and 1,000 px layouts.

A new inventory found no public changes. The 26 local file updates were the only differences. All 206 proposals, 150 file sources and credits, and reader dependencies remained identical. The access check confirmed the same two protected titles. Recheck the browser controls immediately before any authorized save.

The six game textures name their source texture. Gallery files link to the project map and name the original gallery file. Terrain and locator views credit the interactive map tiles. The 80 captures identify the game and wiki capture work. Read-only hosted parses of one example per source family displayed the source and Burgee Media notice. Avoid inferring personal authorship from an upload account. The [developer announcement](https://store.steampowered.com/news/app/2382520/view/6652451880916886397) endorses the official wiki. The [game template](https://erenshor.wiki.gg/wiki/Template:License/Game) supplies attribution. The project owner confirmed Brian supports this use of Erenshor content on the wiki. Keep the credits and restrict this decision to the wiki.

The [release lock](release-lock.json) records content fingerprints of the reviewed revisions and proposals, retained targets and hashes, new file identities and credits, and the four hosted license revisions. Rebuild the inputs before checking it. Investigate differences against public revisions and rerun affected rehearsals before updating reviewed signatures with release_lock.decisions. Keep raw article text, image responses and backups private. A matching lock does not authorize publication.

## Pre-publication rehearsal

The private release contains 356 operations across eight batches. The hosted plan matched 114 edit bases, 92 absent page titles and 150 absent file titles. The API access report has two known cascading restrictions. The private command journal is distinct from the hosted plan. Never reuse revision IDs across origins.

The first integrated run paused at the media boundary, resumed and verified all 356 writes. Seven reader suites and 166 additional article parses passed before reversal. An anonymous refresh failed to confirm a batch. The authenticated refresh completed and the workflow now checks acknowledgements. Rollback restored the 114 original sources and removed all 242 additions from the current namespace. Deleted history remains on the disposable mirror.

### Integrated acceptance on 20 December

The second run used the batch CLI throughout. The final run moved helper modules and templates ahead of existing consumers. Only the order and ranks changed. All three journals matched their respective deployment sequences in both directions. This rehearsal predates the hosted CSS changes. Its historical signature was `sha256:e530902a96b9a3d9f46823e3c37e56dbfa683df93357469f13d3fd69458088b3`.

- Verified all 356 receipts and confirmed refresh responses for 3,181 pages. The 166 older articles passed immediately after the components batch and again after the full rollout.
- All seven suites passed. Compared 122 readers, 163 transclusions and 1,683 image references with wiki-dev. The same four optional images used infobox fallbacks. Checked the homepage, Journal search, The Mathers' Demise, Port Azure and Acceptor at 390 px in WebKit and 1,280 px in Chromium. The separate wiki-dev dependency report still matched.
- Reversed all eight batches, refreshed 3,089 pages and verified 114 restored texts and 242 absent additions. No pending receipts remained. This checks current content and file presence. It does not rewind revision history.
- The final hosted read-only check matched all 356 original targets. The private wiki used one local administrator. Production uses separate accounts and two protected browser saves. Actual hosted writes, cache propagation and gadget delivery still need verification during the authorized rollout.

## Earlier rehearsal results

On 20 December, the disposable text mirror started from the public revisions for all 206 target titles, with new titles absent. It reused wiki-dev media and local runtime helpers. Applied all 206 changes, refreshed 3,000 detail pages, verified the resulting text, ran all seven checks below, reversed the changes and verified every original or absence. The 122 readers had the same links, red links, dependencies and image consumers as wiki-dev.

Additional checks covered 89 articles and 77 song, note and skill book pages. Stats needs the public Template:MarginNote and Template:MarginNote/styles.css. Include both when seeding the baseline. All 166 parses passed with those dependencies present.

A second empty loopback wiki accepted all 150 verified binaries with draft descriptions. Checked hashes and file text after upload, checked revision and file identity before removal and confirmed all titles and binaries absent afterwards. The hosted MediaWiki:Licenses and Template:License/doc specify `{{License|Game|source=...}}` for Erenshor content. This test did not simulate production file caches or apply a license to any hosted content.

## Before and during an authorized release

1. Recheck the game build, public revisions, media hashes, contributor changes and account permissions. Confirm the lock and the exact ordered signature. If anything changes, review the differences and rehearse the revised candidate before proceeding.
2. Obtain explicit approval. Follow the [batch gates](release-operations.md#hosted-release-only-after-explicit-approval) one at a time. Preserve Bellwain, protected stories and existing hosted media. Leave local compatibility code and draft galleries out.
3. Check signed-in and anonymous readers, hosted caches and gadget delivery. Verify both protected browser receipts. Stop on any conflict or regression. Use the private journal to reverse affected batches in reverse order when authorized.

## Earlier text-only rehearsal

Use a separate loopback mirror seeded with the public text for every target, including absence for new titles. Use only a disposable local wiki. Keep the public gadget registration as the starting point. The review and snapshot contain complete text. The release script validates the origin and baseline, checks each local revision before editing and records every written revision. Rollback removes additions and restores edits in reverse order.

```sh
export WIKI_READER_PORT=18781
python wiki-dev/rehearse_release.py plan "$WIKI_READER_PORT" "$RUN/review.json" "$RUN/stage.json"
python wiki-dev/rehearse_release.py apply "$WIKI_READER_PORT" "$RUN/review.json" "$RUN/stage.json"
python wiki-dev/check_hub_dependencies.py --port "$WIKI_READER_PORT" --report "$RUN/stage-readers.json" --compare "$RUN/reader.json"
python wiki-dev/check_quest_areas.py --port "$WIKI_READER_PORT"
python wiki-dev/check_hubs.py --port "$WIKI_READER_PORT"
python wiki-dev/check_people.py
python wiki-dev/check_zone_touch.py
python wiki-dev/check_profiles.py
python wiki-dev/check_article_paths.py
python wiki-dev/rehearse_release.py rollback "$WIKI_READER_PORT" "$RUN/review.json" "$RUN/stage.json"
```

If a large gallery times out, check the last saved revision before retrying. The server may finish rendering after the client disconnects. Stop on any unknown revision. This procedure exercises text changes on existing media. Use the integrated workflow above for release acceptance.
