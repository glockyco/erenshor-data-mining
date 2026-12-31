# Character article review

Historical review baseline. See the [active roadmap](../../ROADMAP.md) for published scope and the next checks.

Build 27322019. Fourteen saved wiki-dev pilots use the opt-in Character profile template. Thirteen articles have an environmental photo and one portrait. Nine have locators and four have grouped maps. The Pocket Vendor is player-placed and still needs an in-game photograph. Six locators open an exact zone stop, including Alyssia at the Hidden Hills settlement. The separate interactive map link uses the source selection. Soluna uses the arena marker. Characters with multiple placements have no single position unless the eligible copies share a site.

## Local review and recovery

Generate the main data with `erenshor wiki generate-lua` first. From the repository root, choose an unused local snapshot path. Review every proposed change before applying it.

```sh
python wiki-dev/character_maps.py
python wiki-dev/check_profile_evidence.py
python wiki-dev/preview_hubs.py plan pilot.json --characters
python wiki-dev/preview_hubs.py apply pilot.json --characters
python wiki-dev/check_profiles.py
python wiki-dev/check_character_links.py
python wiki-dev/check_zone_touch.py
```

Keep the applied file outside version control. To undo a single deployment use `python wiki-dev/preview_hubs.py rollback pilot.json --characters`. For a revised plan supply each applied snapshot with `--previous` in chronological order. Preserve the earliest source and latest saved revision for each title in a consolidated recovery snapshot before rolling back layered edits. Review intervening edits individually.

For example, after a second applied pass run `python wiki-dev/preview_hubs.py consolidate combined.json --characters --previous pilot.json --previous second.json`. This reads the revision chain without changing the wiki. A missing intermediate revision, changed content or an intervening edit stops consolidation. Use the resulting file as the sole previous snapshot for the next plan. Keep the separate zone navigation snapshot. Recovery of article revisions leaves uploaded terrain files intact.

The browser checks cover seven widths from 320 to 1440 at 2× density. Inspect the pages visually at 390, 1024 and 1440 too. Test the links from NPCs and Enemies. Check Breena's seven initial offers and fourteen quest unlocks against availability predicates. The profile option on Vendor stock adds sortable prices and separates unlocks.

## Editing and ownership

The bot supplies character facts, encounter ranges, drop chances and quantities, inventory restrictions, offer eligibility, dialogue records and map selection. Editors own the lead, directions, lore, tactical advice, selected interactions, captions and photo choices. Keep quoted text faithful, including unusual spelling. Do not infer identity or allegiance from a reused mesh. Use the source revision hash and previous saved revision as review gates. A changed article needs a new editorial comparison. The production bot still needs a field-preserving integration test before migration.

Keep this pilot local. Before wider use, reconcile template ownership with bot updates, preserve contributor prose and original dialogue, and verify Soluna's player tactics in a raid.

## Article order

Start with the character's name, role and place. Add the reason a reader might recognize them. Keep the directory link, a few relevant section links and an interactive map destination near the title. Avoid a second contents list. A short article can end after its locations and drops.

| Role | Likely reading order after the introduction |
| --- | --- |
| Merchant | Location if needed, inventory, quests, dialogue. Put a short quest first if it explains a surprising access condition. |
| Story NPC | Location, relevant history, quest involvement, dialogue, consequences of combat |
| Enemy | Locations, distinctive abilities or behavior, drops |
| Boss | Access or summoning, combat, quest uses, drops |
| Raid boss | Access, mechanics and strategy in fight order, optional story outcome, drops |

Use the same infobox shell, typography, table conventions and section names. Use the render alone when a location photo shows the character, retaining the screenshot as a fallback. Document distinct forms separately. Show a short role, the encounter levels, faction and verified location. Use one location table for multiple zones. Keep the overview and external map links accessible at the top. Put HP, mana where relevant, armor and four named resistances together. Separate faction membership from signed changes on a credited kill. Friendly NPCs keep secondary combat stats folded when scripts run. On phones keep the direct map link accessible even when the map and stats are closed.

A map thumbnail earns space when it helps orient the reader. Use the same north-up projection as the zone, test the pin against the full map and label the destination. Do not select an arbitrary point for multi-zone characters. On short articles let the text and loot continue beside the infobox to avoid a gap below the location section. Check the image at actual size for blocked paths and repeat photography.

## Readability checks

