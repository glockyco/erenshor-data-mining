# Local wiki development stack

This directory contains the local MediaWiki stack used to check repository-owned pages before deployment.

See [Reader hubs](hubs/README.md) for the editor-owned preview, browser checks and rollback procedure.

## What this stack is for

- Rendering repo-owned templates and Scribunto modules through real MediaWiki.
- Running local smoke tests with `action=parse`.
- Proving null-edit refresh behaviour before production deployment.

It is not a production wiki. Final validation uses live TemplateSandbox on erenshor.wiki.gg.

## Included skins and extensions

The Dockerfile installs MediaWiki 1.43-compatible branches for the local
runtime surface used by production pages:

```text
Cite
EmbedVideo
Gadgets
InputBox
NoTitle
ParserFunctions
PortableInfobox
Scribunto
TemplateSandbox
TemplateStyles
TemplateStylesExtender
Vector
```

`TemplateStyles` is paired with `TemplateStylesExtender` because the live wiki
runs both. The Extender is what permits CSS custom properties and `var()`, so
pages that adapt to the night and day themes through the skin's Codex tokens
only sanitize correctly when it is loaded. `wikimedia/css-sanitizer` ships in
the base image, so neither extension needs composer.

`NoTitle`, `EmbedVideo`, and `InputBox` back `__NOTITLE__`, `<evlplayer>`, and
`<inputbox>` respectively. The main page uses all three, and without them the
local preview leaks the raw markup as literal text instead of rendering it.

Two consequences of `EmbedVideo` are worth knowing. It is pinned to `v2.9.0`
rather than tracking master, and it touches the service container while
registering, which MediaWiki 1.43 reports as deprecated. Because the container
runs with `display_errors` on, that notice would otherwise be printed into
every API response and page body, so `LocalSettings.extra.php` silences
deprecations while leaving warnings and errors visible.

The stock 2 MB PHP upload ceiling rejects ordinary live assets such as the
world map plate, so the image raises it to 32 MB. MediaWiki applies the live
15 MiB file limit and offers 160, 240 and 320 px thumbnails (320 px by default).

The site name resolves the mirrored `MediaWiki:Mainpage` to `Erenshor Wiki`.
Project pages use the live project and talk prefixes. Before upgrading an
existing installation with articles named `Erenshor Wiki:…`, move those
articles to `Project:…` without redirects while the original namespace
configuration is still active. The old project prefix remains an alias.
The main, file and category namespaces support subpages.

Sign in locally to edit. The link picker tests use a fresh signed-in browser
and the synthetic spell catalog imported by the fixture harness. Run them on
an isolated stack when the preview holds a full game export. Keep the two
catalogs separate to avoid overwriting the preview.

The image includes CodeEditor, SyntaxHighlight, CategoryTree, ImageMap and
Poem. CodeMirror is on by default. Hosted search, shared wiki.gg Lua modules,
network accounts and ad services remain outside this stack.

Scribunto runs on LuaSandbox, as on the live wiki, so the Lua memory and time
in a local parse report are comparable with live ones.

The live wiki is MediaWiki 1.43.6 with Classic Vector, Scribunto,
TemplateSandbox, Gadgets/DataTables, and PortableInfobox. It also runs
LIBRARIAN, wiki.gg's fork of Cargo, which the stack leaves out because the wiki
stores no Cargo data. Local PortableInfobox uses the same
`Universal-Omega/PortableInfobox` build as the live wiki. Use live
TemplateSandbox for the final check.

## Bootstrap the stack

From the repository root:

```bash
wiki-dev/bootstrap.sh
```

The bootstrap script starts the Docker Compose stack, runs first-time MediaWiki installation when needed, copies the generated `LocalSettings.php` into `wiki-dev/runtime/`, includes `LocalSettings.extra.php`, and runs `maintenance/run.php update --quick`.

Local admin credentials:

```text
username: WikiSysop
password: DevWikiPassword-2026
```

The helper scripts default to those credentials.

## Deploy bot account

`bootstrap.sh` also provisions a local bot account used by the wiki deploy
pipeline and the deploy integration tests. It is in the `bot` group, so
`assert=bot` safe edits succeed against it:

```text
username: ErenshorBot
password: BotDevPassword-2026
```

Override with `BOT_USER` / `BOT_PASSWORD` when running `bootstrap.sh`. The
account is local-only and never mirrors a production credential.

## Sync live interface pages

Local CSS and JavaScript preview depends on the live `MediaWiki:` interface
pages. Sync the current live versions before importing local pages:

```bash
uv run erenshor wiki sync-interface
```

