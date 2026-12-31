# Design

## Decisions

- Read `quest_routes`, `quest_route_conditions` and `progression_prerequisites` through the repository functions that the wiki uses.
- Fill the guide's existing prerequisite field. The tracker already prints "Requires X".
- Decide quest-giver markers from the conditions of the start routes, never from the prerequisites. `WorldMarkerSystem.cs` hides a giver while any prerequisite without an item is open, so adding prerequisites without changing this would hide givers who do offer the quest.
- Add one condition, `item_not_held`, for a start that closes while the player carries an item. It is the clean database's `item_not_owned`, because `NPCDialog.GetDialog` checks the bags and the worn equipment, not the bank. While every start is closed, the guide leads to the next step, because a turn-in works without accepting the quest.
- A giver keeps a second line only when it works while the first is closed, as "sadness" does in A Dying Wish, Part 3.
- `progression_prerequisites` names locked areas as well as quests. The guide shows quests only, so an area stands for the quests that open it, read from the area's own rows.
- Alternative 0 is what every way needs. Each other number is a set of prerequisites, and one set is enough. The guide keeps the number, and the mod joins the sets with "or".
- A quest cannot be completed when its progression node has no tier, which is how the wiki decides its notice.
- The conditions of a scripted completion become steps, such as collecting the Rainbow Flint before the torches of Bellwain Island.
- An inventory change marks navigation as changed, and the next tick resolves it once. Today each item gain resolves it immediately, and twice while the bag is open.
- Build new labels when a display cache rebuilds, never in a draw call.
