---
name: wiki-pictures
description: Add, retake, review or publish the pictures of guide, class and help pages on the Erenshor wiki. Use when an article needs a new picture, a picture is outdated after a game update, or a page source fails the picture source test.
---

# Pictures on guide and class pages

A recipe in `wiki/pictures/<article>.toml` makes every picture of an article. It creates a new character in a separate copy of the game, performs steps as a player would, and takes the pictures. Change the recipe to change a picture. Never edit or crop a picture by hand.

The other zone pictures follow `src/mods/MapTileCapture/Landscapes.md`, and character and item renders follow the `images` commands in `wiki-templates`.

## Retake pictures

1. After a game update or a change to the capture mod, run `uv run erenshor capture setup`.
2. Run `uv run erenshor images articles status`. It lists each picture and what it needs. `captured` means that a new capture waits for your review.
3. Run `uv run erenshor images articles capture <recipe>`. It starts the game, runs the recipe and closes the game. A recipe takes 1 to 3 minutes and up to 7 GB of memory. The game needs a visible window, so nobody can play Erenshor with mods meanwhile. Before each start, check that no other game is open and that `memory_pressure -Q` reports at least 50 % free. Stop the game with `uv run erenshor capture stop` when less than 25 % is free. The copy has its own saves and never touches the ones of the installed game.
4. Run `uv run erenshor images articles review` and look at every sheet. Check that the picture shows what the page's text says at that place, that windows are readable at 500 pixels width, and that nothing covers the subject. Look at a creature at full size: its head, feet and wings must be clear of the ground and the frame. A walk animation can push the head into the ground, so take a large creature in its standing animation.
5. Ask for approval with `skill://question-cards`. Put the old and the new picture side by side.
6. Run `uv run erenshor images articles approve --all`, commit `wiki/pictures/captures.json`, then run `uv run erenshor --dry-run images publish`. A full run also uploads other new pictures and deletes the orphans that the plan names. If the plan has more than the approved pictures, name each approved one with `--title "File:<name>"`. Publish with the same command without `--dry-run`.
7. Open the live page on desktop and phone width. The wiki can serve the old thumbnail for some minutes.

## Add a picture

1. Add the picture to the page source in `wiki-dev/theme/pages/`. If the page has no recipe yet, add its name to `ARTICLES` in `tests/unit/application/services/test_article_picture_records.py` and create `wiki/pictures/<article>.toml`. The test `test_every_picture_of_an_article_has_one_source` now names it as missing.
2. Add a `picture` step to the article's recipe, after the steps that lead to it. Copy the closest existing step.
3. State in `expect` what must be true for the text to be right, such as the level, the gold, an item or the target. The capture fails when it is not.
4. Capture, look at the result, and adjust the distance, bearing and camera until it is clear.

If a picture can't come from the game, list the file in `wiki/pictures/other-sources.toml` with its source.

## What a picture shows

- Show only the person or window that the text names. `alone = true` hides everyone without a name plate in `names`.
- Match the reader's situation. A page for new players shows a new character. Class pages show gear of the last levels.
- Show the player from behind or the side, never in first person.
- Use the same light on a page: hour 11 and sun angle 25.
- Mark the one button that the text tells the reader to press with `marks`.
- Raise `interface_scale` until the window fills about half of the picture.

## Recipe reference

`[character]` has `name`, `class`, `start`, `hair`, `hair_color` and `skin_color`. Colors are positions in the game's lists. Name a `hair` such as `Chr_Hair_29`, because the game otherwise rolls one at random. Every recipe starts with a new level 1 character with 100 gold and the starting items of its class.

