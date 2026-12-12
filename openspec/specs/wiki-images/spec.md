# wiki-images Specification

## Purpose
Track missing images on generated pages, capture game models consistently, and upload reviewed files without replacing images that people own.

## Requirements

### Requirement: Character infoboxes identify missing images by kind

Character infoboxes SHALL add a hidden, kind-specific `Needs Image` category to a main-namespace page when neither the render nor the screenshot title has an uploaded image, including when a file description page or redirect exists at the title. They SHALL NOT add that category when either image exists. They SHALL distinguish chest, summon, and other character images.

#### Scenario: A missing chest appears on a boss page

- **WHEN** Frost holds a Braxonian Chest infobox whose render and screenshot do not exist
- **THEN** Frost is in `Category:Needs Chest Image`
- **AND** its chest infobox remains on the page

#### Scenario: A file description exists without image bytes

- **WHEN** a page or redirect exists at the render title but no image is uploaded there or at the screenshot title
- **THEN** the page remains in the right `Needs Image` category

### Requirement: Exported icons do not create image requests

Item, spell, skill, and stance icons come from the game's icon export, so their infoboxes SHALL NOT add a `Needs Image` category.

#### Scenario: An exported icon is not an image request

- **WHEN** an item, spell, skill, or stance page shows an icon from the game's icon export
- **THEN** its infobox adds no `Needs Image` category

### Requirement: Existing character images prevent image requests

Character infoboxes SHALL NOT add a `Needs Image` category when either the render or the screenshot image exists.

#### Scenario: A screenshot without a render

- **WHEN** the Aetherfiend has no render and an editor's screenshot exists at its screenshot title
- **THEN** its page is in no `Needs Image` category and shows the screenshot alone

### Requirement: Refresh clears resolved image requests

A later upload SHALL remove the page from the category when the page is refreshed.

#### Scenario: A missing file is uploaded

- **WHEN** a reviewed render is uploaded and the article is refreshed
- **THEN** the article leaves its `Needs Image` category

### Requirement: Every character model has a capture source

The image workflow SHALL list every character model of the clean database once, under the subject that its characters share, whether or not the wiki has a picture for it. It SHALL show the subject, the render title, the pages of its characters, including pages with the unused notice, its kind, and the game object to capture. Captures and approvals SHALL name a model by its subject.

#### Scenario: Characters share a model

- **WHEN** the Vithean Chests of several arena rounds share one model
- **THEN** the manifest captures the subject `Vithean Chest` once, for `Vithean Chest render.png`, from the chest of a generated page

#### Scenario: A character has no page

- **WHEN** a character's model is not shown on any page
- **THEN** the manifest still selects the character for capture, with no pages

#### Scenario: A page with the unused notice

- **WHEN** `Queen Evadne` carries the unused notice
- **THEN** the manifest names her model with that page and selects her prefab for capture

### Requirement: Unlocatable character models remain accounted for

A model whose characters no capture can locate SHALL be listed apart, so that every character belongs to one listed model.

#### Scenario: No capture can locate a model

- WHEN no capture can locate any character of a model
- THEN the workflow lists that model apart
- AND every character still belongs to one listed model

### Requirement: Game icons are not substitutes for character images

The image workflow SHALL use a game's item, spell, or skill icon as the matching item's, spell's, or skill's image. It SHALL NOT treat an icon of a summon spell as an image of the summoned creature. A character or chest without a suitable sprite SHALL be captured from the running game or reported for editor attention when a useful capture cannot be made.

#### Scenario: A summon spell has an icon but its creature does not

- **WHEN** a summon spell has an icon and summons a creature
- **THEN** the manifest captures the creature's model
- **AND** it does not use the spell icon as the creature's picture

### Requirement: Captures are repeatable and reviewable

The capture workflow SHALL read the manifest of character and item models. It SHALL record the game build and camera preset for each output.

#### Scenario: Kinds with different models share a page

- **WHEN** the Training Dummy page holds the plain, 400 AC, and 800 AC kinds, which share one model, and the 1000 AC kind, which has its own
- **THEN** the first three show `Training Dummy render.png`
- **AND** the manifest captures `Training Dummy (1000 AC) render.png` from the Expert Training Set's dummy

### Requirement: Captures reproduce the outdoor player camera

The workflow SHALL render each subject at 1024 × 1024 pixels as the player's camera shows it in an outdoor zone at midday: in the game's day sun and ambient light, through the camera's image effects at the game's default graphics options. It SHALL crop each render with a consistent margin and save one transparent PNG per subject.

