## Purpose

Defines what the Adventure Guide shows about one quest, and the data that the guide export carries for it, so that the mod and the wiki state the same starts, completions, rewards, requirements and texts for every quest.

## ADDED Requirements

### Requirement: The guide shows only the rewards that a route grants

The guide SHALL show a quest's experience, gold and item rewards only for a completion route that grants the rewards of its resource, and SHALL name that route. A quest that no such route completes SHALL show no reward from its resource. Faction changes and the completion of other quests SHALL show for every route that applies them.

#### Scenario: A quest that a shout completes

- **WHEN** a player opens Awakening Azynthi in the quest panel
- **THEN** the panel shows no experience
- **AND** the guide export carries no experience for it

#### Scenario: A quest with a trade-window turn-in

- **WHEN** a player opens A Hermit's Request
- **THEN** the panel shows the experience of its resource for the turn-in to A Hermit

### Requirement: A start route closes while the player carries its item

A start or completion route that the game skips while the player carries an item SHALL be unavailable in the guide while that item is in the player's inventory. Quest-giver markers and the quest panel SHALL follow that availability.

#### Scenario: Kio's Papers with the papers in the bag

- **WHEN** the player carries the Deportation Papers and has not started Kio's Papers
- **THEN** the guide shows no quest-giver marker for Kio's Papers over Corporal Slate
- **AND** the quest panel says that Corporal Slate does not hand out the quest while the player carries the Deportation Papers

### Requirement: The guide shows how a scripted end completes a quest

A quest that a scene script completes SHALL show a step that names the zone of the script and what the player does there, and SHALL quote the lines that the script writes for the quest in the game's order.

#### Scenario: She Sees You

- **WHEN** a player opens She Sees You
- **THEN** the panel shows a step in The Jaws that a scripted event completes

#### Scenario: A quest with scripted lines

- **WHEN** a player opens The Dark Flame
- **THEN** the panel quotes the line that the scene script writes for it

### Requirement: The guide shows the conversation that leads to a start keyword

A dialog start SHALL show the keywords that the player says from the greeting to the keyword that hands out the quest, in order, with the replies that reveal each next keyword. A start whose keyword no reply reveals SHALL show the reviewed hint and the source that it names.

#### Scenario: A start that takes several keywords

- **WHEN** a player opens Aragath's Imprisonment
- **THEN** the panel shows "they", then "Watchlights", then "four" for Aragath Swellsteer

#### Scenario: A start with a hint

- **WHEN** a player opens The Loss Stone
- **THEN** the panel shows the hint that tells the player to ask about "Us", then "time"

### Requirement: The guide shows what a quest requires and opens

The quest panel SHALL show the nearest quests and locked areas that every way of a quest needs, the alternatives of which one is enough, and the quests and areas that it opens, each with what connects them. These SHALL be the prerequisites that the clean database derives for the wiki. The tracker SHALL name the first required quest that the player has not completed.

#### Scenario: A part of a series

- **WHEN** a player opens A Dying Wish, Part 3 without having done Part 2
- **THEN** the panel shows that it requires A Dying Wish, Part 2
- **AND** the tracker row says "Requires A Dying Wish, Part 2"

#### Scenario: Alternatives through locked areas

- **WHEN** a player opens A Portal to Vitheo's Rest
- **THEN** the panel shows that it requires A Dying Wish, Part 1, and either Shivering Step or Vitheo's End

#### Scenario: What a quest opens

- **WHEN** a player opens Completing the Ritual
- **THEN** the panel shows that it opens The Loss Stone Pt. 2

### Requirement: The guide shows a quest's chain

The quest panel SHALL show the chain of a quest in order as the progression data records it for the wiki, with the quest marked, and the quests that the chain forks into after its last quest.

#### Scenario: A chain with a fork

- **WHEN** a player opens Lighting the Nighthollow Candle
- **THEN** the panel shows Recovering the Nighthollow Candle, Lighting the Nighthollow Candle, The Guardian Awakens and She Sees You, with Lighting the Nighthollow Candle marked
- **AND** it shows A Pious Guest and The Mathers' Demise, Part 3 as the quests that follow She Sees You

### Requirement: Quest-giver markers follow the start routes

A quest-giver marker SHALL appear over a character while one of the quest's start routes from that character is available. Requirements that only the completion needs SHALL NOT hide the marker.

#### Scenario: A requirement of the completion only

- **WHEN** a quest starts by dialog with no condition and its completion needs a locked area that the player has not opened
- **THEN** the guide shows the quest-giver marker over the character who hands it out

### Requirement: A quest that cannot be completed says so

The guide SHALL mark a quest that no way completes, and the quest panel SHALL say that the quest cannot be completed instead of showing steps.

#### Scenario: Sivakayan Intel for Kilkay (3)

- **WHEN** a player opens Sivakayan Intel for Kilkay (3)
- **THEN** the panel says that the quest cannot be completed

### Requirement: The guide export fails on a fact that it cannot carry

The guide export SHALL fail and name the quest and the fact when a quest has a route method, a route condition, a requirement relation or a chain shape that the guide schema does not carry. The mod SHALL reject a guide whose schema version it does not read.

#### Scenario: A new requirement relation

- **WHEN** the progression data names a relation that the guide has no wording for
- **THEN** the guide export fails and names the quest and the relation

### Requirement: Quest details keep the guide's frame, event and scene-load budgets

With the mod built before this change as the baseline, AdventureGuide SHALL meet the per-frame, event and scene-load budgets of the `guide-gated-navigation` spec under that spec's host conditions, measured in the running game.

#### Scenario: Inventory changes near a giver that an item closes

- **WHEN** the player's inventory changes ten times in Stowaway's Step while Kio's Papers has not started
- **THEN** the guide's average and slowest work per inventory change stay within the event budget against the baseline

#### Scenario: A steady frame

- **WHEN** the guide ticks 600 times with twelve tracked quests and one navigated quest
- **THEN** its average cost per tick and its managed allocation per steady frame stay within the per-frame budget against the baseline

### Requirement: The guide data loads within budget

Loading the guide data in the running game SHALL take at most 10 percent longer than the baseline's load and SHALL leave at most 10 percent more managed memory than the baseline's load.

#### Scenario: Game start

- **WHEN** the guide loads its data five times in the running game on this build and on the baseline
- **THEN** the average load time and the managed memory after loading are each at most 10 percent above the baseline's

### Requirement: The quest panel stays within budget

Opening a quest in the quest panel SHALL cost at most 1 ms more on average, and its slowest opening at most 2 ms more, than the baseline opening the same quest. While the panel shows a quest, a repaint SHALL cost at most 0.1 ms more on average than the baseline's and SHALL allocate no more managed memory per steady frame.

#### Scenario: A quest with a long conversation

- **WHEN** the player opens Aragath's Imprisonment ten times and keeps the panel open
- **THEN** the openings stay within 1 ms on average and 2 ms at most above the baseline
- **AND** the repaints stay within 0.1 ms on average above the baseline with no more steady-frame allocation

#### Scenario: A quest with many requirements and a forked chain

- **WHEN** the player opens Lighting the Nighthollow Candle and A Dying Wish, Part 4
- **THEN** the same opening and repaint budgets hold for each
