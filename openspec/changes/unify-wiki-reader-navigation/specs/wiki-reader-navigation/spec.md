## ADDED Requirements

### Requirement: Consistent quest discovery
The reader SHALL show each quest key once in All quests and credit each verified scene once per key across the Journal, Explorer and zone article links.

#### Scenario: An objective is away from the quest giver
- **WHEN** a player browses The Bonepits for Clearing the Bonepits
- **THEN** the Journal shows the local objective and identifies the origin on Willowwatch Ridge
- **AND** the same key appears once in All quests

### Requirement: Fault isolation
The reader SHALL retain independently valid entries on invalid editorial input and the preview SHALL reject invalid assignments before writing.

#### Scenario: A stale objective references a removed quest
- **WHEN** the template still contains the removed key
- **THEN** the Journal reports the fault and valid zone links remain available
- **AND** local preview validation rejects the candidate

### Requirement: Article navigation
Illustrated articles SHALL link only to available local sections and retain usable destinations without JavaScript.

#### Scenario: A dungeon has no annotated map
- **WHEN** the opening has no map label
- **THEN** no Gallery jump appears and the interactive map link remains available
