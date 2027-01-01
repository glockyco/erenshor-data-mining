---
name: game-update
description: Update the data, wiki, map, sheets and mods after a game update of Erenshor, for one variant (main, playtest or demo). Use from the Steam update through extraction, comparison, fixes, checks and approved publication.
---

# Update one variant of Erenshor

Read the common rules first: `skill://game-update-steps`. If your agent can't open that address, read [the same file on GitHub](https://github.com/glockyco/omp-agent-setup/blob/main/plugin/skills/game-update-steps/SKILL.md). If you can read neither, the steps below are enough. Ask the maintainer before you publish anything.

Work through all steps for one variant. Run the commands from the repository root and replace `{v}` with `main`, `playtest` or `demo`. `-V {v}` stands before the command group. The variant has to be installed in the CrossOver Steam bottle.

| | `main` | `playtest` and `demo` |
| --- | --- | --- |
| Code and raw data | Diffodil saves the code and compares both. | Diffodil doesn't cover them. Compare the backups of the two builds. |
| Mods | They compile against the names of this variant. | Leave `src/mods/references` as it is. |
| Publication | Wiki, map, sheets, pictures and mods | Only the variant's own spreadsheet. `config.toml` has none for `demo`. The wiki, the map and the tiles are shared, and they show `main`. |

## 1. Keep the old version and install the new one

1. Before Steam updates the game, check that the old build is saved:
   - `uv run erenshor backup list --variant {v}` has to list it. `variants/{v}/backups/build-<build>/` holds the raw and the clean database and the decompiled scripts. `extract export` and `extract build` write them, and nothing deletes them. If the old build is missing, run step 3 for it before the update.
   - For `main`, `~/Library/Application Support/diffodil/builds/2382520/` has to contain a folder with its build number. If it doesn't, run `diffodil keep`. If the command is missing, install it from [diffodil.glockyco.com](https://diffodil.glockyco.com).
