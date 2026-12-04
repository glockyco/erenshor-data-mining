## ADDED Requirements

### Requirement: Every zone has viewpoints from game data

The image workflow SHALL list for every zone an overview from its main entrance and one viewpoint for each boss placement, each object that a quest needs, and each usable zone exit, chosen by rules over the clean database. Each viewpoint SHALL name the fact that chose it. The workflow SHALL report a zone that has no entrance.

#### Scenario: The main entrance of a zone

- **WHEN** three usable zone lines land in a zone at one position and one line lands elsewhere
- **THEN** the zone's overview stands at the shared landing position

#### Scenario: A quest object

- **WHEN** a quest needs an item that lies at a place in a zone
- **THEN** the manifest lists a viewpoint of that place and names the quest fact that chose it

### Requirement: Zone captures show the place as a player arrives

The capture SHALL stand on the walking path from the main entrance to the place, at the player's eye height, and look at the place, in the midday light and default camera effects of character captures, without the player character or the interface. When no walking path reaches the place, the capture SHALL use the straight line from the place toward the entrance and the review SHALL mark it.

#### Scenario: A boss room

- **WHEN** the workflow captures the room of a boss deep in a dungeon
- **THEN** the picture shows the room from its approach, at eye height, without the player or the interface

### Requirement: Zone captures are reviewed before upload

A contact sheet SHALL show every zone capture with its zone, its title and the fact that chose it. Only captures a person approves SHALL enter the picture catalog. A rejected viewpoint SHALL stay out of later runs until a person approves a new capture of it.

#### Scenario: A viewpoint shows a wall

- **WHEN** the reviewer rejects the picture of a zone exit that shows only a wall
- **THEN** the picture does not upload, and the next capture run does not offer it again unless retaken with other camera parameters

### Requirement: A quest step can show a place picture

A quest step SHALL show the approved picture of a zone viewpoint that it names. A step that names a viewpoint without an approved picture SHALL show no picture.

#### Scenario: The Island Tomb step

- **WHEN** the step that sends you into the Island Tomb names the tomb entrance viewpoint
- **THEN** the step shows the approved picture of the entrance

## MODIFIED Requirements

### Requirement: People keep their chosen zone images

The workflow SHALL NOT change a zone page's image field or upload under the title of an editor's zone image. Zone captures SHALL upload under their own titles. After an upload, the workflow SHALL show a comparison sheet of each zone page's current image beside the new overview, for a person to decide each zone page's image.

#### Scenario: The game has a map sprite with a different name

- **WHEN** a page names `Underspine Hollow.png` and the game has `UnderspineMap.png`
- **THEN** the bot does not upload the map sprite as the page's image or change the page's image field

#### Scenario: A zone has an editor's image and a new overview

- **WHEN** a zone page shows an editor's screenshot and the zone's new overview was approved
- **THEN** the upload leaves the page and the editor's file unchanged, and the comparison sheet shows both pictures side by side
