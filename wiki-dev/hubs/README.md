# Reader hubs in wiki-dev

Start with the [active roadmap](roadmap.md) for priorities and release boundaries.

See the [full release review](full-release.md) for published scope, live checks, recovery records and exclusions.

See [character article review](character-articles.md) for the separate fourteen-page pilot, browser checks and recovery steps.

The wikitext and TemplateStyles here are review copies of editor-owned pages. Keep them outside the bot's managed content tree. Preserve contributor attribution and page history when updating an existing wiki page. The shared templates, Lua and gadgets under `wiki/` use the repository's normal review and deployment process.

See the [reader rollout](roadmap.md) for milestones and validation evidence.

## Refresh a populated local mirror

Run from the repository root with the development environment active. Back up the database and uploads first and keep snapshots outside the repository. Use a fresh path for each plan. These steps read public data and write only to the local development stack. They are separate from publishing.

1. Run `python wiki-dev/mirror_audit.py audit.json`. Compare revision hashes for main, category and file pages and original file hashes separately. A file redirect can have text without a binary. A matching title alone does not establish parity.
2. Review missing entries. Run `python wiki-dev/fill_missing.py audit.json` for absent, unmanaged text and redirects. It checks revision IDs and absence again before importing. Run `python wiki-dev/fill_uploads.py audit.json cache` for absent originals. It checks allowed extensions and hashes and reports excluded files. Keep upload protections enabled. Review local edits and conflicts separately. Rerun the audit to check results.
3. Keep the clean database and installed Lua export before regenerating. After extraction and Lua generation, run `python wiki-dev/check_build.py PUBLIC_BUILD_ID` using the current Steam public branch for app 2382520. It compares the installation, update state, Unity, database and Lua. Run `python wiki-dev/profile_refresh.py --previous-db SAVED/erenshor-main.sqlite` and review any changed fields. Run `python wiki-dev/refresh_export.py plan modules.json --previous-data SAVED/lua/Erenshor/Data`. Inspect the before and after text and base revisions. Use `apply modules.json` or `rollback modules.json` with that same script and checkpoint. Stop on revision drift. If a write timed out, inspect page history before continuing. Run another plan with a fresh filename.
4. Preview the reader pages separately. Run `python wiki-dev/check_hub_dependencies.py` and inspect fallback images and outstanding links. Never treat a successful script exit as editorial review.

## Character directories

