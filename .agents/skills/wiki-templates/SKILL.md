---
name: wiki-templates
description: Fetch, generate, validate, deploy, and roll back Erenshor wiki articles, Lua modules, templates, and interface gadgets. Use when editing or publishing wiki content.
---

# Wiki content workflow

Run commands from the repository root. Use `-V <variant>` on `erenshor` when the target is not `main`.
Keep standalone generated-article, repository-page, and interface-gadget commands available. Use an ordered publication plan when one review covers dependent content or several publishing surfaces.

## Rules

`ROADMAP.md` lists the open wiki work, and `wiki-dev/hubs/page-plan.md` says what a page is for and which pages belong to someone else.

- Track wiki work in `ROADMAP.md`. Do not open GitHub issues for it.
- The bot owns `Module:Erenshor/Data/*`. The repository owns the modules, templates, content pages and gadgets under `wiki/` and the redesign's sources in `wiki-dev/hubs/`. People own article text, the main page, the sidebar and modules that editors write. Keep one source file per page, and own every template that a generated article calls.
- The processor makes every selection and aggregate in the clean database. The generator only writes them down. A record holds its own values and the stable keys of other things, never copies of their names or places.
- Declare each dataset in `wiki_lua/schema.py` and read it through `Module:Erenshor/GameData`, never with `mw.loadData`. A dataset's title carries its format version. Wording belongs to the module that renders it.
- The legacy templates `Item`, `Character`, `Ability`, `Stance`, `Quest`, `Zone`, and `MapLink` render only their parameters. They call no module. Do not add a Lua branch or a `lua=1` switch. `stablekey` is an identity, never a switch.
- An infobox that reads game data gets a template of its own, such as `Character profile`. Do not change the legacy templates for it.
- Generation skips a page whose live text uses `Character profile`, `Item profile` or `Zone directory`, and names it in a warning. Those layouts read the data modules.
- Generated data lives only on the bot-owned `Module:Erenshor/Data/*` pages. A list that spans entities, such as a vendor's stock, is a view: a generated data module keyed by the page's entity, a repository module, and a template. The wiki stores no Cargo data, so no page under `wiki/` declares, stores, or queries it.
- A fact the export misses goes into code facts or the export. A correction of how the export is read goes into `mapping.json` with a reason. An editor's fact goes into the pipeline after a report on the talk page of `Erenshor Wiki:Game Data`. Article parameters only present fields that people own.
- Do not change the structure of a live data module in place. Publish the new structure under a new title, move the readers, then remove the old page.
- When a module function gets a new name, publish the module with both names, then its callers, then the module without the old name. The deploy checks each module alone against the live pages and stops at a caller of a missing function.
- When a template parameter or a stable key changes, publish the templates, the link data and the regenerated pages in one plan. Pages keep their old parameters until they are written, so readers saw "Unresolved item link" in between. Some character keys hold coordinates, so a moved spawn changes the key.
- Check whether a picture exists with `#ifexist:Media:`. `#ifexist:File:` is also true for a description page without a picture.
- A tooltip quotes the game's text even where the game is wrong, because players compare it with the game. Put the correction in the article.
- Every live write needs approval after a dry run. Read the dry run's whole output before asking: `grep` drops the lines that Rich wraps and the warnings it was not written for. The bot cannot delete pages, and wiki.gg limits it to 8 moves a minute, so publishing images moves and deletes files with the administrator account. Delete other retired pages that no page transcludes with `uv run erenshor --dry-run wiki delete-pages --pages-file pages.txt --reason "..."`, then the same command without `--dry-run` after approval. It uses the administrator account, checks each page's revision and users again directly before its deletion, and writes a manifest under `page-deletions/` that `wiki restore-deleted-pages --manifest` undeletes.
- Show a screenshot of the local wiki for review before deploying a visible change. Review the wiki's appearance, not code, a spec, or the game's UI.
- Keep the note of the world drop table to the default loot rate, without eligibility or the replacement of owned items. Keep the gradient ring of item icons, which matches the framed icons that editors made before.

## Ordered publication review

Use `publish prepare` with the fixed selection schema in `src/erenshor/application/publish/models.py`. Select exact repository, data, and article titles. Preparation captures live revisions and generates data and articles inside the new variant-local run directory without changing shared fetched pages or tracked editor text.

