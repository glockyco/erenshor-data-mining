# Design

## Context and Evidence

The original inspection queried the clean database read-only. It did not launch the game, rebuild a database, write a local wiki, or publish content. Implementation and runtime evidence are recorded separately from that inspection.

The inspected acquisition paths differed in observable structure:

| Executing path | Evidence | Consequence |
|---|---|---|
| `application/processor/writer.py:1501-1555` | `character_fact_sources` selects encountered copies or reviewed dynamic fallback copies. `vendor_offers` retains copy and unlocking quest. | Reuse these rules. Display representatives cannot contribute facts merely by representing a group. |
| `infrastructure/database/repositories/characters.py:528-579,648-731` | Drop rows take a group maximum. Vendor and dialog rows select wiki representatives and turn quest keys into prose. | Distinct copy outcomes and typed gates cannot be recovered by consumers. |
| `infrastructure/database/repositories/items.py:663-698,700-751,890-938` | Obtainability lists eight source families. Craft and item-use queries aggregate slots or mechanisms. Auction selection reduces all routes to one boolean row. | The source lists and the obtainable flag do not have the same domain. |
| `infrastructure/database/repositories/zones.py:106-181` | Mining and fishing source queries require a matching wiki-visible zone. | A factual source can disappear because its location has no wiki page. |
| `application/wiki_lua/items.py:244-288,410-463` | A wiki-specific assembler selects acquisition kinds and emits prose conditions, with no location relation or copy identity. | It is not a reusable acquisition contract. |
| `application/wiki/generators/pages/entities.py:288-370` | Article sources use a second query set and choose only the first rewarding mold's ingredient list. | A nonempty crafting field can hide other recipes. |
| `maps/src/lib/database.base.ts:1251-1638` | Map SQL selects the same families again, aggregates drops, loses vendor quest gates, and adds its own treasure locations and item alias rule. | Presentation visibility and factual selection are coupled. |
| `application/guide/edge_builder.py:496-579,752-802` | Graph sources are reselected. Day and night fishing can become one maximum chance. | Time-specific outcomes can be lost. |
| `application/guide/node_builder.py:177-250` and `mod_writer.py:807-915` | Background sources are selected separately. Ordinary serialized source rows do not copy edge chances or quantities. | Presence checks cannot catch payload fact loss. |
| `application/sheets/queries/drop-chances.sql:4-69` | Sheets reads raw clean source families independently, including every loot copy. | It can disagree with encountered-source selection. |
| `tests/data/test_item_source_rows.py:20-46` | Coverage checks only selected kinds and whether a second query has any rows. | Wrong identities, omitted variants, conditions, probabilities, and quantities still pass. |
| `infrastructure/database/repositories/quests.py:164-183` | Requirement rows take a maximum across quest variants and prefix an already stable quest key. | Preserve variant identity and validate keys. The migration must remove the extra prefix, not preserve it as compatibility. |

Read-only counts from the inspected clean database: 1,537 items, 6,391 loot rows, 586 vendor offers, 2,400 auction routes, 240 furniture placements, 123 possible treasure placements, 438 gate atoms, one conversion, and four fishing bonus records. These are evidence of populated input families, not future fixed acceptance counts. All `src/` paths in the table are relative to `src/erenshor/` except the map path, which is relative to `src/`.

The WaterListener map-key defect and guide chance/time serialization losses are assigned corrective work, not assumptions the future cutover may preserve. `src/Assets/Editor/ExportSystem/AssetScanner/Listener/WaterListener.cs:76-106` synthesizes four map keys and combines the bonus in the raw water rows. The reported clean-data consequence is 184 invalid map-key rows. Integrate the assigned water/mining and guide fixes before freezing provenance fixtures. Preserve native day/night pools, null-slot denominators and actual `GameManager.Maps` identities. Explicitly label native versus final per-catch probability stages so a global replacement roll is not added twice.

