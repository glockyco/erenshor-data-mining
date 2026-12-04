# Tasks

## 1. Viewpoints

- [ ] 1.1 Write the zone viewpoint manifest from zone lines, teleports, encounter placements, item places and scripted activators, with the fact behind each viewpoint and the collapse of exits that share a landing position. Verify with unit tests for the entrance rule, a boss, a quest object and a zone without an entrance, and with the manifest of Bellwain Isle.
- [ ] 1.2 Add `erenshor images zones manifest`, and report zones without an entrance.

## 2. Capture

- [ ] 2.1 Add the `capture_view` request to `MapTileCapture`: scene load, walking path from the entrance, eye height, midday light, default camera effects, hidden player and interface, restore afterwards. Verify with a mod test of the camera placement and with one capture in the running game.
- [ ] 2.2 Add `erenshor images zones capture`, `review` and `approve` on the portrait pipeline, with the contact sheet naming each viewpoint's fact and the rejection record. Verify with unit tests of the review sheet and the rejection record.
- [ ] 2.3 Capture every zone in the running game, open the contact sheet for review, and approve the chosen pictures.

## 3. Wiki

- [ ] 3.1 Add `place` to `Template:Quest step` and `Module:Erenshor/QuestData`, with testcases for an approved and a missing place picture, and document it in the Game Data guide and the `quest-articles` skill.
- [ ] 3.2 Publish the approved pictures through `images publish` after a dry run and an approved digest, and verify the uploads on the live wiki.
- [ ] 3.3 Add the place picture to the Island Tomb step of The Island Tomb and publish the page.
- [ ] 3.4 Write the comparison sheet of each zone page's current image beside its new overview and ask for the decision on each zone page.
