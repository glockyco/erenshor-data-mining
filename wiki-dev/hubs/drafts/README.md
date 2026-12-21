# Full article comparisons

Run `python wiki-dev/hubs/drafts/review_articles.py OUTPUT_FOLDER` from the repository root with wiki-dev on port 8088, httpx, Playwright, Chromium and WebKit. Choose a fresh folder outside Git. Open `index.html` there and choose Compare with baseline. Use Compare designs on samples with two treatments. Share only with reviewers who can see the source pages. The link to the current article requires wiki-dev.

The gallery pairs 168 full-page images from 23 articles at desktop 1440, WebKit 390 and Chromium 320. They are static captures. For the four Mathers articles, the baseline comes from the reviewed local revision and the proposal is a direct capture of the saved page. Install the Mathers pilot before generating the gallery. The other quest proposals use MediaWiki's parser to render the same [Quest profile](../Quest%20profile.wiki) with the actual page title. The browser places that component into the experimental article and triggers the installed gadget. Add new fields to the [Lua renderer](../Quest%20profile.lua). Never recreate the quest card or phone controls in the review script. The ten other item proposals parse [Item profile](../Item%20profile.wiki) and [Item sources](../Item%20sources.wiki) on wiki-dev. Their templates load the installed styles. Keep their stable keys and editorial arguments in articles.json. Use GameData for item facts and locations. Preserve the existing tooltip and quality controls. The other samples use the current wiki-dev page as their baseline. It does not save wiki pages. The older reader-drafts excerpts remain for review history.

## Review before sharing

Generate into a fresh directory. A failed run can leave partial images. Only replace the review gallery and archive after the runner succeeds and the index opens. Check the original-size images as well as the scaled gallery. Compare Alice and Mathers side by side, then compare the long letter with Water, Cinder and the key on a phone. Check the Sylvan Giant recipe sentence on both sides of each icon, including punctuation. Review the saved pages independently of the proposals.

The runner compares computed card, portrait, title and row styling between quest proposals at each width. It checks inline item text against adjoining prose, both edges of the article, compact mobile facts and a full-width quest card. Keep flex layouts for icons inside list and table cells. In prose, inherit ItemLink's inline alignment. Wait for MediaWiki to initialize the expandable lists before comparing source text.

## Decisions to test before implementation

Start with Cinder of Birth and Malaroth Food. Ten samples have alternatives. Both designs keep vendors and drops in the main article, even for one enemy. Proposed puts the game card first. Alternative puts sources first. Prefer the game card first across the whole wiki, with the Sources jump beside the parent link. Compare Cinder of Birth, Tangle and Water at the same width. For the oven compare a single ingredient table with two independent recipes. For The Lost Soul compare the seven-page table with the current walkthrough paragraph.

- Give a short source list the same care as a long one. Preserve the character, zone, rate and its unit. Check each restriction before borrowing a character's general locations for a specific drop. Keep vendor conditions, counts, quantity ranges, global rules and quest gates together. Use portraits only when they help identify someone. Never invent filler fields for a sparse item.
- Read the item text, relevant dialogue, journal and follow-up quest before writing an opening. Lead with the detail that explains the player's choice. For Malaroth Food the batch with Moongill smells strange, the bowl draws a different creature and Lucian needs its brain. Credit the dialogue and preserve the original game lines in context. Keep the route and coordinates in the steps.
- On phones keep the picture by the step heading so instructions, dialogue and tables can use the full column. Review a long word, a stack of identical items and a collection of distinct items separately. Do not lose the map or item links when shortening visible names.

## Reader conventions