Loot host eligibility is another assigned producer correction. `variants/main/unity/ExportedProject/Assets/Scripts/Assembly-CSharp/LootTable.cs:79-87` returns before any loot rolls if the host is missing, has `DestroyOnDeath`, or is an NPC with `DoNotLeaveCorpse`. The verified affected population is 38 serialized loot rows across four exported hosts. Canonical input completeness must account for these as non-acquirable evidence, not promote every serialized table to player access. Reuse the corrected producer's actual lootable-host predicate for explicit, common-world and special-world roll eligibility. Do not exclude summons as a class. Summoned wolf, warhound and fallen warrior are positive controls with both flags false.

The corrected water producer boundary is `src/erenshor/application/processor/item_mechanics.py:149-209`: raw WaterFishables retain native `(water, type, position, nullable item)` slots, while clean `water_fishables` stores final percent per successful catch with the global replacement applied exactly once. `derive_fishing_bonus_catches` supplies that shared replacement. Preserve this boundary instead of inventing per-water global-source metadata. Native duplicate/null evidence remains in the raw export, and the fresh-export prerequisite must be satisfied before rebuilding a clean candidate or freezing clean-data coverage expectations.

Quest rewards require an executed route, not merely configured fields. `variants/main/unity/ExportedProject/Assets/Scripts/Assembly-CSharp/GameData.cs:640-669` marks completion and applies its shown non-reward side effects without granting configured item, XP or gold. `TradeWindow.cs:365-394` grants those values in the successful trade path and separately marks additional quests complete. Integrate the route/reward correction owned by the active quest-panel work before freezing shared fixtures. Preserve raw `quest_variants` reward fields as producer evidence, but create a quest-item acquisition only for a completion route that actually executes the item grant. Keep route identity, selected variant and branch conditions in the acquisition key/record. A dialogue, zone, read or kill route that only calls `FinishQuest` must not inherit a trade reward, and chained completion must not grant the newly completed quest's configured reward unless that route executes its grant too. `ItemRepository` obtainable-item selectors and `QuestRepository.get_quest_reward_sources` must consume the corrected route-derived outcomes during cutover.

## Goals and Non-Goals

Every acquisition and use fact has one selector, explicit identity and units, and an accountable path to each output. Surface grouping must not erase factual alternatives. This does not introduce a generic cross-surface renderer, a new gameplay gate evaluator, or a wiki query engine.

Presentation targets ordinary wiki and map visitors. Keep established concise terms such as "Any enemy" and "At the default loot rate." The map shows actionable conditions such as the needed quest, furnished room, day/night period or eligible player levels briefly. A wiki item infobox entry names only the source and its chance, or a vendor and its zone, because conditions repeated for every source made the field unreadable. A display of conditions on the wiki belongs in the article body. Exact ownership-replacement semantics, independent-roll mechanics, internal source stages, access-state enum names and audit dispositions belong in the contract, tests and developer evidence, not public explanatory paragraphs or unfamiliar labels. Do not add caveats merely to qualify conventional drop chance. Surface grouping can be concise while offline coverage still accounts for every fact.

## Decisions

### 1. Processor ownership and one database boundary

`application/processor/writer.py` remains the only DDL owner. Add `application/processor/item_provenance.py` as the only acquisition/use selection builder. Run it after items, characters, deduplication, spawns, treasure, quests, code-fact mechanics, and gates have been inserted, before finalization. Validate and publish the complete database atomically using the existing processor staging boundary. The builder reads source tables once and materializes the contract, avoiding repeated per-item selection in every output.

The builder selects complete facts in memory. A complete acquisition has its key, item, kind, source, source group and character copy, variant, mechanism, player access (`verified_player`, `unconfirmed_player`, `internal_only` or `non_acquirable`), probability kind, bounds, basis and stage (`native_pool` or `final_acquisition`), quantity kind, bounds, expected count, count distribution and guarantee, typed conditions in gates of alternative groups of atoms, and its locations. A complete use has its key, input item, target, kind, variant, slot, quantity, mechanism, outcome and the same conditions and locations. The stage separates native pool evidence from final rates, so a replacement mechanism is not counted twice. Mechanic and UI sources have their own stable source identity, and a source key is empty only for a global or random mechanism, never because a link page is absent. All gates hold, and within a gate any group holds when all its atoms hold. Conditions are typed, never English strings, and copy, placement and route scope stay explicit so alternatives cannot become conjunctions. An unlocated relation carries no fabricated coordinate, broker locations describe access to an auction route rather than stock, and possible treasure sites stay per site. Crafting reward slots, quest variants and required slots, item conversion, smithing, quality offerings and item-use zone restrictions stay separately addressable, and an acquisition and a use share a mechanism where they are opposite projections of one operation.

