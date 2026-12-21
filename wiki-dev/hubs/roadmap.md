# Reader experience roadmap

## Published baseline

The [first release](full-release.md#hosted-rollout) and [homepage follow-up](rollout-history.md#homepage-major-updates-published-21-december-2026) are live. The Journal was checked on build 27450925. Earlier article reviews used 27322019. The directories cover far more entries than the illustrated articles. Keep the [rehearsals](rollout-history.md) for evidence and use [release operations](release-operations.md) for new changes.

## Next work in wiki-dev

1. Measure coverage against the public wiki, saved local sources and game identities. Separate indexed, published, reviewed, changed, missing and intentionally held pages. Check feedback and broken paths from the homepage first.
2. Compare Steam, the installed game, the extracted database and generated modules. Rehearse a changed export with a contributor edit, a conflicting edit and rollback. Check media separately. Preserve human writing and report changed facts for review.
3. Give contributors a compact writing and capture guide and a local component reference using the real articles. Exercise sparse and dense examples on phones and desktop with and without scripts. Keep the native game tooltips. Check keyboard navigation, delayed thumbnails and old anchors.
4. Follow the Mathers route from the stone house on Blacksalt Strand to Yarren in Vitheo's Watch, back to the hidden church and on to the Jaws of Sivakaya. Check the note, night meeting, key, passages, alternate sources and return trips in both directions. Keep the Mathers room distinct from the hidden church.
5. Expand by connected routes. Take Fernalla's Revival Plains and Silkengrass together for the Sylvan Giant and Nighthollow route. Then compare Elderstone and Blacksalt, Willowwatch, Loomingwood and Malaroth, then the west and raids. Keep scenes sharing an article together. Include relevant quests, items, people and maps in each review. Reassess order from player feedback and missing links after each batch.

## Evidence still needed

- [Zones](zone-inventory.md) need reachable entrances, phase and spawn identity checks. Walk both Island Tomb approaches and the underground Brake trigger. Check Fearantula and Ilyth on a physical screen. Photograph actual rare occupants.
- [Characters](character-articles.md) need Pocket Vendor photography, Soluna timing in a real raid, the Ghost and Kio phase changes, Azure Guard identities, patrols, elevation, conditional stock and loot. Separate player tactics from scripted behavior.
- [Connected articles](connected-review.md) need verified reverse links, alternate prerequisites, portal walkthroughs and the Verdant Energy keyword. Investigate The King and Aquilimar Guild before creating pages. Test long source lists, multi-use recipes, housing and sparse rewards.
- Repeat the [batch checks](rollout-history.md#review-each-batch) and [character checks](rollout-history.md#character-rollout-checklist) against each new candidate. Record the build and scope with results.

## Release boundaries

Leave Bellwain alone. Hold Fallen Braxonia, Brax's Plane of Elements and Ripper's Keep for attributed review and explicit approval. Keep contributor guides outside bot management. Exclude local galleries and experiments. Start from fresh public revisions, retain redirects and media credits, verify permissions and rehearse recovery before requesting publication. Check each published batch logged out before continuing.

## Repeat the coverage check

Run `python wiki-dev/mirror_audit.py --release AUDIT.json` then `python wiki-dev/article_coverage.py AUDIT.json RELEASE.json FOLLOWUP.json --output COVERAGE.json` with completed private journals in publication order. Keep these files outside Git. A review entry and a matching public revision establish released coverage. Other pages can contain substantial contributor work. Local differences alone never authorize replacement. Review unassigned identities, redirects and shared titles separately.

The 27450925 comparison matched all 361 public revisions across both journals. Reviewed articles covered 12 of 44 zone titles, 14 of 914 character titles, 2 of 199 quest titles and 2 of 1640 item titles. The six missing quest titles are the portals of Hidden Hills, Ripper's Keep, Sands, Silkengrass, Soluna and Windwashed. Blaze Fiend (Game Piece) redirects to Blaze Fiend. Check the target's identity before changing that redirect.

## Local review after release

Yarren's [character page](http://localhost:8088/index.php/Yarren_Mathers) brings the local set to 15. The shore photograph shows his tent at dawn. The night spawn window and the time he leaves are separate checks. Test Yarren's return links from the Watch and the finale. Preserve the existing community map on the Watch and the unsealing instructions in the Jaws when reviewing those zones.

The [saved component reference and editorial checklist](article-design.md#compare-saved-components) cover three widths. The local Mathers route now includes Part 3 and all eight book pages. Test with `python wiki-dev/check_article_paths.py` and `python wiki-dev/check_hub_dependencies.py --port 8088 --report NEW_FILE.json`. The two bosses supplement the four regular enemies in the quest preview. The item pages show all six sources. Keep access for deeper spawns separate. The pages are pending review against the new export. The wiki-dev work does not change the public baseline above.
