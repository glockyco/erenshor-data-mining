## Purpose

Lists of game content, such as all weapons or the fish of a zone, render on wiki pages from declared generated data, so they follow each game update without hand edits and stay within the wiki's Lua limits.

## ADDED Requirements

### Requirement: Lists render from generated data

A list SHALL render its rows from a generated data module at page render time. A page that shows a list SHALL hold only the template call and the notes that people own, never copied rows. A game update SHALL change a list's rows through a data deploy alone.

#### Scenario: A new weapon in a game update

- **WHEN** a game update adds a weapon and the generated data is deployed
- **THEN** the Weapons page lists it without an edit of the Weapons page

#### Scenario: A new column

- **WHEN** a column such as Harmony is added to the weapon list
- **THEN** the Weapons page shows it after a deploy of the data and the list module, without an edit of the Weapons page

### Requirement: Every generated dataset has one declaration

Each generated data module, views and lists included, SHALL be declared once with its owner key and the name, type, default and meaning of each field. Generation SHALL write records only through the declaration. The data guide and the comment that opens each module SHALL show the same declaration.

#### Scenario: A field without a meaning

- **WHEN** a declaration adds a field without a meaning
- **THEN** generation fails and names the dataset and the field

#### Scenario: Reading a module

- **WHEN** an editor opens a generated data module
- **THEN** its opening comment lists each field with its type and meaning, as the data guide does

### Requirement: Generated data is checked before it is written

Generation SHALL fail, naming the dataset, the record and the field, when a stable key does not resolve in the link catalog or in the names of its part, when a text holds wiki markup or a line break, when a value has another type than declared, or when a record holds an undeclared field.

#### Scenario: Markup in a value

- **WHEN** a list row's text holds `[[`
- **THEN** generation fails and writes no module

#### Scenario: An unknown key

- **WHEN** a list row names an item key that neither the link catalog nor its part names
- **THEN** generation fails and names the row

### Requirement: One module reads the generated data

Repository modules SHALL read generated data only through `Module:Erenshor/GameData`. It SHALL check each dataset's version and fail with the dataset and the version it found.

#### Scenario: A version mismatch

- **WHEN** a dataset's index carries a version that `GameData` does not know
- **THEN** the page shows a script error that names the dataset and the version

### Requirement: A list loads only its own data

Rendering a list SHALL load the list's own part and the link catalog, not the records of each row's entity. The heaviest list page SHALL use at most 75 percent of the wiki's Lua memory and time limits and of the post-expand include size, as measured by the parse limit report.

#### Scenario: The Armor page

- **WHEN** the Armor page renders the armor list of about 600 rows
- **THEN** its parse limit report stays within 75 percent of each limit, and no `ItemsV2` part loads

### Requirement: List tables share one presentation

Every list and view table SHALL be sortable, sort numeric columns by value, show an empty cell for a missing value, and use the site's DataTables search and column filters when it has more rows than the configured threshold.

#### Scenario: Sorting by level

- **WHEN** a reader sorts the weapon list by Level
- **THEN** level 9 sorts before level 10

#### Scenario: A long list

- **WHEN** the armor list renders
- **THEN** it offers the DataTables search box and a fixed header

### Requirement: Lists can be filtered

A list template SHALL accept the filters that its list declares, such as `class`, `slot` or `zone`, and show only matching rows. A filter value that matches no declared value SHALL show a visible message and add the page to `Pages with unknown Erenshor list filters`.

#### Scenario: Weapons for one class

- **WHEN** a page calls `{{Item list|weapons|class=Bard}}`
- **THEN** only weapons that a Bard can equip are listed

#### Scenario: A misspelt class

- **WHEN** a page calls `{{Item list|weapons|class=Bart}}`
- **THEN** the page shows that no class is called Bart and joins the tracking category

### Requirement: Editors annotate rows

A list SHALL take an optional note for each row, named by the row's page title, and show it under the row's name, without adding a column. A note that names no row SHALL add the page to `Pages with unknown Erenshor list notes`.

#### Scenario: A note on a key

