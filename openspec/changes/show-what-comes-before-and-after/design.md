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
| Is this part of a series? | the runs where that relation is a single line |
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

Anchors are the nodes a reader thinks of as steps: quests, locked areas and barriers. A locked area is a zone that is a milestone, which the graph's spec defines as a zone whose every way needs a gate. In this build these are 15 of the 48 zones: Azynthi's Garden in its cleared state, Reliquary Hall, Shivering Step, Bellwain Island, Vitheo's Rest, the three zones named Mysterious Portal, Fallen Braxonia, Island Tomb, Secluded Sanctuary and the four planes. A barrier has no page, so a row names it in plain text.

Anchors are a subset of the graph's milestones. Gated characters, key items and world states are milestones too, but a reader meets them as the reason between two steps, so they become the connection of D4 and not rows of their own.

The build reads the graph as it stands: an anchor is done by one of its usable ways, a way needs all of its needs, and a need that is no anchor is met by one of its own usable ways. Following this down to the first anchor on every path gives the anchor's alternatives, each a set of anchors that together are enough. The build skips needs whose target must stay undone and advisory needs, as tiers do.

- A path that leads back to a node already on it is dropped, because it cannot be how a player first gets there. An item that a quest needs and also rewards is the usual case.
- An anchor without a usable way gets no prerequisites. The graph keeps such nodes without a tier, and this build has 14 such quests, 2 barriers and 1 zone.
- An anchor with more alternatives than the graph's expansion limit fails the build and is named, as gate expansion does.

Stopping at the nearest anchor keeps each page to what is directly before it. A quest inside a locked area names the area, and the area's page names what unlocks it.

A prerequisite that is also reachable through another prerequisite of the same anchor is left out, so the rows of an anchor are its direct ones.

### D3. Required, one of, or optional

- Required: every alternative holds it.
- One of a group: no alternative is empty once the required anchors are taken out, and what remains differs between alternatives. Each remaining set is one alternative of the group, and a set that contains another is left out.
- Optional: some alternative holds it and another holds nothing beyond the required anchors.

Pages show required prerequisites and groups. Optional ones are part of a route, not a requirement, and the progression view shows routes.

### D4. The connection

A prerequisite keeps the relation and the node of the anchor's own need that led to it, such as "required item" and the Offering Stone, or `after` for the game's own link. Pages show it as the reason. When several needs lead to the same prerequisite, the row keeps each.

### D5. Storage and publication

The build writes `progression_prerequisites` beside the graph: anchor, prerequisite, necessity, group and alternative for "one of", and the connecting relation and node. `ProgressionRepository` reads it in both directions.

The wiki publishes it as the dataset `Prerequisites` in the declared format of `adopt-data-backed-wiki` D19, keyed by anchor, with each record's `requires` and `opens`. `Module:Erenshor/GameData` gains `requires(key)` and `opens(key)`. It is its own dataset and not a field of `Quests`, because areas, barriers and the pages of bosses and key items read it too.

### D6. One wording for requirements on the wiki

`Module:Erenshor/Requirement` words a gate and a prerequisite: one table of wordings by predicate and relation, one function for a list of gates, one for a prerequisite with its reason. It takes the declared gate format.

- Quest pages use it in this change.
- `ItemData/Provenance` moves its condition wording into it in this change, because its gates already have the declared format.
- `ZoneRoster`, `VendorStock` and the progression view keep their data shapes until their datasets next change format, and then move. Tasks in `publish-wiki-data-views` and `publish-wiki-progression-graph` record this, so the wording is not forked again meanwhile: a wording that changes before then changes in `Requirement` and is copied by none.

The Python wording table of `erenshor progression show` stays, because it serves the command line. A test compares its wordings for the shared relations with the Lua table's, read from one fixture.

### D7. What a page shows

One block answers the first two questions on every page kind, in the infobox:

- "Requires": each required prerequisite with its reason, such as "Wishlan's Hope, for the Offering Stone".
- "Requires one of": each group.
- "Opens": what the entity is a required prerequisite or alternative of.

A row without entries is left out. The quest infobox drops Previous, Next and the "after X" condition, which these rows cover.

The chain timeline answers the third question. A series is a run of quests in which each has exactly one required prerequisite, that prerequisite is a quest, and it opens exactly one quest. `Quest chain` draws it from the prerequisites, whatever connects the quests, and keeps its `summary` parameters, which are an editor's text.

For the fourth question the block links to the progression view of the entity once that view is published. `publish-wiki-progression-graph` adds the link.

The labels and the reason's wording are a visible choice. They are compared on screenshots of the local wiki before anything is published.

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

- A locked area or a barrier as a prerequisite is less direct than a list of quests. Its page must then say what unlocks it, and area pages gain that only with `convert-zone-pages-to-data`. Until then the row links the area's page as it is.
- The graph has gaps and unconfirmed needs. A prerequisite built on an unconfirmed need is marked as such in the data, and how a page words it is part of the comparison of D7.
- "One of" groups can be large. A group of more than four alternatives is shown as a count with a link to the route.
- The series rule drops chains at every branch. That is intended: a branch is not a series, and both pages still show their rows.

## Migration Plan

1. Processor: prerequisites, tests, clean build.
2. Dataset, `GameData` functions, data guide.
3. `Requirement`, then `QuestData`, `Quest data/Infobox` and `Quest chain` on it. Remove the chain reading of acquisition rows and the Previous and Next rows.
4. Screenshots of quest pages for review, including the ten published ones.
5. One ordered publication after approval.

## Open Questions

- The labels: "Requires" and "Opens", or others. Decided on the screenshots of step 4.
- Whether world states, such as a boss made damageable, should be anchors of their own or stay connections. They stay connections until a page needs them as steps.
