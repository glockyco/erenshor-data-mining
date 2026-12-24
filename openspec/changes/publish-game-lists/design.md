# Design

## Decisions

- Declare each list in `wiki_lua/schema.py`, read it through `Module:Erenshor/GameData` and render it with `Module:Erenshor/Table`.
- A contributor's note on a row stays when the generated list replaces a hand-written table. Give it to the template as a parameter named after the row. An unknown name puts the page in a tracking category.
- Take the way to get a key from the public item source view.
- Take class stats from the export or a code fact, never from the old page.
- Compare a generated list with the page it replaces, and record the cause of each difference.