The command writes gitignored mirrors under `wiki-dev/interface/MediaWiki/`
and `wiki-dev/images/`. It prints unified diffs for interface page changes
against any existing local mirror before overwriting. It downloads fixed skin
assets such as `Site-logo.png` plus image assets referenced by synced CSS so
`/images/...` URLs resolve locally.
It also mirrors the stylesheets that wiki.gg itself supplies, such as its skin
and infobox styles, under `wiki-dev/interface/platform/`. The local wiki loads
each file in place of the ResourceLoader module of the same name, so local pages
use the live styles in the live order. Run the command with `--dry-run` to see
whether the mirror is out of date, and restart the MediaWiki container after a
sync.
The committed `wiki-dev/interface/theme-shim.css` holds only deliberate local
differences. Fix a style difference by syncing, never by copying a live rule
into it. `theme-shim.js` adds the same dark-theme and wiki.gg Vector classes
that live pages use. Import prepends
these shims to `MediaWiki:Common.css` and `MediaWiki:Common.js`; sync never
overwrites them.

Compose mounts `interface/skin-legacy.mustache` over the Vector 1.43 legacy
template. It puts navigation before the article so the floated panel and
flexible content row share the available width as they do on wiki.gg. Compare
the template with upstream Vector when upgrading MediaWiki. It keeps wiki.gg's
empty ad slots, so articles have their live width. The live wiki shows the same
dashed boxes until an ad loads. The main page has banners only. Category pages and the Armory
and Catalog category drafts use the full content column.
Run `tests/system/wiki/test_wiki_item_tooltip_layout.py` against wiki-dev
to check the article edges at the mobile, sidebar and rail breakpoints.

Repo-owned gadgets are declared in `wiki/gadgets/gadgets.toml`. That file is
the authoritative allowlist, source order, and `MediaWiki:Gadgets-definition`
registration for local preview and production. During local import, declared
files under `wiki/gadgets/` replace any same-title live mirror and the importer
reconciles only the declared gadget lines, preserving unrelated live gadgets.

Production interface deployment uses a dedicated account rather than the
content bot. Set `interface_username` and `interface_password` under
`[global.mediawiki]` in `.erenshor/config.local.toml`, then use:

```bash
uv run erenshor --dry-run wiki deploy-interface
uv run erenshor wiki deploy-interface
uv run erenshor wiki rollback-interface
```

Deployment snapshots every target in one batch, writes revision-guarded edits,
and checkpoints a manifest plus rollback sidecars under
`output/wiki-interface/`. Rollback restores edited pages only when their
revision still matches the deployment; pages created by the deployment are
reported and deliberately left in place. The ordinary content-bot deployment
cannot discover or edit `MediaWiki:` interface pages.


## Import local pages

From the repository root:

```bash
uv run python wiki-dev/import_pages.py --dry-run
uv run python wiki-dev/import_pages.py
```

The importer reconciles only repository-managed titles. It compares current
sources with exact remote content, creates missing pages, updates drifted pages,
and deletes titles only when they were recorded in the previous managed
manifest. Unmanaged wiki pages are never queried or changed. A successful run
atomically refreshes the gitignored manifest at
`wiki-dev/runtime/import_pages.manifest.json`. Re-running an unchanged import
performs no edits, deletes, or purges.

Mappings:

```text
wiki-dev/interface/MediaWiki/Common.css                 -> MediaWiki:Common.css
wiki-dev/interface/MediaWiki/Sidebar                    -> MediaWiki:Sidebar
wiki-dev/interface/MediaWiki/Gadget-foo.js              -> MediaWiki:Gadget-foo.js
wiki/gadgets/foo.js                                     -> MediaWiki:Gadget-foo.js (repo override)
wiki/modules/Erenshor/Link.lua                          -> Module:Erenshor/Link
wiki-dev/fixtures/modules/Erenshor/Data/ItemsV2.lua     -> Module:Erenshor/Data/ItemsV2
wiki/templates/Item.wiki                                -> Template:Item
wiki/templates/Item/Armor.wiki                          -> Template:Item/Armor
wiki/templates/Character/styles.css                     -> Template:Character/styles.css (sanitized-css)
wiki-dev/fixtures/pages/Foo.wiki                        -> Foo
wiki-dev/fixtures/file-pages/Foo.png.wiki               -> File:Foo.png (description page, no upload)
wiki-dev/fixtures/files/Foo.png                         -> File:Foo.png (uploaded file)
```

The importer uploads each file under `wiki-dev/fixtures/files/` before it imports
the pages, and uploads it again when its bytes change. It records the uploaded
titles in `wiki-dev/runtime/import_files.state.json` and deletes the upload of a
file that left the directory. Parse cases use these files as images that exist,
and the file pages as description pages or redirects without an image.

## Run smoke tests

From the repository root:

```bash
uv run python wiki-dev/smoke_test.py
```

The default `wiki-dev/fixtures/smoke.tsv` renders `Smoke Page` through `action=parse` and verifies text returned by `Module:Erenshor/Smoke` through `Template:Smoke`. An expectation that starts with `!` names text that must be absent, such as a category that a page must not join.

## Visual parity gate

The smoke harness checks whether pages parse. The parity gate checks how they
render against the live wiki. It uses Chromium to compare computed styles and
DOM classes against a baseline from live parser output and stylesheets.

