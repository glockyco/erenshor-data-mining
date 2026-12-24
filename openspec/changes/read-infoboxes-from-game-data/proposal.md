# Proposal

## Why

Item, character, ability and stance pages carry their facts as template parameters that generation copies into each article. A wording or layout change of one infobox therefore edits hundreds of pages, and generation needs a merge engine to keep what editors wrote. Deploys between 4 October and 5 December 2026 wrote 17,527 article edits, 13,033 of them on item pages. Quest pages already read generated data and need no such edits.

The redesign added `Item profile` beside the older, unused `ItemData`. Both read `Module:Erenshor/GameData`, and neither is complete.

## What Changes

- One item infobox reads the item datasets by stable key and replaces `Template:Item`, `Item profile` and `ItemData`.
- Ability and stance infoboxes read their existing datasets by stable key.
- `Character profile` reads a new character dataset by stable key and replaces `Template:Character`.
- Generation writes one template call per entity. Editors keep captions, locations and extra sources as parameters.
- The merge engine and the generators of the old infoboxes are deleted after the last type.

Zone pages are not part of this change. They move to the illustrated layout as `wiki-dev/hubs/roadmap.md` describes.

## Impact

- Templates and modules under `wiki/`, owned by the repository and written by `publish` or `wiki deploy-repo-pages`.
- Article infobox calls, owned by generation and written by `wiki deploy`. Text around them belongs to editors.
- A failed deploy stops at the page it names. Each run rolls back through its manifest.