- Match NPCDialogManager.cs for typed prompts. Use brackets and green `#16EC00`. Collapse case variants within one response because the game lowercases both strings. Keep greetings, class conditions and hand-ins visually distinct.
- Give icons a fixed slot so long ability and vendor names wrap under their text. Check the slot edge when comparing alignment. Some source artwork is narrower than its frame.
- Let Gold claim only the space needed for the price. On narrow screens show each unlock under its item and keep all three sort controls. Check both Joan Jetty and the furniture vendors.
- Use linked quest names as column headings for the two braziers. Separate recipes from ingredients and put quantities after item names. Check the material counts with `check_profile_evidence.py`.

## Ownership and sources

| Source | Generate or derive | Editor review |
| --- | --- | --- |
| Character, spawn and zone records | Identity, base values, per-location chances and timings, shared points, available markers | Actual encounter ranges, access, patrols, conditional triggers, finding a roaming creature |
| Character dialogue and quest variants | Exact keywords, greetings, conditions and responses with source identity | Narrative, prompt order, loop handling, branches and chronology |
| Quest character roles and requirements | Direct quest start and turn-in links, required items | Intermediate steps, story involvement and indirect relationships |
| Vendor offers | Stock by source copy and unlock, item links, prices with currency | Eligibility, class and faction restrictions |
| Spells, summons, area events and scripted encounters | Ability identity, icon, effect when supported | NPC scaling, real cast behavior, phase order and strategy |
| Loot and crafting records | Quantity where known, per-item probability, restrictions and immediate uses | Independent rolls, exclusivity and quest-specific nuances |

Preserve contributor writing outside generated fields. Compare each existing revision before adapting the layout. Use the QuestData dialogue source for both article types. Keep original words separate from explanatory links. Label speaker, keyword, conditions and outcomes in text. Keep short exchanges open. Show references to longer quest walkthroughs instead of copying them.

Use sortable rows as the baseline for stock and drops. Compare grouping only on long lists, using the same underlying records. Label each item's chance and keep conditions attached. Never merge unequal probabilities just because display rounding makes them look equal. Verify uniqueness, quantities and which copy can drop the item. Grouped lists in the image drafts use rounded wiki values for visual comparison only.

## Map and cross-link checks

Run `python wiki-dev/check_character_links.py` against the local server with the main export. It uses TemplateSandbox to compare the candidate Link module with the installed Links catalog and the map scene set. Run `python wiki-dev/check_character_coverage.py` separately for the published directory and category comparison.

Use the catalog stable key for an entity. Give Template:Interactive map link a raw zone key only for a zone destination. Use Link.selectionUrl with the actual marker identifier for a specific shared spawn. A marker indicates a spawn point, not the current position. Never substitute a similar name when an entity has no marker. Stage the catalog, Link module and wrapper before updating consumers. Confirm that unmapped rows disappear and that links in saved article HTML work before rollout.

The local audit found 969 character records, 564 markers, 338 enemy searches, 40 NPC searches and 27 without a selection. The catalog includes entries outside the two directories. Recheck after each export. Raw relationship counts include 316 quest roles, 1,062 dialogue records, 839 offers including 22 unlocks, 1,458 faction modifiers, 809 attack spell rows, 536 summon records and 80 area events. The attack skill table is empty. Do not infer the absence of combat mechanics from an empty field.

Link the first meaningful occurrence in prose and repeat where sections stand alone. Use entity templates in tables. Follow the return journey from a quest, shop, faction, drop or zone. Check direct sources separately from crafting dependencies. Audit reverse ability and faction lists before generating them. Keep contributor notes and unsupported links for review.

## Regression cases

- Alyssia Fearnon and Breena Carpenter. Greeting eligibility differs from quest eligibility. Fixed stock and blueprint unlocks should be readable without empty columns.
- Captain Kilkay. Asking about Sivakayans starts Sivakayans in Port Azure. Secure Port Azure is a separate hand-in. Preserve all authored interactions when migrating.
- Acceptor and Plaxitheris. Compare the long loot views. Keep the single-copy passage restriction visible. Check repeated items and alternative quest uses.
- A Skeleton Soldier. Preserve zone-specific timings and chances. A name match alone cannot establish that all copies drop the same loot.
- Sylvan Giant. Thirteen 1% points and one 25% point. Do not promise a fresh roll on every entry. Blood is a crafting ingredient. Check the two movement effects without assuming player spell damage applies to NPCs.
- The Abomination. The placed record starts disabled. Explain the two flames before the loot. A marker alone cannot establish availability.
- Soluna. Compare SolunaFight.cs with the existing guide. The faster waves begin below 40% and shadows below 10%. The spawn loop stops below 4%. Magic resistance can prevent knockback. Verify timings, raid tiers and tactics in play. Preserve the full background and community strategy during migration.