Read the complete prepared payloads and diffs through `publish apply` with root dry run before approval. Show the pages and the digest on one card and ask once, instead of asking about the pages first and the digest later. Include changed catalog pages and required data shards explicitly, because preparation never expands the live write set. A provisional render finding still requires the direct pre-write check.

For prose changes, separately review the exact variant-local edit file and provide its SHA-256 declaration in the selection. The plan projects those replacements before article generation. Execution applies the frozen guarded edit, refetches its receipt revision, and regenerates. Any difference from the reviewed projection blocks the article write.

Only a human may approve the reviewed digest for live apply or resume. Changed sources, destinations, dependencies, or editor revisions require a new plan. The plan pins the repository's source tree too, so commit nothing under `src/` while a live run is open: a commit stops the run at its next write. Inspect status after a failure and reconcile uncertain outcomes before continuing. Keep the native per-page manifests and rollback sidecars. Rollback uses the existing guarded command and does not delete newly created pages.

## Generated articles

1. Fetch existing articles before generation so manual fields survive: `uv run erenshor wiki fetch`.
   Use `--pages-file pages.txt` to fetch only named pages.
   `--pages-file -` reads titles from stdin. A title file has one title per line.
   Fetch compares saved and live revisions. Use `--force` to download unchanged pages again.
   Fetched pages go to `variants/<variant>/wiki/fetched/`.

2. Generate articles from the clean database and inspect the generated text:

   ```bash
   uv run erenshor wiki generate
   uv run erenshor wiki generate --pages-file pages.txt
   ```

   Generated pages go to `variants/<variant>/wiki/generated/`.
   Generation merges fetched content, then validates every page of the run: page structure, stable keys, preserved fields, categories, and semantic links.
   A validation finding fails the run, and the command prints the first findings. The offline link audit goes to `variants/<variant>/wiki/link-audit.json`.

3. Review the merge output and the generation warnings.
   A generated root replaces the live root with its `stablekey`, or the live root with its name when the live root has no key.
   Same-name roots pair so that the most field values agree. A merged root takes the generated companion templates.
   A live root that matches no generated entity stays unchanged. Generation lists it as a warning and records it for the deploy review.
   Generation fails a page when equal pairings give different pages. The error names the stable keys to add to the live roots.
   Generation owns item icons, which the tooltip templates show. Item `othersource` is preserved.
   Item `type`, `questsource`, and `relatedquest` merge by link target: a generated link replaces live links to the same page. A live entry that leads with a stable-key link came from generation, so it goes when generation no longer produces its page.
   Character `type` comes from the database. Character `zones`, `coordinates`, and `respawn` use database values when present.
   Character `imagecaption` and `location` are preserved, and so is Stance `imagecaption`. Generation owns every picture parameter: `icon` on Item, Ability, and Stance, and `render` and `screenshot` on Character. Each holds a full file title, and no template or module appends `.png` to a name.
   The Character infobox shows the render first and the screenshot as a second tab. The Character and Item galleries list only files that exist, checked with `#ifexist`, because a gallery line of a missing file puts the page in the tracking category `Pages with broken file links`. A lone file shows without tabs. A character page joins the hidden `Needs Image` category when neither file exists, and an item infobox shows its icon then. Infoboxes of summoned creatures also carry `imagekind=summon`.
   A picture title names its subject and its role: `<subject> icon.png` for an item, spell, skill, or stance, `<subject> render.png` for the render of a character or an item, `<subject> screenshot.png` for an editor's screenshot, and `<subject> interface.png` for an editor's picture of a window that the subject opens, which articles show in their text. The subject is the entity's image name without `:|#<>[]{}`, so no title needs a redirect from another spelling. `picture_file_title` in `src/erenshor/domain/value_objects/wiki_filename.py` is the only place that builds one. The bot uploads icons and renders and never writes a screenshot or interface title.
   The pictures of guide, class and help pages come from recipes in `wiki/pictures/`. Follow `skill://wiki-pictures` to add or retake one.
   Renders come from the game's models in the game that `capture setup` and `capture launch` prepare. `images manifest` lists the character models, and `images items manifest` the item models. Each group's `capture`, `review`, and `approve` stages captures, draws contact sheets beside the file that each title shows on the wiki, and copies approved PNGs, which `extract build` catalogues.
   To choose a character's lighting, capture the same subjects with `images capture --lighting current` and `images capture --lighting calibrated`, then run `images review --compare-lighting`. Approve each pick with `images approve --lighting` and carry decisions shared by all variants into [`portrait-lighting.json`](../../../portrait-lighting.json) by character stable key. Ordinary character captures use the local lighting approval first, then the shared choice, then current lighting. Item lighting stays fixed.
   An item render shows the piece by itself: a weapon or shield, the parts that a worn item turns on in its own colours, a mask, a furniture set's furnishing in the Reliquary, or the belt lamp or lens that a lamp or the Watcher's Lens turns on in a cosmetic slot. A worn item whose male and female parts differ gets `<subject> render (male).png` and `<subject> render (female).png`, and `item_renders` links each item to its renders. Skin that a part draws takes the game's first palette colour. Weapons and shields are seen face-on and upright, capes from behind, and items keep only the particle effects that stay close to their meshes; an item that shows only particles fails its capture and keeps its icon. The mod fails a capture whose part the body or the Reliquary lacks, and the review rejects one that shows another object. On the contact sheets, check each kind for missing, clipped, or miscoloured parts.
   Zone pages merge in the same way. Each `Zone` field other than `title` keeps its live value when that value is not blank.
   Generated zone values fill new pages and blank fields only.
   See `src/erenshor/application/wiki/generators/field_preservation.py` for the other rules.