- **WHEN** the Keys page calls `{{Item list|keys|Ghostly Key=Opens the locked door of the Island Tomb.}}`
- **THEN** the Ghostly Key row shows that note

### Requirement: List pages share one layout

A list page SHALL open with a lead that has no heading and says what the items are. No heading SHALL repeat the page title, and sections SHALL start at level 2, with level 3 for subsections. The generated list SHALL follow the lead, and a list page SHALL use no horizontal rule. Categories SHALL go at the end. `wiki apply-page-edits` SHALL refuse an article edit or a new article whose text keeps a level 1 heading or a heading that repeats the page title.

#### Scenario: A heading that repeats the title

- **WHEN** a reviewed edit of Masks leaves the heading `==Masks==`
- **THEN** `wiki apply-page-edits` stops before any write and names the heading

### Requirement: Item lists follow the item kinds of the data

Item lists SHALL select items by the kind and use that the generated item data records. Shields SHALL be weapons. The weapon list SHALL show slot, type, level, damage, delay, the Standard quality stats, Harmony, Dissonance, effects with their chances and triggers, and classes. A general item SHALL be in every use list it qualifies for.

#### Scenario: A shield

- **WHEN** the weapon list renders
- **THEN** Old Buckler is listed with the type Shield and is absent from the armor list

#### Scenario: Harmony and dissonance

- **WHEN** a weapon has a harmony or dissonance modifier
- **THEN** its row shows the value, and a weapon without one shows an empty cell

#### Scenario: A key that a quest needs

- **WHEN** an item opens a door and a quest requires it
- **THEN** it is in the key list and in the quest item list

#### Scenario: An item a quest needs without a hand-in

- **WHEN** every way of The Scent of Brashell needs Tempestalia to cast Invoke Storm
- **THEN** Tempestalia is in the quest item list, and its row says that The Scent of Brashell needs it to cast Invoke Storm

### Requirement: Place lists show where things are

Fishing, forge, wishing well, mining node and treasure location lists SHALL group their rows by zone and link each place to its marker on the interactive map. The fishing list SHALL show the day and night chance of each catch per water and the bonus catches that apply everywhere.

#### Scenario: Fishing at night

- **WHEN** a water has no night pool
- **THEN** its night chances equal its day chances, as the game draws them

#### Scenario: A forge

- **WHEN** the Forge page renders the forge list
- **THEN** each forge row links to its map marker

### Requirement: Class lists show what a class starts with and gains

Class lists SHALL show for each playable class its starting stats, its gains per level, its proficiency benefits, its starting gear and its ascensions with their ranks and effects. The general ascensions SHALL be one list of their own.

#### Scenario: A newly exported class

- **WHEN** a game update adds a playable class
- **THEN** the class lists include it without a template change

### Requirement: Achievements list how each is earned

The achievement list SHALL show every achievement that the shipped game can unlock, with its name and each way to earn it: a quest started or finished, a character spawned or defeated, a place entered, or a game event in code. Generation SHALL fail when an unlocked achievement has no name.

#### Scenario: An achievement on a boss

- **WHEN** a character's defeat unlocks an achievement
- **THEN** its row names the achievement and links the character

### Requirement: Lists replace hand-maintained tables after review

A list SHALL replace a table on a page that people own only after its rows were compared with the table and each difference was explained, and only through one guarded edit per page with a rollback manifest.

#### Scenario: A stale hand table

- **WHEN** the comparison finds a row that the hand table lacks
- **THEN** the difference is recorded with its cause before the replacement

### Requirement: Retired generators and data stop

After the lists replace them, generation SHALL no longer write the Weapons and Armor tables or `Module:Erenshor/Data/Items` and its shards. A view moved to a new title SHALL keep its old title live until no page transcludes it.

#### Scenario: Article generation after the cutover

- **WHEN** article generation runs after the Weapons page holds the weapon list
- **THEN** it plans no edit of the Weapons page

#### Scenario: An old view title

- **WHEN** a page still transcludes `Module:Erenshor/Data/VendorStock`
- **THEN** the old module stays live and the retirement lists that page
