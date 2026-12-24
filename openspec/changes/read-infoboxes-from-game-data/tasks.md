# Tasks

## 1. Items

- [ ] 1.1 Build the item infobox from `Item profile` with every source kind, quality cards, the loot-rate wording and the item ID. Verify: a random sample of 40 items and one item of each source kind render on the local wiki without an error, and screenshots at desktop and phone width are approved.
- [ ] 1.2 Generate one infobox call per item and keep the editors' `othersource` text that the data does not cover. Verify: generation tests cover a page with an editor's note, a page with several items and a redesigned page.
- [ ] 1.3 Publish in batches after approval, then delete `Template:Item`, `ItemData` and the item generators that no page uses. Verify: no article uses the old templates, and a second generation plans no edits.

## 2. Abilities and stances

- [ ] 2.1 Let `Template:Ability` and `Template:Stance` read their datasets by stable key, and add the Spells and Skills categories. Verify: the local wiki shows one page of each kind with the facts of the live page.
- [ ] 2.2 Publish after approval and delete their section generators. Verify: a second generation plans no edits.

## 3. Characters

- [ ] 3.1 Publish a character dataset with stats, class, spawns, respawn, faction and drops. Take spawn places from the public item source view, and compare them with `wiki_character_spawns` once. Verify: each difference has a recorded cause.
- [ ] 3.2 Let `Character profile` read the dataset, first on the 14 redesigned pages, then on the others. Show the level scaling of treasure guardians and what a boss opens. Verify: screenshots of a boss, a vendor, a shared page and a treasure guardian are approved.
- [ ] 3.3 Publish after approval. Verify: no article uses `Template:Character`.

## 4. Cleanup

- [ ] 4.1 Delete the merge engine, the Jinja article templates and the validation of the old infoboxes. Measure how many pages re-render when `Data/Links` gains one entity, and split it if the number is a problem. Verify: `uv run erenshor test ci` passes.
