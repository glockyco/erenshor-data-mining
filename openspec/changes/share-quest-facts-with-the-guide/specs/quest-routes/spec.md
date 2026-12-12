## ADDED Requirements

### Requirement: The Adventure Guide reads the canonical routes

The guide export SHALL take each quest's starts, completions, their sources, conditions and keywords, and what each route grants, only from the canonical routes. It SHALL NOT name a source that no canonical route names, such as a character copy that players never meet.

#### Scenario: A backup copy of a quest giver

- **WHEN** the game data holds a backup copy of Leyor M'Chante that no player meets
- **THEN** the guide names only the copy that the canonical start route of Soluna's Celestial Blade names

#### Scenario: A changed route

- **WHEN** a game update moves a quest's turn-in to another character
- **THEN** the canonical routes, the wiki quest panel and the guide all name the new character after one clean build, one Lua generation and one guide export