4. Audit links, review the deploy plan, and deploy:

   ```bash
   uv run erenshor wiki audit-links
   uv run erenshor --dry-run wiki deploy
   uv run erenshor wiki deploy --pages-file canaries.txt --summary "Show item renders"
   uv run erenshor wiki deploy --summary "Show item renders"
   ```

   `wiki audit-links` fails when a generated link points to an item, ability, character, or zone article that is neither live nor in the deploy.
   People write the quest, faction, and class articles. A generated link to such an article that does not exist is a red link.
   The audit lists it as the warning `missing_manual_target_article`, so that a contributor can write the article.

   A dry run writes nothing to the wiki. It groups the planned writes by kind of change: new pages, encounter tiers, field values, links, stable keys, categories, and structure.
   Field values compare with link syntax ignored. A value whose links reach the same pages through other syntax is a link change.
   The dry run lists each encounter tier change, each live root that generation kept, and each conflict. It fails when a page is a conflict.
   It saves the full report to `variants/<variant>/wiki/deploy-plan.json`.
   A live `wiki deploy` needs `--summary`, which says what changed; the edit summary adds the game build. `wiki deploy` writes an article only while its live page is still at the fetched revision.
   A page that changed or was deleted after the fetch is a conflict. Fetch and generate it again.
   A page that differs from its fetched text only by page normalization is not written.
   Before each write, the deploy parses the new text on the wiki. A script error or a missing template blocks the page.
   A new category without a page or a new Erenshor link tracking category also blocks it.
   Before it writes, the deploy checks the live semantic-link catalog. If that catalog is stale, deploy repository-owned Lua data first.
   Each run writes a manifest and rollback text under `variants/<variant>/wiki/article-deploys/<run>/`.
   Restore a run with `uv run erenshor wiki rollback-repo-pages --manifest <manifest>`.
   The command fails when a page is a conflict or blocked, or when the run stops early.
   Before the first write, the manifest lists every planned page with its base revision. Each request is checkpointed as pending before it is sent, so a lost response cannot look like a run that wrote nothing.

## Lua data and repository-owned pages

1. Regenerate database-backed Lua data after clean database changes: `uv run erenshor wiki generate-lua`.
   Data modules are written under `variants/<variant>/wiki/lua/`.
   Keep generated values deterministic and compatible with `mw.loadData()`: strings, numbers, booleans, and tables.
   Generation writes each module's final text itself, sizes pages on those bytes, and compiles every module in one run of Lua 5.1's `luac -p`, which the dev shell provides. A failed compile names the module and line.

2. Edit maintained Lua modules under `wiki/modules/Erenshor/` and templates under `wiki/templates/`.
   For example, `wiki/modules/Erenshor/Link.lua` maps to `Module:Erenshor/Link`.
   `wiki/templates/Item.wiki` maps to `Template:Item`.
   A template's CSS goes in a TemplateStyles stylesheet: `wiki/templates/Character/styles.css` maps to `Template:Character/styles.css` with the `sanitized-css` content model, and the template loads it with `<templatestyles src="Template:Character/styles.css" />`.
   The deploy treats the stylesheet as a dependency of the template, like an `#invoke` module: it writes the stylesheet first and stops a template whose stylesheet is missing.
   The legacy entity templates render from article parameters.
   Spell, Skill, and Stance tooltips read generated data by stable key.
   Test public Lua entry points through the local Scribunto testcases.

