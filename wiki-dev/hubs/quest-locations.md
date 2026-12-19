# How to verify a quest location

Ask what a player can do in the scene. The Journal can show one quest in several places. A search across the wiki's Journal returns one result per quest, using the best matching stop. All quests shows the card in its home section. Without scripting each extra stop is a normal link with a local hint.

## Evidence

1. Read the acquisition and completion rows in `Module:Erenshor/Data/Quests`. Use the source copy's zones or a direct zone target. A character name alone can refer to several copies. Treat alternatives as possible routes. A finish does not imply a mandatory visit.
2. Follow an explicit quest chain to the assigning resource. Accept a matching parent completion or an unscoped completion when the matched parent has only one resource. Leave unmatched resources unresolved. Prerequisites and rewards alone cannot establish a start.
3. Check named walkthrough steps against character placements, scene transitions, dialogue and item sources. Add verified tasks to the objectives argument of `Template:Quest areas`. Use one plain-text action per game key and scene. For example, Clearing the Bonepits starts and ends with William in Willowwatch Ridge. The Ritual Stone comes from the apparition in The Bonepits. Record the stone objective there.
4. Keep incidental drops, travel landmarks, common vendors and destinations unlocked by rewards out of the index. The Hidden Hills rune from Willow Soil does not put that quest in Hidden Hills. The Lost Soul specifically requires seven pages. Each named page source is useful, including both alternatives for page one.
5. Check every scene of a shared article separately. The Warded Shadow and the linked spiders belong to Shivering Tomb (2). The portal scenes also have distinct destinations. Preserve any legacy section anchors.

## Checks after an export

- Compare game keys, titles, route sources and variants with the previous export. This preview has 201 records across 199 titles. Three records share The Mystery of Bellwain Island. Six portal unlocks use rune hints. Keep the separate game records even where an article covers several.
- Check every objective key against Quests and Zones. The first valid home and objective win. Unknown or duplicate references produce a maintenance notice on Quests. Unassigned records use the inferred area or Other quests. A missing quest link is reported and the affected record cannot render. Fix the source before applying a preview. Run `python wiki-dev/check_quest_areas.py` to exercise bad references in the Journal, Explorer and zone article output. Review the notes against the current walkthrough whenever an NPC, item or location changes. The notes are editorial and can become stale.
- Inspect unassigned records before moving them. Sivakayan Intel for Kilkay (3) has no verified recipient. Ealdred’s Journal goes to Secure Port Azure instead. Keep the unassigned quest discoverable globally.
- Run `python wiki-dev/check_hubs.py`. Check the quest counts, search by local directions, a follow-up that starts in a different scene, the return to All quests, static references and links to grouped scenes. Confirm each card returns to its original position after clearing search. Inspect parser limits and the latest public article revisions before rollout.
