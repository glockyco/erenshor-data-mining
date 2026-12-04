# Design

## Context

Character and item pictures come from `erenshor images`: a manifest names each subject, the `MapTileCapture` mod answers a `capture_portrait` request in the running game, a review sheet shows each capture beside the wiki's current picture, and only approved captures enter the picture catalog that `images publish` uploads. The `wiki-images` requirement "People keep their chosen zone images" keeps the bot away from zone page images.

The clean database already places what a zone picture needs: `zone_lines` with their positions and landing positions, encounter placements with `encounter_tier = 'boss'`, `item_places` for the objects that quests use, and the scene objects of scripted activators. A quest step shows a picture through `subject`, which names a character or an item.

## Goals / Non-Goals

**Goals:**

- Every zone gets an overview and pictures of its important places, chosen by rules over game data, so a later game update captures the same set again.
- A person reviews every capture before upload, as for characters.
- Quest steps can show a place picture.

**Non-Goals:**

- Changing the image of a zone page. That decision waits for the comparison sheet.
- Map tiles, which the map capture already owns.
- Pictures of places that no rule selects. Editors can still upload their own.

## Decisions

### Viewpoints come from four rules

The manifest lists for each zone:

1. The overview, from the main entrance: the landing position that the most usable zone lines into the zone share. A zone that no usable line enters uses the arrival point of a teleport into it, and the manifest reports a zone without either.
2. One picture for each boss placement, at the spawn point.
3. One picture for each item place and scripted activator object that a quest needs.
4. One picture for each usable zone exit, at the zone line.

Each viewpoint keeps the fact that chose it, so the review sheet can name it. A hand-picked list per zone was rejected, because it does not survive game updates and does not scale to every zone.

### The camera arrives the way the player does

For a place, the camera stands on the navigation mesh path from the main entrance to the place, a fixed distance before it, at the player's eye height, and looks at it. For the overview it stands at the landing position and looks toward the middle of the zone's placements. The mod computes the path in the running game, because the navigation mesh only exists there. The fixed distance and eye height are parameters of the request, so a reviewer can ask for one viewpoint again with a wider frame.

### Captures reuse the portrait pipeline

A `capture_view` request beside `capture_portrait` loads the scene, sets the midday light and the default camera effects, hides the player and the interface, and returns one 1280 by 720 picture. Scene grouping, state restore, review sheets, approvals and the picture catalog stay as they are.

### Titles belong to the bot

A picture's title names the zone and the place: `<Zone> overview.png`, `<Zone> <Boss>.png`, `<Zone> <Object>.png`, `<Zone> exit to <Zone>.png`. Two places with the same name in one zone get the coordinates of the place in the title. These titles do not collide with editors' zone images, so the bot never replaces an editor's file.

### Steps name a place

`{{Quest step|place=<viewpoint key>}}` shows the place picture where `subject` would show a character or item. A step without an approved picture shows no picture, as it does today.

### Editors' zone images wait for a comparison

After the first upload, a comparison sheet shows each zone page's current image beside the new overview. The decision about each zone page's image follows that sheet and is outside this change.

## Risks / Trade-offs

- [A rule picks a viewpoint that shows a wall or the sky] -> The review rejects it, and the reviewer can retake it with other camera parameters. The rejection is recorded, so the next run keeps it out.
- [Many zone exits make large manifests] -> Exits of one zone that share a landing position collapse into one picture.
- [The navigation mesh has no path to a place] -> The camera falls back to the straight line from the place to the entrance, and the review sheet marks the fallback.
