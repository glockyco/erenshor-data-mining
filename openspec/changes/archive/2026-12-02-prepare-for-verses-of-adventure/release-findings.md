# Release-day findings

Issues found while publishing 0.8 on 2026-12-01. Each one names its cause, its state and the check or trial that would have caught it earlier. Use this list to choose new generation checks, deploy checks and persona trials.

| # | Symptom | Cause | State | Check that would catch it |
|---|---|---|---|---|
| 1 | Weapon proc line ("1% chance on ATTACK") sat left-aligned against the description. | `.item-tooltip-proc-name` lacked the centering and top gap of the worn and activatable lines, which the game prints in the same `ClickSpell` field. | Fixed and live (d05e9abb5). | Layout test: every `ClickSpell` line style is centered and spaced alike. Added for proc lines. |
| 2 | Live pages showed "Unresolved item link: item:weap - 42 - ..." for new items. | The link data went live with retail keys (99 items renamed 42 to 45) before the article deploy rewrote the pages that still used playtest keys. | Resolves with the article deploy. | Deploy order check: a live link-audit pass between steps, or deploy link data and the pages that use it together. |
| 3 | Wands and other gear showed "General Item" instead of their classes. | New `Template:Item/*` reads `classes=`. Live pages from October pass per-class flags such as `arcanist=True`. Templates went live before the pages. | Resolves with the article deploy. | Template contract check: render a sample of live (not generated) pages against the new templates before deploying templates alone. |
| 4 | A consumable's Activatable line hugged its description. | Consumables used their own style with no top gap and a 1.2em font. | Fixed locally, deploy with the next template and gadget round. | Layout test of the gap below the description for each item kind. Added for consumables. |
| 5 | 77 item pages list a quest twice in "Reward from": once bare and once with requirements. | The list merge matched entries only when the whole entry was one link, so the generated entry with requirements never replaced the bare link an earlier generation wrote. | Fixed locally, needs regeneration and deploy. | Generation check: no list field repeats an entry's leading link. |
| 6 | Edit summaries read "build 27063703 (game build 27063703)". | `wiki deploy` appends the game build. The summary passed also named it. | Help text fixed. Page history keeps the doubled text. | None needed beyond the help text. |
| 7 | Baking Oven, Azure Guard and Training Dummy each show one character twice. | A character group's key is its smallest member key. New 0.8 members sort first (`baking oven (1):ripper...`, `azure brake guard 1`, `dpsdummy`), so the live infobox under the old key found no generated counterpart and stayed beside the new one. | Open: remove the leftover infobox on the three pages in the next round. Lasting fix is the vault task to pair a live infobox through its persistent identity. | Generation check: every infobox key on a page is a current group key, not a member or a removed key. |
| 8 | Chunk of Iron Ore lists Bronze Sceptre and Bronze Sword twice in "Component for". | Those recipes take iron ore in two material slots, and the list had one entry per slot. | Fixed locally, needs regeneration and deploy. | Same as 5. |
| 9 | A fishing source lists one zone twice, once for day and once for night. | Deliberate format: one entry per time of day. | Wording choice for later. | Reader trial on fishing items. |
| 10 | `sheets deploy` never finished. | The publication guard read every cell of the whole workbook three times per tab (about 1 GiB for `items`). | Fixed: scoped reads with field masks. | Run each publication path against the real destination's size before release day. |
| 11 | `item-bags` could not widen over formatted empty cells, then failed its check after writing. | Formatting-only cells counted as occupied, and owned cells were compared against formatting the after-write read did not request. | Fixed. | Unit tests with formatted neighbor cells. Added. |
| 12 | One picture update failed with "database locked while replicas catch up". | Transient wiki read-only state. | Retried by hand. | Publisher retries a read-only refusal after a pause. |
| 13 | The tooltip parity check ran eight times in one evening. | Any change to any generated page or stylesheet invalidates the whole report, and every run re-renders all ~3,000 pages. | Removed: the check, its deploy gate and its spec. It found no wiki defect this release. | Not a content defect. |
| 14 | Karsith's drop reads "in Jaws of Sivakaya (requires A and B) or Jaws of Sivakaya (requires A and B and C)". | Two spawn places in one zone, the second needing everything the first needs and more. | Fixed locally, needs regeneration and deploy. The nested parentheses remain. | Generation check: no source entry names one zone twice. Reader trial on boss drop entries. |
| 15 | 483 item infoboxes list sources with full conditions, up to 22,743 characters in one field (Star Stone). Most repeat a zone's entry quests for every enemy. | `unify-item-provenance` states each source's conditions in the infobox. Today is the first deploy that publishes it. Before, the infobox showed `Source (chance)`. | Fixed locally: infobox entries name only the source and its chance, and gathering sites read as one chance range per zone. Post-release: a sources table in the article body, as on the OSRS, Terraria and Minecraft wikis. | Reader trial on item pages with many sources. Length limit per infobox field. |
| 16 | Recipes print one term per slot ("+ 1x Bronze Ore + 1x Bronze Ore"). The live page said "2x". | Recipe materials were listed per slot. | Fixed locally. | Generation check against the live form of unchanged recipes. |
| 17 | 54 item pages show identical drop lines, such as two "A Seafiend (14.9% per kill ...)". | Character variants with different keys link one page and render alike. | Fixed locally (identical entries merge). | Generation check: no list field repeats an entry. |