3. Select only the pages needed for a live deploy. The default selects maintained Lua modules only.
   Opt in to templates, maintained content pages, and generated data explicitly:

   ```bash
   uv run erenshor --dry-run wiki deploy-repo-pages --include-templates
   uv run erenshor wiki deploy-repo-pages --include-templates
   uv run erenshor wiki deploy-repo-pages --include-generated-data --pages-file pages.txt
   ```

   `--include-generated-data` requires `--pages-file` with exact page titles.
   The `--pages-file` filter also narrows other selected pages. Missing opt-in flags reject requested optional pages.
   Generated data deploys before the modules that read it, modules deploy in dependency order, then templates, then content pages.
   Before any write, the deploy checks dependencies: a module or template whose `#invoke`, `require`, or `mw.loadData` target is neither live nor written earlier in the run is blocked, and the output names both pages.
   `--render-check` parses pages that use each changed module, template, or stylesheet twice through `action=parse`, once as live and once with the new text through TemplateSandbox. It is off by default because it takes minutes for a large deploy: use it for a risky module change. A change of templates alone is quicker to check in the local stack and by parsing a few live pages after the write.
   It selects pages that cover every template, filled parameter, `type` or `kind` value, and entity kind among the users. `--full-render-check` parses every user page.
   A new script error or missing template blocks the write. The dry run lists every page whose visible text or categories change. Review that list before approving the deploy.
   In a dry run, a page that depends on another page of the same run shows a provisional result: its script errors and missing templates are listed as unchecked instead of blocking, because the sandbox cannot load pages that the run has not written. The real deploy checks it again directly before its write.
   The render check sandboxes one page at a time. When a change removes something that a live page still uses, such as a module function or a parameter value, deploy the pages that stop using it first and the removal in a second run. Without the check nothing catches the wrong order, so plan the passes.
   Before the first write, the deploy stops when another account made the latest revision of a page whose live text differs from the repository.
   The bot edits as the account part of `bot_username`, so edits by your own main account count as another account.
   A dry run reads the live pages, counts the planned changes, and names each such page. Review each one.
   Copy live text that the repository should keep into the source file. Pass `--accept-drift <title>` for a page to overwrite.

   After a correction in `mapping.json`, the processor or a module, publish the generated data and the modules too, not only the pages you changed. Otherwise the map shows the correction and the wiki keeps the old facts. Put the titles of all files under `variants/<variant>/wiki/lua/` into a pages file, and a dry run lists the ones that differ. Publish modules before data that needs their new wording. When an entity disappears, publish the lists that name it before `Data/Links`.
   Then run `uv run python wiki-dev/check_script_errors.py <changed modules>`. It purges the articles that use them and lists those with a script error.

4. Keep the deploy manifest and its rollback sidecars. Each deploy writes them to a new `repo-page-deploys/<UTC time>-<id>/` directory in the selected variant's wiki directory.
   Pass that run's `manifest.json` to `wiki rollback-repo-pages --manifest` to undo the deploy. `--manifest-output` chooses another path.
   Deployment checks source hashes, saves old text, and guards edits with live revisions.
   The default assertion is `bot`. Use `--assert-user <username>` to guard the account identity.
   A failed deploy may have written pages even when it has no acknowledged revision. Keep its manifest and run its rollback command to reconcile pending requests before another deploy.

   After the deploy, pages show the new templates once the job queue rerenders them. To check sooner, parse a page's wikitext (`action=parse` with `text=`); `action=parse` with `page=` returns the parser cache. Purge the users of a changed module when readers must see it at once.