#### Scenario: A capture shows the game's colours

- **WHEN** the Fernallan Sister Hailey is captured
- **THEN** her robe shows the saturated orange that the player's camera shows in Port Azure at noon, not the duller texture colour

### Requirement: Failed captures remain unpublished

The output SHALL show the right subject without UI, another character, a clipped model, or a blank image. An unsuccessful capture SHALL be reported, not uploaded.

#### Scenario: A capture fails

- **WHEN** the selected game entity has no visible model
- **THEN** the workflow reports its subject and entity and does not offer a blank file for upload
- **AND** the running game is restored to its prior state

### Requirement: Captures restore game state

The workflow SHALL restore game state after success, failure, or cancellation.

#### Scenario: A capture is cancelled

- **WHEN** a capture is cancelled after it changes lighting or hides other characters
- **THEN** the game restores its lighting, characters, camera, and UI

#### Scenario: An item capture leaves the player's equipment alone

- **WHEN** the workflow captures the Wolfhide Boots while the player wears other boots
- **THEN** the player wears the same equipment in the same colours after the capture

### Requirement: Rendered pictures stay readable on the wiki's theme

A rendered character or item picture SHALL keep its transparent background. The character and item infoboxes SHALL show it on a surface that keeps very dark and very bright subjects readable on the wiki's theme. The surface SHALL show only through transparent pixels, so an opaque screenshot looks unchanged.

#### Scenario: A black subject on the dark theme

- **WHEN** a character infobox shows the transparent render of an almost black subject, such as a constellation
- **THEN** its silhouette stands out from the surface behind it

#### Scenario: A dark item

- **WHEN** an item infobox shows the transparent render of an almost black weapon
- **THEN** its silhouette stands out from the surface behind it

#### Scenario: An editor screenshot in the same infobox

- **WHEN** a character or item infobox shows an opaque screenshot
- **THEN** the screenshot looks as it did before the surface existed

### Requirement: Bot uploads need human review

The bot SHALL upload a rendered picture only from a set approved after visual review. The review SHALL show each file's title, subject, build, camera preset, and image. An unapproved or failed render SHALL remain unpublished. Game icons, which the game itself ships as pictures, SHALL need no review of single pictures, and every icon that a run changes SHALL appear in its dry run's contact sheet.

#### Scenario: A review rejects one image

- **WHEN** a reviewed batch has one dark or wrong-model image
- **THEN** the bot uploads no copy of that rejected image

#### Scenario: A game update changes an icon

- **WHEN** a game update changes an item's icon texture
- **THEN** the dry run's contact sheet shows the item's live and new icon before anything is uploaded

### Requirement: A missing image upload does not replace an existing file

Before each write, publishing SHALL check the exact file title against the live wiki again, including a redirect target. A title that gained a file since the plan SHALL be skipped and reported with its uploader. The bot SHALL NOT overwrite an image whose latest version someone else uploaded, including an editor's replacement of a bot capture. Uploads SHALL use the title that the generated page names.

#### Scenario: An editor fills a missing title while the upload is prepared

- **WHEN** an editor uploads the file after the plan was made but before the bot uploads it
- **THEN** the bot leaves the editor's file intact and reports that it skipped the title

#### Scenario: A file name contains a colon

- **WHEN** the summon spell's creature has the image name `Summoned: Brute`
- **THEN** its page names `Summoned Brute render.png`, and the bot uploads the reviewed creature image under that title

### Requirement: People keep their chosen zone images

A missing image on a zone page SHALL remain the editors' work. The workflow SHALL NOT upload a different map sprite as its image or change the zone page's image field.

#### Scenario: The game has a map sprite with a different name

- **WHEN** a page names `Underspine Hollow.png` and the game has `UnderspineMap.png`
- **THEN** the bot does not upload the map sprite as the page's image or change the page's image field

### Requirement: Publishing plans against one listing of the live wiki

Publishing SHALL read the live wiki's files in one listing that gives each file's hash, latest uploader, and upload comment. It SHALL give every catalog title one verdict: create, update, unchanged, move, redirect, retire, describe, or conflict, and list the orphans. A dry run SHALL write nothing and SHALL show the count of each verdict, each move with its old title, and a contact sheet of every picture that would change, with the live and the new picture side by side.

#### Scenario: A game update changes two icons

