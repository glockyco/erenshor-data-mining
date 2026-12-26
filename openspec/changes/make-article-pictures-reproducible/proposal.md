# Proposal

## Why

The wiki's guide and class pages show 60 pictures of people, fights, windows and buttons that nobody can retake. They came from shell scripts in an ignored folder, C# passed as text, crops typed into one session and a save that had already played. Nothing records which character, light, camera or crop made a picture, or which game build it shows.

Readers notice. The *Player Guide* tells a new player what is in their inventory beside a picture of a level 7 character with 246 gold. After a game update, nothing says which pictures are outdated.

Capture sessions also run in the maintainer's own game: on real saves and settings, with other mods loaded and Steam Cloud active. A copied and restored save folder is the only protection.

Zone pictures and character renders already work better. They have recipes, a capture mod with typed requests, a result log, a review and a guarded publication. This change extends that system to article pictures.

## What changes

- **A separate game for captures.** `erenshor capture setup` creates the CrossOver bottle `Erenshor Capture` with a clone of the installed game, only the capture mod, no Steam and no links to personal folders. It can be deleted and rebuilt at any time. All captures move there, including map tiles, zones and renders.
- **One recipe for each picture.** `wiki/pictures/<article>.toml` is the source of a picture. It names the wiki file, the character, the place, the actions, the light, the camera, the visible windows, the crop, the marks and what must be true when the picture is taken.
- **Typed steps in the capture mod.** MapTileCapture gets a request that creates a character, performs a recipe's steps and takes the picture. The steps are a fixed list, such as greet, say, give, equip, open a window, cast, and place an enemy.
- **A record of every published picture.** `wiki/pictures/captures.json` binds each file to its recipe, game build, picture hash and approval.
- **Four commands** under `erenshor images articles`: `status`, `capture`, `review` and `approve`. The existing `images publish` uploads them.
- **A skill, `wiki-pictures`,** that tells an agent how to add, retake and review a picture.
- The *Player Guide* gets pictures of a real new character first. The class, *Combat* and *Simulated Players* pictures follow, and the shell scripts are deleted.

## Out of scope

- Windows of other programs. The six r2modman and two Lunaris pictures are listed by name with short instructions for retaking them by hand.
- The composition of zone pictures and renders. They keep their recipes and only change the bottle.
- Pictures that other editors uploaded.

## Decisions

1. **Reproducible means the same composition, not the same file.** Two runs from an empty save folder gave the same camera, light, shadows, person and windows. 2.9% of the pixels differed: leaves, water, dust, and the character's hair and skin color, which the game rolls at random. Recipes set the appearance. The review judges the rest.
2. **A separate bottle instead of backup and restore.** A crash can't damage real saves, no mod has to be hidden, Steam Cloud can't pick up a test save, and the maintainer's game stays usable. The game reaches its menu without Steam in 9 seconds. The clone shares unchanged files with the installed game, so the clone needs almost no space of its own and the bottle's Windows files about 300 MB. The mod refuses to stage a picture anywhere else.
3. **The game creates the character.** The mod uses the game's own character creation instead of a stored save, because a stored save ages with each update. Pictures of later content start from the same new character and then set level, gear and spells in the recipe.
4. **A picture of a guide step reaches it as a player does.** The mod greets the guard and hands over the pass through the game's own functions, so a step that no longer works fails the capture. Fights may be staged, and their recipe says so.
5. **Steps are compiled C#, not text in a recipe.** A renamed game function then breaks the build after an update instead of a capture weeks later. A new kind of step needs a small code change and a test.
6. **Crops and marks follow the window.** The mod reports where a window or button is on screen, and the recipe names it. Typed pixel positions break when the window moves.
7. **A capture checks itself.** A recipe states facts such as level 1, 100 gold or an open trade window. If one is false, nothing is saved for review.
8. **Every picture on an article needs a source.** A test fails when an article source shows a file that has neither a recipe nor an entry in the list of other sources.
9. **Publication keeps its guards.** Only approved pictures upload, a file that someone else changed is left alone, and `images publish --revert` restores the previous version.

## Ownership and failure

Recipes, the list of other sources and `captures.json` live in Git. `images articles approve` is the only writer of `captures.json`. Full-size pictures stay outside Git with the other captures, because a recipe can make them again. A failed step stops that picture, names the step and leaves the others. A failed setup deletes the unfinished bottle.

## After a game update

`status` lists every picture whose recipe, build or live file no longer matches its record. `capture` retakes those, and `review` puts each new picture beside the live one. Only pictures that look different need approval. The others get the new build in their record.

## Open questions

- The window's pixel size depended on the display (3600 x 2338 for a requested 1600 x 900). Task 1.2 settles whether a fixed size works in the bottle on every display. If not, the mod scales the interface and picture to one size.
- Whether every step of *Reach the mainland* can be reached from a new character through the game's own functions. Task 2.3 tries each. A step that can't is staged, and its recipe says so.
