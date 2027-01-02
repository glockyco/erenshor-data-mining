# Adventure Guide

Adventure Guide is a mod for Erenshor players. It tells them what to do next in their quests and leads them there.

[Read about Adventure Guide](https://erenshor.compendiums.org/adventure-guide).

## Install and use

Choose the release for your loader:

- [BepInEx installation and settings](thunderstore/README.md).
- [Lunaris installation](https://erenshor.compendiums.org/mod#lunaris). Change the settings in the Lunaris config UI in the game.

Press L to open the guide, K to show or hide the tracker, and P to show or hide the line on the ground. Select a quest, then click NAV beside a step or beside one of the ways to get an item. Looking at another quest doesn't change where the arrow leads.

The guide reads quests, items and the world from the running game. If a step needs something else first, NAV leads to that. It saves settings and per-character guide state in the loader configuration, and saves window layout separately. The loader-specific instructions above explain where to change settings.

## Build and deploy

Follow the [repository setup](../../../CONTRIBUTING.md#set-up) first. From the repository root, with the game closed:

```sh
uv run erenshor mod build --mod adventure-guide --loader bepinex
uv run erenshor mod deploy --mod adventure-guide --loader bepinex
```

Use `--loader lunaris` instead for the Lunaris build. Deployment installs the selected artifact and activates its loader. Restart the game after deployment. Keep the BepInEx runtime files with the plugin. Do not put one loader's DLL into the other loader's plugin directory.

## Update guide data

From the repository root:

```sh
uv run erenshor guide export-mod
```

The exporter reads the selected variant's clean database and writes [quest_guides/quest-guide.json](../../../quest_guides/quest-guide.json), which the mod embeds at build time. Generate it only from a complete clean build. Keep reviewed presentation overrides in [quest_guides/graph_overrides.toml](../../../quest_guides/graph_overrides.toml), not in generated output.

The guide restores shared strings, spawn references and public source place sets at load, then evaluates typed source conditions against live game state. [src/Data/GuideJsonReader.cs](src/Data/GuideJsonReader.cs) defines wire decoding.

## Development and releases

[src/Config/GuideConfig.cs](src/Config/GuideConfig.cs) defines settings. [src/Navigation](src/Navigation) handles routes and source selection. [src/State](src/State) reads live quest and tracking state.

The [mod-development guide](../../../.agents/skills/mod-development/SKILL.md) covers local development. The [mod-pipeline guide](../../../.agents/skills/mod-pipeline/SKILL.md) covers packaging and publishing. Run checks through the repository's `erenshor test` commands, as described in the [contributing guide](../../../CONTRIBUTING.md#check-a-change).

## License

[MIT](../../../LICENSE).