5. Roll back edits with their exact deployment manifest:

   ```bash
   uv run erenshor --dry-run wiki rollback-repo-pages --manifest <manifest.json>
   uv run erenshor wiki rollback-repo-pages --manifest <manifest.json>
   ```

   Rollback refuses to overwrite later edits unless you pass `--force`.
   Rollback reconciles pending writes against revision-bound live source, the writing account, and the exact parent revision captured before the request. It refuses ambiguous outcomes even with `--force`, because matching text after an intervening edit does not prove a receipt.
   Keep the same manifest while retrying rollback. It checkpoints each restoration and skips acknowledged restorations.
   A post-write verification failure keeps its receipt and requires rollback before publishing again. When the server merged an intervening edit, rollback restores its actual parent's text and content model and keeps the original reviewed preimage beside it, so the intervening editor text survives.
   Rollback leaves pages created by the deploy in place. Delete them manually if appropriate.

## Removed, renamed, and unused content

`content-lifecycle.json` records what happened to content that a wiki page still names.

- `pages` gives a page the state `removed`, `unobtainable`, or `unused`, with its `source` evidence. Generation shows the notice of `Template:Historical Content` on that page. The notice of an unused page also says that simulated players can name it in chat when its knowledge entry has a zone. The file holds no chat flag: the retired-page commands read it from the clean database.
- `renames` sends an old title to the current title of the same stable key. `apply-retired-pages` writes the redirect.
- `splits` lists the current titles of one old page. `apply-retired-pages` writes a disambiguation page.
- `authored` lists pages that people own although WoWBot wrote their first revision, such as a class or quest article created from a reviewed draft, each with its `source`. The audit skips them, because it treats every other WoWBot creation as generated content.

1. After a game update, run `uv run erenshor wiki audit-retired-pages`. It lists each live page that WoWBot created and generation no longer writes. An unexplained page, one with no record, makes it fail. A pending page has a record that is not live yet.
2. Record each unexplained page in `content-lifecycle.json`. Use the renamed copies of `skill://auditing-spawn-coverage` for characters. Never record a state that the game files do not show.
3. Run `uv run erenshor --dry-run wiki apply-retired-pages`, review each planned notice, redirect, and disambiguation page, and apply them only after approval. Each run keeps a rollback manifest in `retired-page-deploys/` in the variant's wiki directory.

## One-time edits of text that people own

Generation never rewrites prose or templates outside the generated roots. When such text is wrong, or when a page must give up a legacy template before generation can add its root, write a reviewed one-time edit.

1. Write a TOML file under the variant's wiki directory, never in the repository, because it quotes text that people wrote. Each `[[pages]]` entry has a `title`, an edit `summary`, and either one or more `[[pages.replace]]` entries with the exact `old` live text and its `new` text, or the `create` text of a page that does not exist yet. Record each page to create under `authored` in `content-lifecycle.json` first. The command refuses an unrecorded one.
2. Run `uv run erenshor --dry-run wiki apply-page-edits <file>`. Each `old` text must occur exactly once on the live page. The dry run prints a diff for each page and parses the new text: a script error, a missing template, or a new category without a page blocks the run. An article whose new text keeps a level 1 heading or a section heading that repeats the page title fails before the diff, because sections start at `==` under the page title.
3. Apply it only after approval: `uv run erenshor wiki apply-page-edits <file>`. Each edit is guarded by the revision that the run read, and each creation fails if the page appeared after the run read it. The run keeps a rollback manifest in `page-edit-deploys/` in the variant's wiki directory. Restore it with `wiki rollback-repo-pages --manifest`, which lists created pages for deletion instead of deleting them.

The bot cannot edit pages with administrator protection, such as the main page `Erenshor Wiki`, or the menu `MediaWiki:Sidebar`. Leave these pages out of the file, because a run stops at a protected page and the dry run refuses only the `MediaWiki:` ones. After approval, make its edit with the maintainer's administrator account in the signed-in browser: open the edit form in a new tab, change the text, check **Show changes** and save. The administrator login in the local configuration lacks the right to edit protected pages.

## Prose on guide and class pages

