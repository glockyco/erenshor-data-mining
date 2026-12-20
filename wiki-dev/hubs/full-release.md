# Full wiki release review

Private preparation only. Keep the public wiki unchanged until explicit approval. The [roadmap](roadmap.md) defines scope. The [Journal rehearsal](journal-release.md) covers just one part of this release.

## Baseline and open decisions

The 20 December review used Steam build 27450925. The local refresh changed 15 data modules. The second pass found no differences across 599 generated modules. Retain the previous snapshot until rollback has been exercised.

- The broad comparison covered 13,766 titles. The reader audit covered 98 local pages and 163 transclusions. A dependency or smoke test alone does not justify replacing an article.
- Review 113 edits and 62 additions including 22 generated modules. Compare every diff against current contributor revisions. Preserve newer public fixes, including Bard. Keep Bellwain, Fallen Braxonia, Brax's Plane of Elements, Ripper's Keep and site-wide Common CSS and JS out of this change set.
- Reconcile the remaining non-file differences separately. Check 186 divergent titles for missed work and 406 local additions for reader content versus fixtures. Keep 185 public-only titles. The public walkthrough for A Bounty on Guard Captain Kilkay illustrates why copying local pages wholesale loses information.
- Check ten runtime dependencies against hosted equivalents. Resolve 24 absent link targets, including the Game Data maintenance links. Aquilimar Guild and The King were already missing. Confirm an actual destination before changing those links.
- Of 1,680 image references, four have intentional fallbacks, 1,264 match, 262 need comparison and 150 new files match local source bytes. Preserve hosted originals and credits by default. Following redirects resolved 337 apparent omissions. Document authorship, rights and descriptions before including new files.
- All seven interface targets and 316 of 318 ordinary targets passed the action checks. The administrator session passed deletion preflight for 212 additions. Repeat checks after any change. An action check on a missing title cannot guarantee actual rollback.
- Erenshor Wiki (71787) has cascading protection inherited by Template:Main page/styles.css (45138). The administrator API login has editprotected but lacks protect. Ordinary sysop-protected Main Page is a separate title. Verify the two actual targets with an authorized browser login without saving. Keep protection intact. See [MediaWiki's permission checks](https://doc.wikimedia.org/mediawiki-core/master/php/PermissionManager_8php_source.html).

## Reproduce the review

Use the project environment, a running local mirror, the clean game export and a new private RUN directory. Set the image directory variables to the corresponding capture collections. Keep credentials, raw snapshots and logs outside the repository. These commands do not publish.

```sh
python wiki-dev/mirror_audit.py --release "$RUN/inventory.json"
python wiki-dev/check_hub_dependencies.py --report "$RUN/reader.json"
python wiki-dev/release_review.py "$RUN/inventory.json" "$RUN/reader.json" "$RUN/review.json"
python wiki-dev/release_sources.py "$RUN/review.json" "$RUN/sources.json" \
  --pilot "$PILOT" --field "$FIELD" --landmarks "$LANDMARKS" --bosses "$BOSSES" \
  --retakes "$RETAKES" --profiles "$PROFILES" --guardian "$GUARDIAN"
python wiki-dev/release_access.py "$RUN/review.json" "$RUN/access.json"
```

The access check exits unsuccessfully on drift or denied actions, even when it records a second session's diagnostic results. Inspect each denial before selecting a deployment path.

## Integrated rehearsal still required

1. Freeze a reviewed allowlist with public base revisions, media hashes, contributor merges and rollback content. Keep draft galleries separate. Check the game build again.
2. Seed a separate private stack from the public originals. Apply approved media, data, shared components and registrations before their dependent articles and navigation. Verify older consumers after each batch.
3. Exercise the homepage, sidebar, directories and cross-links into the twelve illustrated zones, fourteen profiles and four Mathers articles. Include classes, item browsing, mechanics, services, contributor resources, older articles and signed-out readers. Measure parser limits, missing images, redirects, cache behavior, no-script navigation and narrow layouts.
4. Reverse the batches and compare restored text, files and registrations with the baseline. Stop on concurrent changes. Recheck permissions and revisions immediately before requesting release approval. Reserve actual hosted cache and delivery checks for the approved rollout.