| Step | Keys | What it does |
|---|---|---|
| `light` | `hour`, `sun_angle` | Stops the clock and clears the weather. Repeat it after `travel`. |
| `travel` | `scene`, `at`, `sun` | Loads a zone. |
| `stand` | `who` or `at`, `distance`, `bearing`, `turn` | Stands facing a person or place. The bearing goes around the person from where they look, or around a place from north. |
| `greet`, `say`, `give`, `accept`, `use` | `who`, `text`, `item` | Talks, types in the chat, opens the trade window with an item, clicks Give Items, right-clicks an item. |
| `open`, `click`, `select`, `close` | `window`, `text`, `item` | Opens the window `inventory`, `spells`, `group builder`, `roles` or `bank`, clicks a button by its label, selects a spell in the spellbook, closes all windows. |
| `details` | `item` | Shows a worn aura and its effect in the window `item`, as holding the right mouse button does. |
| `finish` | `quest` | Completes a quest that the pictures don't show, for people who appear after it. |
| `portals` | `items` | Puts runes, of the planes or of a zone, on the planning table of the Reliquary Hall, so that their portals open. Use it after `finish` with `Claiming the Reliquary` and `travel` to `Reliquary`. |
| `level`, `wear` | `level`, `items` | Raises the level, puts on exactly these items. |
| `carry` | `items`, `count` | Puts items and an amount of gold into the bags. |
| `smith` | `items` | Opens the smithing window at a forge within reach and fills in a mold, a fuel and the materials from the bags, in this order. |
| `price` | `item`, `count` | Clicks an item in the bags while the auction house shows the player's listings, and types a price. `greet` an auction broker first and `click` **Your Listings**. `accept` then lists the item. |
| `search` | `text` | Searches the open auction house for a word. |
| `enemies` | `who`, `count`, `distance`, `turned_away` | Stands enemies of the zone in front of the player and hides other creatures. Everyone stands ready to fight, and relaxed again with `count = 0`. |
| `summon`, `invite`, `inspect` | `spell`, `who`, `forward`, `side` | Calls a companion, adds a SimPlayer of a class to the party, opens a SimPlayer's equipment. Other steps address them as `party:<class>`. |
| `fight` | | Lets the party and the target fight each other. |
| `treasure`, `dig`, `guardians` | `at`, `items`, `distance` | Reveals the treasure spot at a place of the zone, digs up the chest within 5 meters, strikes the chest and stands its guardians at a distance behind it. `items` names the guardians, which the game otherwise picks at random. The window `treasure` shows the coordinates beside the compass. |
| `fish` | `at`, `bearing` | Finds the shore nearest to a place at the height of the water, up to 150 meters away, with the shore in this direction from the water. Stands there, faces the water and casts the pole in the hand. The picture has about seven seconds until the bobber is pulled in. |
| `song` | `items` | Opens a Bard song with room for the notes and chords and adds them: Simple Song for up to two, Tavern Song for three, Medley for four and Elrehon's Cacophony for five. |
| `assign` | `items` | Gives quests without a talk. |
| `spawn`, `kill` | `who` | Lets the nearest spawn point create this creature instead of a random one of its list, kills the nearest creature and removes its body. Use `hold` after `spawn`, or the creature walks away. |
| `screen`, `guide` | `size`; `track`, `follow`, `number`, `path`, `page` | For pictures of mods, see `mod-pipeline`. |
| `hold`, `wait` | `who`, `seconds` | Keeps a person still, waits. |
| `picture` | see below | Takes a picture. |

A `picture` has `file` and `expect`, and can have:

- `camera` with `forward`, `side` and `up` in meters from the player, `look_forward` and `look_up` for the point it looks at, and `fov`. Without it, the game's own camera behind the player is used.
- `windows` to show, each with an optional place `at` as fractions of the screen, and `interface_scale`.
- `names`, the people whose name plates show, `ring` for the ring of the target, and `alone`.
- `pose` with an `animation` and the moment `at` in seconds, or `cast` with a `spell`, `at` and `on_self`. To find the moment, capture the same picture under several file names. Add those steps to the recipe itself and remove them before the final capture.
- `crop` with `around`, `margin` and `part`, and `marks`. Both `around` and `marks` take `window:<name>`, `button:<label>`, `person:<name>`, `party:<class>`, `player`, `weapons` or `target`. `part` keeps a section of what `around` surrounds, as its left, top, right and bottom edge in fractions.
- `brighten` below 1 for a place that is nearly black in the game, such as 0.5 for The Blight.
- `size` in pixels. The default is 1040 x 585. Class portraits use 600 x 800.

In `expect`, a list or a text list must be contained, other values must be equal, and a key with `no_` in front must be absent. The facts are `scene`, `class`, `level`, `gold`, `items`, `worn`, `quests`, `finished`, `target`, `conversation` and `version`.

A new kind of step belongs in `StageMessages.cs` for its checks, in the switch of `StageController.cs`, and in `_STEP_KEYS` of `article_pictures.py`. Call the game function that the player's click or key reaches.

A recipe with `[textures]` instead of steps copies pictures that the game holds as files, such as the round buttons. It names the texture of the export for each wiki file and needs no game.

A recipe with `[[view]]` entries takes pictures of places, such as `zone-guides.toml`. Each view has `file` (a .jpg), `scene`, `landing` (where the player stands), `origin`, `target` and `fov`, and can have `sun`, `height`, `approach`, `hour`, `fill_light`, `brighten` and `crop` (left, top, right and bottom edge of the 3840 x 2160 screenshot). Find a camera as `src/mods/MapTileCapture/Landscapes.md` describes. The capture starts the game again after every 15 zones and needs up to 10 GB. After an interruption, the same command takes only the zones that are missing.

## When a capture fails

The message names the recipe, the step and the reason. The pictures so far are in `variants/main/images/article-captures/staging/<recipe>.new/`, with the uncropped screenshots in `raw/`. The game's log is `BepInEx/LogOutput.log` in the capture copy. To look around in the copy, start it with `uv run erenshor capture launch` and use `runtime-eval`.