- Take tone, length and rhythm from pages that players wrote and the maintainer named as good: *Raid Unlocking Walkthrough*, *The Mystery of Bellwain Island*, and Jerigord's *Server Admin Panel* and *Minimap*. Reread one of them before you draft. Pages written by an agent, also published ones, are no model.
- Write from the list of facts instead of polishing an old draft, because the old sentence shapes survive polishing. Compare the facts with the old draft afterwards.
- Build a page from the blocks in `Erenshor Wiki:Building blocks` (`Page links`, `Lead`, `Entry`, `Tile`, `Step`, `Said`, `Note`) before you touch a style. For a picture beside text inside a section, use a second `Lead`, as on *Crafting* and *History of Erenshor*. Don't use `thumb` frames: their double border touches the text, and on phones the caption slides under the picture. If a page you only wanted to reword still uses old markup, move it to the blocks too. `wiki-dev/hubs/article-design.md` says when a new block is justified.
- When you edit part of a page, read the whole page and rewrite its old sentences by these rules too. Readers can't tell which sentence is new, so a stiff one beside your text counts as yours. Look for semicolons between clauses, "see the sidebar", "can be found", "Note that" and sentences that only say how hard or important something is.
- Use the terms players use in chat, such as threat, aggro, cooldown, crowd control, damage over time, main hand and off hand. A paraphrase such as "makes enemies angrier" is harder to understand than the term.
- Assume a full party of the player and four SimPlayers. Nobody plays Erenshor solo, so leave out advice for playing alone and don't recommend bringing a party. Give times and numbers for the full party first.
- Link a term to the page or section that explains it, such as `[[Resonance]]` or `[[Combat#Threat|threat]]`, instead of explaining it in the sentence. Explain only a term without a page, once, where it first appears.
- In a template, put a plain space before an optional attribute: `class="er-tile" {{#if:{{{id|}}}|id="{{{id}}}"}}`. MediaWiki drops an attribute after `&#32;` without an error. That encoded space only works inside a value, such as a class list. Test it with `action=parse` and the template sandbox.
- Write a word that the player says to an NPC as `{{Keyword|shovel}}`, never in italics. It shows the word in green brackets, as in the game's dialog. Check the word in `character_dialogs.keywords`.
- Before you write that a group of spells, items or enemies does something, query every member of the group. Name the members when only some do it.
- Say when, where and to whom a rule applies. "`Shift`-click sells an item right away" is only true with a vendor's window open, and "White names are within 3 levels of you" doesn't say names where. Read the code around the rule for its conditions, then ask a fresh subagent to look only for conditions the text leaves out. A check that compares the new text with the old one misses them, because both leave out the same ones.
- Before you show pages, print their text without markup and read it apart from the layout, because sentences get skimmed in a screenshot. The maintainer has rejected these patterns as LLM writing again and again: an opening that says nothing ("Combat starts when you attack an enemy or an enemy attacks you"), a short contrast as a punch line ("Turning doesn't."), reassurance ("You don't have to sit down"), a lecture ("A 20% chance doesn't mean that..."), a reason or result on every rule ("..., so you can also use it to..."), drama ("each want the other dead"), overselling ("extremely rare"), arithmetic that repeats a number ("a 20% chance each time, which means 5 respawns on average. About 1 in 10 players need more than 10"), and a thing as the subject where a player would say "you" ("Loot that doesn't fit stays on the body"). One of them on a page can be fine. A page where most sentences have the same shape is not.
- Don't cure this by cutting sentences down to fragments. "Named crocodile. Spawns 80% of the time. Drops the wand (40%)" in every entry read just as mechanical, and new players couldn't follow it. Use ordinary running sentences of different lengths, and put chances in brackets after the item.
- Give the finished text to a fresh subagent, mixed with player-written pages and without saying which is which. Ask which sentences read like an AI wrote them. A second one compares the facts of the old and new text against the game's code.
- Never describe the page itself: how it is sorted, what a name, link or picture on it is, or what "this page", "each page" or "the table" shows. "These quests belong together. The name of each questline is its first quest" and "Each page tells you who they are" were both cut without a loss. A heading may stand without a sentence under it. Send readers on with "For raids, see [[Raids]]" or a "See also" line instead of "[[Raids]] explains raids". Search the text for "page", "table", "list", "explains", "shows" and "below" before you show it.
- Use the verb a player would use for a thing. A chest doesn't "hold" gear, you get gear from it. A map doesn't "lead" you anywhere, you use it to find a chest. Search the text for "holds", "leads", "decides", "grants", "yields", "offers" and "lies" before you show it.
- Describe enemies in the terms of the game: a boss spawns, has a placeholder, aggros, adds, drops something, and you pull it or clear the room first. The maintainer rejected "Like most of the leaders here, he isn't always at home" and "She leaves you alone until you attack her, but the drones around her don't", because no player talks that way. Search the text for "lives", "stands", "waits", "often", "sometimes", "now and then", "leaves you alone" and "has the" next to an enemy's name, and check the spawn and aggro data for what the sentence should say.
- Change the subject and the opening from sentence to sentence. Making the player the subject everywhere gave pages full of "You can", "You find" and "If you", and turning every card into an instruction gave eight that began with "Look for the". Put a fact that is true for most entries, such as "the enemy always drops the key", once in the introduction.
- When you show examples from a larger group, say that there are others and where to look them up. Two rare enemies without a word about the others looked like all of them. Don't list the whole group instead: a table of 36 rare enemies with their placeholders was rejected as "way too verbose, and not a polished look at all". A guide page explains a rule with one or two examples, and the enemy's or item's own page has the numbers.
- Leave out closing advice that repeats the sentence before it, such as "Use it to finish an enemy, not for every spell".
- Advice, such as a kill order, where to farm or what to buy first, comes from players who did it or from the developer, never from your own reading of the code. Search Discord for whole conversations with the nicknames too, weigh who says it and for which patch, and then check that the code agrees. A kill order worked out from the code alone told players to kill the Shadow of Vitheo last, and the developer says first. Facts such as damage and timers can come from the code.
- Before you name a button, menu or default key, check that the current scene shows it and that no start-up code overrides it. The scene still holds switched-off buttons, such as "Load Backup", and `ControlProfile` replaces the mouse defaults in `InputManager`.

