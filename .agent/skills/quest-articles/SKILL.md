---
name: quest-articles
description: Research, draft and publish an Erenshor wiki quest article in the step-card layout. Use when writing, migrating or reviewing a quest page.
---

# Quest articles

A quest article covers one quest part. Data parts render from `Module:Erenshor/Data/Quests`: the infobox (`{{Quest data}}`), the journal (`{{Quest journal}}`), each step card's picture, item sources and dialogue (`{{Quest step}}`), and the chain timeline (`{{Quest chain}}`). People own the lead, the step titles and text, and the notes. Publishing follows `wiki-templates`, and task 5.3 of `publish-wiki-data-views` holds the layout decisions.

## Collect the facts

1. Run `uv run erenshor wiki quest-facts <quest key or page title>` for every part of the chain. It prints the start route with the conversation path and its hints, the required items with all their sources, the turn-in and its dialogue, the rewards, the chain, the live page text, and other lines in the game that name the quest's characters.
2. Read the live page. Keep what editors found that the data does not show, such as routes, dangers and tips. Check each claim against the facts before keeping it.
3. When the facts leave a question open, read the shipped code under `variants/main/backups/build-<build>/scripts/Assembly-CSharp/`, for example `NPCDialogManager.cs` for how keywords match. State game behavior only as the code or a recording of the same build shows it.

## Find the intended path

- Take the conversation the facts print, not only the keyword that hands out the quest. Players who skip it miss the story, and the step text says what the skipped lines tell.
- When no reply mentions a keyword, the build fails until `dialog-hints.toml` explains how a player learns it. Search the facts' list of lines that name the character, journal texts and item lore for the word. Write one sentence that names the source, and use `{source}` for its link. When nothing in the game names the word, say what the player has to infer and from which line.
- When a hint in the game points the wrong way, such as a note that names a place the character has left, say where the character is and why the hint differs.
- Order the steps as the game expects a first-time player to take them. Mention a faster order only when it skips nothing the player needs.

## Write the steps

- Step 1 is how the quest starts: the conversation, the note, or the previous part. A quest that starts when you hand in an item, such as Bear Meat for Fredrick, begins with getting the item. The last step is the turn-in.
- One card per action at one place: talk, collect, kill, use, hand in. Give the card the character or item the player meets as `subject`, and the place in the text.
- For a collect step, name the nearest or easiest source in the text. The card lists the sources from the data. Leave out `sources` when the item has one source that the text already names.
- Plain prose: short sentences, no run-ons, and the keyword in green brackets as the game shows it.

## Review and publish

1. Write each draft to `variants/main/wiki/quest-drafts/<page title>.wiki`. A page that covers several parts gets one draft per part, and its parts get their own page titles in `mapping.json`. Record a page that does not exist yet under `authored` in `content-lifecycle.json`.
2. Render every page in the local wiki at desktop and phone width with managed Chromium (`app: "chromium"`), and inspect each screenshot. Headless WebKit can leave pictures unpainted on tall pages.
3. Show a batch of pages on a card with the live page and the draft side by side. Record the steps a reviewer rejects and why.
4. Turn the approved drafts into a guarded edit file with `uv run python src/tools/migrate_quest_pages.py --output <file> <titles>`. When the pages need templates, modules or data that are not live yet, publish them together through `publish prepare` as `wiki-templates` describes. Otherwise use `wiki apply-page-edits` with a dry run first. Verify the live pages in a browser.