## Found by the reviewer agents

Five reviewers read all generated pages by type. These findings predate today's round or come from the game's own text, unless the row says otherwise.

| Area | Finding | Pages | State |
|---|---|---|---|
| Characters | Raid boss pages keep stale, unkeyed chest boxes (Tojokom omits Screeching Lute, Gladiator's Axe 50% against 33.3%). Vitheo the Tactician keeps a second box with level 42 and 1 health. | 8 | Fixed and live: generated `Reward chest` boxes replace the hand-copied ones. |
| Characters | The Spirit of pages have no dialogue, so players miss the keywords for the runes and the Celestine Portal. | 4 | Fixed and live: lead and 0.8 dialogue on all four. |
| Characters | Vendors with stock but no inventory on the page, and store tables that disagree with current stock. | 12 and 6 | Fixed and live: every vendor table matches `vendor_offers`. |
| Characters | Leads that name another NPC ("Pierson is an NPC" on Peony Shalmo). Unclosed dialogue tables and broken keyword markup. | 8, 20, 5 | Fixed and live by guarded edits. |
| Characters | Same-title infoboxes with different drop odds and nothing to tell the variants apart (Gloopa (Quarter) 1.7% and 35.3%). | 14 | Open: needs a design for naming variants. |
| Items | Sell prices on items the game will not let players sell (Vithean Arena Fee (8) at 2,600,000). | 19 | Fixed and live. |
| Items | Several loot tables for one enemy name with very different odds (Soul Linked Spider 50% and 2%), indistinguishable to readers. | 62 | Open: same design question as the same-title infoboxes. |
| Items | Quest returns listed as a way to get the item ("requires Artisinal Bag" on Artisinal Bag). | 7 | Fixed and live. |
| Items | Helmet of Clarity shows its activatable spell but not the worn 13% haste, and loses its cast time. | 1 | Fixed and live. |
| Items | Chest loot reads "per kill". | 81 | Fixed by the source-and-chance infobox entries of row 15. |
| Abilities | Stance skill pages give old modifiers (Aggressive 50% against the stance's 40%). | 2 | Fixed and live. |
| Abilities | Weapon-scaled skill multipliers shown as flat "Target Damage" (Reckless Strike: 4). The number is the asset's `SkillPower`, a multiplier on some attack and bow skills and unused on others. | 17 | Fixed and live: the row is empty until damage formulas are checked in the game. |
| Abilities | Minor Regeneration loses its classes because its level is -1. | 1 | Fixed and live. |
| Abilities | Game descriptions that contradict the game's own numbers (Moon Bolt 10 against 5, Enlightened Path "60 minutes" against 3000 seconds). | about 20 | Kept: shown as the game ships them. |
| Zones | Walkthrough prose with missing or circular steps (Vitheo's Rest, Jaws of Sivakaya candle, Stowaway's Step return ferry). Editor content. | 6 | Open. |
| Zones | `connects` fields that miss Glowmere Grotto and other routes. | 4 | Fixed and live. Every live zone page now names each destination of its usable zone lines. |