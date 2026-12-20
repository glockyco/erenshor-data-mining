# Character article review

Build 27322019. The eight articles are isolated design previews. Keep the saved articles, original dialogue and revision history intact. Review the screenshots at 1440, 1024 and 390 pixels. The interactive examples demonstrate controls in isolation. They do not prove that the skin, PortableInfobox and TemplateStyles will render an implementation identically.

## Article order

Start with the character's name, role and place. Add the reason a reader might recognize them. Keep the directory link, a few relevant section links and an interactive map destination near the title. Avoid a second contents list. A short article can end after its locations and drops.

| Role | Likely reading order after the introduction |
| --- | --- |
| Merchant | Location if needed, inventory, quests, dialogue. Put a short quest first if it explains a surprising access condition. |
| Story NPC | Location, relevant history, quest involvement, dialogue, consequences of combat |
| Enemy | Locations, distinctive abilities or behavior, drops |
| Boss | Access or summoning, combat, quest uses, drops |
| Raid boss | Access, mechanics and strategy in fight order, optional story outcome, drops |

Use the same infobox shell, typography, table conventions and section names. Keep the render and screenshot together. The initial facts are role, level when meaningful, faction and location. Show coordinates only for one unambiguous placement. Preserve base level labels until actual encounter ranges are verified. Put HP, mana where relevant, armor and four named resistances together. Separate faction membership from signed changes on a credited kill. For friendly NPCs try folding the secondary stats. On phones keep the direct map link accessible even when the map and stats are closed.

A map thumbnail earns space when it helps orient the reader. Use the same north-up projection as the zone, test the pin against the full map and label the destination. Do not select an arbitrary point for multi-zone characters. On short articles let the text and loot continue beside the infobox to avoid a gap below the location section. Check the image at actual size for blocked paths and repeat photography.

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

## Cases to review before implementation

- Alyssia Fearnon and Breena Carpenter. Greeting eligibility differs from quest eligibility. Fixed stock and blueprint unlocks should be readable without empty columns.
- Captain Kilkay. Asking about Sivakayans starts Sivakayans in Port Azure. Secure Port Azure is a separate hand-in. Preserve all authored interactions when migrating.
- Acceptor and Plaxitheris. Compare the long loot views. Keep the single-copy passage restriction visible. Check repeated items and alternative quest uses.
- A Skeleton Soldier. Preserve zone-specific timings and chances. A name match alone cannot establish that all copies drop the same loot.
- Sylvan Giant. Thirteen 1% points and one 25% point. Do not promise a fresh roll on every entry. Blood is a crafting ingredient. Check the two movement effects without assuming player spell damage applies to NPCs.
- The Abomination. The placed record starts disabled. Explain the two flames before the loot. A marker alone cannot establish availability.
- Soluna. Compare SolunaFight.cs with the existing guide. The faster waves begin below 40% and shadows below 10%. The spawn loop stops below 4%. Magic resistance can prevent knockback. Verify timings, raid tiers and tactics in play. Preserve the full background and community strategy during migration.

Open design questions include map usefulness at phone size, the default loot view for long lists, and the balance between a compact infobox and visible combat information. Keep these questions separate from live release approval.