Start at [NPCs](http://localhost:8088/index.php/NPCs), [Enemies](http://localhost:8088/index.php/Enemies) or [Vendors](http://localhost:8088/index.php/Vendors). The two /Directory titles redirect. People.lua groups placed characters by article. Links and letter groups work without JavaScript. The gadget adds role filters, level and text search and on-demand portraits. Searchable loot covers bosses and elites. See [character sources](character-sources.md) before interpreting missing matches or changing eligibility.

Run `python wiki-dev/check_character_coverage.py` against a refreshed local export. Pass `--baseline PATH` with the saved pre-migration plan for NPCs, Enemies and Vendors to review historical differences. Keep the original plan for rollback. A new empty plan cannot reproduce the legacy comparison.

Run `python wiki-dev/check_people.py` for filters, search, letter links, static access, portrait loading, character map links and starting standings. Run `python wiki-dev/test_standing.py` for the individual faction changes and article guards. Update counts only after reviewing a new roster. Run `python wiki-dev/measure_hubs.py` twice to compare the Journal, Explorer and both character directories. Each visit uses a fresh browser context with a shared local server cache. Compare decoded document size, requests and filtering after readiness. These timings include browser automation and are not production benchmarks.

## Journal and portrait load checks

The live Quests, Zones and Weapons pages sampled on wiki.gg use native lazy loading. The local equivalent is `$wgNativeImageLazyLoading`. Purge cached article HTML after changing it. It defers many portraits, but Chromium still requested every small inline item graphic in the Journal during testing.

The Journal opts into deferred item artwork in the shared Link and Icon modules. Keep those modules, TemplateStyles and the reader gadget together in the review plan. A normal item link remains usable without the gadget. IntersectionObserver batches nearby icons and character portraits through the local MediaWiki imageinfo API. Other item links retain their usual wiki file markup. The dependency audit checks deferred filenames separately because the parser cannot see them as transcluded files.

Run `python wiki-dev/check_reader_images.py` to scroll through All quests and both directories. Run `python wiki-dev/check_hubs.py` for script-free links, keyboard tooltip activation and the player journeys. In the 27322019 review all 368 inline graphics, 350 NPC portraits and 536 enemy portraits loaded. The dependency sample covered 41 pages, 126 transclusions and 1,513 image titles. Treat these as build observations.

For a quick manual check, search for **Braided Belt**, focus the reward and follow the link. Search for **Plaxitheris** to distinguish the boss from its ghost, then **Stowaway’s Step Fishing Pole** to find Amethi Plazzo. Try an empty result and reset. The original alphabetical order must return. Area and stock matches apply to the same article. They do not prove that every spawn or version offers the same stock.

## Preview

Use the repository development environment and run from the project root. Start the wiki-dev stack first. The disposable fixture import exercises the installer, but reader tests require a populated local mirror. Keep those stacks separate. Importing synthetic fixtures on a populated stack can replace its data.

The full preview needs a coherent game export (including Links, Zones and Quests), the shared modules and templates, the wiki.gg skin approximation and the original wiki files. Include zone maps and thumbnails, class icons, item icons and the articles used by `check_hubs.py`. Use the wiki-dev mirror workflow for missing public revisions and files, preserving attribution. Never overwrite local drafts with a bulk refresh.

```sh
# Supply the five capture directories described under Zone article photographs.
python wiki-dev/seed_hub_assets.py --pilot "$PILOT" --landmarks "$LANDMARKS" --field "$FIELD" --bosses "$BOSSES" --retakes "$RETAKES"
# On a fresh mirror, review the missing names and repeat with --apply.
python wiki-dev/check_quest_areas.py
snapshot_dir=$(mktemp -d)
python wiki-dev/preview_hubs.py plan "$snapshot_dir/preview.json"
# Inspect the before and after text and the recorded base revisions.
python wiki-dev/preview_hubs.py apply "$snapshot_dir/preview.json"
python wiki-dev/preview_hubs.py plan "$snapshot_dir/check.json"
python wiki-dev/check_hub_dependencies.py
python wiki-dev/check_hubs.py
python wiki-dev/parity_check.py
```

The asset check regenerates maps and photos in temporary storage and compares upload hashes. It needs the main game export, map gallery, zoom 1 tiles, a compatible Pillow version and the original capture folders. A conflict stops the batch before upload. A failed transfer can be resumed by rerunning the check. Page rollback does not remove uploads.

The Journal check uses TemplateSandbox on the populated mirror. The apply step also validates the planned QuestList and Quest areas together before writing. Fix the source and prepare a fresh plan if the check reports a fault. Rollback remains available. The dependency audit checks pages, actual transclusions, files, parser headroom and gadget registration. It reports missing article links for review separately from missing dependencies. Investigate any resource reaching 80% of its local limit and check actual host budgets separately.

For partially generated articles, passages.json contains only reviewed before and after text. Keep each anchor unique. If the passage has changed, compare revisions and edit the pair before planning. Preserve dialogue and bot-owned fields. Full-page drafts still require manual comparison against current revisions.

The second plan should have zero changes. The parity check needs the captured baseline described in the parent README. Use `--port` for another local stack with the hub scripts. The Playwright check exercises desktop, touch and static navigation, including real article destinations. A changed export may require updating its representative examples.

Keep the original plan privately until review is complete. It contains wiki source. Each successful write records its revision. To undo that preview on the same instance, run:

```sh
python wiki-dev/preview_hubs.py rollback "$snapshot_dir/preview.json"
```

Rollback restores previous text and deletes pages created by the preview. It leaves wiki history intact. It does not undo imports, uploaded files or other edits. If a revision changed, stop and compare the current text before replanning. Rolling back a later preview also creates revisions, so older snapshots can become stale. An interrupted write between the API response and journal save needs manual revision review.

## Updating the indexes

* **Zones** and **Quests** use the shared area list below. Former local review titles redirect to the canonical directories. Keep the old section fragments, including World_Map and List_of_Quests.
* **Classes** shows all seven entries together with their wiki icons. Keep the homepage link labeled “All classes” and leave out the comparison controls. Confirm any changed anchor in the class article, especially Starting gear and Abilities and Spells.
* **Items** derives search results from the generated link catalog. Legacy parameters on Category:Items pair titles with files. Append `;removed` for removed entries. Reconcile this list after every catalog migration.

## Quest Journal

Open `/index.php/Quests`. The reader-navigation gadget enhances the server-rendered lists. Include approved character renders from the same game export when populating a fresh mirror. Check for missing files before reviewing portraits.

In [Quest areas](../../wiki/templates/Quest%20areas.wiki), start each area with its zone key and image filename, for example `|zone:azure;Port Azure.png`. Keep the semicolon even if no image is available. The special groups are `raid` and `other`. Use one exact article title per line. Prefix a legacy fragment with @ to attach it to the following entry. Use Portal of Sands > Rune of Sands for a journal unlock with an activation item. Assign one home per quest. The Journal identifies quests by game key. One article can describe several distinct records. A home controls reading order in All quests. Unlisted quests default to a unique acquisition scene, then a unique finish if no start is known. Ambiguous records fall back to Other quests.

The same QuestList index drives Journal sections, Explorer counts and article links. See [how to verify a quest location](quest-locations.md) before adding an objective or changing an area. On existing articles the Zone template uses `{{Quest areas|article=links}}`. Each illustrated article uses `{{Quest areas|article=section}}` once below its prose. Stage the module and updated Quest areas template before the Zone infobox. Purge dependent articles when testing changes locally.

The game export supplies area types, item slots and follow-ups. Sum identical required items within one variant. Each follow-up link comes from a quest_chain acquisition referencing the preceding quest. A prerequisite, shared item or similar title alone cannot establish that relationship. Check alternate paths on the linked article. The equipment filter includes armor, weapons, charms and auras. Vendor unlocks have their own filter.

When checking a new export, select Port Azure and turn on Repeatable. Confirm that only local turn-ins appear. Search all areas for Unlit Nighthollow Candle and check that the journal distinguishes a reward from a required item. Clear the query to restore the area order. Without JavaScript the area links jump directly to the complete lists.

## Zones Explorer

Open `/index.php/Zones` for Explorer. Run `python wiki-dev/seed_reader_maps.py` before applying the preview on a fresh mirror. This checks existing uploads against their hashes and fills in missing images from the game export and the project's interactive map gallery in `src/maps/static/maps`. The gallery contains overhead captures. Use the existing interactive map thumbnail workflow to refresh it.

* Edit `Template:Quest areas` once for both the Journal and Explorer. The quest link uses the actual section name, and its number counts the listings there. A raid or fallback heading does not count as a scene. Its quests can still have verified locations.
* `Template:Zone world map` holds the marker positions. The scene key identifies a single row even when several zones share a wiki article. The map starts collapsed. Its toggle remembers the last explicit choice in this browser using MediaWiki storage. The pin beside a row opens its marker. Neither locating a zone, opening #World_atlas nor resetting filters changes the saved preference. The folded map beside it opens the external map. The legend filters the directory and combines with the search and level filters. Use All to clear just the legend or Reset to clear everything. In the gadget, `entrances` places additional markers near the entrance region as percentages of the artwork. These are schematic positions. Check the names against usable connections when the export changes. Bellwain Island sits on the island east of Port Azure. Prison has an approximate city marker only, with no confirmed entrance. The raid planes and Shivering zones have links below the artwork. Map markers open articles directly. Keep previews in tooltips and avoid persistent row highlights. Test marker backgrounds with a fresh page and a warm cache after changing gadget markup.
* The normal Lua export and local preview share the generator for `Module:Erenshor/Data/ExplorerIndex`. Refresh the mirror's Links, Zones, ZoneRosters and Quests from the same export before planning. Stage the generated index and reader-navigation gadget before enabling the directory.
* The level input uses each eligible hostile placement's actual level bounds including spawn modifiers and initialization variance. Each identity counts once per possible level. Scaling groups are excluded. The counts measure possible enemy types, not spawn frequency or recommended player levels. Each chart spans that row’s own level range and scales to its highest count. Hover, tap or focus it and use the arrow keys to inspect individual levels. The travel map carries separate player recommendations.
* Search suggestions request thumbnails for up to five matches from the local MediaWiki image API. If a render or icon is unavailable, the zone thumbnail stays visible. Loot matches include visible, enabled, positive-probability boss and elite drops excluding common world items. Check the illustrated search with Armorer Nell, Corrupted Fungal Bear and Sivakayan Axe.
* For the landscape experiment run `python wiki-dev/explorer_viewpoints.py` from the repository. This read-only report groups usable incoming zone lines by landing position. Review tied or absent entrances before choosing a camera. Positions are game coordinates, independent of the illustrated map. The report does not operate the game or replace any images.
* Zone names, roster names, journal titles, vendors and selected boss and elite drops are searchable. Drops require a visible enabled source with positive probability and a wiki page. Common world items are excluded. Conditions such as quest gates can still apply.

## Before any live rollout

1. Compare each editor-owned page against its latest public revision. Merge intervening edits, check filenames and preserve anchors. Agree on any outstanding verification requests with the editors.
2. Save current source and revision IDs for the interface, templates and pages. Review the normal repository deployment diff separately. The local preview script only targets localhost.
3. Validate shared modules and templates with TemplateSandbox. Check the skin's actual gadget dependencies and permissions. Stage styles and scripts before referencing them from reader pages. Preserve unrelated gadget definitions and sidebar entries.
4. Review logged-out and signed-in desktop and mobile views, mobile navigation, a cold item search, keyboard selection and no-script access. Confirm the quest source and reward links and compare the actual zone map destinations. Review the homepage and sidebar last.
5. For a live regression, restore affected editor pages and interface references before backing out shared dependencies. Compare revision IDs before each undo so later contributions survive. Purge affected pages and repeat the reader checks.

### Zone article photographs

Keep the overview in `Template:Zone photograph` so Explorer, the Journal and the article use the same picture. Put additional views on the article only. Choose a recognizable landmark for each task. Check camera targets against `wiki_character_spawns`, verify the visible scene at full size and confirm directions and dialogue in the quest walkthrough. A spawn point alone cannot establish an entrance or a route.

Run `python wiki-dev/seed_landscapes.py PILOT_DIRECTORY` for the original overview batch and `python wiki-dev/seed_landscapes.py --landmarks LANDMARK_DIRECTORY` for the article photographs. For the next batch run `python wiki-dev/seed_landscapes.py --field FIELD_DIRECTORY` with Tutorial, Hidden and Glowmere. Each batch contains scene folders with plan.json, result.jsonl and numbered PNG originals. Use the reviewed labels and order in seed_landscapes.py. The seeder checks the hashes before uploading to wiki-dev. Preview the nine articles with preview_hubs.py and check both widths and image links with check_hubs.py.

The Bonepits encounter batch lives in a separate directory with its own Bonepits subfolder. Use `python wiki-dev/seed_landscapes.py --bosses "$BOSSES"` to seed it alone. For a retake on the same export, use `erenshor images zones capture wiki-dev/hubs/bonepits-capture.json NEW_DIRECTORY` in the isolated capture session. Check lighting, actor movement and identity again. The camera plan reproduces composition, not the exact frame. Preserve the selected original files and hashes separately.

The [Captain](captain-capture.json) and [Apparition](apparition-capture.json) each need a separate player landing to activate nearby lights. Run each manifest in the isolated session with the corresponding output directory below. Preserve both directories under one RETAKES root.

```sh
erenshor images zones capture wiki-dev/hubs/captain-capture.json "$RETAKES/captain"
erenshor images zones capture wiki-dev/hubs/apparition-capture.json "$RETAKES/apparition"
```

Check the torch and both guards in the Captain shot and the illuminated statue and floor in the Apparition shot. Review both at article thumbnail size. Run `python wiki-dev/seed_landscapes.py --retakes "$RETAKES"` to seed the complete retake set. The Island Tomb interiors are now selected in encounter-takes.json. Also supply harbor, settlement-and-shore and wings-and-event in that root. For each, use the matching NAME-capture.json and save into "$RETAKES/NAME". The importer checks the saved camera plans against the manifests and the PNG hashes against the capture logs. Distinct filenames preserve the original article revisions. See the [landscape runbook](../../src/mods/MapTileCapture/Landscapes.md) for nearby encounter scouting.

The pictures of *Where to go next* and *Keys and locked doors* come from zone-guides-capture.json and zone-guides-second-visit-capture.json. Capture each into a directory of the same name without "-capture" and run `python wiki-dev/seed_landscapes.py --guides DIRECTORY`. Six of the views are nearly black in the game. Their `brighten` value is the gamma that the importer applies to them, so don't use those pictures to show how dark a place is.

### Reviewing a new scene

Run `python wiki-dev/check_zone_coverage.py --inventory` against the current export. Compare each eligible boss with its spawn, patrol and phase before selecting an anchor. Use `Template:Zone encounter` with the scene key, character key, page name, anchor id and a recognition cue. Pair each photographed landmark or encounter with a distinct verified image and alt text. Keep a draft pending if a rare spawn is missing. Compare its appearance with the character render before selecting the frame. Use the same scene key in Zone overview for the shared levels and counts. Use `{{Quest areas|article=section}}` for cross-zone references when the article has a quest section.

Generate `python wiki-dev/check_zone_coverage.py --candidate NEW_PATH` outside the tracked snapshot. Diff against reviewed-stops.json, check each change in game or against the export and account for off-map entrances in the prose. Update the snapshot only after review. Run the command without options to verify. Update ZONES in check_hubs.py. Run that suite and `python wiki-dev/check_zone_touch.py` with Playwright Chromium and WebKit installed. A narrow desktop window cannot detect a fixed mobile viewport. Also check a physical phone before release.

### Read the rendered article before accepting a scene

Read the article in the skin at desktop, narrow desktop and phone widths. Compare it with the adjoining zone and open it from Zones and the Quest Journal. Follow a marker through to the linked character and back. Expand resident lists and check the longest names. Look for clipped subjects, dark figures, repeated compositions, empty columns, stranded headings and photos interrupting the path from the legend to its entries. Check the actual thumbnail sizes. Passing link and layout checks alone cannot answer these questions.

Give the opening a thread from local dialogue, a quest or a book. Let the reader discover something about the place through the people there. Keep the route and counts available in the map and facts. Check that the quote adds something.

Keep the map column for the map, key and related map links. For a short list alongside a tall map, try `zg-wide-shots` on the `zone-shots` block. Check the resulting caption lengths before keeping it. A second view of a subject should answer a different question, such as how to recognize the approach from a distance.

Read the encounter section in one pass. If a sentence only explains what a player can already see on the nameplate or in the photograph, cut it. Keep visual descriptions in alt text. A short direction, a shared spawn or the connection between two drops often answers the actual question. Let the individual article carry the full loot table. Check named places against [scene objects and written sources](zone-sources.md#checking-scene-objects-on-build-27322019).

Pass `Template:Community map` as `community` in Zone overview when the original map adds a useful perspective. Preserve its anchor, identify the map’s own key and check the navigation link against the original file page.

### Check the links a reader will need

- Start from a search result. The opening should offer one ordinary link to its directory. Use Template:Directory link in Zone overview, Item, Quest and Quest data/Infobox. Confirm All quests reaches the list, All items opens Category:Items and All zones opens Explorer. Leave nearby destinations at the foot of the article. Keep the link independent of browser history and JavaScript.
- Read each encounter as if you had just arrived at its map anchor. Link the first useful mention of a character, place or quest in that passage. Link to a local anchor for directions and to the article for the subject itself. Skip repeated names within the paragraph. Keep quotations intact.
- Use `{{ItemLink|Chapters of Descent, Passage 3|text=the third passage}}` for named items. Check the icon, display name, destination and preview. Compare sibling drops, parts and numbered pages together. If the item and quest have similar names, open both. Use the picker’s stable key for ambiguous items.
- Run `python wiki-dev/check_zone_coverage.py --inventory` against the matching export. It flags plain links to item titles. It cannot catch an unlinked phrase such as “the fourth passage”. Read the drops and quest objectives side by side, including alternate sources, rare replacements and existing inventory restrictions.
- Check keyboard focus, hover and a direct tap. Keep the icon with the first word. Confirm the item can still be opened without previews. Scope photograph styles and photo counts to file links so inline icons never count as a photographed stop.
- Read directions from every usable arrival. Compare incoming landing positions with outbound triggers. Name the door, wing or landmark before giving a turn. Record when a route is inferred from coordinates and still needs a playthrough.

### Choosing landmarks

Mark something if a player can recognize it on arrival and would use it to orient themselves, find a destination or make a route decision. Include usable entrances, distinctive encounters, gathering places, important services, concealed passages and unusual interactions selectively. A view can establish the character of a zone without earning a marker. Common spawns, every quest giver and individual drops belong in their directories.

Use one number for one stop. A nearby landmark often belongs in the caption. The torch and skeletons identify the Captain, the statue identifies the Apparition, and the trees identify Zashlyn. Separate pins for those details would cover the same ground. For a larger outdoor zone, Wickliff and the coastal ruins can serve as independent destinations. A character coordinate is a suitable anchor only when the character actually stands at the named place. Verify fixed coordinates against terrain before adding places without NPCs.

Keep the same numbers on map, key and article. A service that players return to can link to its own entry in Services. Use a zg-service block with a unique ID and a zg-name heading with Coords. Check the numbered entries follow map order and the tooltip matches the person who provides the service. Group ordinary shops in prose. Retain letters for exits. All annotated maps use gold circles for places, red shields for bosses and teal squares for entrances. In landmark_maps.py, BOSS_STOPS names the section anchors for encounters. The generator verifies each boss against the game export. Keep the numbers in photo order and group boss photos together in a `zone-shots zg-encounters` block. Add `zg-bosses` only for the separate two-column gallery used on Stowaway’s Step. A place can use an NPC position without becoming an encounter. The separate key headings preserve that distinction without relying on color. Check that each pin matches its key and photo caption at both desktop and phone widths.

### Annotated zone maps

Run `python wiki-dev/landmark_maps.py` to seed clean terrain from the interactive map's zoom 1 tiles before planning the local preview. The normal preview plan generates `Template:Zone landmarks` from the main database. Place `{{Zone landmarks|Azure}}` or `{{Zone landmarks|Stowaway}}` inside zg-chart, beside the numbered points of interest in zg-places.

In landmark_maps.py, BOUNDS gives the left, top, right and bottom edges after rotation to compass north. Terrain and markers use the same scene rotation (180° minus north_bearing), matching transformToMapCoords in src/maps/src/lib/map/config.ts. Tooltips show the original game X/Z coordinates. Keep the upper right clear for the north arrow.

Check every usable outgoing transition against the export before cropping. Both the renderer and the coverage audit check IDs and destinations, including separate doors into the same zone. Expand the terrain when a valid exit falls outside the frame. The extra Brake to Hidden trigger at Y −380 remains unconfirmed. Verify it in play before mapping it. Check gate conditions separately from location.

POINTS lists character placements linked to section IDs and usable transitions linked to destination articles. Counts vary by scene. Repeated entrances keep their destination name. Distinguish them by letter and show the full X and Z on a second line. For character markers the generator ignores zero-probability rows and accepts a single distinct location. If several remain, use a separate character:key@spawn:key entry for each reviewed placement. Each pin then uses its own coordinates in the tooltip. Use a distinct section anchor per location and describe the place in the caption when Coords cannot resolve a unique character location. Run `python wiki-dev/test_landmarks.py` after changing the selector. Use up, down, left or right for close neighbors. Add far to left or right if the leader needs more room. Keep the point on the actual spawn or transition. If changing the crop, use a fresh terrain filename and seed the matching image before applying the template. The seeder refuses to overwrite a different upload.

Run check_hubs.py to check targets and marker spacing. Verify each stop link with scripting disabled and compare the terrain to the compass view of the interactive map.

### Reviewing a zone article

The twelve pilot articles use `Template:Zone overview` for the opening photograph, a brief introduction and navigation. Establish the place first. Use a short quotation from a resident when it adds a perspective the narrator cannot supply. Verify dialogue against the speaker’s placement and credit the speaker. See [the source notes](zone-sources.md) for the pilot articles.

Let the setting determine which sections follow. Stowaway’s Step gives its two island bosses a separate spread. Port Azure discusses the people inside the walls and distinguishes city encounters from the dungeons below. Keep puzzle solutions in the linked walkthroughs. Where a local quest section exists, use it for a few representative paths and link directly to the relevant Quest Journal area.

Keep photographed entries in the same order as the numbered map links, even across sections. Name each photo target after the landmark so bookmarks survive a reorder. The map and Explorer share tooltip positioning. The visible legend and native links must also work without scripts.

At the end, `{{Zone directory|connections=Azure}}` or `{{Zone directory|connections=Stowaway}}` lists linked destinations from the zone export. This includes gated routes. Multiple entrances to one place share a single footer link. The four directory shortcuts point to the existing Explorer sections.

Review the whole page at desktop and phone widths. Follow the journal link into the correct zone, return to the article, and use All zones to find it again in Explorer. Check that the selected overview photo matches in all three views.

### Encounter and inhabitant review

The retake root also contains an encounters directory. Each batch in [encounter-takes.json](encounter-takes.json) names a subdirectory under encounters containing the scene directory with plan.json, result.jsonl and the numbered PNGs. Keep unused frames in their original positions. Indexes start at zero. The importer checks the scene, camera, selected PNG digest and recorded fill light. Use a fresh directory, a new filename and a new review for replacements. Keep game captures and saves outside Git.

For the event, record the character's phase before shooting. The reviewed island captures use an isolated copy with Seeing the Truth, Find The Hider, Warming the Isle and Changing the Lighthouse completed. The Abomination capture uses both flames. Use a disposable profile only. Exit the game before restoring it. The capture manifest describes cameras and does not change quest progress. For lighting credits check each selected view’s fillLight in the manifest, including the updated Island Tomb interiors, Crypt Guardian and Darkwarden Ilyth. Fearantula is a silhouette, best recognized against the ground. Keep this distinction in photo credits before release.

Use a separate zg-encounters block for each wing, preserving map order across blocks. Put access requirements in the wing introduction. Check return links at phone width and ensure a sticky map releases before Quests. Put each resident under a meaningful role, condition or location. Use one Zone inhabitant per entry inside zg-residents. Add a short verified cue where it helps distinguish similar portraits. This is a selection of recognizable inhabitants, not a census of every spawned effect or summoned minion. Preserve older links and check the matching render files.

## Maintaining linked articles and rosters

Use a Field note outside the generated template for a distinctive landmark, a short explanation and a useful next link. Supply image and alt together when the picture identifies the location. Use a normal inline link instead when the walkthrough already describes the route. Keep quest step text and dialogue intact. Review a passage against both the local source and current public revision before planning.

For each zone, group Zone inhabitant calls by a useful distinction such as district, trade or event phase. Put a short service or landmark in the second parameter. Preserve the existing Services section when it explains how a service works. Do not repeat a boss from the encounter list. Specify image only where the exported portrait differs from the page title. Check the image at thumbnail size against the dark skin. The audit checks listed names and images against active placements, without requiring every spawn to be listed.

For large districts use the native collapsible groups in Port Azure and Stowaway’s Step. Keep the heading visible and the roster available without scripts. Run check_zone_touch.py after changing a group. Check the complete list with scripts disabled and follow the first and last links. Run the unit checks with `python -m unittest discover -s wiki-dev -p 'test_*.py'`.

For release rehearsals use a fresh Compose project, isolated database, runtime and image volumes and a separate port. Confirm the snapshot origin and both container identities. On the disposable copy only, interrupt after a saved checkpoint, resume the same plan, compare the API text of each candidate, then roll back and compare the prior text or absence of each title. Never reuse the clone plan on the working wiki. If a timeout left an unrecorded revision, reconcile it with page history before continuing. Keep uploaded files and imports separate from page rollback.

### Refresh detail pages in wiki-dev

After a shared template changes, preview_hubs purges the affected detail pages on apply and rollback. Check an existing page through the ordinary reader URL after the refresh. On a fresh mirror check Template:Spoiler and the File:Lunar Madness icon.png redirect. The local review restored revisions 63004 and 57906 respectively. The redirect uses the existing Glimpse of Truth icon. Verify both a current and a legacy quest on a narrow screen.