The clean database stores the public view that section 7 describes, not the complete facts. Reviewed dispositions (`current`, `removed`, `unobtainable`, `unused`) keep records for removed identities absent from `items`, and unknown coverage is a build error or explicit unresolved coverage, never evidence of removal. `item_provenance_meta` holds the schema version, the source game build and the input digests, including reviewed lifecycle input.

Use deterministic tuple-derived keys from input identities, slots, mechanism and variant identifiers. Names, page titles, display representatives, and probability values are not identities. Exact schema column types and indexes follow writer conventions. Index item keys, source/copy keys, child owner keys, and reverse use targets. Do not materialize full Cartesian products of acquisition rows and locations.

`infrastructure/database/repositories/item_provenance.py` exposes `get_acquisitions(item_key)`, `get_uses(item_key)`, `get_disposition(item_key)`, `get_player_access(item_key)`, `iter_acquisitions()`, and `iter_uses()`. Immutable domain records in `domain/value_objects/item_provenance.py` mirror the typed contract. `get_player_access` distinguishes verified, unconfirmed and no verified path. Existing boolean obtainability callers can return true only for a satisfiable verified-player acquisition, and must not describe false as proven unobtainable. TypeScript reads the same persisted relations. Python and TypeScript codecs validate the same schema version. There is no wiki-provenance service that other surfaces must import.

### 2. Full acquisition and usage domain

The selector covers explicit character loot, common-world substitution, special world pools, vendor stock including quest unlocks, dialog gifts, quest rewards by variant, every recipe reward slot, item-drop pools, spell-created items, scripted item conversions, mining, day/night fishing, fishing bonus replacement, auction routes, placed item bags, starting class inventory, UI grants and non-world mechanic transfers. UI and mechanic sources must not be coerced into vendor or dialog identities. Quality changes and special smithing operations remain typed uses/outcomes, not invented new named items. Input slot or pool distinctions remain even when the same item repeats.

No new probability is inferred. Percent values stay percent. Store basis such as per kill, per catch, per node, per use or listing opportunity. Distinguish exact chance, bounded chance across specified copies, unknown, and not applicable. A guaranteed pool roll does not mean the individual item is guaranteed. Preserve guaranteed-roll count, expected count and count distribution separately. Preserve zero probability as evidence with a non-acquirable disposition instead of promoting it to a source. Unknown quantity is not silently one. Fixed one can be supplied only where the shipped mechanic or input schema establishes it. Conditional formulas remain structured operands, not precomputed unconditional chances.

Player-access evidence is independent from lifecycle. A source used only by a simulated player or seeded in a UI is not automatically obtainable by the player. Preserve unresolved transfer paths as `unconfirmed_player` and proven internal-only use as `internal_only` in the contract and audit. Only verified player paths feed affirmative obtainability and actionable navigation. Do not turn those internal states into public jargon or research disclaimers. Failure to resolve an optional research question is not permission to fabricate a route or mark an item removed.

Known non-world evidence must be covered by implementation fixtures and export/code-fact work:

