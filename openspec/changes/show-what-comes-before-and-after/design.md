# Design

## Context

The state on 2026-12-04, for game build 27063703:

- The game gates things with conditions: spawn points, characters, zone lines, doors, vendor items, quest routes and item sources. The clean database holds them as gates of alternatives of atoms (`gate_conditions`, `quest_route_conditions`, and the public view's `item_conditions`).
- The progression graph (`progression-requirements`) says how each condition is met. A node has ways, a way has needs, and the build ranks ways by tier and depth. It holds 203 quests, 48 zones and 44 barriers among its nodes, and its relations include the game's "assign next quest" link as `after`.
- The graph already connects Wishlan's Hope Pt. 2 to Wishlan's Hope: the quest requires the Offering Stone, the Bag of Offering Stones creates it, and Wishlan's Hope rewards the bag.
- `Module:Erenshor/QuestData` shows dependencies from the quest acquisition rows only: `prerequisites` as "after X", the infobox rows Previous and Next, and the chain order. These are the game's 26 "assign next quest" links.
- A throwaway walk of the graph from each quest to the nearest earlier quests found 73 quests with a quest that every way needs, 118 such pairs, 21 quests that need several, 15 quests that several need, 41 pairs where only the easiest way passes the earlier quest, and 5 game links where either of two quests starts the next. Most connections branch or join.
- Five wiki renderers word requirements, each from its own data shape: `ItemData/Provenance` ("Requires X", nested gates), `ZoneRoster` ("Requires X", "Only before X", row fields), `VendorStock` ("Requires X", a quest field), `QuestData` ("after X", a list of quests) and the progression view (a wording table in `progression_wording.py`).
- The progression view shows the whole route to any goal in chapters and steps (`publish-wiki-progression-graph`). It is built and not published. The Raid Unlocking Walkthrough is written by hand and stays.

A reader has four questions, and each needs a different amount of the graph:

| Question | Needs |
|---|---|
| What must I do before this? | the nearest prerequisites |
| What does this open? | the same relation, read backwards |
| How did I get here, and what follows? | that relation followed back to the first quest, and forward while one quest follows |
| How do I reach a distant goal? | the whole route, which the progression view shows |

## Goals / Non-Goals

**Goals:**

- One derivation of "what comes before what", made by the processor from the graph, for every product.
- One answer on every page kind: the same rows, the same wording and the same data, whether the page is a quest, an area, a boss or a key item.
- No dependency stated in an article.

**Non-Goals:**

- New facts. The graph holds them, and a gap in it is fixed in the graph.
- Publishing the progression view or replacing the hand-written walkthrough. Both stay with `publish-wiki-progression-graph`.
- A reader's checklist of progress.
- Area, character and item pages in this change. They show the same rows when their own conversion changes build their templates.

## Decisions

### D1. Three layers, each with one owner

| Layer | Says | Owner |
|---|---|---|
| Gates | what a thing requires, as the game states it | the clean database's condition tables |
| Graph | how each requirement is met, with alternatives | `progression.py` |
| Prerequisites | which quest, locked area or barrier comes directly before another | `progression.py`, from the graph |

No product derives dependencies itself. The wiki, the map and the guide read the prerequisites from the clean database, and a wrong or missing one is corrected in the graph.

Alternatives considered:

- Join quest rewards to required items. Rejected: it is a second derivation beside the graph, and it misses every connection through a key, a barrier, a created item or an area.
- Walk the graph in Lua from the published progression module. Rejected: every quest page would load the whole graph and decide requirements in Lua.

### D2. Anchors and nearest prerequisites

Anchors are the steps that have a page of their own: quests and locked areas. A locked area is a zone that is a milestone, which the graph's spec defines as a zone whose every way needs a gate. In this build these are 15 of the 48 zones: Azynthi's Garden in its cleared state, Reliquary Hall, Shivering Step, Bellwain Island, Vitheo's Rest, the three zones named Mysterious Portal, Fallen Braxonia, Island Tomb, Secluded Sanctuary and the four planes.

Everything else connects two anchors and becomes the connection of D4: barriers, gated characters, key items and world states. A barrier was an anchor in the first draft. The built data showed why it should not be: The Mathers' Demise, Part 2 then required only the Door of the Old Church, a row without a page to follow, and the door hid The Mathers' Demise behind it. As a connection, the door is the reason why Fallen Braxonia requires Repairing Orion's Ring, Part 2.

The build reads the graph as it stands: an anchor is done by one of its usable ways, a way needs all of its needs, and a need that is no anchor is met by one of its own usable ways. Following this down to the first anchor on every path gives the anchor's alternatives, each a set of anchors that together are enough. A set that contains another is dropped, because the smaller one is enough. The build skips needs whose target must stay undone, as tiers do, and advisory needs, which no way depends on.

- A path that leads back to its own node is dropped, because it cannot be how a player first gets there. An item that a quest needs and also rewards is the usual case. The same holds for an alternative through an anchor that itself requires this one, such as a zone by way of a second zone that is entered only from it.
- An anchor without a usable way gets no prerequisites and is none. The graph keeps such nodes without a tier, and this build has 14 such quests and 1 zone.
- An anchor with more alternatives than the graph's expansion limit fails the build and is named, as gate expansion does. The largest in this build has four.

Stopping at the nearest anchor keeps each page to what is directly before it. A quest inside a locked area names the area, and the area names what unlocks it.

A required prerequisite that another required prerequisite of the same anchor already requires is left out, so the rows of an anchor are its direct ones. The Guardian Awakens then names Lighting the Nighthollow Candle and not the candle's own prerequisites again.

### D3. Required or one of

- Required: every alternative holds it.
- One of a group: no alternative is empty once the required anchors are taken out. Each remaining set is one alternative of the group.

An anchor that only some sources pass, while another source needs none, is no prerequisite and is not recorded. It is part of a route, and the progression view shows routes from the graph itself. The first draft recorded it as optional. No reader of the data used it, and keeping it would have meant keeping every set that the smaller ones make redundant.

### D4. The connection

A prerequisite keeps the relation and the node of each of the anchor's own needs that lead to it, such as "required item" and the Offering Stone, "barrier" and the gate of Fallen Braxonia, or "started" and the quest's start for a quest that the game assigns after another. Pages show it as the reason.

### D5. Storage and publication

The build writes three tables beside the graph. `progression_prerequisites` holds anchor, alternative and prerequisite, where alternative 0 is what every way needs and the others number the sets of a group. `progression_prerequisite_links` holds the connecting relation and node of each pair. `progression_quest_chains` holds the chain of D7 for each quest in order. `ProgressionRepository` reads them, and the graph's contract version rises.

The wiki publishes them as the dataset `Prerequisites` in the declared format of `adopt-data-backed-wiki` D19, keyed by anchor, with each record's `requires`, `oneOf`, `opens` and `chain`. A quest or area that no way reaches has a record that says so. `Module:Erenshor/GameData` gains `requires`, `requiresOneOf`, `opens`, `chain` and `unreachable`. It is its own dataset and not a field of `Quests`, because area pages read it too.

### D6. One wording for requirements on the wiki

`Module:Erenshor/Requirement` words a condition of a gate and the reason of a prerequisite: one table of wordings by predicate, one by relation. It takes the declared gate format.

- Quest pages use it in this change.
- `ItemData/Provenance` takes from it every condition that other page kinds can have, in this change, because its gates already have the declared format. It keeps the wording of the conditions that only item facts have: quality, formula, route, replenishment and zone of use.
- `QuestData` takes the words for the conditions of a quest's routes from it in this change. The routes keep their fields until the quest data takes the declared format.
- `ZoneRoster` and `VendorStock` keep their data shapes until their datasets next change format, and then move. A task in `publish-wiki-data-views` records this.
- The progression view prints sentences that the generator writes in Python, so it has no Lua wording to move. Whether those sentences and `Requirement` should share one source is left to `publish-wiki-progression-graph`, which owns the view.

Generation accepts only the relations that `Requirement` has a reason for, and a test compares the two lists. A new relation in the graph then fails generation and not a page.

### D7. What a page shows

One block answers the first two questions on every page kind. On a quest page it is the last group of the infobox, "Progression":

- "Requires": each required quest or area on a line of its own, as the only link of its entry. What connects the two stands under it as a quiet aside in plain text, such as "for Offering Stone".
- "Requires one of": one alternative per line.
- "Opens": what the entity is a required prerequisite or alternative of. A quest that the turn-in starts carries the aside "starts on turn-in", and is listed even when another way starts it too, because the turn-in still hands it out.

An aside names things without links or icons, because the rows above it link them, and it leaves out what the Start row says. A first version put the reasons into the row as a sentence with links and icons, which read as busy in the narrow column.

A row without entries is left out. The quest infobox drops Previous and Next, which these rows cover. A route keeps its own conditions, such as a quest that one of two starting characters asks for, because they are facts of that route. They take their words from `Requirement`, so "after X" becomes "requires X".

The chain timeline answers the third question with the way to the page's quest: every quest that it requires, directly or through other quests, then the quest, then the quests after it for as long as exactly one quest requires the last. Each quest stands after the quests it requires, and where a quest requires several, the shorter way comes first. Only required quests count. A quest that is one of several alternatives is in no chain, and the areas a quest requires stay in the infobox. The build derives the chains, so every product draws the same ones. `Quest chain` draws the chain of its page, whatever connects the quests. A summary or picture names its quest by stable key, because each page of a story shows its own chain and a position would mean a different quest on each.

A line of quests that each lead only to the next was the first rule. It cut a story at every branch and join, so A Dying Wish showed two fragments that started in the middle, at Part 3 and at Part 4. The way to a quest cannot start in the middle, because it goes back to the first quest. The forward part stops at a branch, because the page cannot say which of several quests comes next. A quest that follows may require other quests that the chain does not show. Its own page shows them.

A quest that no way completes says so in a box across the top of its page, above the article text and the infobox, titled "Cannot Be Completed", and joins the category "Quests that cannot be completed". The box is the one that Historical Content uses, and both take it from the template `Notice box`. An infobox row hid the fact. The graph decides it: the quest has no usable way. In this build these are the 14 quests for which the game has no turn-in and no other ending, and their box says that too.

For the fourth question the block links to the progression view of the entity once that view is published. `publish-wiki-progression-graph` adds the link.

### D8. Owners and write boundaries

- `progression.py` owns the prerequisites, and the clean build writes them. Their tests live with the graph's.
- `wiki_lua/schema.py` declares the dataset, and the generator writes it through the declaration.
- `Requirement`, `QuestData`, `GameData`, the templates and the data guide are repository pages, deployed through the ordered publication with a dry run and an approved digest.
- The ten published walkthrough pages change through a reviewed page edit file where their chain sections change.

### D9. Failure handling, grouping and rollback

- The build fails on an anchor whose alternatives exceed the expansion limit, and names it. An anchor without a usable way and a path that leads back are no failures (D2).
- The page of an anchor that the dataset lacks shows its other data and adds the existing missing-data tracking category.
- One publication carries the dataset, `GameData`, `Requirement`, `QuestData` and the templates, because the new `QuestData` needs all of them. The old `QuestData` keeps working until then, since the acquisition rows stay in `Quests`.
- Rollback restores the edited pages from the run's manifest. New pages stay until an administrator deletes them.

## Risks / Trade-offs

- A locked area as a prerequisite is less direct than a list of quests. Its page must then say what unlocks it, and area pages gain that only with `convert-zone-pages-to-data`. Until then the row links the area's page as it is.
- Two locked areas, Vitheo's Rest and Shivering Step, have no prerequisite, because one of their doors opens with a key that needs no quest. The key is a requirement of the entrance and not an earlier step, so the area page has to state it from the area's own ways when `convert-zone-pages-to-data` builds that page.
- The graph has gaps and unconfirmed needs. A prerequisite built on an unconfirmed need is marked as such in the data, and how a page words it is part of the comparison of D7.
- "One of" groups can be large. A group of more than four alternatives is shown as a count with a link to the route.
- The chain of a late quest is long. The longest in this build has 13 quests.

## Migration Plan

1. Processor: prerequisites, tests, clean build.
2. Dataset, `GameData` functions, data guide.
3. `Requirement`, then `QuestData`, `Quest data/Infobox` and `Quest chain` on it. Remove the chain reading of acquisition rows and the Previous and Next rows.
4. Screenshots of quest pages for review, including the ten published ones.
5. One ordered publication after approval.

## Open Questions

- Whether world states, such as a boss made damageable, should be anchors of their own or stay connections. They stay connections until a page needs them as steps.
