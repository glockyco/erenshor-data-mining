# Spec Delta

## Purpose

What the wiki's pages show about what must come before an entity and what the entity opens, and how every page words a requirement.

## ADDED Requirements

### Requirement: A page states what its entity requires and what it opens

A data-backed page of a quest SHALL list the entity's required prerequisites, its groups of alternatives and what it is a prerequisite of. Each SHALL be a link, and what connects the two SHALL stand with it as plain text. It SHALL NOT list an optional prerequisite as required.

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

### Requirement: A quest page shows the way to its quest as a chain

A page of a quest that has a chain SHALL show the chain in order as the progression graph records it, whatever connects its quests, with the page's quest marked. An editor's summary or picture for a quest of the chain SHALL name that quest, so that it stays with the quest on every page that shows it.

#### Scenario: A chain connected by an item

- **WHEN** a reader opens Wishlan's Hope or Wishlan's Hope Pt. 2
- **THEN** the page shows both quests as a chain of two, with the current one marked

#### Scenario: A quest after a branch

- **WHEN** a reader opens The Life Flame
- **THEN** the chain starts at A Dying Wish, Part 1 and not at the quest after the branch

### Requirement: A quest that cannot be completed says so

A data-backed page of a quest that no way completes SHALL say at its top, before the article text, that the quest cannot be completed in the current version of the game, and SHALL be listed with the other such quests.

#### Scenario: A quest without an ending

- **WHEN** a reader opens The Tragedy at Goodsoil, for which the game has no turn-in and no other ending
- **THEN** the page says that the quest cannot be completed, and the category of such quests lists the page

#### Scenario: An update adds the ending

- **WHEN** the next data deploy carries a way to complete the quest
- **THEN** the notice and the category entry go without an article edit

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