Open design questions include map usefulness at phone size, the default loot view for long lists, and the balance between a compact infobox and visible combat information. Keep these questions separate from live release approval.

## Evidence and layout checks

For location advice, check the scene hierarchy and the camera direction together. A landmark behind the camera can be a good direction but makes a poor caption. For Acceptor, the statue is behind the camera. Keep the direct link to the scene and verify the reverse view before adding another photograph. See zone-sources.md for the placement evidence. Keep model identifiers in the review notes. Trace player interpretations through revision history, dialogue, books and item lore. Preserve plausible identifications with a qualifier when the evidence is indirect. A generic model name alone is no reason to discard them.

### Soluna

- PlaneOfSoluna.unity links four add positions and Constellation.prefab. Constellation.cs starts a random 720–999 tick countdown at 60 ticks per game second. A survivor becomes a bear, cobra, warrior or wolf after roughly 12–17 seconds. Explain this before asking players to switch targets.
- SolunaFight.cs switches to faster constellation waves below 40% HP. The guide says 30%. The timer carries over, so crossing 40% need not cause an immediate wave. New shadow waves can start from 4% up to but excluding 10%. An existing wave can finish spawning.
- Both Corruptor references resolve to Soluna Azynthian Corruptor.prefab. NPCFightEvent.cs subtracts 28 percentage points from 100 repeatedly. Growing Voids trigger below 72%, 44% and 16% of the Corruptor’s own health.
- Preserve the guide's advice on two groups using Get Adds, switching to Voids and finishing Soluna before clearing Shadows when damage allows. These are player choices. Check the feel of that last push in a raid before generalizing across tiers.

### Edge cases

The original eight isolated drafts and stock sample are superseded by saved skin checks at 320, 390, 731, 900, 901, 1024 and 1440 pixels. With scripts disabled, test the loot table, shop, map and facts without empty controls.

- Lucian has two dialogue records at the same altar with different sets of lines. Preserve both identities. Show the early conversation first and place the later eight responses and artifact hand-in behind the spoiler control.
- Joan has 31 offers. Verify both numeric sort directions. A Brittle Skeleton appears in eight zones. Tutorial resolves to Island Tomb. Count distinct positive-chance sites and label respawn estimates as full-group values. Loomingwood Minotaur Legionnaire tests long titles and sparse copy.
- Pocket Vendor has 136 offer rows across 16 copy keys. Joining each copy to its furniture placement gives eight Wood Vendor Sets with six items and eight Stone Vendor Sets with those same six plus five. A representative room coordinate would mislead readers.
- LootTable.cs uses the unique inventory check but never filters drops by ZoneThisLootIsFrom. That field also feeds the knowledge database. The same Skeleton Soldier copy and eye reward apply in all three zones. Recheck acquisition conditions if a build changes the identities.
- SolunaFight.cs pauses new constellation waves at 80% through 75% inclusive. Constellation.cs uses 720–999 ticks at 60 ticks per second. The phase rows describe new waves only. Existing adds may still be alive.
- The Sylvan Giant layout uses the local source directive `{{Character spawn maps}}`, expanded before saving. Regenerate the two crops from the tile pyramid using `character_maps.py`. The detail maps share the zone projection. The dots are spawn sites, not roaming boundaries. Compare them with the table counts and confirm the single Silkengrass point south of Edgar. The attack records confirm Tangle roots and Biting Vines slows and deals damage over time.

### Image and lore review

Check the loaded image's natural width against its rendered width times device pixel ratio. Inspect full-size location shots at 2× and test both portrait tabs. Never stretch a small infobox thumbnail across the article. Keep the original capture available and use density-appropriate derivatives for the final wiki layout. Preserve the intended CSS width of gallery previews at high density.

For a lore connection, compare item descriptions, books, dialogue, quest text and scene references. Check the actual mesh, trigger and inventory references when object labels disagree. Record which details come from a character's perspective. See the Jaws of Sivakaya example in zone-sources.md.

## Completion standard

Every article needs a recognizable identity and role, a useful introduction, a route back to its directory and an explanation of where or how the character appears. Link the interactive map wherever a verified selection exists. Review the render, an environmental photograph and spatial guidance independently. Record an exception when the subject has no meaningful fixed site, or a shot cannot add information. A missing capture stays open. Do not mark an article complete from file existence alone.

Use a locator for a fixed site, and group positive spawn points by zone for roaming or widespread enemies. Compare site counts with the table. Check separation at phone size, vertical overlaps, north and the destination of every map. Preserve access instructions and text alternatives. A placed service needs placement instructions. A spawn point alone cannot establish a patrol.