- `item:tmog - hideslot` is Transmog - Hide Slot, identified by `Resources/items/TMOG - HIDESLOT.asset:15-16`. `ReplenishTMOGHide.cs:7-14` replenishes `GameData.Misc.TMOGHIDE` in its item icon to quantity one, and `ItemIcon.cs:816-918` handles the cosmetic-slot exception. Model the unlimited CosmeticPanel token as a UI grant with transfer/replenishment semantics, not as stock.
- `item:gen - box of portals` is Box of Portals, identified by `Resources/items/GEN - Box of Portals.asset:15-16`. `PlanningTableUI.cs:35,58-95` exposes and updates the Portal icon. Recorded normal UI transfer produced one inventory copy and left the source empty. Model this verified transfer separately from the cosmetic token's replenishment. Preserve the planning desk's native activation conditions and do not claim an unlimited or per-session supply.
- `item:aura - arcanism` is Stone of Arcanism, identified by `Resources/items/AURA - Arcanism.asset:15-16`. `SimPlayer.cs:3778-3798,5193-5238` carries simulated equipment and its aura slot. Preserve internal equipment-generation evidence separately from the unconfirmed player-transfer question, and require the implementation evidence record to trace the specific item through generation. Do not assert a player source or a reviewed unobtainable lifecycle state.

The game script paths above are under `variants/main/unity/ExportedProject/Assets/Scripts/Assembly-CSharp/`. Resource paths are under that project's `Assets/`. The original inspection was read-only. Approved runtime receipts are recorded in `item-access-evidence.json`. They confirm normal pointer transfer without item injection, sound off and regular saved shutdown.

### 3. Identity, copies, locations and conditions

Reuse `character_fact_sources` and `vendor_offers` as the encountered-source rule. Preserve each contributing `source_copy_stable_key`. Select a wiki/map display representative later using existing visibility metadata, and never substitute its loot, stock or dialogs. Reviewed dynamic sources with no known placement stay present and unlocated. A group with encountered copies cannot inherit facts from its unused backup copy.

Item stable keys remain distinct even when pages match. The map may carry hidden variants to exactly one visible page representative, as it does now, but each row retains the originating item key and acquisition key. Multiple visible variants stay separate. No source is merged merely because display names match.

Apply `gate_conditions` and `target_entries` without changing their Boolean or entry semantics. Reliquary furniture sources and completion interactions retain furniture item, room slot, and room-furnished gate per placement. Do not let one unconditional copy erase a gated copy's identity. Treasure retains chest identity, player eligibility, and every possible site's relation. Common-world swap-only rows become one global source per item with its supported range, while rows also bearing own-table flags remain named sources. Retain special-world pool identity even if two pools have equal chances. Auction `direct`, `replacement`, and `gear_surplus` routes retain separate SimPlayer/player bounds and random-stock semantics. Never give them a fixed price or a listing probability absent from input evidence.

Account lifecycle conditions are separate from current-character quest state. Reliquary Fiend placement requires the native suppressor-to-host binding and the account claim condition. Completion marks `CLAIMRELIQUARY`, persists the account claim and can propagate quest completion to other characters. Do not infer repeatability from a loot pool or replace this account condition with a page-name exemption or a nonrepeatable-quest heuristic. The suppressor binding and planning portal routes require their own verified producer addendum before those route-availability contracts are complete.

### 4. Lifecycle integration without two authorities

Move the neutral loading/validation of `content-lifecycle.json` out of the wiki application boundary into shared input handling when implementing this change. Keep that reviewed file as the human-owned source, not a second editable database authority. Resolve its stable-key records and rename/split relations during the clean build. Page-only notices that cannot be linked to an item remain wiki page records and must not be guessed into an item disposition. Wiki lifecycle rendering and map/guide obtainability read the same resulting item disposition. Existing administrative retired-page writes still use guarded manifests. Missing sources do not imply removed or unused content.

### 5. Consumer cutover