- Keep the item and its activation effect together with one divider. Explain the consequences of using a second map in the lead and link Treasure Hunting there. Link class names in the infobox. Keep the game text and visual treatment inside the tooltip.
- Use the same image, name and rate columns for From items and Dropped by. Keep the original item link and icon. Label rates by action (per use or per kill). Check Treasure Map against Water at 320px.
- Include portraits even in expandable lists. The item renderer resolves portraits from Link. The runner compares expanded Water rows against the old destinations, conditions and quantities, excluding embedded style text. Only the walkthrough experiment still batches separate character lookups. For Water, verify all 12 vendors and 58 named drop sources. Plan for lazy image loading in production.
- In the article body put Vendors before Dropped by. Order named drops and item sources by descending chance within each section before folding long lists. Preserve the original order for ties and vendors. Keep chance per kill and stack size separate. Lead with the global drop rule when applicable. Merge equivalent rows only if all displayed facts and destinations match. Retain the identities behind them in the data. A shared room with two furniture choices is one location with alternatives. Some spawns may require a key even when others in the same zone do not.
- Read each quest link as a claim about a specific action. A start requirement, an ingredient source, an alternative completion and an automatic follow-up are different. Include links where players need them in the steps or chain. Use prose for a relationship that the route leaves unexplained. Check every original destination survives. Recheck the order of generated chains before migration, especially where parallel objectives are numbered.
- Describe an observable event and its consequence. A lit portal confirms quest completion. The zone inventory and Stop Sivakaya! support the travel limitation. Recheck this on game updates. Explain why the quest log still mentions entering the plane. Travel requires a future update. Promise no release or date without developer confirmation. Avoid assigning a voice to a game notification.

## Real data cases

| Sample | What to check |
| --- | --- |
| Water | Both source groups expand. Compare every destination and the full condition text with the original, including the general drop rule. Check the Hydrated panel and starting classes. |
| Celestine Portal | No price or enemy. Stop Sivakaya! explains how to build and power it. Check the current zone export before promising travel. The old plane link is red. |
| Faded Journal Entry | A long inscription, one guaranteed drop and a turn-in. Keep the letter distinct from the wiki's instructions. |
| A Treasure Hunter's Journal | The same thirteen paragraphs appear twice. Keep one only where markup matches after trimming outer whitespace. Stop for review on any difference. |
| The Lost Soul | Seven separate pages with different bosses. The first can be found in two zones. Keep the nighttime hand-in. Check the journal's coast wording against the ghost's actual position before migration. |
| Apprentice: Shards to Stones | Preserve the stack of twelve and the cheaper ten-shard golem alternative. Reconcile repeated advice in the walkthrough and Notes with contributors. |

## Review as a player

- Follow **The Mathers Note → The Mathers' Demise → Old Church Key → Acceptor**. Can someone who already found the note skip to Yarren? Keep the spoiler warning, journal, step maps, optional dialogue, key reward and link into the church. Check nighttime access in play.
- Compare **Mino Hatchet** and **Cinder of Birth**. Keep the actual quality switcher, stats, restrictions and triggered ability in the game card. Put the render and transaction facts in the character-style sidebar. Allow space in the article for drop rates and other sources. Check how the classes, slot and trade information read beside the detailed stats.
- Compare **Sylvan Giant's Blood**, **Gift of Fernalla**, **Spell Scroll: Tangle** and **Treasure Map**. Explain what each unlocks, where to find it and when a recipe, spell, vendor or map deserves a direct link. Preserve the difference between a spawn roll and a drop roll. Check links in both directions.
- Start with **Alice Hewer's Necklace** and **Seaslimed Bracelet**. Separate quest pickup, hand-in and physical location. Check the route from the island into the tomb. On mobile, compare how quickly readers reach the steps with how easily they find rewards behind Quest details.
- Compare **A Way To Erenshor**, **Malaroth Food**, **Accessing the Ethereal Planes**, **A Dying Wish, Part 4** and **The Life Flame**. Keep alternate outcomes together. Show shared ingredients once and identify the addition that changes the result. Keep prerequisites next to the chain and retain branches, faction effects and notes.

