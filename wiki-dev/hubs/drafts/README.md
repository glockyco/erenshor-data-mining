# Full article comparisons

Run `python wiki-dev/hubs/drafts/review_articles.py OUTPUT_FOLDER` from the repository root with wiki-dev on port 8088, httpx, Playwright, Chromium and WebKit. Choose a fresh folder outside Git. Open `index.html` there and choose Compare. Share only with reviewers who can see the source pages. The link to the current article requires wiki-dev.

The gallery pairs 96 full-page images from 16 articles at desktop 1440, WebKit 390 and Chromium 320. They are static captures. The runner parses proposed wikitext locally and rearranges the existing article in memory. It does not save wiki pages. The older reader-drafts excerpts remain for review history.

## Review as a player

- Follow **The Mathers Note → The Mathers' Demise → Old Church Key → Acceptor**. Can someone who already found the note skip to Yarren? Keep the spoiler warning, journal, step maps, optional dialogue, key reward and link into the church. Check nighttime access in play.
- Compare **Mino Hatchet** and **Cinder of Birth**. Keep the actual quality switcher, stats, restrictions and triggered ability in the game card. Put the render and transaction facts in the character-style sidebar. Allow space in the article for drop rates and other sources. Test whether prices alone justify a separate panel on sparse equipment.
- Compare **Sylvan Giant's Blood**, **Gift of Fernalla**, **Spell Scroll: Tangle** and **Treasure Map**. Explain what each unlocks, where to find it and when a recipe, spell, vendor or map deserves a direct link. Preserve the difference between a spawn roll and a drop roll. Check links in both directions.
- Start with **Alice Hewer's Necklace** and **Seaslimed Bracelet**. Separate quest pickup, hand-in and physical location. Check the route from the island into the tomb. On mobile, compare how quickly readers reach the steps with how easily they find rewards behind Quest details.
- Compare **A Way To Erenshor**, **Malaroth Food**, **Accessing the Ethereal Planes**, **A Dying Wish, Part 4** and **The Life Flame**. Keep alternate outcomes together. Show shared ingredients once and identify the addition that changes the result. Keep prerequisites next to the chain and retain branches, faction effects and notes.

The [Guild Wars 2 item layout](https://wiki.guildwars2.com/wiki/Glob_of_Ectoplasm) helped separate game text from acquisition and uses. [BG3's quest walkthrough](https://bg3.wiki/wiki/Save_the_Refugees) shows how several routes and outcomes can share a page.

## Implementation boundary

The study reuses Profile.css, existing images and live local component markup. The browser checks image decoding, unresolved links, selected overflow boundaries, counts of steps, maps, foldouts, chains and game cards, first and last quality selection, opening a dialogue where present and one desktop item hover. These checks passed for the initial set. Manually check map destinations, prices at each quality, keyboard focus, touch, anchors, alternate paths and the reading order without scripts before accepting a pilot.

The first quest paragraph is replaced for comparison only. Compare every changed passage with the credited original and preserve player advice and references. In production generate stable markup from the existing item and quest modules. Share the character heading, navigation and fact styles. Keep tooltips independently usable on other pages. Derive recipe groups from exact ingredient identities, quantities and results. The oven example and authored jump in these studies are specific to their samples. Never migrate by rewriting rendered HTML or by assuming step numbers stay fixed.

Keep these proposals out of the [Journal release](../roadmap.md#first-candidate-inventory). Pilot one linked route after review, including edit preservation, old anchors, caches, page budgets and rollback.