| Reader | Required migration |
|---|---|
| `repositories/items.py` | Replace `is_item_obtainable` and spell/skill obtainable-item source predicates with public sources and item statuses. Remove old item acquisition/use selectors after all callers migrate. Keep entity/stat queries. |
| `repositories/characters.py`, `zones.py`, `quests.py` | Source/loot/vendor/quest/material row methods read the public view or are removed with their callers. Character loot pages, vendor stock views and zone lists use reverse indexes, not raw source selectors. |
| `wiki_lua/items.py`, `wiki_lua/generation.py` | Remove provenance repository protocols and `build_item_sources_by_item`. Serialize the public view to new-version module titles, without condition wording in Python. |
| `wiki_lua` vendor stock/world-drop views | Read public sources, place conditions and contributors. Keep wiki-specific view grouping. |
| `wiki/generators/pages/entities.py`, `sections/item.py` | Until item conversion, format public sources through the legacy parameter renderer. Enumerate every recipe, not the first mold. Transitional text formatting is not another source selector. |
| `maps/src/lib/database.base.ts` | Read public sources, their conditions and their places by marker key into the item search and character popups. Sources without coordinates remain listed and linked. |
| `guide/node_builder.py`, `edge_builder.py`, compiler, `mod_writer.py` and the mod | Build acquisition edges and background sources from public sources. Write one entry per public source that refers to its place set, and let the mod evaluate the typed conditions. Ranking and navigation may order sources but must not reselect them. |
| `sheets/queries/` | Source and obtainability SQL reads the public view. Common world items list their contributors without pretending that substitution rows are explicit droppers. Keep raw numeric values until formatting. |

The same-cutover search must cover imports of `SourceInfo`, all old source repository methods, raw source table queries, spell/skill obtaining lists, character popup loot, and non-item views. Keep low-level source tables only where they remain producer inputs. Delete obsolete source-selection tables, views and mixed presentation/provenance fields after their maintained callers move. Do not retain schema compatibility solely for unknown consumers.

### 6. Coverage accounts for inputs and identities

The selector is the only implementation of the selection rules. The build checks that every row of every input relation, clean and raw, is used by a fact or excluded with a reason, and it fails on a populated native table that it does not support. Positive controls distinguish an empty input from a broken query. Fixtures cover every source family and access state, including repeated reward slots, same-name different keys, copy-specific loot rates, default classes, missing wiki pages, all auction routes, disjoint treasure intervals, furniture gates, unknown locations, common-world mixed flags, exact, unknown and zero rates, and lifecycle states. Mutation tests change a rule's input and require a different fact or a failure. The rule that derives the public view has its own fixtures.

Each product records which public sources and uses it shows, and why it leaves any out, and its check compares those identities with the public view. A source without a marker is still shown as an unlocated source. Coverage does not compare fields across products, and no payload carries a field that only coverage reads. Coverage manifests are offline generation and test artifacts, not runtime publication data. Do not add diagnostic coverage rows, instrumentation, allocations or per-frame validation to live C# source ranking, navigation or rendering hot paths. Publication approval and browser or game acceptance remain separate gates.

### 7. Each product receives the public view

The build derives one public view from the complete facts, and every product receives only that view. A product formats it with its own links, wording and grouping, but no product decides again which facts or conditions players see. When products received the complete facts, each payload carried every fact dimension for coverage to compare, and the map, the wiki's Lua and Python and the guide mod each applied their own rule for public conditions.

The public view holds:

- `item_sources`: one row per way a player can get an item, meaning a current item, verified player access, the final probability stage, satisfiable conditions, a compatible place when the source has places, and a chance above zero. A row holds its key, the item, the kind, the source with its group and character copy, the variant, the mechanism, the chance (exact, a range, unknown or none, with its basis), the quantity range and average, whether the item itself is guaranteed, and the key of its place set. Products read a vendor's price from the item.
- `item_usages`: one row per use a player can perform, with its kind, the input item, the target, the variant, the slot, the quantity range, the mechanism, the source it yields and its place set. A use whose outcome is not public is left out.
- `item_conditions` and `item_place_conditions`: the conditions a player must meet for a source, a use or a place, as numbered gates of alternatives of atoms. An atom holds its gate key, predicate, subject and slot, actor, value and bounds, and its phase. Formula operands, mechanism parameters, source replenishment, ownership history at initialization and account outcomes are not conditions a player meets, so they stay in the build, and so does a gate with an alternative that needs only such atoms.
- `item_places`: the places of each source, stored once per place set with their relation, scene, zone, marker key, position, eligible player levels, character copy and entering zone lines. A place set is a source's places, or the subset of them that a fact's own conditions allow, such as a level cap. The marker key is the key of the map's marker and of the guide's spawn point.
- `item_place_zones` and its conditions: the same places per zone, for products that name the zone and leave the points to the map. A row holds the place set, the zone or scene, the relation, the eligible player levels, the character copy, the number of places and, for a single mapped place, its marker key.
- `item_mechanism_parameters`: the parameters and formula operands that every fact of a mechanism shares, such as the Flame Wells' chance per stone pair, once per mechanism.
- `item_source_contributors`: the characters whose loot rows a common world item summarizes.
- `item_statuses`: each item's reviewed disposition, its reason and its current and former pages.

