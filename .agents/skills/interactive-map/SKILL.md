---
name: interactive-map
description: Build, verify, deploy, or debug the interactive map. Use when changing src/maps/, map markers, zone pages, or renderer dependencies.
---

# Interactive map

## Build and deploy

1. Select the variant with `-V` before `maps` when it is not the default.
2. Run `uv run erenshor maps dev` for local changes.
   Use `--port` if port 5173 is occupied.
3. Run `uv run erenshor maps build` after changing data, tiles, or site code.
   This command runs lint, Svelte diagnostics, and fixture-backed Vitest tests before building.
4. Run `uv run erenshor maps preview`.
   Inspect `/map` and a zone page in a browser.
5. Run `uv run erenshor test maps` for the fixture-backed Playwright smoke test.
   Install Chromium with `pnpm --dir src/maps exec playwright install chromium` if its preflight requests it.
   `pnpm --dir src/maps run test:e2e` runs only that smoke test.
6. After a change to the database, the tiles or the pictures, run `uv run erenshor maps release-data`
   and commit `src/maps/published-data.json`. It uploads the data as a public GitHub release, so ask first.
   Only the variant `main` can be released.
7. Push `main` and run `uv run erenshor maps deploy`, which needs a signed-in `gh`.
   GitHub builds the site from the released data in `deploy-maps.yml` and uploads it to the canonical
   service, then to the legacy one. The command waits and compares every file of the live site with the build.
   The summary of the run has the way back for each service.

When GitHub doesn't work, `uv run erenshor maps deploy-direct` uploads the build of this computer.
If its second upload fails, resume with `uv run erenshor maps deploy-direct --target legacy`.

A checkout without the game gets the data of its commit with `uv run erenshor maps install-data`
and builds the site with `uv run erenshor maps build --finished-pictures`.
The workflow reads the secret `CLOUDFLARE_API_TOKEN` and the variable `CLOUDFLARE_ACCOUNT_ID` from the
GitHub environment `cloudflare`, which only `main` may use. The token may only edit the two map Workers.

For a coordinated publication, use the prepared `publish` workflow instead of
chaining wiki, map, and Sheets deploy commands. Select map targets explicitly in
the selection file. Preparation runs the checked maps build and freezes its
Worker bundles, assets, input snapshots, and native provenance for review.
Review the complete artifact manifests and captured Cloudflare account,
service, deployment, and version identities before approving the plan digest.
Apply and resume never rebuild under that approval.

Map deployment uses a preflight-and-postflight guard, not an atomic provider
revision guard. Another writer can race the deployment. Resume verifies the
recorded active version, its upload annotation, and pinned input and artifact
evidence before skipping a completed target. After canonical success,
resume only the remaining legacy operation through the same plan. A lost or
unknown provider receipt requires reconciliation, not a blind redeploy.
Provider recovery is a separately reviewed action using the recorded previous
deployment/version IDs. It is not an automatic or cross-service rollback.

Production analytics uses the tracked public configuration in `src/maps/.env.production`.
Do not require a machine-local token to publish the normal site.
Development leaves analytics off so local browsing does not count as site traffic.
Prepared publication rejects private dotenv overrides and non-public dotenv
assignments, so credentials never become approval fingerprints. Keep public
production build inputs in the maintained production environment file.

Use the CLI rather than `pnpm dev` or `pnpm build`.
It sets `ERENSHOR_MAPS_DATABASE_PATH` to the selected clean database.
The Node-side `sql.js` repository reads that database during prerender and dev-server loads.
Browser pages use prerendered data, not a browser database download.
Neither host serves the clean database.
Remove any `.sqlite` under `src/maps/static/` if `maps dev` or `maps build` rejects a conflicting static file.
`maps build` fails when a build file exceeds 25 MiB, because Cloudflare serves no larger file.
Rebuild when `maps preview` or `maps deploy` reports stale inputs.

`maps dev` and `maps build` generate catalog-backed WebP sets incrementally:
item icons under `static/items` (20 px search, 48 px item popup) and approved
character portraits under `static/characters` (96 px and 192 px for 1x/2x).
Portraits sit centred above the text in character popups and spawn cards, leaving
the narrow popup's full width for details. Files use the catalog pixel hash,
shared pictures share files, and stale files are removed. A character with no
portrait leaves no image slot; the map never uses wiki pictures as a fallback.

The smoke test covers `/`, `/map`, `/maps/Stowaway`, marker popups, and legacy `layers` query state.
It fails on site-initiated `.sqlite` requests.
Extend it when changing a companion-facing URL or data contract.
When you keep an interface for a client that this repository no longer ships, say beside the code who
still uses it, why it stays and what would allow removing it.
Before a smoke test replaces an open page, use the font-settling navigation helper.
Hydration can start fonts after the load event, and replacing the document cancels them.

## Renderer dependency updates

1. Change map dependencies in `src/maps/package.json`.
   Update the root `pnpm-lock.yaml` with `pnpm install --lockfile-only` from the repository root.
2. Keep deck.gl updates separate from routine dependencies.
   Root `package.json` pins luma.gl to 9.3.6, and `renovate.json` keeps deck.gl and luma.gl below 9.4.
   Do not lift that restriction until the in-game check passes.
