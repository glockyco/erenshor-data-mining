# Spec Delta

## Purpose

What the wiki's pages show about what must come before an entity and what the entity opens, and how every page words a requirement.

## ADDED Requirements

### Requirement: A page states what its entity requires and what it opens

A data-backed page of a quest SHALL list the entity's required prerequisites, its groups of alternatives and what it is a prerequisite of, each with a link and with the reason that connects the two. It SHALL NOT list an optional prerequisite as required.

#### Scenario: A quest that needs another quest's reward

- **WHEN** a reader opens Wishlan's Hope Pt. 2
- **THEN** the page says that it requires Wishlan's Hope and names the Offering Stone as the reason

#### Scenario: A quest that opens another

- **WHEN** a reader opens Wishlan's Hope
- **THEN** the page says that it opens Wishlan's Hope Pt. 2

#### Scenario: Alternatives

- **WHEN** either of two quests starts a third
- **THEN** the third quest's page says that it requires one of the two

#### Scenario: Nothing comes before

- **WHEN** a quest has no prerequisite
- **THEN** the page shows no empty row

### Requirement: A series of quests is shown as one chain

When quests follow one another so that each has one required prerequisite and opens one quest, their pages SHALL show the series in order, whatever connects them.

#### Scenario: A series connected by an item

- **WHEN** a reader opens Wishlan's Hope or Wishlan's Hope Pt. 2
- **THEN** the page shows both quests as a chain of two, with the current one marked

#### Scenario: A branch

- **WHEN** a quest opens two quests
- **THEN** no chain runs through the branch, and each page still lists what it requires and opens

### Requirement: Every page words a requirement the same way

The wiki SHALL word a requirement, such as a completed quest, a held item or the time of day, with one set of wordings for item sources, zone rosters, vendor stock, quest pages and the progression view.

#### Scenario: The same condition on two page kinds

- **WHEN** a spawn and a vendor's stock both need the same completed quest
- **THEN** the zone roster and the vendor's stock state it in the same words

### Requirement: Dependencies come from generated data only

A page SHALL take what comes before and after its entity from the generated prerequisites. An article SHALL NOT state them in template parameters.

#### Scenario: A game update moves a reward to another quest

- **WHEN** the next data deploy carries the change
- **THEN** both quests' pages show the new connection without an article edit
