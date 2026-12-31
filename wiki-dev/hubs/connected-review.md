# Connected article review

Historical review baseline. See the [active roadmap](../../ROADMAP.md) for published scope and the next checks.

Build 27322019, wiki-dev only. Run the scripts below from the repository root in the project environment. Keep private snapshots and browser images outside Git.

The [full article gallery](drafts/README.md) supersedes the earlier excerpt previews for item and quest design. Keep the source checks below for migration.

## Reader checks

- Run `python wiki-dev/check_profiles.py`. The 14 pilots include nine single locators, four sets of area maps and one placed vendor. Narrow viewports now check individual words in spawn headings. A table can fit the viewport while splitting a label.
- Each of the 15 area maps preserves the character selection and passes the camera for its own terrain crop. The main link keeps the complete selection. Checks compare all 307 projected sites with the saved links. Verify the deployed external client separately, including the sidebar, zoom limits and returning to the wiki.
- On a 320px screen the 87-site Faerie’s Brake map had 57 pins touching another pin. After reducing the diameter, 37 still overlap. Preserve exact coordinates. Use the count beside each zone and open the interactive map for detail. Soluna’s locator now includes the junction west of the platform. Check actual traversal in game.
- Run `python wiki-dev/check_article_paths.py` against the seeded local wiki. The six paths use visible article links on Chromium desktop and WebKit phone. They cover the giant through the candle, Tangle’s collapsed caster list, vendor stock and standing, player housing, Brice’s note and a summoning recipe. Continue with reciprocal links for quest branches, triggered summons and characters who change faction.
- Tangle’s charge is 75 ticks, or 1.25 seconds. The generator now rounds to 1.3 like the tooltip. Checked the complete set of generated spells. Refreshed only the cast time on Tangle, Envenomed Arrow, Sever, Blessed Quiver, Ionize, Static Invocation, Synchrotron Burst, Targeted Gust and Targeted Windstorm in wiki-dev. Verified each saved ability and tooltip agree.

## Comparing saved profiles across builds

Use `python wiki-dev/profile_refresh.py --previous-db SAVED/erenshor-main.sqlite` after rebuilding the clean database. The tool reads the actual wiki-dev articles, checks pinned article identities independently of optional map keys, and compares scalar fields generated from each export. A second merge must be identical and reversing a delta must restore the exact current text. It never writes to the wiki. A conflict requires editorial review. The previous snapshot procedure below is for checking migration originals.

## Authorship and release

Run `python wiki-dev/profile_refresh.py PATH_TO_CONSOLIDATED_SNAPSHOT` to compare a reviewed source with the current character generator. Run `python -m unittest discover -s wiki-dev -p 'test_profile_refresh.py'` to exercise edits and rollback. Keep the last generated fields separate from the last saved page. Using the merged page as the next generator baseline can erase an independent change during rollback.

This rehearsal handles 14 scalar combat fields only. An unknown identity, duplicate template, duplicate field or competing change requires review. It does not publish. Leave prose, role, links, location, photos, levels, dialogue and drop tables outside that refresh. Retain strict revision checks on preview snapshots. Before integrating, exercise a real build change beyond the single simulated health delta.

### Disposable character installation

A fresh local MediaWiki installation with separate database, image and runtime volumes received the reviewed originals and their template dependencies. It had no imported gallery. The installer stopped after four checkpointed writes. Resuming the same plan restored the expected articles and dependencies. Checked all 23 results and then compared all 23 original texts or missing titles after rollback.

A second application exercised a signed-in addition to Acceptor. After logging in again, obtain a fresh edit token. A simulated one-point health change and its reversal preserved the note byte for byte. Attempting to roll back the pre-note snapshot failed the revision guard as intended. All fourteen articles rendered anonymously without Lua errors. The isolated project was stopped. Repeat with full media, credits and a changed export before release.

### Mirror inventory

The public revision comparison found 3,435 matching main or category pages and 249 differences. Of the 1,012 file conflicts, 232 have two differing binaries, 777 have a local binary only and three have a public binary only. Separately, 3,935 equal binaries have differing description revisions. Preserve credits and check redirects before resolving them. Construction.svg, Disambig gray.svg and Site-favicon.ico were absent locally. The comparison preceded the new local arena terrain upload and nine cast-time updates. Repeat it against the release candidate.

## Scouting decisions

These are leads from the scene export and scouting frames. Confirm access in play. A usable trigger does not establish an unconditional return route.

- **Fernalla’s Revival Plains**. Frame 11 gives a clear line from the trees toward the smoke. Frame 08 is a second candidate. Reject the cropped figure in 18. Check Gruhglor at X 805, Z 1059 and all six outgoing transitions, including the portal. Keep the giant’s 13 sites separate from its one Silkengrass site. Confirm shared spawns and patrols before recommending a route.
- **Vitheo’s Watch**. Frame 01 shows the approach, 17 shows the tents and 11 is obstructed. Verify Yarren at X 415, Z 129 at night. Check both the Faerie’s Brake and Old Krakengard transitions. Photograph the Lost Sea Giant King, Old Brackey and Sagan Ilth. The four Skeleton Captain rows with zero chance need separate trigger evidence.
- **The Elderstone Mines**. Frame 18 shows the crystals but the paths are dark. Reframe with local fill. The Orator at Y −58 and Slumbering Queen at Y −144 warrant a vertical route check. Verify transitions to Rottenfoot and Blacksalt Strand. Check the Fungal Sentinel’s tier against the old list. Gloopa’s base and three triggered records share X 98, Z −725. Verify the split and which copy grants loot. Do not mark four bosses.

## Drafts for reader review

Run `python wiki-dev/hubs/drafts/render_drafts.py OUTPUT_DIRECTORY` to parse the examples in wiki-dev and capture article excerpts at 1440 and 390 pixels. The browser replaces the article in memory. No edit requests are sent.

Review the sources and uses together for blood and wax. Compare the key with the letter, where the full text matters. Keep all equipment qualities accessible beyond the standard hatchet preview. Compare a hidden start, an alternate completion and a two-brazier encounter. These excerpts are layout studies. Preserve existing walkthroughs, optional dialogue, spoiler controls, quest chains, map links, prices and reward conditions before any replacement. The next comparison needs a genuinely branching quest and raid access.

### Dense spawn maps

Maps with more than 20 sites now offer Enlarge map in wiki-dev. The native scroll region opens on the pin-centred view containing the most sites, keeps the map link, and supports keyboard navigation. Fit map restores the overview. Without script, the original map and site count remain. At 320px in Chromium and WebKit the 87-site Brake map had 54 pins within seven pixels of another in the overview and 22 in the enlarged view. This measure includes the outline. Nearby sites can still coincide. Never jitter their coordinates. Ground detail is limited by the 600px thumbnail.
