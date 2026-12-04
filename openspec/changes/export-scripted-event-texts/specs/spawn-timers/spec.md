## Purpose

Records when a spawn point spawns its character again, so that the wiki can tell a spawn that returns after a timer from one that returns each time you enter its zone.

## ADDED Requirements

### Requirement: The export records spawns that start over on zone entry

The export SHALL record for each spawn point whether it ignores its saved respawn timer when the zone loads, and the clean database SHALL record for each spawn whether its timer starts over when you enter the zone and the delay it then waits.

#### Scenario: The Secluded Sanctuary bosses return

- **WHEN** the export scans the five event spawn points of Secluded Sanctuary, which ignore their saved timers and which `StowawayPortal` sets to a 300-frame delay
- **THEN** the clean database records that each spawns again 5 seconds after you enter the zone

#### Scenario: An ordinary spawn keeps its timer

- **WHEN** a spawn point keeps its saved timer
- **THEN** the clean database records that its timer runs on across zone loads

### Requirement: Character pages say when a spawn starts over

A character page SHALL say that the character spawns again when you re-enter its zone when every spawn of the character starts over on zone entry.

#### Scenario: The Shadow of Brax

- **WHEN** the generator writes the Shadow of Brax's page
- **THEN** its respawn row says that it spawns again a few seconds after you enter Secluded Sanctuary