```bash
# Refresh the baseline from live MediaWiki API output and live CSS.
uv run python wiki-dev/parity_check.py --capture

# Check the local stack against that baseline (routine; headless, offline).
uv run python wiki-dev/parity_check.py
```

The contract (which pages, elements, and properties are checked) lives in
`wiki-dev/parity/contract.py` and is committed. The captured expected values
live in `wiki-dev/parity/baseline.json`, which is **gitignored**: it is derived
from third-party live content and must not be committed. Run `--capture` before
the first check, and again whenever the live wiki's styling changes.

`--capture` does not navigate a browser to live wiki article routes. It fetches
live parser HTML through the MediaWiki API, wraps it in a static Vector page with
live ResourceLoader CSS, and extracts the target styles in Chromium. The routine
check only touches the local stack. Import the local pages (`import_pages.py`)
before checking so the rendered output is current.

## Full local validation sequence

After changing modules, templates, fixtures, or interface shims, run the local
validation in order from the repository root:

```bash
uv run erenshor wiki sync-interface     # refresh gitignored live interface mirror
uv run python wiki-dev/import_pages.py  # import interface, modules, templates, pages
uv run python wiki-dev/smoke_test.py    # refresh and parse fixture pages
uv run python wiki-dev/parity_check.py  # rendered-style parity vs captured live baseline
```

The import edits only changed pages. A page that uses a changed template or
module can serve cached output until the MediaWiki job queue refreshes it, so
the smoke test null-edits and purges every page it checks first. `uv run
erenshor test wiki --warm` runs the import, smoke, and browser checks in this order.

Run `uv run python wiki-dev/parity_check.py --capture` first (and after live
styling changes) to refresh the gitignored baseline the check compares against.

## Isolated clean parity

Use the canonical clean gate to prove that a fresh MediaWiki installation
matches the warm developer wiki:

```bash
uv run erenshor test wiki --clean-parity
```

The command validates the warm wiki first and creates an isolated Docker
Compose project on an ephemeral port. It imports into fresh database, image,
and runtime volumes, refreshes fixture pages, and runs the smoke and browser
contracts. It compares deterministic acceptance snapshots, then removes the
isolated containers and volumes. The warm wiki must have the same managed page
hashes, smoke outcomes, interface inventory, and browser counters before and
after the run.

The comparison report is written to
`artifacts/test-reports/wiki-clean-parity.json`. Warm and clean parity each run
three browser contracts: source insertion, VisualEditor replacement, and
combined tooltip success and failure behavior.

On the first browser failure, pytest writes the rendered HTML, screenshot,
console messages, failed requests, page errors, test metadata, and Docker
Compose service logs under
`artifacts/test-reports/wiki-diagnostics/first-failure/`. A new browser test
session clears stale diagnostics, so a passing run cannot leave an old failure
bundle behind.

## Preview pages with real data

The warm wiki holds the small fixture data modules, so a page shows fixture
rows. To see a page as the live wiki will show it, load a variant's generated
data modules and the page text:

```bash
uv run erenshor wiki generate-lua
uv run python wiki-dev/preview_real_data.py load "variants/main/wiki/quest-drafts/Kio's Papers.wiki"
uv run python wiki-dev/preview_real_data.py restore
```

`load` writes each file as the page its file name names, copies the templates
and pictures those pages lack from the live wiki, such as editors'
`Template:Keyword`, and takes about a minute. Scribunto testcases fail while
the real data is loaded, because they expect the fixtures. `restore` puts the
pages back as they were, deletes the copied templates and pictures and the
data modules that the fixtures do not hold, and runs
`import_pages.py`.

## Reset local state

This deletes the local wiki database, generated settings, and uploaded files:

```bash
cd wiki-dev
docker compose down -v
rm -rf db images runtime
```

## Mirror live content for review

`import_pages.py` imports only repository-managed sources, which leaves the
local wiki with a few hundred pages against the live wiki's several thousand.
Anything that depends on real content (main page links, category sizes,
navigation, search) therefore cannot be reviewed locally.

```bash
uv run python wiki-dev/mirror_live.py --dry-run
uv run python wiki-dev/mirror_live.py                # pages only, ~6 minutes
uv run python wiki-dev/mirror_live.py --with-files   # also images, ~800 MB
```

It reads live through the export API and imports with `importDump.php`. It
holds back every title `import_pages.py` manages, so repository sources still
govern those and the import manifest stays authoritative. It only reads from
live and cannot write there.

Namespaces default to main, File, and Category. Template and Module are
excluded deliberately: mirroring them would hide local changes under whatever
live currently has. Pass `--namespaces` to override.

Note that `importDump.php` runs with `--no-updates`, so the script recomputes
`site_stats` afterwards. Without that, `Special:Statistics` and
`{{NUMBEROFARTICLES}}` keep reporting the pre-mirror counts.