- **WHEN** the catalog differs from the live wiki in two icon pictures and nothing else
- **THEN** the dry run plans two updates and counts every other title as unchanged
- **AND** its contact sheet shows the live and new picture of both icons

#### Scenario: A run is interrupted

- **WHEN** a publish run stops after half of its uploads
- **THEN** the next run plans only the uploads that did not happen

### Requirement: Unchanged pictures are not uploaded

Publishing SHALL NOT upload a picture whose pixels equal those of the live file at its title, even when the files' bytes differ.

#### Scenario: The live file has the same pixels in another encoding

- **WHEN** the live file at a title decodes to the same pixels as the catalog picture but its bytes differ
- **THEN** the plan counts the title as unchanged and uploads nothing

### Requirement: The bot updates only the files it owns

The bot SHALL update a file only when the bot account or the project's administrator account uploaded its latest version. A file whose latest version someone else uploaded SHALL be a conflict: the plan SHALL name the file and its uploader, and the bot SHALL NOT overwrite it. An upload SHALL be confirmed only when the wiki's warnings are among those expected for that verdict.

#### Scenario: An editor improved a bot icon

- **WHEN** an editor uploaded a new version of a bot icon and the game later changes that icon
- **THEN** the plan reports a conflict naming the file and the editor
- **AND** the editor's version stays the latest version

#### Scenario: An icon that the old pipeline uploaded under the project's administrator account

- **WHEN** the project's administrator account uploaded the latest version of an icon before the bot account existed
- **THEN** the plan updates or retires that file like one of the bot's

#### Scenario: An unexpected warning

- **WHEN** the wiki answers an update with a warning other than the one its verdict expects
- **THEN** the bot skips the upload and reports the warning

### Requirement: Every bot upload records its provenance

Every bot upload SHALL carry an upload comment with the game build, the picture's kind and source asset, and its pixel hash. A new file's description page SHALL say how the picture was made and carry the game's copyright notice. Later uploads SHALL NOT replace the description page's text. A description page without any text, at a file whose latest version the project uploaded, SHALL get the picture's description.

#### Scenario: An icon is updated after a game update

- **WHEN** the bot uploads a changed icon
- **THEN** the new file version's comment names the game build, the source texture, and the pixel hash
- **AND** the file's description page keeps its text

#### Scenario: An editor's first upload left the description page empty

- **WHEN** an editor's upload created `File:Ancient Braxonian Key icon.png` without text and the bot uploaded its later versions
- **THEN** the run writes the picture's description on the empty page
- **AND** it leaves the page alone when someone writes text there after the plan, or when someone else uploaded the file's latest version

### Requirement: One file holds each picture

Each distinct picture SHALL have one file. Every other entity title that uses the picture SHALL be a file redirect that names that file directly, because MediaWiki shows a file through one redirect only, so that every title a page names keeps resolving. When the title that holds a file leaves the catalog, the bot SHALL move the file to a title that still uses its picture.

#### Scenario: Two items share a picture

- **WHEN** a new item uses the same picture as an existing item
- **THEN** the bot creates the new item's title as a redirect to the existing file and uploads nothing

#### Scenario: A shared picture changes

- **WHEN** a game update changes a picture that 35 items use
- **THEN** the bot uploads one new file version, and all 35 titles show it

### Requirement: An entity that takes another picture keeps its file

When the entity whose title holds a shared file takes another picture, that file SHALL take the new picture as a new version, so its history stays the entity's. The old picture SHALL get a file of its own at one of its other titles, uploaded in place of that title's redirect before the shared file changes. The shared file SHALL keep its picture while such a title has no file of its own.

#### Scenario: An item takes a new icon that another item shared

- **WHEN** a game update gives Corruptor a new icon, and Singularity, Vessel of Creation still uses the icon that both showed through a redirect to Corruptor's file
- **THEN** the bot uploads the old icon at Singularity's title in place of its redirect and then the new icon as a new version of Corruptor's file

#### Scenario: The other item's upload fails

- **WHEN** MediaWiki refuses the upload of the old icon at Singularity's title
- **THEN** Corruptor's file keeps the old icon, so Singularity's title still shows it

### Requirement: Copies of a picture are deleted

When a title that the catalog makes a redirect holds a file whose latest version the project uploaded, publishing SHALL delete that file with the project's administrator account and create the redirect at the freed title at once. Every other File redirect that names the deleted copy SHALL then name the picture's file. Publishing SHALL NOT delete a file whose latest version someone else uploaded.

