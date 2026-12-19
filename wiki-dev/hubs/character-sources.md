# Character directory review

Local wiki-dev, build 27322019. The reader destinations are NPCs and Enemies. The category indexes can also include old records, summons, test fixtures and pages without a verified location. Never turn category membership alone into a map marker.

## What changed

- Before migration, the local NPCs table had 86 linked names and the two Enemies galleries had 387 distinct targets. All 350 NPC and 536 enemy articles in the new lists match the placed roster and appear in the respective local categories. The counts measure articles per list, not individual spawns. Category-only entries remain reviewable with check_character_coverage.py.
- A Faerie Drone and Eldoth Molorai (Character) resolve through redirects. Arcane Headmaster, Arcane Pupil and Crypt Keeper appear under NPCs. Ancient Demon, Ancient Horror and Ancient Skeleton lack verified placements. Nightmarian Rake, A Rottenfoot Tribalist and Molorai Militia Archmage lack a confirmed current match. Retain the six historical links. A similar name is insufficient evidence for a redirect.
- The legacy Nightmarian Rake template uses a linked NPC type. Treat it as an NPC for navigation, interactive map and categorization. Its original location claim remains historical. After a type change check category membership as well as HTML. A stale link table can survive an HTML purge. Refresh affected titles with forcelinkupdate and compare again.
- Vendors retains the 50 character targets in the old service tables. Services by zone uses the same placed records and vendor nameplates. Merchant stock and quest links can be conditional. A text match on an article with several locations cannot prove that a particular copy offers the item. Searchable enemy loot covers bosses and elites.
- Check A Protected Memory in Blooming Sepulcher. Its two intervals cover 20–25 and 29–31. A level 26 search must exclude it. Test the original level fragments, including both dash styles and numbered duplicate headings. Category links point into the same lists. Ordinary links and A–Z navigation survive without scripts.

## Recheck against the game

Use the main Unity export under ExportedProject/Assets/Scripts/Assembly-CSharp. Recheck the named methods when lines shift.

| Reader question | Evidence |
| --- | --- |
| What does Consider tell me? | InputManager.cs sets C. PlayerControl.cs, ConsiderOpponent, compares levels at +7, +5, +3, +1, 0, −2 and −4. The fallback covers −5 and lower. Faction standing and invisibility affect attitude. BossXp above 1 adds a separate warning. Right-click may initiate melee combat. Maintain the table on Consider alone. |
| When will it attack? | NPC.cs around 2563 and 2668 checks the level gap, visibility and exceptions when acquiring targets. Avoid promising safety or extrapolating from a party average. |
| Why does its level vary? | NPC.cs around 520 checks eligibility below level 35 and rolls twice in sequence. The second 20% roll runs only after the first fails. Clamp at level 1. SpawnPoint.cs also applies placement modifiers. |
| When will it return? | GameManager.cs around 333 sets party factors of 1, 1.1, 1.5 and 1.8. SpawnPoint.cs handles respawn configuration and rare selection. Faster timers do not guarantee the same occupant. |
| Who provides a service? | NPC.cs around 578 checks vendor descriptions and special service names. Recheck Validus Greencent, Prestigio Valusha, Comstock Retalio and Wealthen Giallara for banking, Thella Steepleton and Goldie Retalio for auctions. |
| Where does shared loot come from? | LootTable.cs around 136–199 replaces one in ten common rolls with a shared item. Server rate, loot blessing and the top guild bonus enter the global multiplier. Masks roll separately. Global drops uses the existing World drops transclusion. Retain the Enemies#Global_Drops entry point and credit the original Enemies history when splitting the live page. |

## Review and recovery

Save each preview plan with its before text and revision IDs. Retain the pre-migration plan for the legacy comparison. Run the [directory checks](README.md#character-directories), inspect both direct fragments and in-page links, then verify the dependency report and a second empty preview. For rollback, reverse the applied plans in order from newest to oldest, reviewing revision drift before each step. Restore consumers before removing data they require. Live publication needs its own current source comparison, attribution and approval.

## Illustrated reference pages

The directory introductions should answer a question prompted by the image. Keep the two short routes above search readable with scripts disabled. The original Enemies mechanics anchors lead to the relevant explanations. Archive notes belong after the list.

- Consider uses the chat colors in PlayerControl.ConsiderOpponent and the serialized palette in Scenes/LoadScene.unity (DeepRed through EasyLow). The highest band is pink despite its field name. The lowest chat band uses Color.green while the targeting ring uses the serialized Green. Label every color in text. The Timothy Allorn capture uses the game’s ConsiderOpponent response on Stowaway’s Step. The player was level 7 and Timothy was level 8. Compare the transcript with the last chat line and the yellow ring when replacing the image.
- GlobalFactionManager initializes DEFAULTVAL and applies changes. Compare all displayed standings against the factions export each build. PlayerControl uses numeric thresholds. The table shows integer standings. The quest A Skeleton Eye changes Fernalla by +1 and Sivakaya by −1. Check quest_faction_affects and the GameData quest completion path before replacing that example. The Ancients and Aquilimar Guild have records but lack local articles.
- Vendor portraits come from the character index. Preserve merchant specialties, service links and the earlier zone anchors. Recheck the two Port Azure service destinations when editing that map.

## Individual standing and character pages

Run `python wiki-dev/test_standing.py` against the current main export. Check GameData.cs for quest awards, Character.cs and ModifyFaction.cs for kill credit. Review the titles in standing.py against the articles before previewing. The preview preserves authored lore and appends the Faction standing template. Review the saved revisions before applying.

Only changes common to all eligible copies of a title within an activity appear. A quest continuation or an unplaced character can otherwise create a misleading reward. Keep NPC deaths separate from enemy kills. Check the opposing amounts on both sides of Alyssia’s quest. The Followers of Good and The Followers of Evil currently show only the starting value. An empty list does not prove that no script can change standing.

For shared spawns, check wiki_character_spawns at the specific point. In Blacksalt Strand at X 740, Z 338, Acceptor has 20% and Acolyte and Prioress have 40% each. In Faerie’s Brake at X 1341, Z 1263, Tinkles has 33% and Faerie Drone has 67%. Do not apply those odds to every wandering drone.

Use the reviewed before and after text in passages.json for individual changes outside generated fields. Field note is useful for short directions. On longer articles link the existing Location section to the map. Test the link after the phone shortcut, including pages with gallery tabs.
