---
name: refreshing-game-data
description: Refresh one Erenshor variant after a Steam update. Use from the new install through extraction, review, validation, and approved publication.
---

# Refresh game data

Run these steps from the repository root. Put `-V {v}` before the command group. Use the variant installed in the CrossOver Steam bottle. Do not publish a non-shipping variant to a shared destination.

## 1. Prepare the installed build

1. Update the selected variant in Steam. Run `uv run erenshor -V {v} status` to check the resolved installation and tools.
2. Run `uv run erenshor extract packages` on a fresh checkout. It restores the Editor dependencies before the rip.
3. Run `uv run erenshor -V {v} extract rip` for each new build. It replaces the Unity project only after a successful staged extraction and records the ripped build in the project's `build.json`. Export refuses a project from another build than the installed one.
4. Run `diffodil keep`. It saves the installed build, because Steam replaces the files with the next update. If the command is missing, install it from [diffodil.glockyco.com](https://diffodil.glockyco.com).
5. For `main`, refresh the names that the mods compile against, as `skill://mod-pipeline` describes.

If rip reports an unreadable old `Packages/manifest.json`, repair it before retrying. Rip must preserve manually added UPM dependencies. It also injects Newtonsoft.Json through `com.unity.nuget.newtonsoft-json`. Do not install another copy under `src/Assets/Packages`.

## 2. Export and build

1. Run `uv run erenshor -V {v} extract export`. The command replaces the raw SQLite database and backs up the raw database and decompiled scripts by Steam build ID.
2. If the pre-export field-coverage gate fails, reconcile `src/tools/ExportSurface/field-coverage.json` with the shipped DLL and listener types. Do not bypass the gate.
3. If export exits 3, classify the findings in `variants/{v}/.export/dynamic-spawn-errors.json`. Follow `skill://auditing-spawn-coverage` and rerun export until it passes.
4. Run `uv run erenshor -V {v} extract code-facts`. Resolve changed matcher bindings against the shipped assembly. Follow `skill://code-facts`.
5. Run `uv run erenshor -V {v} extract build`. The build requires the code-facts tables. It writes the clean database and adds it to the build's backup.
6. If the build rejects a stale `expected_npc_name`, review the new raw NPC name. Update or remove that `mapping.json` override, then rebuild. Fix processor errors at their source in `src/erenshor/application/processor/`.
7. If the build stops because the clean database exceeds its budget, find the tables that grew with `sqlite3 <database> "SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC LIMIT 20"`. Raise `CLEAN_DATABASE_BUDGET_BYTES` in `src/erenshor/application/extract/clean_database_workflow.py` only for new game data, because a table that repeats facts also grows the map, the wiki modules and the guide.

If Unity reports `Unity licensing validation failed`, open Unity Hub, wait for licensing, and retry export.

## 3. Review and validate

Start with Diffodil. For `main`, it lists what changed in the game's code and raw data and which of our files that affects:

1. Build the release versions of the mods with `uv run erenshor mod package`, as `skill://mod-pipeline` describes, because the check reads their DLLs.
2. Run `nice -n 15 diffodil check` and work through its answer as `diffodil guide` describes. Read the changes without a link too. A new mechanic often isn't mentioned anywhere yet, and it may need a code fact, an export field or a change on the wiki.
3. Mark each change with `diffodil done <name> --note "..."` and commit `diffodil.done.json`. Never publish the folder `.diffodil`, because it holds game code.

Then review our own data:

1. If an earlier clean backup exists, run `uv run erenshor -V {v} extract changes --limit 0`. Use `--since <build-id>` to select another backed-up build, or `--baseline <path>` to compare a saved clean database from before a processor change in the same game build. These options are mutually exclusive. Review removals and changed values, not only totals. Without an earlier backup or saved database, inspect the new clean database directly.
2. Review the requirement graph's rows in that report (`progression_nodes`, `progression_ways`, and `progression_needs`), then run `uv run erenshor -V {v} progression show --gaps`. For each new gap, and for each changed tier on a chain that a consumer explains, such as a raid plane's, read `uv run erenshor -V {v} progression show <key>`. Add a missing fact at its source: the export, code facts, or a reviewed file.
3. When the report shows new or moved placements, objects, or zone lines in a zone that has a barrier, recheck that barrier's targets in the game with its recorded check before publication. The `barriers.toml` header describes each check.
4. For `main`, run `uv run erenshor -V main test data`. This command always reads main's database. For other variants, inspect the selected clean database and consumer previews. Follow `skill://auditing-spawn-coverage` for the post-build orphan and mapping-exclusion audits. Resolve new orphans before publishing sheets, wiki, or map.
5. Run `uv run erenshor -V {v} wiki generate`. It validates every generated page and fails on a semantic error. For the shipping variant, generate Lua modules with `uv run erenshor -V {v} wiki generate-lua`.

## 4. Review consumers before publication

| Consumer | Scope and action |
| --- | --- |
| Sheets | Each variant has its own spreadsheet ID. Preview with `uv run erenshor -V {v} --dry-run sheets deploy --all-sheets`. Publish with `uv run erenshor -V {v} sheets deploy --all-sheets` only after approval. |
| Wiki | `erenshor.wiki.gg` is one shared target. Review local output. Publish the shipping variant only after approval. Use `skill://wiki-templates` to select pages for `wiki deploy-repo-pages`. |
| Wiki pictures | `extract build` catalogues every game picture under `variants/{v}/images/catalog/`, each under `<subject> icon.png` or `<subject> render.png`. Preview with `uv run erenshor -V {v} --dry-run images publish`. Review the verdict counts, every move and conflict, and the contact sheets under `variants/{v}/images/publish/<stamp>/`. A renamed entity's file moves to its new title with its history, and the old title stays a redirect. Publish the shipping variant with `uv run erenshor -V {v} images publish` only after approval. A run that moves or deletes files needs `administrator_username` and `administrator_password`, an administrator's bot password with the delete and file-move grants. Administrators skip the wiki's limit of 8 moves a minute that bot accounts have. Undo a run with `--revert <stamp>`. After an update that changes models, run `images manifest` and `images items manifest`, recapture the new and changed subjects with `--subject` in the running game, and review and approve them before `extract build`. A capture with the same pixels as its approval keeps its picture. |
| Article pictures | The pictures of guide, class and help pages come from recipes. Run `uv run erenshor capture setup`, look for changed windows, gear or text, and retake what is outdated as `skill://wiki-pictures` describes. |
| AdventureGuide | `uv run erenshor -V {v} guide export-mod` replaces `quest_guides/quest-guide.json`, which the mod embeds. Run it for the shipping variant and commit the file before building the mod. |
| Map | `uv run erenshor -V {v} maps build` reads that variant's clean database. Check with `uv run erenshor -V {v} maps preview`. After approval, deploy the shipping variant with `uv run erenshor -V {v} maps deploy` to both Workers. |
| Tiles | Map tiles, `src/maps/src/lib/data/zone-capture-config.json`, `src/maps/src/lib/data/zone-positions.json`, and `mapping.json` are shared. Review cross-variant effects. Keep tiles of a playtest build local until that build ships on main, because the live map would show them to everyone. |

For new zones, follow `skill://tile-capture` to add capture bounds and tiles. Add the overview position using `skill://interactive-map`. Without a capture-config entry, the map omits the zone and its markers. Without an overview position, `/map` can fail. Restart the game between bounds discovery and `capture run` if auto-login waits for `MainCam`.

Use `skill://sheets-queries` for sheet queries. The map reads the clean database only while building and does not publish it on either host. Do not create a database symlink in `src/maps/static/db`, because static assets are public. If the canonical Worker deploy succeeds and the legacy deploy fails, resume with `uv run erenshor -V {v} maps deploy --target legacy` after approval.