#### Scenario: An identical copy from the old pipeline

- **WHEN** `File:Spell Scroll Annihilate icon.png` holds a bot copy of a picture whose file has another title
- **THEN** the run deletes the copy and makes the title a redirect to the picture's file

#### Scenario: A title with a colon during a deletion

- **WHEN** the old title `File:Spell Scroll: Annihilate.png` redirects to a bot copy that the run deletes
- **THEN** the run points the old title at the picture's file before it deletes the copy, so the old title shows a picture throughout

#### Scenario: A redirect that no page names

- **WHEN** `File:RoyalCarapace.png` redirects to a copy that the run deletes, and no catalog title is `File:RoyalCarapace.png`
- **THEN** the run points it at the picture's file

#### Scenario: A redirect through another redirect

- **WHEN** a title redirects to a redirect of the picture's file
- **THEN** the plan points the title at the file itself

#### Scenario: A copy that hides its redirect

- **WHEN** a title holds a bot copy and its description page redirects to the picture's file
- **THEN** the run deletes the copy, so pages that name the title show the picture

#### Scenario: A picture's file whose description page is a redirect

- **WHEN** the title of a picture's file holds the picture but its description page redirects to an old copy
- **THEN** the run writes the picture's description in place of the redirect

### Requirement: The bot's files that nothing produces are deleted

Publishing SHALL delete every file whose latest version the bot account uploaded, that no catalog title produces, that no move takes to a catalog title, and that no page shows, together with the File redirects that name it, and the dry run SHALL list each one before. It SHALL NOT delete a file that a page shows when the run reaches it, and it SHALL NOT delete a file of another account as an orphan.

#### Scenario: An icon under an old spelling

- **WHEN** `File:Spell_Scroll-_Aetherstorm.png` is a bot file, the picture it holds has its file at `File:Spell Scroll Aetherstorm icon.png`, and no page uses the old file
- **THEN** the run deletes the old file

#### Scenario: The administrator account's own upload that no page shows

- **WHEN** the project's administrator account uploaded `File:Raids.png` by hand and no page shows it
- **THEN** the plan lists it as unused and the run leaves it alone

### Requirement: The wiki draws the frames of game icons

Icon files SHALL be the game's pictures without frames. Every template and module that shows an item, spell, skill, or stance icon SHALL draw its frame at every size it uses.

#### Scenario: A framed icon is displayed

- WHEN a template or module shows an item, spell, skill, or stance icon
- THEN it draws the frame rather than using a framed icon file

#### Scenario: An infobox picture

- **WHEN** an Ability infobox shows its spell's picture at full size
- **THEN** the picture shows without a frame


### Requirement: Item icon frames use the slot gradient

An item icon SHALL sit in a slot whose ring is a vertical gradient from light grey through blue to grey-teal, as the wiki's earlier icon files showed.

#### Scenario: An item tooltip

- **WHEN** an item's tooltip header shows its icon at 80 px
- **THEN** the icon sits in a slot whose ring runs from light grey at the top through blue to grey-teal at the bottom

### Requirement: Spell skill and stance frames use scaled black borders

A spell, skill, or stance icon SHALL sit in a solid black border, 8 px of 150 and at least 1 px wide, as the wiki's earlier icon files showed.

#### Scenario: The spell details of a tooltip

- **WHEN** a spell tooltip or an item's spell details show the spell's icon at 48 px
- **THEN** the icon sits in a 3 px black border

#### Scenario: A spell link in running text

- **WHEN** a page links a spell with its icon at 24 px
- **THEN** the spell's art sits in a 1 px black border

### Requirement: Icons retain proportions within their frame

An icon SHALL fit within its frame's inner square, keep its proportions, and never extend past it.

#### Scenario: A texture wider than tall

- **WHEN** an item's texture is 501 × 486 pixels
- **THEN** the wiki shows it within the slot's square at its own proportions

### Requirement: Character infoboxes show the render and the screenshot

A character infobox SHALL take the title of the character's render in `render` and of its screenshot in `screenshot`, and generation SHALL fill both: the render title from the catalog and the screenshot title as `<subject> screenshot.png`. The infobox SHALL show the render first. When both files exist, it SHALL show them as two tabs labelled Render and Screenshot. When only one exists, it SHALL show that one alone. An editor's `imagecaption` SHALL show beneath the pictures in every case.

