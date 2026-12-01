## ADDED Requirements

### Requirement: Pages that WoWBot created for people are not retired

The retired page review SHALL not report a page that WoWBot created for people when the lifecycle file records it as authored with its reason. A reviewed creation of a page SHALL fail before any write until the lifecycle file records the page as authored.

#### Scenario: A quest article written from a reviewed draft

- **WHEN** WoWBot created the quest article `A Key to Ripper's Keep` from a reviewed draft and the lifecycle file records it as authored
- **THEN** the retired page review does not report it

#### Scenario: An unrecorded page to create

- **WHEN** a reviewed edit file creates a page that the lifecycle file does not record as authored
- **THEN** the edit command names the page and writes nothing