## Zone pages

- Before you write or change a walk, read two published ones from top to bottom, such as *Vitheo's Watch* and *Soluna's Landing*, and collect what people, books, quest texts and the SimPlayers' guild chat say about the zone. Start each place from that. A walk written from a list of game facts reads like a data sheet, and the maintainer rejected four of those.
- Write a zone page as a walk through its places, in the order players reach them. Each place gets a large picture (`Lead`), its part of the story and a quote (`Said`) from someone there, a book or the SimPlayers' guild chat. The maintainer rejected lists of places and bosses with their drops, because those only repeat other pages.
- Players come to a zone page to get in, find their way, see whether the zone suits their level and learn who is there. Put levels, dangers, the nearest wishing well and the way in under "Before you go" beside the map.
- Name a boss where it belongs in the walk and link it. Its drops, chances, attacks, timers and damage numbers belong on its own page. Leave out how to fight it, such as what to pull first, what it casts and which warning comes in the chat. An earlier exception for attacks that surprise players filled the walks with fight tactics, and the maintainer had them removed. A danger of the place itself belongs in the walk, such as the heat in a crater or a wyrm that roams the whole zone. The steps of a quest belong on the quest page.
- Balance the walk between the place, its people and what players do there. A quest or an item belongs in it when it says who someone is, what they want or why players come, such as Annaleigh, the inventor who wants Nagalok claws. It becomes too much when most sections of a page are errands and drops. Then keep the ones that carry the place and leave the rest to the list under "Quests". The maintainer rejected both a page that read like a quest list and a rule that bans quests, so read the page as a player and decide.
- Link a group, a person or a place where the page first names it: the Wisp, the Sivakayans, the Priels, the Molorai, the Azure Guard and the Braxons to their faction pages, gods to their own pages, and an event to its section in *History of Erenshor*. Read the target first, because the link must fit what the sentence says.
- Whether an enemy attacks on sight follows from the standing, not from `aggressive_towards` alone. An enemy attacks the player at a standing of 0 or lower, and one without a faction gets the standing -300 when its type is evil, undead or predator. It stays calm with an aggro range of 0 or a friendly faction, such as Failed Cremation and the Slumbering Queen. `LoadGenericWorldFaction` and `NPCAggroArea` have the rule.
- The cover makes a player want to go there. Show what sets the zone apart, such as an island with its lighthouse in a red sea or a figure in the light at the end of a dark tomb. A corner of a building, a wall or an empty floor fits any zone. Judge it at the size on the page, beside the covers of the neighbouring zones.
- Decide for each picture in the walk what a visitor would remember, and frame that. For a creature or a person with a striking look, such as Shivunax, Druo or Sigrid with his dogs, that is a close picture. For a village, a shrine, a camp or a lighthouse, it is a view from where all of it fits. The maintainer rejected both formulas: one figure on empty ground on every page, and then wide views in which the subject was a dot on an empty lawn or floor.
- Put a new picture beside the one it replaces, at a large size, and keep the old one unless the new one is clearly better. Reject a picture with a cut-off subject, something in front of it, a figure from behind, or mostly empty ground. Mood counts: a lone figure in blue light beat a bright empty hall.
- Check that the picture shows what the text beside it says. A sentence about red light needs the light in the picture, and a statue needs its front. Show the place in the state that the text describes. The capture character has done no quests, so an enemy who leaves for good after a quest still stands there, such as the Reliquary Fiend in the furnished hall.
- Fold an ending, a secret or a solution with `{{Spoiler|What it is about|2=Text}}`, and don't show it in a picture beside the box either.
- Give every boss a marker on the map that leads to its place in the walk. `check_zone_coverage.py` checks this.