#### Scenario: A character with a render and a screenshot

- **WHEN** `Faith render.png` and `Faith screenshot.png` both exist
- **THEN** Faith's infobox shows the render under the selected Render tab
- **AND** the Screenshot tab shows the screenshot

#### Scenario: A character with a render only

- **WHEN** `Faith render.png` exists and `Faith screenshot.png` does not
- **THEN** Faith's infobox shows the render alone, without tabs

#### Scenario: An editor uploads a screenshot

- **WHEN** an editor uploads `Faith screenshot.png` and the page is refreshed
- **THEN** Faith's infobox gains the Screenshot tab without an edit of the page

#### Scenario: A caption with two pictures

- **WHEN** a character infobox with both pictures has the caption "Ruff and ready"
- **THEN** the caption shows beneath the tabs

### Requirement: Editors' screenshots have their own title

The bot SHALL NOT upload to a character's or an item's screenshot title, and SHALL NOT move or delete a file there, because the title belongs to the editors. The publication plan SHALL NOT count a screenshot title as a conflict. The Game Data guide SHALL tell editors to upload a character's or an item's screenshot under the screenshot title that its infobox names, and a picture of a game window under `<subject> interface.png` in the article's text, which the infobox does not show.

#### Scenario: A screenshot beside a bot render

- **WHEN** an editor uploaded `Faith screenshot.png` and the bot updates `Faith render.png`
- **THEN** the publication plan lists the render's update and nothing for the screenshot

#### Scenario: A picture of a game window

- **WHEN** an editor uploads a picture of the Shrine of Blessings' window
- **THEN** the guide names its title `Shrine of Blessings interface.png`
- **AND** the article's text shows it, and the infobox does not

#### Scenario: An item screenshot beside a bot render

- **WHEN** an editor uploaded `Mask Fox screenshot.png` and the bot uploads `Mask Fox render.png`
- **THEN** the publication plan lists the render's upload and nothing for the screenshot

### Requirement: A picture whose title changes keeps its file history

When a picture's file title changes and a file of the project at another title holds the picture, publishing SHALL move that file to the new title instead of uploading a copy. The move SHALL leave a file redirect at the old title. Publishing SHALL NOT move a file whose latest version someone else uploaded.

#### Scenario: A game update renames an entity

- **WHEN** a game update changes an item's image name and its picture stays the same
- **THEN** the run moves the file from the old title to the new one, and the old title redirects to it

### Requirement: Moved picture redirects remain direct

Every other File redirect that named the old title SHALL then name the new title, so no redirect leads through another.

#### Scenario: A redirect to the moved file

- **WHEN** another item's title redirects to the file that the run moves
- **THEN** the redirect names the file's new title

### Requirement: Planned file moves are reviewable and reversible

The plan SHALL list each move with its old and new title, and a reverted run SHALL move each file back and restore each redirect it changed.

#### Scenario: A run is reverted

- **WHEN** a run that moved a file and retargeted its redirects is reverted
- **THEN** the file is back at its old title and every redirect names the title it named before the run

### Requirement: Every item model has a capture source

The image workflow SHALL list once, under the subject that its items share, every item whose model the game shows: a weapon or shield, a worn item, a mask, the furnishing of a Reliquary furniture set, and the belt lamp or the lens that a lamp or the Watcher's Lens turns on in a cosmetic slot. It SHALL show the subject, the render title, the item's page, its kind, and the game object to capture. An item without a model SHALL NOT be listed.

#### Scenario: Items share a subject

- **WHEN** the common and the rare Letters and Words share the page and the image name `Letters and Words`
- **THEN** the manifest captures the subject `Letters and Words` once, for `Letters and Words render.png`

#### Scenario: An item without a model

- **WHEN** an item has no model in the game, such as Bread
- **THEN** the manifest does not list it

#### Scenario: A furniture set

- **WHEN** the Wood Training Set builds its furnishing in a Reliquary room
- **THEN** the manifest captures that furnishing for `Wood Training Set render.png`

#### Scenario: Lamps that light the same belt lamp

- **WHEN** the Belt Lamp, the Shivering Belt Lamp, and the Keeper's Lantern each light the player's belt lamp in a cosmetic slot
- **THEN** the manifest captures the belt lamp for each of their render titles
- **AND** the catalog holds one picture that all three titles name

### Requirement: Missing item models are reported

A capture that cannot find an item's model SHALL report the subject and the missing object.

