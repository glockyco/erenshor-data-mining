# Spec Delta

## ADDED Requirements

### Requirement: The graph names each anchor's nearest prerequisites

Quests and zones that are milestones are anchors. For each anchor, the build SHALL record every anchor that a usable way of it needs without passing through another anchor. A need whose target must stay undone and an advisory need SHALL add no prerequisite. An anchor without a usable way SHALL have no prerequisites and SHALL be none.

#### Scenario: A quest needs an item that another quest rewards

- **WHEN** Wishlan's Hope Pt. 2 requires the Offering Stone, the Bag of Offering Stones creates the stone, and Wishlan's Hope rewards the bag
- **THEN** Wishlan's Hope is a prerequisite of Wishlan's Hope Pt. 2

#### Scenario: A quest sits behind a locked area

- **WHEN** every way of a quest needs a character that is only found in a locked area
- **THEN** the area is a prerequisite of the quest, and the quests that unlock the area are prerequisites of the area and not of the quest

#### Scenario: The game assigns the next quest

- **WHEN** completing The Mathers' Demise assigns The Mathers' Demise, Part 2
- **THEN** The Mathers' Demise is a prerequisite of Part 2, recorded like every other prerequisite

#### Scenario: A barrier lies between a zone and the quest that opens it

- **WHEN** the gate of Fallen Braxonia needs Repairing Orion's Ring, Part 2
- **THEN** the quest is a prerequisite of Fallen Braxonia, and the gate is no prerequisite of its own

#### Scenario: A prerequisite that another one already requires

- **WHEN** a quest needs two quests and the second of them requires the first
- **THEN** only the second is recorded as a prerequisite of the quest

### Requirement: A prerequisite says whether every way needs it

An anchor's alternatives are the sets of anchors that are each enough for one way of doing it, without the sets that contain another. The build SHALL mark a prerequisite as required when every alternative holds it. When every alternative holds a further anchor, the build SHALL record what remains of each as an alternative of one group. An anchor that some alternative holds while another holds nothing beyond the required ones SHALL NOT be recorded.

#### Scenario: Either of two quests starts the next

- **WHEN** Sivakayan Intel for Kilkay and Sivakayan Intel for Ripper each assign the same next quest
- **THEN** the next quest has the two as alternatives of one group, and neither as required

#### Scenario: Only one of several sources passes a quest

- **WHEN** an item is a quest reward and also drops from an enemy in an open area
- **THEN** the quest is no prerequisite of what needs the item

### Requirement: A prerequisite names what connects it

Each prerequisite SHALL name the relation and the node of every need of the anchor that leads to it.

#### Scenario: The connection is an item

- **WHEN** Wishlan's Hope Pt. 2 needs Wishlan's Hope through the Offering Stone
- **THEN** the prerequisite names the relation "required item" and the Offering Stone

### Requirement: Quests that lead only to one another form a series

A quest SHALL follow another quest when it requires that quest and is the only quest that requires it. A quest that several such quests lead to SHALL follow none. The build SHALL record each line of two or more quests as a series in order, and a quest SHALL be in at most one series.

#### Scenario: A part that also requires another quest

- **WHEN** The Mathers' Demise, Part 3 requires Part 2, which leads nowhere else, and She Sees You, which other quests require too
- **THEN** The Mathers' Demise and its two parts are one series of three

#### Scenario: A branch and a join

- **WHEN** a quest opens two quests, and a third quest requires both
- **THEN** no series runs through the branch or the join

### Requirement: A path that leads back adds no prerequisite

A path that returns to its own node SHALL add no prerequisite, and neither SHALL an alternative through an anchor that itself requires this one. The build SHALL fail and name the anchor when its alternatives exceed the graph's expansion limit.

#### Scenario: A quest rewards the item that it requires

- **WHEN** a quest requires an item that drops from an enemy and that the quest itself also rewards
- **THEN** the quest is not its own prerequisite, and the drop is the way that counts
