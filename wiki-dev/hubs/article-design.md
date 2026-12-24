# Article design in wiki-dev

Start with the questions a reader brings to the page. A letter should be comfortable to read. A shopping list should be easy to scan. A walkthrough should help someone who has already done the first few steps. Keep the same places for navigation, facts and supporting detail across those tasks.

[Article layout.css](Article%20layout.css) is the shared TemplateStyles source. Character profiles and the Mathers articles load it. The [comparison gallery](drafts/README.md) also loads it, alongside experimental styles. Older articles, directories and maps still have independent styles. A gallery experiment is a proposal until someone has tested the actual template on wiki-dev.

## Ownership

| Owner | What readers see | Rule |
| --- | --- | --- |
| Wiki skin | Title, section headings and rules, body type, links and category footer | Inherit the skin. Avoid inline font, background and link overrides. |
| Theme | Tables, contents, older infoboxes, and the parts of guides: link bar, lead, entry, tile, quote, note and finder | [theme.css](../../wiki/gadgets/theme.css) and the templates that `Erenshor Wiki:Building blocks` shows. It carries the look of character profiles and illustrated zone pages to every other page. Characters and zones use their own templates. |
| Article | Parent link and local jumps, facts beside prose, sources and walkthroughs | Use one fact panel. Keep ordinary sections on the page background. Put the parent first, map last. Retain the native Directory link when the existing template supplies it. |
| Game | Item and spell tooltips, dialogue keywords, rarity, encounter markers | Preserve recognizable cues. Pair colour with text, shape or a label. Keep an effect next to the item. Use left alignment for long letters. |

## Sources

Take levels, chances, formulas and rules from the current game code and data, because they change with patches. Use talk with the developer and players for what the code can't tell: why a rule exists, how a fight or a zone feels, what confuses people. State such a reason as fact only if the current game still works that way, and never name a private channel.

Use the game's own words for commands and windows, such as Consider and Group Builder.

## Shared visual choices

| Role | Value in the shared sheet |
| --- | --- |
| Fact surface and group headings | Deep navy `#172531` and blue `#153958` |
| Transparent artwork | Slate `#445167` to `#252f40`, contained and uncropped |
| Structure | Outer rule `#947633`, navigation `#816933`, quiet dividers `#35414b` in facts and `#494636` in lists |
| Text | Inherit body and links. Labels `#e0e5eb`, supporting text `#dfd8c6`, focus `#ffda69`. Preserve Keyword green for words a player can say. |
| Scale | Body line height 1.55, compact rows about half an em of padding, a full em or more between groups. Let the skin define heading sizes. |
| Layout | Desktop facts about one third of the column, capped at 21em. Stack at 760px and below. Verify narrow columns separately. |

Change shared values at their source. Keep a single definition for a visual decision wherever the markup permits it. Quest pages use Template:Quest data and the layout of the `quest-articles` skill. Template:Quest profile is retired and goes once no live page uses it. Check the sanitized CSS in MediaWiki before adopting new syntax. Avoid global overrides of other contributors’ templates.

## Decisions for editors

- Use the existing ItemLink, CharacterLink, QuestLink, Keyword, Quest step, Quest chain and map helpers. Preserve stable keys, tooltip behaviour, fragment IDs, keyboard focus and the plain link underneath each enhancement.
- Reserve the facts panel for scan-friendly properties. Drop sources always belong in the article. Give the name and location a common left edge and align quantities or rates at the right. Keep the number with its unit. A spawn chance and a drop rate answer different questions.
- Use ordinary prose for one finding. A recipe with one result can introduce its ingredients in a sentence. Use a table for genuine comparisons. Avoid a special banner, heading or inset when the sentence already explains the relationship.
- Before adding a component, show the problem on real pages. Try the smallest, densest and most unusual examples. Record which existing pattern failed, who owns the replacement, and which obsolete selectors can go. Keep exceptional story content in the article.
- Inspect entire pages side by side at 1440, 390 and 320px. Check both edges of the content column, image clarity, line breaks, repeated names and what comes before the first useful action. Follow a link away and back. Verify the destination, focus, dialogue, tooltips and script-free reading order. Record failures as regression cases.

## Next consolidation

1. Extend [Item sources](Item%20sources.lua) only after checking the next data shape. The item pilot covers vendors, named and common drops and item openings. It groups copies by source, rate and quantity, preserves location conditions and ranks before folding. Multiple conditional alternatives, variable named rates and alternative probability units need their own tests. Keep QuestData's nearby shortlist distinct from complete item provenance. Pass structured rows to the same presentation once its selection rules are settled.
2. Audit directories and maps against the same colour roles, focus treatment and link behaviour. Keep distinct marker shapes. Avoid repainting the skin or shipping the draft stylesheet wholesale.

## Reader copy

Use straight double quotes and straight apostrophes throughout articles, captions, labels and drafts. Keep original revision snapshots intact. Preserve the wording of dialogue and distinguish a character's belief from established lore.

State each fact in full where the page raises it. Do not tease it, joke around it or save it for a punchline. The character of a page comes from what people in the game say, quoted exactly, and from its pictures.

Give the detail that changes what a player does. For a night spawn, distinguish when the character can appear from when they leave. Cut repeated instructions, unsupported claims such as "the only hint", and descriptions of things already obvious from a nameplate. Read the opening, infobox and first section together before deciding what to repeat.

Quest pages and the Journal can describe objectives and rewards without a blanket spoiler banner. If a passage gives away a different storyline or a late reveal outside the current task, label that passage and keep it optional. Leave directions and rewards visible.

## Compare saved components

Run `python wiki-dev/component_review.py NEW_OUTPUT_DIRECTORY` in the project environment with wiki-dev running. Open the resulting index outside the wiki. Each example is a screenshot of a saved page at 1440, 390 and 320 CSS pixels. The linked local pages exercise their own templates, styles and gadgets. Keep the output private. Compare one change at a time against the previous capture, then read the whole article. The gallery cannot check surrounding spacing or interaction by itself.

## Editorial review

1. Follow the route from the directory through the article and back. Check the first useful link, the actual destination after a redirect, the selected map stop, keyboard focus and the return trip. Include readers who arrive halfway through a quest.
2. Start with a detail that changes what a player understands or does. Read the journal, dialogue, books and item descriptions. Attribute a character's beliefs. Keep conflicting accounts distinct. For example, Passages 2 and 3 disagree about Sivakaya, and Passage 5 explains the split. Use straight quotes in authored prose. Remove filler, generic spoiler notices and descriptions that merely identify something visible under a nameplate.
3. Check scene and model names against the environment, visible approach and game logic. A shared mesh alone cannot identify a deity. Capture a recognizable setting, a clear subject facing the camera and nearby landmarks. Check the actual rare spawn. Keep a distinct purpose for every photo and avoid duplicating a scene in the infobox.
4. Verify entrances and return routes separately. Include the compass, accessible labels and coordinates, using letters for distinct entrances even if the destination repeats. Check conditions by spawn, time, phase and quest. Distinguish an encounter chance from a drop chance.
5. Exercise a long name, an empty reward, a conditional source, a missing image, a dense vendor and a quest with no successor. Check links and tooltips in prose and tables. Try keyboard controls and no scripts. Compare actual anonymous desktop and phone layouts before calling a batch ready.