#### Scenario: A model that the capture cannot find

- **WHEN** the capture finds no object of the name that an item switches on
- **THEN** it reports the item's subject and the name, and offers no file for upload

### Requirement: An item render shows the piece by itself

A render of an item SHALL show only the item's model, as the game shows it in use: a weapon or shield, the parts that the game switches on for a worn item, a mask, the furnishing of a furniture set, or the belt lamp or the lens of the player. A render SHALL NOT show a body, other equipment, a room, or UI.

#### Scenario: A pair of boots

- **WHEN** the Wolfhide Boots are captured
- **THEN** the render shows both boots in the item's colours
- **AND** it shows no body and no other equipment

### Requirement: Worn item renders preserve body-specific parts

A worn item SHALL show every part that it switches on, in its own colours, without the body: once on each body when the male and female bodies have different models for its parts, and once otherwise.

#### Scenario: Parts that differ between the bodies

- **WHEN** the Wolfhide Boots switch on `LeatherBoots`, which the male and the female body hold as separate models
- **THEN** the workflow captures `Wolfhide Boots render (male).png` from the male body's parts and `Wolfhide Boots render (female).png` from the female body's parts

#### Scenario: A part that both bodies share

- **WHEN** the Feathered Cape switches on a cape that both bodies share
- **THEN** the workflow captures one `Feathered Cape render.png`

#### Scenario: Items that share a part

- **WHEN** the Aged Plate Bracer and the Azure Plate Bracer both switch on the `ThickPlate` part
- **THEN** each render shows that part in its own item's colours

### Requirement: Weapon renders exclude surrounding equipment

A weapon render SHALL show only the weapon's model without a body, other equipment, a room, or UI.

#### Scenario: A weapon

- **WHEN** the Molorai Bow is captured
- **THEN** the render shows the bow by itself

### Requirement: Item infoboxes show the render and the screenshot

An item infobox SHALL take the titles of the item's renders in `render`, `render_male`, and `render_female`, and of its screenshot in `screenshot`. Generation SHALL fill the render parameters from the item's approved renders in the catalog, and `screenshot` as `<subject> screenshot.png`.

#### Scenario: An item with a render and a screenshot

- **WHEN** `Molorai Bow render.png` and `Molorai Bow screenshot.png` both exist
- **THEN** the Molorai Bow's infobox shows the render under the selected Render tab
- **AND** the Screenshot tab shows the screenshot

### Requirement: Item picture tabs follow render order

The infobox SHALL show the existing files in the order render, male, female, screenshot, as tabs labelled Render, Male, Female, and Screenshot, or one alone.

#### Scenario: An item with a render only

- **WHEN** `Molorai Bow render.png` exists and `Molorai Bow screenshot.png` does not
- **THEN** the infobox shows the render alone, without tabs

#### Scenario: An item with a male and a female render

- **WHEN** `Wolfhide Boots render (male).png`, `Wolfhide Boots render (female).png`, and `Wolfhide Boots screenshot.png` exist
- **THEN** the infobox shows the tabs Male, Female, and Screenshot, with Male selected

### Requirement: Items without pictures fall back to icons

When no render or screenshot exists, the item infobox SHALL show the item's icon.

#### Scenario: An item without a model or a screenshot

- **WHEN** Bread has no render and no screenshot
- **THEN** its infobox shows `Bread icon.png`

### Requirement: Item screenshots replace icon fallback

When only the item's screenshot exists, the infobox SHALL show it alone.

#### Scenario: An editor uploads a screenshot of an item without a model

- **WHEN** an editor uploads `Bread screenshot.png` and the page is refreshed
- **THEN** Bread's infobox shows the screenshot instead of the icon, without an edit of the page

### Requirement: Item captions remain beneath picture tabs

An editor's `imagecaption` SHALL show beneath the item's pictures.

#### Scenario: A caption

- **WHEN** an item infobox with a render and a screenshot has an editor's `imagecaption`
- **THEN** the caption shows beneath the tabs

### Requirement: Item tooltips and links keep the icon

Item tooltips, item links, gear slots, and hover cards SHALL show the item's icon, whether or not the item has a render or a screenshot.

#### Scenario: An item with a render

- **WHEN** the Molorai Bow's infobox shows its render
- **THEN** the tooltip on its page shows `Molorai Bow icon.png` in its header
- **AND** an `ItemLink` to the Molorai Bow shows the same icon
