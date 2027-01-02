---
name: mod-pipeline
description: Use when refreshing the mod references after a game update, building or deploying a native loader target, or releasing a mod on GitHub, Thunderstore, Nexus Mods and the website.
---

# Companion mod pipeline

Run commands from the development shell. Use `-V main`, `-V playtest`, or `-V demo` before `mod` to select the installation. The CLI resolves the selected Steam app ID inside a CrossOver bottle. Set `CROSSOVER_BOTTLE` if several bottles contain that variant.

## Select a loader

1. Close the game. Install BepInEx and Lunaris once if you need both targets.
2. Run `uv run erenshor -V playtest mod status` to check the selected installation, available loader proxies, and active loader.
3. Use `uv run erenshor -V playtest mod activate --loader bepinex` or `--loader lunaris` when switching. Restart the game after switching.

Both plugin trees can remain installed. Activation replaces the root `winhttp.dll` from an installer-saved proxy. If activation rejects an unknown, conflicting, missing, or symlinked proxy, repair the loader installation. Do not replace `winhttp.dll` by hand.

## Refresh the references after a game update

Every mod compiles against `src/mods/references`. These assemblies hold only the names of public classes and members, so they are committed and CI builds the mods without the game. Never ship one, because its methods have no code. The build check rejects it.

1. Run `uv run erenshor mod setup`. It needs the game with BepInEx installed and makes the whole set again. `game-build.txt` records the variant and the Steam build. Keep the committed set on `main`, the variant that players use.
2. Run `uv run erenshor mod build --loader all` and fix what the new names break.
3. Commit the references together with those fixes.

## Build, deploy, and inspect

```bash
uv run erenshor -V playtest mod build --mod adventure-guide --loader all
uv run erenshor -V playtest mod deploy --mod adventure-guide --loader bepinex
uv run erenshor -V playtest mod deploy --mod adventure-guide --loader lunaris
```

Use one `--loader` per deployment. `build --loader all` builds both targets but does not activate one. `deploy` builds again, copies the selected target, and activates its loader. Deployment without `--mod` requires an explicit loader because the registry defaults span both loaders.

- Public BepInEx deployment uses the layout of the released package, `<game>/BepInEx/plugins/<PackageName>/`. The files are listed in `src/erenshor/application/mods/catalog.py`. Internal `map-tile-capture` deploys its DLL directly there.
- Lunaris deployment copies the native DLL into `<game>/plugins/`. Restart the game and enable a manually deployed plugin in the Lunaris plugin installer. `Plugin found` alone does not mean enabled.
- For BepInEx hot reload, first run `uv run erenshor mod dev-setup`. Then use `uv run erenshor mod deploy --mod adventure-guide --loader bepinex --scripts`. This copies the DLL and PDB to `BepInEx/scripts/`. Reload with F6 or use the reflection call in `runtime-eval`.
- For BepInEx load failures, check `BepInEx/LogOutput.log` and the plugin's folder. For Lunaris failures, check the in-game log UI and the enable state.

`mod dev-setup` installs ScriptEngine and ConfigurationManager, not HotRepl. See `runtime-eval` for the separate HotRepl installation. `--scripts` does not support Lunaris.

## Release a mod

The public mods are `adventure-guide`, `interactive-map-companion`, `sprint`, and `justice-for-f7`. `map-tile-capture` is internal. A release has one version and one changelog for both loaders.

1. Add a section such as `## 2027.104.0` at the top of `src/mods/<Mod>/CHANGELOG.md`. The version is `YYYY.MDD.R`, where R counts the releases of one day from 0. Write a few lines that players notice, such as new game support or a new feature, one `- ` entry each. Keep an entry to about 80 characters and split a longer one. Leave out internal fixes.
2. Check the files with `uv run erenshor mod package adventure-guide-v2027.104.0 --output /tmp/release`. The command stops when the tag and the first changelog heading differ.
3. Commit and push, and wait until CI on `main` is green. Then ask before you push the tag `adventure-guide-v2027.104.0`. `release-mod.yml` builds the BepInEx ZIP and the Lunaris DLL and puts them into a draft release on GitHub.
4. Download both files from the draft and test each one in the game with its loader.
5. Ask before you publish the draft. Publishing starts `publish-mod.yml`, which uploads the ZIP to Thunderstore and Nexus Mods.
6. Run `uv run erenshor mod downloads` and commit the JSON file that it writes. Then build and deploy the website as `interactive-map` describes. `maps build` downloads the files that the JSON names and checks their SHA-256.

The Lunaris file must keep the name `<PackageName>.dll`. Lunaris loads every DLL in its folder, so a second name would load the mod twice.

### Rerun one store

The two store jobs are independent. Rerun a failed one alone with `gh run rerun --job <job-id>`. `gh run view <run-id> --json jobs` lists the IDs.

Look at the mod's page on Nexus Mods before you rerun its job. The changelog is sent last, so a job that failed there has already uploaded the file, and a rerun uploads it a second time. Add the missing changelog by hand instead.

### Update the pictures of a mod

`src/mods/<mod>/pictures.toml` makes the pictures for the mod's page on our website and on Nexus Mods. It is a recipe as in the `wiki-pictures` skill, so the character, the light, the camera and the crop are the same every time, and the game's own interface is hidden. Only Adventure Guide has one so far.

1. Run `uv run erenshor capture setup` after a change to `src/mods/MapTileCapture`.
2. Move the mouse out of the way and run `uv run erenshor mod pictures --mod adventure-guide`. It installs the release that `mod-downloads.json` names in the capture copy, takes the pictures and removes the mod again.
3. Look at each file in `variants/main/images/mod-pictures/<mod>/`. Copy the `.webp` files and the `og-` picture to `src/maps/static/`, and upload the `.png` files to Nexus Mods by hand after approval.

Each `output` in the recipe builds one file from one picture or from a grid of pictures, with an optional `size`, `title` and `text`. The step `guide` sets what Adventure Guide shows: `track` names the quests in the tracker, `follow` and `number` the quest and step that the arrow leads to, `path` the line on the ground and `page` the quest in the window. Put `screen` with a `size` before it, because a mod draws its text for the size of the window.

### Add a mod to Nexus Mods

The upload can only add a version to a file that exists. Until a mod has an entry in `src/mods/nexus.json`, its Nexus job ends with a notice.

1. Create the mod page and upload the released BepInEx ZIP by hand.
2. Open the Files tab while signed in as the owner and expand "Advanced". Copy the Unique Mod ID and the file ID. The Unique Mod ID is longer than the number in the page address, which does not work here.
3. Add them to `src/mods/nexus.json`:

```json
{ "adventure-guide": { "mod_id": "<Unique Mod ID>", "file_id": "<file ID>" } }
```

### Tokens

The GitHub environments `thunderstore` and `nexus` hold `TCLI_AUTH_TOKEN` and `NEXUSMODS_API_KEY`. No store token belongs on a workstation.