Check access, replacements, timing, dialogue branches, quest roles, services, abilities, strategy, loot, faction consequences and relationships for relevance. Omit empty sections. Trace important claims to the game or attributed player experience. Link both ways where a destination exists. Review names and classification independently of internal ranks. Inspect the complete article with and without scripts, by keyboard and at phone and desktop sizes. Keep article-specific evidence and unresolved questions with the pilot review.


## Reference collection review, build 27322019

Use fresh output paths. The snapshot is the consolidated applied history described above. Keep the original frames, plans, capture logs and history outside version control.

```sh
python wiki-dev/seed_landscapes.py /path/to/captures --profiles
python wiki-dev/profile_inventory.py consolidated.json character-review.csv
python wiki-dev/profile_links.py character-paths.csv
```

The inventory lists 969 generated identities. Join by stable key. The 27 without a selection need a source check before adding a map. The scene counts describe distinct positive X/Z coordinates, including eligible copies. They exclude null-chance scripts and cannot distinguish floors at the same X/Z. Evidence columns count raw records. Sixteen vendor copies can represent one shop. Only applied pilots have media assessments. Unreviewed means unknown. Keep human decisions on lore, combat and return paths separate from these counts.

The link audit parses main-namespace destinations on localhost. A stale backlink index missed 21 direct returns for Joan. On this pass 272 of 390 outgoing pilot links had a direct return. A one-way link can be useful. For example, Blight Crystals leads through The Dark Flame to The Abomination, and Nighthollow Wax leads through Sylvan Giant's Blood to Sylvan Giant. Both furniture sets now lead through Breena to the Pocket Vendor. Check the actual journey before adding links.

### Maps and encounters

- Generate terrain before planning. For grouped sites, set map_key to the reviewed stable key, add cp-sites to the location table and place the local directive `{{Character spawn maps}}` after it. Use a linked zone followed by the number of sites. The builder checks counts and follows table order. More than three areas use a native selector. All maps remain readable without scripts. Never merge quest alternatives just because the coordinates coincide. Lucian has two markers at one location and keeps the interactive character search.
- The Legionnaire has 21 forest sites and two in Malaroth's Nesting Grounds. Four in the forest always roll a legionnaire. The export gives 550 seconds solo and about 306 seconds for five. Check SpawnPoint.Update and the Enemy mechanics article before citing respawn times. A Skeleton Soldier has 47 sites, A Brittle Skeleton 223 and Sylvan Giant 14. Check dense pins against the full map.
- Shivering Step uses SpawnUponQuestComplete in SpawnPoint.Start and Update. Ghost of Plaxitheris requires Find The Hider, Kio the Darkbringer requires Changing the Lighthouse. Check StopIfQuestComplete separately. Completion alone does not establish a transformation.
- Three Azure Guard groups share one title. Port Azure and FernallaField use the guard faction. Brake and SaltedStrand use the citizen faction. All use GoodGuard. A standing relationship alone cannot establish hostility.
- Joan's Bard and Fernalla responses explain the Minstrels. The Campfire Lute and Mino Hatchet descriptions support the item details. All 16 Pocket Vendor greetings say it does not speak. The 15 unique placement coordinates do not identify permanent merchants.
- The nine selections in profile-takes.json include the reviewed camera and original hash. The Legionnaire and Skeleton Soldier used supplemental light, disclosed in their captions. The Silkengrass point produced a cobra, bear and giant on different visits. Check each take before approving it. Never reuse an earlier crop to stand in for a different spawn.

## Yarren Mathers follow-up in wiki-dev

The fifteenth profile uses the blue tent at dawn, frame 04 from the isolated watch-dawn session on build 27574246. The selected frame and capture settings are in [profile takes](profile-takes.json). The locator uses the single Vitheo night spawn. The yellow tents in the scouting set are a different landmark.

SpawnPoint checks the hour before spawning a night NPC and again before removing it. Yarren can appear from 23:00 until 04:00 and remains until 07:00. Check this logic after game updates. Compare the three success replies and first quest's repeat reply to the quest variants. The older end of the second reply differed from the game. Keep the current wording and preserve the original in revision history.

Run `python wiki-dev/check_profile_evidence.py` for spawn, text, quest requirements and loot sources. Follow Part 3 to Yarren, the note and the first quest with `python wiki-dev/check_article_paths.py`. Check the north-up locator and the external spawn link separately. The local character snapshot for this addition is independent of the original migration.
