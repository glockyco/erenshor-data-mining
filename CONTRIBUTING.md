# Contributing

You can build the website and the mods without the game. You only need the game to read new data from it or to try a mod.

## Set up

You need [Nix](https://nixos.org/download/) with flakes turned on, and [Git LFS](https://git-lfs.com/). Run `git lfs install` before you clone the repository, because some pictures and videos are stored there. Nix installs the other tools, such as Python, .NET and Node.

Nix shouldn't have to compile anything big. Check this before you open the shell for the first time. On a Mac with an Apple chip, this is the command:

```sh
nix build --dry-run 'path:.#devShells.aarch64-darwin.default'
```

If the list contains `swift`, `dotnet-vmr` or `dotnet-stage0`, something is wrong with the packages. Otherwise, open the shell and install the packages of the project:

```sh
nix develop
nix run .#bootstrap
pnpm exec lefthook install --reset-hooks-path
```

The last command turns on the Git hooks, which check your files before a commit and run tests before a push. With nix-direnv, run `direnv allow` once, and the shell opens by itself when you enter the folder.

Run everything through `erenshor`, and not through `pnpm`, `wrangler` or `dotnet`. `erenshor --help` lists the commands.

## Build the website without the game

This downloads about 70 MB of data, builds the website and starts it:

```sh
erenshor maps install-data
erenshor maps build --finished-pictures
erenshor maps preview
```

The [instructions for the map](.agents/skills/interactive-map/SKILL.md) explain how to work on it and publish it.

## Build the mods without the game

[`src/mods/references`](src/mods/references/) has the names from the game's code that the compiler needs:

```sh
erenshor mod build --loader all
```

The [instructions for the mods](.agents/skills/mod-pipeline/SKILL.md) explain how to install a build in the game and how to release a mod.

## Check a change

```sh
erenshor test ci
```

This runs most of the checks that GitHub runs. `uv run pytest` runs only a part of them. The tests of the map need Chromium, which you install once with `pnpm --dir src/maps exec playwright install chromium`. GitHub also builds the website and all mods and looks for secrets in the code. The tests of the map use a small database that differs from the real one, so also look at the map itself.

After you change a dependency by hand, update its lock file and run `erenshor test dependency-state`. Nix chooses the version of pnpm. After you update the inputs of Nix, run `nix run .#sync-pnpm-version`. Keep pnpm on version 10, in the package that gets security fixes.

## Read the game

```mermaid
flowchart LR
  steam["Erenshor in Steam"] -->|extract rip| unity["Unity project"]
  unity -->|extract export| raw[("Raw database")]
  dll["Code of the game"] -->|extract code-facts| raw
  raw -->|extract build| clean[("Clean database")]
  clean --> wiki["Wiki"]
  clean --> sheets["Spreadsheet"]
  clean --> maps["Map"]
  clean --> guide["Quests"] --> mods["Adventure Guide"]
```

You need a Mac with the game in a CrossOver bottle with Steam, and Unity 2021.3.45f2 from Unity Hub. If you have several bottles, set `CROSSOVER_BOTTLE` to the name of the right one. `erenshor status` shows whether everything was found. Add `--all-variants` to see the playtest and the demo too.

- `extract packages` downloads the packages that the scripts in Unity need. You only need it once in each checkout.
- `extract rip` turns the installed game into a Unity project.
- `extract export` runs the scripts in `src/Assets/Editor/` in Unity and writes the raw database.
- `extract code-facts` adds values that are only in the game's code.
- `extract build` applies [`mapping.json`](mapping.json) and writes the clean database. Its tables are defined in [`writer.py`](src/erenshor/application/processor/writer.py). Everything that is published reads only this database.

The main game, the playtest and the demo each have their own folder in `variants/`. Choose one with `-V`, such as `erenshor -V demo status`. Join data on `stable_key` and not on names, because several things can have the same name.

After a game update, follow the [instructions for it](.agents/skills/game-update/SKILL.md). [`.agents/skills`](.agents/skills/) has instructions for other tasks.

To publish to the wiki or the spreadsheet, copy [`config.local.toml.example`](config.local.toml.example) to `.erenshor/config.local.toml` and fill in your accounts.

## Rules

- Don't edit the files of the game or anything under `variants/`.
- Don't edit files that a command makes, such as databases, `quest_guides/quest-guide.json` or wiki pages. Change the code that makes them.
- Correct wrong data where it comes from. This is the export, the code facts or a file such as `mapping.json` or `barriers.toml`. Don't correct it only on the map or only on the wiki.
- In tests, use only packages that the project names itself. Others can disappear with an update.
- Ask before you publish to the wiki, the map or the spreadsheet. Do a dry run first.
- Interactive Map Companion opens the map at `/map?live=1` and uses port 18585, and port 18586 for other devices. Older mods use port 18584, the parameter `layers` and the old address in `src/maps/wrangler.legacy.jsonc`. Shared links use `sel`. Keep all of these working.
- Fix every check that fails, even if it failed before your change.
- Keep unfinished work on a branch `wip/<topic>` in its own worktree, so that `main` can always be published. Rebase a finished branch onto `main` and fast-forward `main`, so that the history stays linear.

## Work in a second worktree

Run `nix run .#bootstrap` again in each Git worktree. Don't link `node_modules` from another one.

A build overwrites databases, pictures and backups, so each worktree needs its own. Copy them with `/bin/cp -cR` instead of linking them. Then set `images_output` and `backups` in `.erenshor/config.local.toml` to the copies. To export from the game, copy the Unity project too, and link its `Assets/Editor` to `src/Assets/Editor` of the worktree.

## If something doesn't work

- `erenshor status` shows the tools, the installed games and the databases. The logs are in `.erenshor/logs/` and `variants/<variant>/logs/`.
- If `extract build` stops with `Unaccounted item provenance inputs`, the message names a table and a key. Find that row in the raw database. The code that records where items come from has to use this row or leave it out with a reason.
- If a Git hook ends with exit code 127, your Git program runs it outside the shell of Nix. Hooks that need a tool of the project have to start it with `scripts/with-dev-env.sh`.
- If the live map doesn't connect, check that the game runs with Interactive Map Companion.
