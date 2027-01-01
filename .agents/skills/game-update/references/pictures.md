# Pictures

`extract build` catalogues every game picture under `variants/{v}/images/catalog/`, each under `<subject> icon.png` or `<subject> render.png`. The pictures of guide, class and help pages come from recipes instead, and `skill://wiki-pictures` describes them.

## After changed models

1. Run `uv run erenshor -V {v} images manifest` for characters and `uv run erenshor -V {v} images items manifest` for items. They read the clean database, so run `extract build` first.
2. Start the capture game with `uv run erenshor capture launch`, after `capture setup` has copied the new build.
3. Capture the new and changed subjects again with `images capture --subject` and `images items capture --subject`.
4. Review them with `images review` and `images items review`, and approve them with `images approve` and `images items approve`. A capture with the same pixels as its approval keeps its picture.
5. Run `uv run erenshor -V {v} extract build` again. It adds the approved pictures to the catalogue.

## Preview and publish

The wiki is shared, so publish only the pictures of `main`.

1. Run `uv run erenshor -V main --dry-run images publish`. Review the verdict counts, every move and conflict, and the contact sheets under `variants/main/images/publish/<stamp>/`. A renamed entity's file moves to its new title with its history, and the old title stays a redirect.
2. After approval, run `uv run erenshor -V main images publish`. A run that moves or deletes files needs `administrator_username` and `administrator_password`, an administrator's bot password with the delete and file-move grants. Administrators skip the wiki's limit of 8 moves a minute that bot accounts have.
3. To undo a run, use `uv run erenshor -V main images publish --revert <stamp>`.