A catch whose final rate comes only from the global fishing replacement becomes one source per item without places, so no product groups waters again.

The clean database stores the public view, the progression graph and the entity tables. Complete facts, their evidence, and the facts no player can act on (simulated-player equipment, unconfirmed transfers, native pools, zero chances, unsatisfiable routes) stay in the build's memory. The builder passes the complete facts to the progression graph and the quest routes, which run in the same build. The clean build publishes `<database>.report.json` beside the database it describes, which lists every fact the public view leaves out with its reason and counts the hidden conditions.

The products read the view as follows:

- The map's item search reads `item_sources` with display names, and a source's places by marker key. The browser words conditions and does not filter them.
- The wiki's generated articles, its data modules and its vendor, world drop and character views read the view. Weapon and armor pages group smithing and quality-offering uses into one `[[Item Quality|Quality upgrades]]` link instead of repeating the operations and their conditions. The offline provenance manifest retains every use and its presentation field. `Provenance.lua` renders the remaining rows individually, and pages carry no hidden audit spans.
- The guide compiler writes one entry per public source, which refers to its place set, and the mod evaluates the typed conditions. `_source_facts` goes, and the schema version rises.
- Sheets lists the public sources in one readable `item-sources` tab in place of the five tabs that dumped the stored contract.

The map no longer publishes `/db/erenshor.sqlite`. Since the site stopped reading it on 2026-09-28, Cloudflare sampled about 40 requests for it on `erenshor.compendiums.org` in the last 30 days, from curl, a crawler and Cloudflare's own early-hints probe, and none from an application. The workers.dev host's logs need a permission the deploy login lacks. That host exists for shipped companion overlays, which load `/map` only. The database size is a build budget: the clean build fails 20% above its size once this section lands, and the map build fails when one of its files exceeds 25 MiB.

Measured on the first cutover's clean database of game build 24405256:

| Product | First cutover | Public view |
|---|---|---|
| Map item sources | 14.9 MiB of 24.0 MiB page data, 9.8 MiB of it field names | 2.3 MiB, derived from the same rows |
| Guide `quest-guide.json` | 40.1 MB, with 23,706 source entries for 1,790 acquisitions | one entry per public source |
| Wiki data modules | 71 MB of item provenance, 51 MB of characters | public sources only |

### 8. Public presentation

Keep item data inline in the map page rather than waiting for the first search to fetch it. Keep the guide's per-place source expansion at load time rather than making navigation expand it lazily, because the remaining memory saving does not justify changing navigation.

The map shows conditions as short lines beneath the row they govern, such as "Requires Claiming the Reliquary", "Only before Changing the Lighthouse", "Once per character" and "Requires the Wood Vendor Set or Stone Vendor Set in its room". Give a dropper one row per distinct spawn condition. Drop rows show the chance without a count. Spawn popups put conditions beneath each Drops or Sells heading. Any-water catches, interface grants and turn-ins without a map location reuse the nearest existing row structure. Auction House windows join the existing sentence, as in "May be listed by simulated players of level 2 to 13, or once you reach level 8".

Use the same "Requires" phrases on the map, wiki, Sheets and guide requirement lines. A spawn popup says "Requires the Loomingwood Market Set in this room". Use the game's 12-hour clock: fishing "Day (6 AM to 10 PM)" and "Night (10 PM to 6 AM)", and night spawns "Night only: spawns 11 PM to 4 AM, leaves at 7 AM". Name quality tiers, including Standard, rather than their numbers, as in "Requires a Blessed or Ascended item". A level window ending at the cap reads "level 31 or higher". The map addresses the reader with "Scales with your level", while wiki stat descriptions retain "the player's level".

