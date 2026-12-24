# Reader experience roadmap

## Published baseline

The [first release](full-release.md#hosted-rollout) and [homepage follow-up](rollout-history.md#homepage-major-updates-published-21-december-2026) are live. The Journal was checked on build 27450925. Earlier article reviews used 27322019. The directories cover far more entries than the illustrated articles. Keep the [rehearsals](rollout-history.md) for evidence and use [release operations](release-operations.md) for new changes.

## Wiki-dev review on 21 December 2026

- Build 27574246 matches the public branch, Steam installation, Unity project, clean database and Lua. Compared all 147 database tables against 27450925. The Brake treasure site moved from X 836, Z 367 to X 1076, Z 602. Check the external map separately. Character GUID changes did not change reviewed fields. Only the Build module changed among 599 generated modules. Applied, rolled back, replanned, reapplied and read back with zero differences on 8088. The public build remains unchanged.
- The eight passages and Yarren are saved locally. The Mathers quests use the shared quest layout, and Part 3 keeps its live text. All 15 profiles passed the two-build check. Rebuilt Yarren's two new images and verified their bytes and credit sources. Browser checks cover 28 section targets, return journeys and the three quest pages without scripts.
- [Aquilimar Guild](http://localhost:8088/index.php/Aquilimar_Guild) uses the exported faction name. Keep the different spelling on Aquilamar character links. Check the two quests and the seven NPC death entries. Run `preview_hubs.py` with `--factions` for the scoped plan, apply and rollback. Test the infobox at 320px. New articles and removals invalidate incoming article links.
- 65 unit tests passed. The reader audit covered 133 pages, 176 transclusions and 1689 image references. Four optional screenshots use fallbacks. Only The King remains unresolved on two citizen pages. No matching identity was found. Preserve the contributor attribution while looking for supporting lore.
- The read-only comparison found 16 text changes and two new images. Reconcile 237 local media differences against retained hosted originals before staging. Review the separate preview differences on Enemy mechanics, Blacksalt Strand, ZoneDirectory, Atlas, Character, Item and MapLink individually. Keep these out of the faction update. Use a new inventory, lock, attribution review and full rehearsal before any publication.

## Next work in wiki-dev

1. Before previewing, run `uv run erenshor wiki sync-interface` and compare the local articles with `python wiki-dev/mirror_audit.py`. Refresh every article that has no draft here, because old previews stay behind. Pictures can differ in checksum only, since wiki.gg recompresses downloads. Repeat the coverage check after each release. Check feedback and broken paths from the homepage first.
2. Repeat the [build checks](README.md#refresh-a-populated-local-mirror) on every patch. Rehearse a substantive field change alongside independent and conflicting contributor edits when the next export changes reader facts. Check media separately. Preserve human writing and report changed facts for review.
3. Maintain the writing and capture guide and refresh the component reference from saved articles. Exercise sparse and dense examples on phones and desktop with and without scripts. Keep the native game tooltips. Check keyboard navigation, delayed thumbnails and old anchors.
4. Follow the Mathers route from the stone house on Blacksalt Strand to Yarren in Vitheo's Watch, back to the hidden church and on to the Jaws of Sivakaya. Check the note, night meeting, key, passages, alternate sources and return trips in both directions. Keep the Mathers room distinct from the hidden church.
5. Expand by connected routes. Take Fernalla's Revival Plains and Silkengrass together for the Sylvan Giant and Nighthollow route. Then compare Elderstone and Blacksalt, Willowwatch, Loomingwood and Malaroth, then the west and raids. Keep scenes sharing an article together. Include relevant quests, items, people and maps in each review. Reassess order from player feedback and missing links after each batch.

## Evidence still needed

- [Zones](zone-inventory.md) need reachable entrances, phase and spawn identity checks. Walk both Island Tomb approaches and the underground Brake trigger. Check Fearantula and Ilyth on a physical screen. Photograph actual rare occupants.
- [Characters](character-articles.md) need Pocket Vendor photography, Soluna timing in a real raid, the Ghost and Kio phase changes, Azure Guard identities, patrols, elevation, conditional stock and loot. Separate player tactics from scripted behavior.
- [Connected articles](connected-review.md) need verified reverse links, alternate prerequisites, portal walkthroughs and the Verdant Energy keyword. Investigate The King before creating a page. Test long source lists, multi-use recipes, housing and sparse rewards.
- Repeat the [batch checks](rollout-history.md#review-each-batch) and [character checks](rollout-history.md#character-rollout-checklist) against each new candidate. Record the build and scope with results.

- Confirm disputed quest objectives and name changes with editors, and check the Journal, Explorer and an illustrated zone on physical phones.
- Zone facts to settle before their pages move to the illustrated layout: six dungeon pages disagree with the game's dungeon flag, the Mysterious Portal page covers three scenes that each need a map link, and an entrance can require a key or quest that the other entrances do not.
- Compare these portraits with the characters that players meet, and give a page its own picture through `image_name` in `mapping.json` only where they clearly differ: Guardian of Brax (fire and ice), A Lost Sea Giant (level 8 and 11), Priel Enforcer and Priel Naturalist, Pteriaped Matron and Elder, and the two Stoneman types.

## Release boundaries

Leave Bellwain alone. Hold Fallen Braxonia, Brax's Plane of Elements and Ripper's Keep for attributed review and explicit approval. Keep contributor guides outside bot management. Exclude local galleries and experiments. Start from fresh public revisions, retain redirects and media credits, verify permissions and rehearse recovery before requesting publication. Check each published batch logged out before continuing.

## Repeat the coverage check

Run `python wiki-dev/mirror_audit.py --release AUDIT.json` then `python wiki-dev/article_coverage.py AUDIT.json RELEASE.json FOLLOWUP.json --output COVERAGE.json` with completed private journals in publication order. Keep these files outside Git. A review entry and a matching public revision establish released coverage. Other pages can contain substantial contributor work. Local differences alone never authorize replacement. Review unassigned identities, redirects and shared titles separately.

The 27450925 comparison matched all 361 public revisions across both journals. Reviewed articles covered 12 of 44 zone titles, 14 of 914 character titles, 2 of 199 quest titles and 2 of 1640 item titles. The six missing quest titles are the portals of Hidden Hills, Ripper's Keep, Sands, Silkengrass, Soluna and Windwashed. Blaze Fiend (Game Piece) redirects to Blaze Fiend. Check the target's identity before changing that redirect.

## Local review after release

Yarren's [character page](http://localhost:8088/index.php/Yarren_Mathers) brings the local set to 15. The shore photograph shows his tent at dawn. The night spawn window and the time he leaves are separate checks. Test Yarren's return links from the Watch and the finale. Preserve the existing community map on the Watch and the unsealing instructions in the Jaws when reviewing those zones.

The [saved component reference and editorial checklist](article-design.md#compare-saved-components) cover three widths. The local Mathers route now includes Part 3 and all eight book pages. Test with `python wiki-dev/check_article_paths.py` and `python wiki-dev/check_hub_dependencies.py --port 8088 --report NEW_FILE.json`. The two bosses supplement the four regular enemies in the quest preview. The item pages show all six sources. Keep access for deeper spawns separate. Review the zone walkthroughs in play before expanding the illustrated zone set. The wiki-dev work does not change the public baseline above.