2. Update the variant in Steam. Run `uv run erenshor -V {v} status` to check the resolved installation and tools.
3. Read the installed build number from `appmanifest_<app_id>.acf` in the `steamapps` folder of the bottle. The `app_id` of each variant is in `config.toml`. For `main`, compare it with the newest build on [the map's list of builds](https://erenshor.compendiums.org/api/game-version). That list also links the patch notes of each build. The project has no folder for patch notes.
4. For `main`, run `diffodil keep` to save the new build, because Steam replaces the files with the next update.

## 2. List what changed

For `main`, compare the code before the export:

1. Build the release versions of the mods, because the check reads their DLLs. Run `uv run erenshor mod package <mod>-v<version> --output /tmp/release` for `adventure-guide`, `interactive-map-companion`, `sprint` and `justice-for-f7`. The version is the first heading in the mod's `CHANGELOG.md`. Don't refresh the references before this, so that the check can name what the update breaks in the mods.
2. Run `nice -n 15 diffodil check` and work through its answer as `diffodil guide` describes. It compares the code and says that the data of the new build is missing. Step 3 adds the data.
3. Read the changes without a link too, with `diffodil show --not-linked`. A new mechanic often isn't mentioned anywhere yet, and it may need a code fact, an export field or a change on the wiki.

[`diffodil.toml`](../../../diffodil.toml) lists the mods, texts, code facts and raw databases that it compares. Never publish the folder `.diffodil`, because it holds game code.

For `playtest` and `demo`, compare the folders `scripts` in the backups of the two builds after the export.

## 3. Read the game's data again

### Export and build

1. On a fresh checkout, run `uv run erenshor extract packages`. It restores the Editor dependencies before the rip.
2. Run `uv run erenshor -V {v} extract rip` for each new build. It replaces the Unity project only after a successful staged extraction and records the ripped build in the project's `build.json`. Export refuses a project from another build than the installed one.
   - If rip reports an unreadable old `Packages/manifest.json`, repair it before you try again. Rip must preserve manually added UPM dependencies.
   - Rip also injects Newtonsoft.Json through `com.unity.nuget.newtonsoft-json`. Do not install another copy under `src/Assets/Packages`.
3. Run `uv run erenshor -V {v} extract export`. It replaces the raw SQLite database and backs up the raw database and the decompiled scripts by Steam build ID.
   - If the field-coverage gate fails before the export, reconcile `src/tools/ExportSurface/field-coverage.json` with the shipped DLL and the listener types. Do not bypass the gate. `skill://unity-export-system` describes how to change the export.
   - If export exits 3, classify the findings in `variants/{v}/.export/dynamic-spawn-errors.json`. Follow `skill://auditing-spawn-coverage` and run export again until it passes.
   - If Unity reports `Unity licensing validation failed`, open Unity Hub, wait for licensing, and run export again.
4. Run `uv run erenshor -V {v} extract code-facts`. Resolve changed matcher bindings against the shipped assembly. Follow `skill://code-facts`.
5. Run `uv run erenshor -V {v} extract build`. It requires the code-facts tables, writes the clean database and adds it to the build's backup.
   - If it rejects a stale `expected_npc_name`, review the new raw NPC name. Update or remove that override in `mapping.json`, then build again.
   - If it stops because the clean database exceeds its budget, find the tables that grew with `sqlite3 <database> "SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC LIMIT 20"`. Raise `CLEAN_DATABASE_BUDGET_BYTES` in `src/erenshor/application/extract/clean_database_workflow.py` only for new game data, because a table that repeats facts also grows the map, the wiki modules and the guide.
   - Fix processor errors at their source in `src/erenshor/application/processor/`.

### Compare the data

1. For `main`, run `nice -n 15 diffodil check` again. It now compares the raw data too. Look at possible errors in the export with `diffodil show --problems` and at new fields with `diffodil show --new-fields`.
2. Run `uv run erenshor -V {v} extract changes --limit 0` to compare the clean database with the newest earlier backup. Review removals and changed values, not only totals.
   - Use `--since <build>` to select another backed-up build.
   - Use `--baseline <path>` to compare with a saved clean database from before a processor change in the same game build. It can't be combined with `--since`.
   - Without an earlier backup or saved database, inspect the new clean database directly.
3. Review the rows of the requirement graph in that report (`progression_nodes`, `progression_ways` and `progression_needs`), then run `uv run erenshor -V {v} progression show --gaps`. Read `uv run erenshor -V {v} progression show <key>` for each new gap, and for each changed tier on a chain that a consumer explains, such as a raid plane's. Add a missing fact at its source: the export, code facts or a reviewed file.

## 4. Fix what is affected and look for new things

### Data and mods

1. Follow the audits after the clean build in `skill://auditing-spawn-coverage` for orphans and mapping exclusions. Resolve new orphans before you publish sheets, wiki or map.
2. When the report shows new or moved placements, objects or zone lines in a zone that has a barrier, check that barrier's targets again in the game with its recorded check before publication. The header of `barriers.toml` describes each check.
3. For `main`, refresh the names that the mods compile against and fix what breaks, as `skill://mod-pipeline` describes. Commit the references together with the fixes.

### New zones, pictures and tiles

1. For a new zone, follow `skill://tile-capture` to add capture bounds and tiles, and `skill://interactive-map` to add the overview position. Without a capture-config entry, the map omits the zone and its markers. Without an overview position, `/map` can fail. Restart the game between bounds discovery and `capture run` if auto-login waits for `MainCam`.
2. Map tiles, `src/maps/src/lib/data/zone-capture-config.json`, `src/maps/src/lib/data/zone-positions.json` and `mapping.json` are shared by all variants. Review what a change does to the other variants. Keep tiles of a playtest build local until that build ships on `main`, because the live map would show them to everyone.
3. For `main`, run `uv run erenshor capture setup`, so that captures use the new build. Look for changed windows, gear or text in the pictures of guide, class and help pages, and retake what is outdated as `skill://wiki-pictures` describes.
4. If the update changes models, capture them again as [Pictures](references/pictures.md#after-changed-models) describes.

### Wiki pages

These steps are for `main`.

1. Check the [numbers that are written by hand](../../../wiki-dev/hubs/page-plan.md#after-a-game-update). Two scripts help with them:
   - `uv run python wiki-dev/fishing_waters.py` writes the cards of "Fish by zone" on *Fishing*. Compare the best waters and the chances above the cards with the new cards.
   - `uv run python wiki-dev/treasure_maps.py output/treasure-maps` draws the maps for *Treasure Hunting*.
2. Check the texts that depend on a rule of one build: the night spawn of [Yarren Mathers](../../../wiki-dev/hubs/character-articles.md#yarren-mathers-follow-up-in-wiki-dev) and the plane travel in the [reader conventions](../../../wiki-dev/hubs/drafts/README.md#reader-conventions).
3. Run `uv run erenshor wiki audit-retired-pages` and record each unexplained page in `content-lifecycle.json`, as the section "Removed, renamed, and unused content" in [wiki-templates](../wiki-templates/SKILL.md#removed-renamed-and-unused-content) describes.
4. Search Discord again for [what players ask](../../../wiki-dev/hubs/page-plan.md#find-out-what-players-ask).

### Finish

These steps are for `main`.

1. Run `uv run erenshor -V main guide export-mod` after the last `extract build`. It replaces `quest_guides/quest-guide.json`, which AdventureGuide embeds. Then run `uv run python src/mods/AdventureGuide/tests/AdventureGuide.Tests/write_scene_gates.py`, which writes what the scenes hold back for the mod's tests. Commit both files before you build the mod.
2. Mark each change with `diffodil done <name> --note "..."` and commit `diffodil.done.json`. Diffodil keeps comparing with the old build until all changes are done and the data was compared too.

## 5. Check the result

1. For `main`, run `uv run erenshor -V main test data`. This command always reads main's database. For the other variants, inspect the clean database and the previews below.
2. For `main`, build the release versions of the mods as in step 2 and run `nice -n 15 diffodil check` once more. Try the changed mods in the game.
3. Run `uv run erenshor -V {v} wiki fetch`, then `uv run erenshor -V {v} wiki generate`. Generation validates every page and fails on a semantic error. For `main`, generate the Lua modules with `uv run erenshor -V {v} wiki generate-lua` and run `uv run erenshor wiki audit-links`.
4. Run `uv run erenshor -V {v} maps build`, which reads that variant's clean database. Look at `/map` and the changed zone pages with `uv run erenshor -V {v} maps preview`, and run `uv run erenshor test maps`. Do not create a database symlink in `src/maps/static/db`, because static assets are public. The map reads the clean database only while building and does not publish it on either host.
5. Run `uv run erenshor -V {v} --dry-run sheets deploy --all-sheets`. Each variant has its own spreadsheet ID. `skill://sheets-queries` describes the queries.
6. For `main`, preview the pictures as [Pictures](references/pictures.md#preview-and-publish) describes.

## 6. Show one card

Commit everything first, because the plan pins the source tree. For `main`, prepare one plan for wiki and sheets. The map goes up through GitHub and isn't in the plan, but the same approval covers it:

1. Write a selection file with the exact page titles and the sheet tabs. `src/erenshor/application/publish/models.py` has its schema. Select changed templates, link data and regenerated pages together, because pages keep their old parameters until they are written. Readers saw "Unresolved item link" in between.
2. Run `uv run erenshor -V main publish prepare --selection <file> --output <folder>`. The folder has to be a new one in `variants/main/`, outside the pictures, the backups and the Unity project.
3. Run `uv run erenshor -V main --dry-run publish apply <folder>/plan.json` and read all payloads and diffs. `skill://wiki-templates` and `skill://interactive-map` describe what to look at.

The plan doesn't contain pictures, retired pages and mods. Put their dry runs on the same card:

- the output of `uv run erenshor --dry-run images publish`
- the output of `uv run erenshor --dry-run wiki apply-retired-pages`
- the release of the map data, which anyone can download from then on, and the map deployment
- the tag and the changelog of each mod that gets a release, and the map deployment after it

Put the digest of the plan on the card. Only a person may approve it. For `playtest` and `demo`, the card has only the dry run of the variant's spreadsheet.

## 7. Publish and say that it is up to date

For `main`, publish in this order:

1. Publish the pictures, because the pages name the new files. Follow [Pictures](references/pictures.md#preview-and-publish).
2. Run `uv run erenshor -V main publish apply <folder>/plan.json --approval <digest>`. It writes templates and data, then pages and then the sheets. Commit nothing under `src/` until it is finished, because a commit stops the run at its next write.
   - After a failure, run `uv run erenshor -V main publish status <folder>/plan.json` and settle uncertain writes. Then continue with `uv run erenshor -V main publish resume <folder>/plan.json --approval <digest>`.
   - A change of the sources or of a live page needs a new plan and a new approval.
3. Run `uv run erenshor -V main maps release-data`, commit `src/maps/published-data.json`, push and run `uv run erenshor -V main maps deploy`.
4. Run `uv run erenshor wiki apply-retired-pages`. Its redirects lead to pages that the plan writes.
5. Release each mod whose code or texts changed, as `skill://mod-pipeline` describes. AdventureGuide also needs a release when `quest_guides/quest-guide.json` changed. The website offers the new files only after `uv run erenshor mod downloads` and another map deployment.
6. Open [the map's start page](https://erenshor.compendiums.org) and read the footer. It compares the published build with Steam's builds and has to say "up to date". It says how many patches the site is behind if the game was updated in between.

For an update that touches only one target, use its own command after approval:

| Target | Command |
| --- | --- |
| Sheets of any variant | `uv run erenshor -V {v} sheets deploy --all-sheets` |
| Wiki | `wiki deploy` and `wiki deploy-repo-pages`, as `skill://wiki-templates` describes |
| Map, on both Workers | `uv run erenshor -V main maps release-data`, commit `src/maps/published-data.json`, push and run `uv run erenshor -V main maps deploy`. |