Fishing chances say "per catch". The map groups treasure rows under one heading per chest. Sheets rounds averages to three significant digits and says "Requires" once per list. The map and wiki name gathering sources "Mined in", "Fished in" and "Picked up in". The wiki groups gathering by zone with the node count, as in "Port Azure (11 nodes, 18.3% per node)". Sheets uses one noun for each Kind, such as Drop, Vendor and Item use.

## Verification and Precise Test Homes

Replace the nonempty checks in `tests/data/test_item_source_rows.py` with input accounting and identity coverage of the public view. Extend `tests/data/repositories/test_items.py`, `tests/data/test_common_world_items.py`, `tests/unit/application/processor/test_item_mechanics.py`, and add isolated provenance-builder and public-view fixtures. Extend `tests/unit/application/wiki_lua/test_items_module.py`, guide `test_compiler.py` and `test_mod_writer.py`, map `map/search/item-source-provider.test.ts`, and `tests/contract/test_sheet_queries.py`. Run narrow tests once after implementation, then `uv run erenshor test ci`. Build/preview the map via its CLI and inspect `/map`, a zone page, conditional and unlocated results in a browser. No Adventure Guide release is in this scope.

## Rollout, Failures and Approval

Land schema/selector, complete adapters, and removal as one coherent cutover unit after fixtures are prepared. Temporary comparison code may run in tests during development but cannot remain a production dual-reader fallback. Build into isolated output from a worktree-owned database clone. Refuse unknown schema or unresolved mandatory source references instead of silently reading legacy queries. Publish artifacts generated from the same database/build identity. Keep the last published database and output bundle for rollback. A rollback restores a matching bundle, not mixed old/new readers.

This change does not authorize any live writes. Wiki, Sheets, map publication and guide integration use their owning workflows. Wiki and Sheets writes require a separate complete dry run, review and explicit approval. Item template conversion waits for this change's coverage gate. The map stops publishing `/db/erenshor.sqlite` with its next approved deploy. No game is launched by planning. Any future verification that launches one must use regular saved shutdown and leave no game process running. Sound stays off.

## Implementation Handoff and Ownership

Implementation is already approved in intent. Do not stop to reconfirm the backlog. Publication approvals remain separate. Start the apply work in an isolated worktree after `WorktreeIsolation` lands, with worktree-owned APFS database clones. Do not edit the main checkout's active roster/class/quest view paths while those changes own `wiki_lua/generation.py` and repositories.

Use one integration owner for shared files and a frozen interface before adapter work:

| Slice | Exclusive edit ownership | Interface and boundary |
|---|---|---|
| Contract and integration | `processor/writer.py`, new `processor/item_provenance.py`, new domain records and provenance repository, shared lifecycle input, existing repository migrations, `wiki_lua/generation.py` | Own schema/version, immutable record types and builder invocation. Integrate current views first. Deliver a small fixture database and codec records before adapters start. No sibling edits these shared files. |
| Wiki adapters | `wiki_lua/items.py`, view serializers, item article assembly/section formatters and their tests | Accept public-view record/repository inputs only. Return required orchestration/repository edits to the integration owner. Do not add an independent selector or start article conversion. |
| Map adapters | `maps/src/lib/database.base.ts`, source row types/provider/popups and map tests | Read the public view. Keep source identities and typed conditions. Request schema changes through the integration owner. |
| Guide adapter | Guide graph, compiler and serializer, and the mod's data readers | This change moves them onto the public view and raises the guide schema version. Keep offline diagnostics out of live C# hot paths. No guide release. |
| Sheets adapter | Acquisition/obtainability SQL and query contract fixtures | Read the public view, preserve numeric values, and make no live spreadsheet write. |

Exact ordering:

