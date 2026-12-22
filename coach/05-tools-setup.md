# Tools setup (Windows)

Checked: 22 Dec 2026 (patch 1.0)

You don't need everything on day one. Install in this order, and stop when you have what you need.

| Order | Tool | What it's for | When |
|---|---|---|---|
| 1 | Loot filter | Hides junk on the ground | Before you play |
| 2 | In-game Build Planner | Shows your guide inside the game | Before you play |
| 3 | Exiled Exchange 2 | Price-checks the item under your cursor | From Act 3 or so |
| 4 | Path of Building 2 | Sends your whole character to the coach, and tests changes to your build | As soon as you have a character |
| 5 | poe.ninja and poe2db | Prices and item facts, in the browser | Any time |

## 1. Loot filter

Path of Exile 2 drops a lot of junk. A filter hides it and highlights the good things.

1. Open the Path of Exile 2 item filter page on pathofexile.com and sign in.
2. Find **NeverSink's** filter and click **Follow**.
3. In game, open **Options**, then **Game**, and find **Item Filter**.
4. Pick the filter and save.

A followed filter updates itself when its author does. That matters now, because 1.0 added item types that older filters may not recognise.

Start with the least strict version. Move to a stricter one when there is too much on screen. To change colours or sounds, use [FilterBlade](https://filterblade.xyz/), made by the same author.

## 2. In-game Build Planner

This puts your guide on your own passive tree and gem screens. It doesn't spend points for you.

1. On your Mobalytics guide, find **Build Planner Export** and download the build file.
2. Put it in `Documents\My Games\Path of Exile 2\BuildPlanner\`. Create the folder if it's missing.
3. In game, open the passive tree and click **Build Planner** at the top left.
4. Choose your guide.

If the file doesn't show up, check whether Windows keeps your Documents inside OneDrive. The folder may be `OneDrive\Documents\My Games\...` instead.

## 3. Exiled Exchange 2

**Download only from these two places:**

- https://kvan7.github.io/Exiled-Exchange-2/download
- https://github.com/Kvan7/Exiled-Exchange-2/releases

Its developer warns that other sites may be harmful. Version 1.0.104 was in the source on 17 December 2026. The app isn't signed, so Windows shows a warning when you install it. Accept that warning only for a file from the links above.

Set the game to **Windowed Fullscreen** or **Windowed**. The overlay doesn't work in exclusive fullscreen.

Default keys:

| Key | What it does |
|---|---|
| `Ctrl+D` | Price-check the item under your cursor |
| `Ctrl+Alt+D` | The same, but the window stays open |
| `Alt+W` | Open the item's wiki page |
| `Shift+Space` | Open the overlay and its settings |
| `F5` | Go to your hideout |
| `F9` | Exit to character select |

Pick your league in the settings the first time you use it. Settings are stored in `%APPDATA%\exiled-exchange-2\apt-data\config.json`.

**If nothing happens:** another program may be using `Ctrl+Alt+C`. AMD Radeon Software and Discord clips are known causes. If you run the game as administrator, the tool needs that too. It's simpler to run both normally.

## 4. Path of Building 2

Path of Building works out damage and defence without risking your character.

1. Download the installer from the [official releases page](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases).
2. Open **Import/Export Build**.
3. Import your character, or paste a build code from a guide.
4. To share a build here, generate a code on the same screen and paste it into the chat. Every button is listed under "Send your whole character" in `03-builds.md`.

Path of Building 2 is a separate program from the Path of Exile 1 version, and their builds don't mix. Version 0.27.0 (20 December 2026) can also open and save in-game `.build` files.

You can copy an item in game and paste it straight into the Items tab to compare it.

## 5. Websites

- [poe.ninja](https://poe.ninja/poe2/economy): prices for currency and uniques. Its PoE2 prices refresh about once an hour.
- [poe2db.tw](https://poe2db.tw/): every modifier, base item and gem. It's detailed, so ask the assistant to explain anything unclear.
- [Official trade site](https://www.pathofexile.com/trade2): live player listings.

## Getting your stash and items into this project

**There is no automatic stash import for Path of Exile 2.** The official stash feature for outside apps covers only Path of Exile 1. New app sign-ups are also closed at the moment.

Copying item text works, and it's allowed:

1. Hover the item in game.
2. Press `Ctrl+C`. For modifier tiers and roll ranges, press `Ctrl+Alt+C`.
3. Paste it into the chat. You can paste several items in one message.

For currency, a typed list is faster:

```
45x Exalted Orb
12x Chaos Orb
2x Divine Orb
```

## Stay safe

- **Never share your password or your `POESESSID` cookie.** Anyone who has that cookie can act as you. This project never needs it. If you've shared it, sign out everywhere and change your password.
- **One key press, one action.** The developer allows macros only if you trigger them yourself and each press does one thing in the game. Timers, and tools that react to your screen, aren't allowed.
- **No tool is officially approved.** The Exiled Exchange 2 developers say so themselves. They read copied text and don't touch the game's memory. Avoid anything that does.
- **Be careful with search ads.** Fake downloads copy these tools' names. Use the links on this page.

## Sources

- [Exiled Exchange 2 source and docs](https://github.com/Kvan7/Exiled-Exchange-2): keys, settings folder, downloads, known conflicts
- [Path of Building 2 source and changelog](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2)
- [Path of Exile developer docs: policies](https://www.pathofexile.com/developer/docs/index) and [API reference](https://www.pathofexile.com/developer/docs/reference)
- [Loot filters in 1.0, PoE Vault](https://www.poe-vault.com/poe2/news/path-of-exile-2-loot-filters-in-1-0-how-to-set-one-up-and-what-changed)
- [Mobalytics: build files](https://mobalytics.gg/poe-2/guides/build-files)

The advice on when to install each tool, and on filter strictness, is this project's own suggestion.
