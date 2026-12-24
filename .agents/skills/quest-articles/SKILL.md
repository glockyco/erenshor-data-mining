---
name: quest-articles
description: Research, draft and publish an Erenshor wiki quest article in the step-card layout. Use when writing, migrating or reviewing a quest page.
---

# Quest articles

A quest article covers one quest part. Data parts render from the generated quest data: the infobox (`{{Quest data}}`), the journal (`{{Quest journal}}`), each step card's picture, item sources and dialogue (`{{Quest step}}`), and the chain timeline (`{{Quest chain}}`). People own the lead, the step titles and text, and the notes. Publishing follows `wiki-templates`.

Every quest page uses this layout, with the infobox beside the lead and no layout HTML in the page text. Do not give a quest its own page design.

The infobox says which quests and locked areas the quest requires and opens, and the notice of a quest that cannot be completed comes with it. Do not state either in a template parameter. Add `==Quest chain==` with `{{Quest chain}}` when the facts print a chain. Give a quest of the chain a `summary <quest key>` when the first sentence of its journal does not say what to do.

## Collect the facts

1. Run `uv run erenshor wiki quest-facts <quest key or page title>` for the quest and for each quest its chain names. It prints what the quest requires and opens with the reasons, its chain, the start route with the conversation path and its hints, the required items with all their sources, the turn-in and its dialogue, the rewards, the event texts that scene scripts write to the chat, the path of the fetched page text, and other lines in the game that name the quest's characters.
2. Read the live page and the pages that name the quest, its items and its places, such as guides, zone pages and item pages. Keep what editors found that the data does not show, such as routes, landmarks, dangers and tips. Editors' claims are reliable unless the game contradicts them, but check each one in the facts, the code or the game before keeping it.
3. When the facts leave a question open, read the shipped code under `variants/main/backups/build-<build>/scripts/Assembly-CSharp/`, for example `NPCDialogManager.cs` for how keywords match. When the code depends on scene setup, check it in the game with a test character, as `runtime-eval` describes. State game behavior only as the code or the game shows it.
4. Check that every step says how the player gets there and in: the travel, the key, the quest that makes a character or object appear. A step that names only the goal leaves the player stuck.

## Find the intended path

- Take the conversation the facts print, not only the keyword that hands out the quest. Players who skip it miss the story, and the step text says what the skipped lines tell. Every keyword that a step tells the player to say appears in its foldout. `dialogue=start` shows only the path that hands out the quest, so a step that also names other keywords uses `dialogue=talk` with `greeting=yes` and the keywords in order.
- When no reply mentions a keyword, the build fails until `dialog-hints.toml` explains how a player learns it. Search the facts' list of lines that name the character, journal texts and item lore for the word. Write one sentence that names the source, and use `{source}` for its link. When nothing in the game names the word, say what the player has to infer and from which line.
- When a hint in the game points the wrong way, such as a note that names a place the character has left, say where the character is and why the hint differs.
- Order the steps as the game expects a first-time player to take them. Mention a faster order only when it skips nothing the player needs.

## Write the steps

- Step 1 is how the quest starts: the conversation, the note, or the previous part. A quest that starts when you hand in an item, such as Bear Meat for Fredrick, begins with getting the item. The last step is the turn-in.
- One step per action at one place: talk, collect, kill, use, hand in. Give the step the character or item the player meets as `subject`, and the place in the text.
- When the facts print event texts, give the step where they appear `dialogue=event`, so its foldout quotes them as the game prints them. Do not paraphrase them in the step text.
- For a collect step, name the nearest or easiest source in the text that fits the level of the quest's other steps. Send players to enemies, not to friendly NPCs that happen to drop the item, and the source list puts such NPCs last. Compare the zone's enemy levels before you recommend it: a raid plane is no source for a key to a level-26 dungeon when a pond or a world drop gives it too. The step lists the sources from the data. Leave out `sources` when the item has one source that the text already names. List several items in one `sources` when one step collects them.
- Write as a player who walks a friend through the quest, like the Raid Unlocking Walkthrough and The Mystery of Bellwain Island do. Reread one of them before a batch. Move the reader through the world ("Head up the hill", "Return to the docks", "Travel to Abyssal Lake"), say what a step unlocks in the same sentence, and add the advice that saves a trip ("It'll save you time later if you grab an extra one here", "While you are there, also loot ...").
- Join related facts into flowing sentences rather than one short command each. Avoid opening every step with "X stands at ...". Short asides in brackets help, as the guides use them: "(the ghostly deer inside the portal)", "(no quotes)".
- Explain a mechanic so that the reader knows what happens and why: "Without the pin, the pupils attack you on sight", not "so that they leave you alone". Read the code before you write it, and never write a phrase such as "it shows you the way" or "opens up" in place of the mechanic.
- Each keyword goes in as `{{Keyword|word}}`, which prints it in the game's green brackets.

## Required and optional

