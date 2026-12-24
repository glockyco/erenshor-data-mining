## Decisions

### Ownership

Keep game keys, routes, links and scene identities in the export. Quest areas owns reading order and verified objective notes. A scene counts once per key where a player can act. Incidental travel and ordinary loot do not create objectives. Keep the existing unassigned fallback. Route changes under share-quest-facts-with-the-guide must preserve these distinctions. Compare the same journeys before and after the versioned views in publish-game-lists tasks 9.1 and 9.2.

The Journal lists each quest key once in All quests, even when several verified scenes count it.

### Preview and release order

1. Reconcile exported modules and Links with current game keys. Validate dependencies on a populated local mirror. Review asset hashes under capture-zone-pictures.
2. Stage compatible readers, including the local ZoneDirectory, their templates and styles, then Quest areas and Zone directory. Verify the Journal and Explorer before referencing them from shared Zone or navigation. Keep existing readers available during transition.
3. Review editor pages and gadget definitions separately. Keep ordinary links usable before script activation. Test the no-map opening and annotated articles. Coordinate roster ownership with publish-wiki-data-views 3.2 and root ownership with convert-zone-pages-to-data.
4. Compare host limits and latest revisions before proposing writes. Roll back referencing pages before dependencies, using recorded revision guards. File uploads have separate histories.

### Failure boundaries

The Journal reports and skips invalid editorial entries while keeping valid quests and zone links. Preview validation rejects invalid assignments before writing. A missing export module, invalid Lua or absent link identity can prevent full rendering and also blocks the candidate. Inspect missing article links individually. Do not invent redirects to make a check green.