## Lore

- Put lore in a section `Story` on the page of the faction, zone, god or character it is about, after what players need for playing and before long lists. The page *Lore* leads to it. Separate lore pages would hide it from players who look something up, and Erenshor is one game, so its pages have room for both.
- Take lore from books, item texts, dialogue and scenes in the current game data. Read every text that names the subject before you write. Read the whole book, not only the sentence you quote. *Savannah's Musings* calls a beast "shaped like a Malaroth", and the pages around it show that it is a Malaroth with an affliction. Say what a place is in the story, not only how it looks: the dark side of *Azynthi's Garden* is another realm and not the island at night.
- Link who says something or where it is written, in the sentence that uses it. When texts disagree, tell both sides. Leave out theories.
- Fold endings of quests and raids with `{{Spoiler|What it is about|2=Text}}`.
- Use names instead of "he", "she" or "it" when a paragraph has more than one person, and say who someone is where the name first appears. Readers lose track of the story otherwise. Test a new story text with `skill://persona-trials` before the review.
- Keep the full text of a book or letter on its item page, and don't copy long passages elsewhere.

## Interface gadgets and dependent pages

1. Sync live `MediaWiki:` pages into the local preview before importing: `uv run erenshor wiki sync-interface`.
   Maintain gadget sources and registration in `wiki/gadgets/gadgets.toml`.

2. Set dedicated interface-admin credentials in the local configuration before a production deploy.
   The content bot cannot edit `MediaWiki:` pages. Preview, deploy, or restore gadget source pages:

   ```bash
   uv run erenshor --dry-run wiki deploy-interface
   uv run erenshor wiki deploy-interface
   uv run erenshor wiki rollback-interface
   ```

   `deploy-interface` records its own manifest under `output/wiki-interface/`.
   Rollback checks revisions and leaves newly created interface pages in place.

3. After a module or template change, refresh pages that embed it:

   ```bash
   uv run erenshor wiki refresh-embedded --dependency-title Template:Item --namespace 0
   uv run erenshor wiki refresh-embedded --page 'Example Page'
   ```

   Use at least one `--dependency-title` or `--page`.
   A dependency title also requires at least one `--namespace`.
   Use `wiki audit-links` to include live link checks. An error finding exits nonzero.

## Local MediaWiki validation

Use `wiki-dev/` to check the rendered pages through MediaWiki `action=parse`.
Run these commands from the repository root:

```bash
wiki-dev/bootstrap.sh
uv run erenshor wiki sync-interface
uv run python wiki-dev/import_pages.py
uv run python wiki-dev/smoke_test.py
```

The smoke harness null-edits and purges each page it checks, so a module or template change reaches the render, and then checks rendered pages through MediaWiki `action=parse`, not raw source text.
Format Lua with `scripts/with-dev-env.sh pnpm exec stylua <files>`. The commit hook runs `stylua --check` on staged Lua files.
For a regenerated article, copy its text to a temporary `.wiki` file under `wiki-dev/fixtures/pages/`, then reimport.
Check its title through `action=parse` and inspect the parsed HTML. Remove the temporary fixture afterward:

```bash
curl --get 'http://localhost:8088/api.php' --data-urlencode 'action=parse' --data-urlencode 'page=<article title>' --data-urlencode 'prop=text' --data-urlencode 'format=json'
```

Use `wiki deploy-repo-pages --render-check` for the final compatibility check with wiki.gg when a deploy is risky. The local stack loads the small fixture data modules of `wiki-dev/fixtures/modules/`, not the generated ones, so its testcases and smoke rows use fixture keys, and it cannot show a module that is missing live. To see real rows locally, use `wiki-dev/preview_real_data.py` as `wiki-dev/README.md` describes, and restore the fixtures afterward.
