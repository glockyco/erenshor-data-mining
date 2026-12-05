# Spec Delta

## ADDED Requirements

### Requirement: The items a quest needs on every way

The graph SHALL name, for each quest, the items that every way of doing it needs, walking the quest's needs down to its nearest quests and locked zones. Each item SHALL keep the relation and the node of each use, such as the spell that the item casts or the quest that takes it as a hand-in. An item that only some ways need SHALL be left out.

#### Scenario: A ring that frees a boss

- **WHEN** a quest requires an item that only a boss drops, the boss is protected until it rains, and only a ring's spell makes it rain
- **THEN** the quest needs the required item, turned in, and the ring, which casts the spell

#### Scenario: A key to one of two routes

- **WHEN** a required item drops from a boss behind a locked door and a vendor also sells it
- **THEN** the key of the door is not an item that the quest needs
