# Proposal

## Why

Zone pages show screenshots that editors took in different light, at different sizes and from different places, and many zones have none. Quest steps also need a picture of the place they send you to, such as the entrance of the Island Tomb, and the wiki has no picture of most such places. Character and item pictures already come from captures in the running game that a person reviews before upload. Zones need the same workflow.

## What Changes

- The image workflow lists viewpoints for every zone from the game data: an overview from the zone's main entrance, and the places that matter in it, which are the rooms of its bosses, the objects that quests use, and its zone exits.
- The capture mod takes a picture of each viewpoint in the running game, in the same midday light and camera effects as character captures, without the player character or the interface.
- A contact sheet shows every capture with the fact that chose it. A person approves each picture before anything uploads.
- Approved pictures upload under bot-owned titles. Zone pages keep their current images. A comparison of each editor's image with the new overview comes before any decision to change a zone page.
- A quest step can show a place picture, so the Island Tomb step can show the tomb's entrance.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `wiki-images`: zone viewpoints from game data, their capture and review, their titles, and a comparison with the zone images that editors chose.

## Impact

- Clean build: a zone viewpoint manifest from zone lines, encounter placements, item places and scripted activators.
- `src/mods/MapTileCapture`: a view capture request beside `capture_portrait`.
- `erenshor images`: zone manifest, capture, review, approve and publish, reusing the character workflow and the picture catalog.
- `Module:Erenshor/QuestData` and `Template:Quest step`: a place picture on a step.
- One capture run of every zone in the running game, one review, and one upload.
