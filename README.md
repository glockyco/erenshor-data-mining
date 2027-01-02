# Erenshor Maps and Mods

An interactive map and four mods for [Erenshor](https://store.steampowered.com/app/2382520/Erenshor/), the single-player MMORPG by Burgee Media. You can find out where an enemy spawns and who drops an item. The mods can lead you through your quests or show your character on the map while you play.

[Open the map](https://erenshor.compendiums.org/map) · [Get the mods](https://erenshor.compendiums.org/mod) · [Steam guide](https://steamcommunity.com/sharedfiles/filedetails/?id=3500398991) · [Support on Ko-fi](https://ko-fi.com/wowmuch)

[![The world map with the item Aetherial Hood selected. The panel lists who drops it, and the map marks the places.](assets/map.webp)](https://erenshor.compendiums.org/map)

## The map

The [map](https://erenshor.compendiums.org/map) shows enemies, NPCs, treasure, mining nodes and more in all zones. Click a marker to see who spawns there, how often, and what they drop. You can also search for an item to see everywhere you can get it.

The same data is in a [spreadsheet](https://erenshor.compendiums.org/spreadsheet). The program in this repository also adds data to the [official wiki](https://erenshor.wiki.gg).

## The mods

[![Adventure Guide in the game, with a list of quests and a yellow line on the ground that leads to Kio the Light Keeper](assets/adventure-guide.webp)](https://erenshor.compendiums.org/adventure-guide)

| Mod | What it does | Download |
| --- | --- | --- |
| [Adventure Guide](https://erenshor.compendiums.org/adventure-guide) | Tells you what to do next in your quests and leads you there with an arrow. Press P to also see a line on the ground. It also shows where to get each item. | [Nexus Mods](https://www.nexusmods.com/erenshor/mods/15), [Thunderstore](https://thunderstore.io/c/erenshor/p/WoW_Much/AdventureGuide/) |
| [Interactive Map Companion](https://erenshor.compendiums.org/mod) | Shows you, the SimPlayers, NPCs and enemies live on the map. You can also open the map on your phone. | [Nexus Mods](https://www.nexusmods.com/erenshor/mods/19), [website](https://erenshor.compendiums.org/mod) |
| Justice for F7 | Hides name tags, damage numbers and more when you hide the UI with F7, so you can take clean screenshots. | [Nexus Mods](https://www.nexusmods.com/erenshor/mods/21), [Thunderstore](https://thunderstore.io/c/erenshor/p/WoW_Much/JusticeForF7/) |
| Sprint | Lets you run faster while you hold Shift. | [Nexus Mods](https://www.nexusmods.com/erenshor/mods/20), [Thunderstore](https://thunderstore.io/c/erenshor/p/WoW_Much/Sprint/) |

All four work with BepInEx and with Lunaris. These are two mod loaders, and you need one of them. The files on Nexus Mods and Thunderstore are for BepInEx. The [mod page](https://erenshor.compendiums.org/mod) has the files for Lunaris and explains how to install the mods with each loader.

[![Interactive Map Companion shows the player Much on the map on a PC and on a phone](assets/live-map.webp)](https://erenshor.compendiums.org/mod)

## How it is made

A program reads the items, enemies, quests and zones from the files of the game and puts them into a database. The map, the spreadsheet, the wiki data and the quests in Adventure Guide are made from it.

| Folder | What is in it |
| --- | --- |
| [`src/Assets/Editor/`](src/Assets/Editor/) | The scripts that export the game's data in Unity |
| [`src/erenshor/`](src/erenshor/) | The command line program, in Python |
| [`src/maps/`](src/maps/) | The website with the map, made with SvelteKit |
| [`src/mods/`](src/mods/) | The mods, in C# |

## Help out

If something is wrong on the map or in a mod, please [open an issue](https://github.com/glockyco/erenshor-data-mining/issues). You need a GitHub account.

To work on the code, start with [CONTRIBUTING.md](CONTRIBUTING.md). You can build the website and the mods without the game. The [roadmap](ROADMAP.md) lists what comes next.

## License

The code is under the [MIT License](LICENSE). This is a fan project and isn't affiliated with Burgee Media. Erenshor's names, artwork and other assets belong to their owners.