3. Run `uv run erenshor maps build`, then start `uv run erenshor maps preview`.
   In a browser, check `/map?layers=-wm` from fitted view to full zoom-out.
   Zone tiles must remain visible.
4. Capture the loading frames.
   The spinner must lead directly to the fitted view, without a wrong-scale frame.
5. Click a marker and check that its popup appears promptly.
   Search for an enemy and watch the scale bar through the fly-to.
   The zoom must animate throughout, not jump on the first frame.
6. Check markers, rotation, and a popup at `/maps/Stowaway`.
7. On Windows with a hardware GPU, open `/map` in the companion mod's Steam overlay.
   Check tiles and markers, then check `Steam/logs/cef_log.txt` for `GPU process exited unexpectedly`.
   A desktop browser does not cover this check.

A TileLayer without `extent` can hide tiles below its `minZoom`.
A fly-to that interpolates only `zoom` snaps because the orthographic controller uses `zoomX` and `zoomY`.
Keep both orthographic axes in initial, restored and instant camera updates,
because later transitions use those raw values as their starting state.
Wrap DOM focus callbacks so browser events cannot become camera padding.
The overlay has crashed with deck.gl 9.4.0 and luma.gl 9.4.2 on Direct3D 11.

## Add or debug a zone

1. Add capture bounds and tile geometry to `src/maps/src/lib/data/zone-capture-config.json`.
   Use the `tile-capture` skill for tile capture.
2. Add `worldX` and `worldY` to `src/maps/src/lib/data/zone-positions.json`.
   A missing entry fails world-map prerender with `Missing zone position`.
3. Add the display name in `src/maps/src/lib/maps.ts`.
   Check the clean database for the zone's north bearing.
   `buildZoneConfigs` fails with `Missing northBearing for zone` otherwise.
4. Build and open `/map` and the zone page.
   Account for rotated bounds when placing the zone on the world overview.

## Debug missing markers

Item search and popup loot read the public item view stored by the clean database.
Regenerate the clean database when its schema version is missing or unsupported.
Inspect `item_sources`, its stored condition gates, and the referenced place set together.
The map matches places to markers by `marker_stable_key`. It words the stored
conditions without deciding which facts or conditions are public.
The item panel keeps the established rows of each kind of source and adds a
source's conditions as short lines under its row. The `/map` prerender fails with
`Item panels omit public sources` when a panel would leave a public source out,
such as a gathering source whose marker the page lacks.
Common world drops use the public chance range. They do not create named
droppers or enemy markers.
Map builds write offline identity coverage outside the published site.
Use its public source keys, display omission reasons and lifecycle records
when diagnosing missing item results.
Keep the public source keys in page data, because search and coverage use them
as identities. Other joins in `item-source-page-data.ts` are page-local.
Reuse the page's item and character metadata and marker positions rather
than adding them to each source. Check the codec's presentation round trip
when changing its fields or defaults, so compact encoding does not change
conditions, links or location controls.
Saved-return portals are conditional destinations, not fixed zone links, because
their saved origin belongs to the character. Keep serialized defaults in offline
coverage rather than using them to guess a return marker or connection.
Portal markers show `zone_line_connections`: lines that players can use
(`zone_lines.is_usable`, which adds the reviewed exclusions of `mapping.json` to
the raw zoning capability) and that no gate shuts for good. Initial inactivity
does not make a line unusable.
The public view supplies one Any water source for a global fishing replacement.
Higher local catch rates retain their water and time restrictions.

Treasure-hunt drops use possible treasure sites and their eligible player levels.
Every source remains listed when no marker locates it. Coordinates are never
inferred from the source character. Conditional room rewards require the stated
furnishing.
For functionally identical variants sharing a wiki page, keep one map-visible
representative in `mapping.json`. Hidden variants then share that result while
retaining their originating item and public source identities.
Pages with multiple visible variants keep separate results.

1. Inspect `map_character_spawns` and `characters` in the clean database.
   `getSpawnPointMarkers` in `src/maps/src/lib/database.base.ts` requires
   `character_deduplications.is_map_visible = 1` and a non-null spawn point.
   It also requires positive `spawn_chance` or non-null `source_script`.
2. Check the returned marker's tier.
   A spawn point is an NPC marker only if every character has tier `npc`.
   Other points use their most notable enemy tier in `enemiesEnemy`, `enemiesElite`, or `enemiesBoss`.
3. On `/map`, inspect `window.__mapDebug.findEnemy('Name')`,
   `window.__mapDebug.findNpc('Name')`, `window.__mapDebug.layerVisibility`,
   and `window.__mapDebug.levelFilter` in a dev session.
   This hook is not available in production.
4. If a marker exists but is hidden, check layer visibility and level overlap.
   Inspect actual-copy combat eligibility before deduplication or level aggregation.
   Initial immunity and the representative's level cannot replace that result, because
   a proven scripted or quest release can make an initially immune enemy fightable.
5. Check `src/maps/src/routes/maps/[mapName]/+page.server.ts` for a zone-page marker.
   Do not debug the world-map deck.gl layer for a zone-page issue.

The canonical `wrangler.jsonc` serves assets directly except `/api/game-version`.
The legacy `wrangler.legacy.jsonc` keeps the `erenshor-maps` service and same-origin `/map` resources for shipped overlays.
Do not rename that service.
