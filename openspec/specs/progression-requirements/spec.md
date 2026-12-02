# progression-requirements Specification

## Purpose
Derives what each zone, quest, item, and character copy needs from the canonical facts of the clean database, and orders the result as a playthrough from a new character, so that every consumer reads the same requirements.

## Requirements

### Requirement: The graph holds the progression relations of the clean database

The clean database SHALL hold a requirement graph with a node for every quest and zone, every subject of a gate, every item that a quest, craft, gate, or turn-in produces or needs, and every node that these need, transitively. Each relation SHALL come from a clean database fact. The graph SHALL hold no relation that the clean database does not record.

#### Scenario: A raid plane

- **WHEN** reading Brax's Plane of Elements on the current main build
- **THEN** its way needs Reliquary Hall and Rune of Elements in the planning table's slot for that portal

#### Scenario: A keyed zone

- **WHEN** reading Fallen Braxonia
- **THEN** its way needs Braxonian Desert and the door that the Ancient Braxonian Key opens

#### Scenario: A ritual portal

- **WHEN** reading Mysterious Portal (1)
- **THEN** its way needs The Duskenlight Coast and The Duskenlight Ritual done

#### Scenario: A vendor unlock

- **WHEN** reading Azynthian Resting place
- **THEN** one of its ways needs Breena Carpenter, who sells it, and Crafting: Azynthian Resting Place done

### Requirement: Ways are alternatives and their needs are joint

Each node SHALL list its ways as alternatives, and every need of a way SHALL be required. Independent gates on one subject SHALL apply to every way of that subject, and the alternative groups of one gate SHALL become separate ways. The interchangeable rune slots of the planning table SHALL yield one way for each rune, not one for each slot.

#### Scenario: Leaving Stowaway's Step

- **WHEN** reading Hidden Hills
- **THEN** three of its ways start in Stowaway's Step
- **AND** they need The Game Continues... held, A Way To Erenshor done, and Wyland's Note done, one each

#### Scenario: A rune portal

- **WHEN** reading Braxonian Desert
- **THEN** exactly one of its ways needs Reliquary Hall and Rune of Sands in a rune slot of the planning table

### Requirement: A quest follows its intended route

A quest's ways SHALL each combine one of its start routes with one of its completion routes, because finishing a quest that was never started skips its story. A quest without a start route SHALL be done through its completion routes alone. When completing one quest also completes another, the other quest SHALL have a way that needs the first while the other is active.

#### Scenario: A chained quest

- **WHEN** reading Repairing Orion's Ring, Part 2
- **THEN** each of its ways needs Repairing Orion's Ring done
- **AND** turns in Unsocketed Ring, Elderstone Shard, and Chunk of Citrine Sandsilver to Parmalee Gemlyn or to Violet Smithfield

#### Scenario: A quest completed by another

- **WHEN** reading The Loss Stone Pt. 2
- **THEN** one of its ways needs Completing the Ritual while The Loss Stone Pt. 2 is active

#### Scenario: A scripted completion

- **WHEN** reading She Sees You
- **THEN** its way says that a scripted event completes it and names no source

### Requirement: Character copies carry their own places and loot

A character node SHALL be the exact copy that the game places or spawns. Its ways SHALL be its placements, each with its zone and the gates of that placement. An item's way SHALL name the copy that drops, sells, or gives it.

#### Scenario: A boss copy

- **WHEN** reading Eldrich Crystal
- **THEN** one way needs the Azynthian Keeper copy that drops it
- **AND** that copy's way needs Secluded Sanctuary

#### Scenario: A summoned boss

- **WHEN** reading Candlekeeper
- **THEN** its way needs Braxonian Desert and A Strange Figurine, which summons it

### Requirement: A kill release belongs to the kill

When a character copy is invulnerable until a turn-in, another kill, or a world state releases it, the release SHALL be a need of each way that requires killing that copy: its drops, a completion on its death, and an encounter won. Ways that only meet the copy SHALL NOT need the release.

#### Scenario: Stardust

- **WHEN** reading the item Stardust
- **THEN** its way from the Stardust character needs Lost Faith turned in to make that character vulnerable
- **AND** the quest Lost Faith, turned in to the same character, does not need the release

#### Scenario: A world state release

- **WHEN** reading Ancient Braxonian Key
- **THEN** its way from Evadne the Corrupted needs rain in Braxonian Desert
- **AND** the rain names only the sources that the clean database records for it

### Requirement: A barrier is one node for everything it guards

Each door or other barrier that a gate names SHALL be one node whose ways are its opening conditions. A reviewed door SHALL have a node even when no tracked target depends on it. Each target that a barrier guards SHALL need that node instead of repeating its conditions. A barrier opened by player speech SHALL record its spoken phrase and the zone containing its trigger as one opening need, not as NPC dialogue.

#### Scenario: A keyed door

- **WHEN** reading the door between Braxonian Desert and Fallen Braxonia
- **THEN** its way needs the Ancient Braxonian Key
- **AND** the zone line through it needs the door

#### Scenario: A wall opened by speech

