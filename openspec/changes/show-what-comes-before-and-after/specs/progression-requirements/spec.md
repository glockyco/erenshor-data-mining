# Spec Delta

## ADDED Requirements

### Requirement: The graph names each anchor's nearest prerequisites

Quests, barriers and zones that are milestones are anchors. For each anchor, the build SHALL record every anchor that a usable way of it needs without passing through another anchor. A need whose target must stay undone and an advisory need SHALL add no prerequisite. An anchor without a usable way SHALL have no prerequisites.

#### Scenario: A quest needs an item that another quest rewards

- **WHEN** Wishlan's Hope Pt. 2 requires the Offering Stone, the Bag of Offering Stones creates the stone, and Wishlan's Hope rewards the bag
- **THEN** Wishlan's Hope is a prerequisite of Wishlan's Hope Pt. 2

#### Scenario: A quest sits behind a locked area

- **WHEN** every way of a quest needs a character that is only found in a locked area
- **THEN** the area is a prerequisite of the quest, and the quests that unlock the area are prerequisites of the area and not of the quest

#### Scenario: The game assigns the next quest

- **WHEN** completing The Mathers' Demise assigns The Mathers' Demise, Part 2
- **THEN** The Mathers' Demise is a prerequisite of Part 2, recorded like every other prerequisite

### Requirement: A prerequisite says whether every way needs it

An anchor's alternatives are the sets of anchors that are each enough for one way of doing it. The build SHALL mark a prerequisite as required when every alternative holds it. When every alternative holds a further anchor but the alternatives differ, the build SHALL record what remains of each as an alternative of one group. A prerequisite that some alternative holds, while another holds nothing beyond the required ones, SHALL be recorded as optional.

#### Scenario: Either of two quests starts the next

- **WHEN** Sivakayan Intel for Kilkay and Sivakayan Intel for Ripper each assign the same next quest
- **THEN** the next quest has the two as alternatives of one group, and neither as required

#### Scenario: Only the easiest way passes a quest

- **WHEN** an item is a quest reward and also drops from an enemy in an open area
- **THEN** the quest is an optional prerequisite of what needs the item

### Requirement: A prerequisite names what connects it

Each prerequisite SHALL name the relation and the node through which the anchor needs it, as the anchor's own need states them.

#### Scenario: The connection is an item

- **WHEN** Wishlan's Hope Pt. 2 needs Wishlan's Hope through the Offering Stone
- **THEN** the prerequisite names the relation "required item" and the Offering Stone

### Requirement: A path that leads back adds no prerequisite

A path that returns to a node already on it SHALL add no prerequisite. The build SHALL fail and name the anchor when its alternatives exceed the graph's expansion limit.

#### Scenario: A quest rewards the item that it requires

- **WHEN** a quest requires an item that drops from an enemy and that the quest itself also rewards
- **THEN** the quest is not its own prerequisite, and the drop is the way that counts