- A step is required when the quest cannot complete without it. Give every other step `optional=yes`, and say in its text what it gives the player, such as the story or the only hint where a character is.
- Within a step, write the required action first and the optional extra second: "Ask about [Azynthi] to get the quest. To hear how Ripper took the keep, ask about [pilgrim], ... first."
- An alternative that also completes the step goes into the step text, not into Notes. Notes hold facts that fit no step, such as a key that cannot be replaced.

## Words

- Call a character by its encounter tier where the role matters: a boss, an elite, an enemy, an NPC. Say "rare spawn" separately, and keep the spawn chance apart from the drop chance, because a rare boss can still always drop its item.
- Name the enemies that drop an item. Use a lore or faction name only for the story or when it covers exactly the source group.
- Use "loot" for a drop, "buy from" for a vendor, and "give [item] to [name]" for a hand-in. Write "in one trade" only when the items must go together.
- Name the input when it matters: click the hidden wall, click a locked door with its key in your bags (the key then moves to the keyring), right-click an item in your bags to use it, hover over an item in your bags to read it, walk onto a boat to travel. Give one instruction per action. Players who turned on the setting that requires right-click for item info see the game's own "Hold 'RIGHT CLICK' to view info".
- Place things by landmarks the player sees: "under the giant stone archway", "inside the giant skull", "behind an invisible wall off the docks". Take landmarks from the editors' pages, the guides, the zone pages or the game, and never invent one. Give the coordinates in brackets after the sentence only where no landmark places the spot well, through `{{Coords|<character key>}}`.
- Put a number from the game data in through its template, so the text follows the data after an update: `{{Spawn chance}}` for a character that does not always spawn, `{{Respawn time}}` where the player waits for a respawn, `{{Drop chance}}` for a drop or catch that is not guaranteed, and `{{Coords}}`. Give the spawn chance of every character that does not always spawn. The draft check rejects typed percentages, catch rates and coordinates.
- Check each term against the live page, the character pages and the zone roster tables before writing it.
- Name an item with its link in every step that loots, buys or gives it. A short form such as "the journal" works only after the full name in the same step. When the item shares its name with the quest, add what it is: "the journal Wishlan's Hope". Count items by their name too: "Passages 1 to 4", not "all four passages".
- Write as players talk: kill, spawn, respawn, despawn, drop rate, quest log, "if you don't already have one". Avoid formal words such as "defeat", "carry", "absent" or "receive", and "hold" or "holds" for "has" or "contains".
- Leave out sentences that only point at a list the step already shows, such as "the item page lists other sources". When a step shows a source list, the text says where to look ("enemies in the church can drop it") and the list names the sources. Naming them in both places repeats them, and the text can disagree with the list's nearest zone.
- Where a step leads into the next quest, name and link it in the step, such as "sends you to Lucian, which starts [The Loss Stone Pt. 2]", so the reader sees how the quests connect. Leave out bookkeeping that connects nothing, such as "the quest starts and completes with this trade".
- Give the numbers a player acts on, not the code's mechanics. "Stay in its sight for about 13 seconds" helps. A timer that "runs back down three times as fast" retells the script.
- Write the lead as a plain statement of who wants what and where. Leave out dramatic teasers such as "and that wakes something in its keeper".

## Review and publish

1. Write each draft to `variants/main/wiki/quest-drafts/<page title>.wiki`. A page covers one quest as the quest log lists it. A page that covers several quests gets one draft per quest, with its own page title in `mapping.json`. When the game gives several quests the same name, title them with a number, such as `Ripper's Questline (1)`, and draft the shared name as a page that lists them and ends with `__DISAMBIG__`. Record a page that does not exist yet under `authored` in `content-lifecycle.json`.
2. Run `uv run python src/tools/check_quest_drafts.py <titles>`. It checks the text rules and renders each draft with the live modules and data, without writing to the wiki. When a draft uses templates or data that are not live yet, load the preview of step 3 first and add `--render-api http://localhost:8088/api.php`: the drafts then render on the local wiki, and links are still checked on the live wiki. Fix every problem it prints.
3. Load the drafts into the local wiki with `wiki-dev/preview_real_data.py`, as `wiki-dev/README.md` describes. Render every page at desktop and phone width with managed Chromium (`app: "chromium"`), and inspect each screenshot. Headless WebKit can leave pictures unpainted on tall pages. Restore the local wiki afterward.
4. Turn the drafts into a guarded edit file with `uv run python src/tools/migrate_quest_pages.py --output <file> <titles>`. It refuses a draft that drops a section of a live step-card page. When the pages need templates, modules or data that are not live yet, prepare them together through `publish prepare` as `wiki-templates` describes. Otherwise use `wiki apply-page-edits` with a dry run. Read every prepared page diff.
5. Show a batch of pages on one card with the live page and the draft side by side, each line that the run removes beyond the change you show, and the digest when the batch goes through `publish prepare`. Ask in one question whether to publish exactly this batch. Record the steps a reviewer rejects and why. When a draft changes after the card, prepare the batch again and show only the changed pages.
6. Publish the approved batch and verify the live pages in a browser.
