# Tasks

## 1. An isolated game

- [x] 1.1 Add `erenshor capture setup` and `capture teardown`. Setup creates the bottle, removes its links to personal folders, clones the installed game and installs BepInEx, HotRepl and MapTileCapture. Unit tests cover the plan, an interrupted setup and a build that no longer matches the installed game. A real run ends with `eval ping` answering from the bottle.
- [ ] 1.2 Make the game complete its graphics setup without Steam, and fix the picture size. Two captures on the built-in and on an external display have the same size.
- [x] 1.3 Start and stop the capture game with `capture launch` and `capture stop`, wait until its port is free and refuse a second game. A test covers the refusal. Checksums of the real save folder match before and after a session.
- [ ] 1.4 Move tile, zone and render captures to the bottle, and remove the backup steps from the `runtime-eval` and `tile-capture` skills. One zone picture and one render match their published versions.

## 2. The Player Guide with a new character

- [x] 2.1 Add the recipe format with its loader and validation, and the test that every picture in an article source has a recipe or a listed source. The test names the pictures that still lack one, and that list may only shrink.
- [x] 2.2 Add character creation, appearance, light, weather, camera, visible windows, reported window positions, checks and the steps greet, say, give and open window to MapTileCapture. Its tests cover validation and cleanup. A recipe with a false check saves no picture.
- [x] 2.3 Write the nine recipes of the *Player Guide* and capture them twice from an empty save folder. A side-by-side sheet shows the same composition, and the inventory shows the starting items.
- [x] 2.4 Add `status`, `capture`, `review`, `approve` and `captures.json`, and add article pictures to the catalog of `images publish`. A dry run lists the nine guide pictures and the buttons, and nothing else.
- [x] 2.5 After approval, publish the nine pictures and check the live page on desktop and phone.

## 3. The other pictures

- [x] 3.1 Add the steps equip, set level and spells, cast at a chosen moment, animate, summon and place an enemy. Write recipes for the 21 class pictures, including the Druid's wolf without the white specks.
- [x] 3.2 Add party steps and write recipes for the ten *Combat* and *Simulated Players* pictures.
- [x] 3.3 Take the twelve button pictures of *Controls* from the textures of the game, which are sharper than screenshots.
- [x] 3.4 List the eight pictures of other programs with instructions. The list of pictures without a source is empty, and the test forbids new ones.
- [ ] 3.5 Publish the changed pictures after approval.

## 4. Handover

- [ ] 4.1 Write the skill `wiki-pictures`, link it from `wiki-templates` and `refreshing-game-data`, and delete the old capture scripts.
- [ ] 4.2 Give a fresh agent session only the repository and two requests: retake one guide picture, and add one new picture. It finishes both without asking how. Fix the skill or the commands where it hesitates.