1. Land worktree isolation and integrate active view work plus assigned WaterListener/mining and guide chance/time corrections. Freeze their actual output semantics, not their obsolete pre-fix behavior.
2. In the isolated provenance worktree, the integration owner defines the relations, `probability_stage` (`native_pool` or `final_acquisition`), schema version, domain records and repository signatures listed above. A final chance and its constituent native/global mechanisms cannot be counted as additive alternatives. Provide fixtures for every source family, gate algebra and access state.
3. Implement selector and independent input-to-contract coverage. Freeze keys/codec fields after reviewing positive controls. This work remains unintegrated while readers are incomplete.
4. Run wiki, map and Sheets adapter slices independently against that contract. Coordinate the guide slice through its existing owner. Any newly discovered missing field returns to the integration owner, who updates contract and fixtures once for all adapters.
5. The integration owner applies all shared repository/orchestration changes, removes old selectors and obsolete schema, and searches every callsite. No production dual-read fallback remains. Keep only true producer tables.
6. Run narrow checks once after the slices land, then CI and actual-host checks from the task list. Inspect the coherent final diff and integrate only the complete clean cutover. Offline fact coverage passing does not imply live publication is approved.
7. Start `convert-item-pages-to-data` against the integrated canonical schema. Its versioned-data, local render, production parse, canary rollback and broad conversion gates stay ordered as written. No parallel legacy acquisition selection is reintroduced during that conversion.

## Main integration verification

The canonical patch and corrected Guide packet were applied once in order. The Guide packet's corrected inventory covers all 87 patch paths. Its separate override-input delta was then applied after an exact preimage check.

The native Main clean build passed on owned APFS database clones after restoring the omitted reviewed zone classifications. SQLite integrity and foreign-key checks passed. With the omitted Guide override input restored, actual Main generation matched the certified embedded resource exactly. The baseline receipt is `artifacts/canonical-integration-20261017/native-smoke.json`. This proves the packet and input integration, not final acceptance after later source repairs.

Independent review found two additional correctness gaps before the final commit:

- The baseline database has 55 positive verified character-drop facts across 14 permanently undamageable copies. The positive control has 18 facts across three initially immune copies whose native releases make them damageable. Kill availability must use the derived capability rather than serialized invulnerability or loot initialization alone.
- The actual Main ItemData provenance reader renders valid pageless character-copy and quest references as unresolved links. A read-only local Scribunto reproduction records both failures and a working linked-character control in `artifacts/canonical-integration-20261017/native-reference-before.json`.

Both repairs passed the owned native rebuild. All 55 permanently undamageable drop facts retain their native probabilities as non-acquirable evidence. The 18 released-copy facts remain verified. The local Scribunto reader preserves valid pageless names and linked-character controls without unresolved-link categories. The receipts are `artifacts/canonical-integration-20261017/native-repaired-smoke.json` and `artifacts/canonical-integration-20261017/native-reference-after.json`.

Actual Main generation produces the embedded schema-8 Guide resource with 200 quests and all eight excluded quests. The noncombat source correction creates required quest-reward actors without moving reward ownership from the quest. All 799 generated Lua modules pass native validation and page budgets, recorded in `artifacts/canonical-integration-20261017/lua-repaired-smoke.json`.

The complete Main aggregate CI passes. Restored native fixture project inputs compile through the contract suite. The fixture identity catalog preserves its existing entries and adds the 14 native identities required by the quest scenarios. After refreshing dependent local pages, all 41 native smoke expectations pass across 16 item, roster, class and quest pages. The host receipt is `artifacts/canonical-integration-20261017/all-native-fixture-smoke.json`.

Manual Main browser acceptance remains unclaimed because relay navigation timed out. Native Scribunto and Chromium CI results do not stand in for production item parse budgets or publication approval. The certified Guide baseline remains frozen. Changed generated resources come from actual shared-input generation, not manual payload edits.

## Alternatives

A Python-only shared assembler was rejected because TypeScript and SQL consumers would still select sources independently. A single flattened SQL union was rejected because it cannot retain copy/variant conditions and location alternatives without destructive grouping or row explosion. A shared renderer was rejected because wiki infoboxes, map markers and guide navigation have different presentation responsibilities. Giving products the complete facts in a compact encoding was rejected because each product then applies its own rule for what players see and carries every dimension that rule reads. A projection derived by each product was rejected for the same rule duplication. An independent second derivation of every fact was rejected because input accounting and fixtures find dropped facts, while a second implementation doubles every change to the rules.