- **WHEN** reading the moved wall in Glowmere Grotto
- **THEN** its way needs the player to say `respite` at the wall in Glowmere Grotto
- **AND** the placement inside the hidden room needs the wall
- **AND** the exterior zone lines into Glowmere Grotto do not need the wall

#### Scenario: A door within a zone

- **WHEN** reading Ripper's Keep's gate
- **THEN** the gate has its own way that needs Ripper's Gate Key
- **AND** neither arrivals in the zone nor the separate ritual portal need the gate

#### Scenario: A door bound to a placeholder key

- **WHEN** reading the Erenshor Keep doors whose key has no item name or source
- **THEN** the doors have nodes with no opening way
- **AND** the placeholder does not become a key milestone

### Requirement: Only usable paths count

The graph SHALL leave out zone lines whose destination is saved state, inactive zone lines without a recorded activation, ways that a gate makes impossible, and sources that no player can use. A node without a way SHALL remain in the graph without a way.

#### Scenario: A saved-return portal

- **WHEN** reading Hidden Hills
- **THEN** no way passes through the Reliquary Hall exit, which returns the player to the zone they came from

### Requirement: Nodes have a playthrough tier

Each node SHALL carry the tier of its earliest way from a new character's start, counting the milestones on that way, and SHALL name the way that achieves it. A node that no way reaches SHALL have no tier.

#### Scenario: A ritual portal's first way

- **WHEN** reading Mysterious Portal (1)
- **THEN** it has a tier above the tier of The Duskenlight Ritual, and its first way needs that quest done

#### Scenario: A need without a producer

- **WHEN** a release needs a world state that no recorded fact produces, as rain in Braxonian Desert does until its weather mechanism is modeled
- **THEN** the release's world state, the kill ways that need it, and every node that only those ways reach have no tier
- **AND** no producer is invented for the world state

### Requirement: Tiers count from the starts that the game offers

The starts SHALL be the scenes that the game offers a new character: Stowaway's Step, and the alternate start in Willowwatch Ridge. Negative conditions and the initial account state SHALL hold at the start.

#### Scenario: The starts

- **WHEN** reading Stowaway's Step and Willowwatch Ridge
- **THEN** both have tier 0, each through the start that places a new character there

### Requirement: First ways respect the tier order

Each need of a milestone's first way SHALL have a lower tier than the milestone, and each need of any other node's first way SHALL have no higher a tier than that node.

#### Scenario: A milestone's first way

- **WHEN** reading the first way of any milestone
- **THEN** every need of that way has a lower tier than the milestone

### Requirement: Milestones mark progression steps

A node SHALL be a milestone when it is a quest or a barrier, a zone or character copy whose every way needs a gate, or an item that a gate, a summon, or a release needs or whose every source is a quest reward, a craft, or a gated copy.

#### Scenario: A key and a common ingredient

- **WHEN** reading the Ancient Braxonian Key and Wolf Meat
- **THEN** the key is a milestone and Wolf Meat is not

### Requirement: Ways keep their identity across builds

Each way SHALL have a key derived from its needs, so that an unchanged way keeps its key in the next build and the build-to-build report lists only the ways that changed.

#### Scenario: An added way

- **WHEN** a game update adds one way to a zone and changes nothing else about it
- **THEN** the report lists one added way for that zone and no changed or removed way

### Requirement: Facts that the graph cannot represent fail the build

The clean build SHALL fail and name the node and the fact when it meets an acquisition kind, a route method, a gate atom kind, or a release mechanism that the graph does not map, a need that resolves to no node, or a subject whose gates multiply into more ways than the expansion limit.

#### Scenario: An unmapped gate atom

- **WHEN** the clean database holds a gate atom kind that the graph does not map
- **THEN** `extract build` fails and names the subject, the gate, and the atom kind

### Requirement: A reviewer can inspect any node

`erenshor progression show <stable key>` SHALL print the node's tier and ways with their needs and names, and the milestones of its first way in tier order. For a zone it SHALL also list local door ways and gated exits separately from arrival ways. For a quest it SHALL also name the holders killed by its exact item-turn-in routes.

#### Scenario: A ritual portal

- **WHEN** a reviewer runs `erenshor progression show zone:duskenportal`
- **THEN** the output lists its way and the milestones of its first way from a start to The Duskenlight Ritual, each with its tier

#### Scenario: A node without a tier

- **WHEN** a reviewer runs `erenshor progression show zone:planeofbrax` while rain in Braxonian Desert has no producer
- **THEN** the output lists the plane's way and says that no way reaches it from the start

#### Scenario: Ripper's Keep

- **WHEN** a reviewer runs `erenshor progression show zone:ripper`
- **THEN** the output lists the portal spell among the arrivals
- **AND** it lists the gate and its key as a local door, not as a condition of entering the zone
- **AND** it lists the exit to Mysterious Portal (3) and its ritual requirement separately

#### Scenario: A turn-in that kills its holder

- **WHEN** a reviewer runs `erenshor progression show quest:flickeringsouls`
- **THEN** the ways still require a turn-in to Flicker of Souls, not a combat kill
- **AND** the output identifies Flicker of Souls as the holder who dies