The [Guild Wars 2 item layout](https://wiki.guildwars2.com/wiki/Glob_of_Ectoplasm) helped separate game text from acquisition and uses. [BG3's quest walkthrough](https://bg3.wiki/wiki/Save_the_Refugees) shows how several routes and outcomes can share a page.

## Implementation boundary

See the [shared article design guide](../article-design.md). The study reuses Article layout.css, Profile.css, existing images and live local component markup. The browser checks image decoding, unresolved links, selected overflow boundaries, counts of steps, maps, foldouts, chains and game cards, first and last quality selection, opening a dialogue where present and one desktop item hover. The runner also tests class destinations, checks the effect seam, verifies quest relationship destinations and expands both long source lists. It reconstructs the original condition text and links for comparison after grouping equivalent entries. Separate tests before rollout must check unlock semantics against the game and verify that the displayed rate is correct for every site. Review any existing red link and preserve the original in the baseline capture. Manually check map destinations, prices at each quality, keyboard focus, touch, anchors, alternate paths and the reading order without scripts before accepting a pilot.

The first quest paragraph and individually reviewed item passages are replaced for comparison only. The study reads character renders and zones from local wiki source. Use typed game data and resolved wiki links for production. The short-source renderer assumes simple drops and unconditional vendors for these samples. Do not generalize it to arbitrary short lists with conditions. Compare every changed passage with the credited original and preserve player advice and references. In production generate stable markup from the existing item and quest modules. Share the character heading, navigation and fact styles. Keep tooltips independently usable on other pages. Derive recipe groups from exact ingredient identities, quantities and results. The oven example and authored jump in these studies are specific to their samples. Never migrate by rewriting rendered HTML or by assuming step numbers stay fixed.

Keep these proposals out of the [Journal release](../rollout-history.md#first-candidate-inventory). Use the saved Mathers route to check edit preservation, old anchors, caches, page budgets and rollback.

## Item uses

The renderer now reads the main SQLite export in read-only mode for playable class names and reviewed recipes. Run this inventory from the repository root.

```sh
sqlite3 -readonly -header -csv variants/main/erenshor-main.sqlite < wiki-dev/hubs/drafts/item_uses.sql > item-uses.csv
```

On build 27322019 this reports 909 candidate rows across 658 item keys. One row can represent a route to the same quest, a different reward slot or a second door. Preserve these distinctions until review. Empty article names need identity checks. Eleven required slots lack a direct same-variant turn-in. Never infer a recipient from the nearest character. A named spell, a disposable item and actual consumption are separate facts.

Sum repeated inputs within their recipe or quest variant. The apprentice uses 12 shards and the journeyman 10. For Sylvan Giant's Blood check the four blood types plus Vampire Fang against the mold and its one wax result. Require explicit evidence for station, vendor price, upgrade outcome and housing slot. The furniture flag alone cannot locate a piece. The Celestine Portal has a separate PortalCelestine entry in the Reliquary planning table. Designer-controlled alternatives still require individual treatment.

## Component contract for the first linked pilot

| Reader need | Shared behavior | Optional content and limits |
| --- | --- | --- |
| Return to the directory | Parent link first, then existing sections in reading order | Use ordinary links. Keep original IDs and a working no-script route. |
| Recognize the subject | Character-style facts and artwork, native item or ability card | Omit unavailable facts. Keep quest rewards and repeatability visible on phones. Derive All classes from the current roster. |
| Find a source | Portrait or item icon, linked name, location and right-aligned numeric chance | Compare like units. Keep unlocks, partial access and quantity with their row. A percentage alone doesn't establish the fastest route. |
| Follow a walkthrough | Name the action, explain any trap, attach supporting information | Use the compact acquisition rows for comparable drops. Keep mixed sources, ranges and limited availability explicit. Preserve exact map links. |
| Gather ingredients | One step per actual change of phase | The Life Flame uses four slots in one trade. A separate row per ingredient does not imply order. Show the seven Lost Soul pages separately. Keep alternate oven results and required quantities together. |
| Read dialogue | Keyboard-operable disclosure, visible focus, green game keywords | Keep dialogue wording and speaker intact. Keep indispensable instructions outside the disclosure. |
| Understand a route | Link the destination, item or character where the player needs it | Label the interactive map by subject. Show the zone overview for context, the exact spawn link for travel and the community plan only where it adds information. |

The walkthrough study ranks the existing visible subset. QuestData currently selects up to four sources using NPC status, proximity, vendor status and distance. Before migration, supply the whole eligible set to the shared renderer and sort comparable drops before limiting. Keep locality and friendly-NPC warnings visible. Verify ties, restricted sources and different quest variants. Never reorder a mixed set as if every source had a per-kill rate.

Keep generated values keyed to their export identity, manual guidance in editor-owned wikitext and layout in templates or modules. Compare the last generated value, current page and new export before writing. Retain the current revision and test restoration after an intervening edit. Do not copy the draft DOM transformations into a gadget.
