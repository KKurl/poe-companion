# Builds: choose one, import it, follow it, improve it

Applies to PoE2 1.0 (Conquerors of Wraeclast). Menu names for Path of Building 2 come from v0.27.0.

## The three things people call "a build"

| Thing | What it is | Use it for |
|---|---|---|
| Guide page | A Mobalytics web page | The reasoning: how to play, what to buy |
| `.build` file | Small JSON file the game reads | Highlights passives, gems and gear hints inside the game |
| PoB code | Long block of letters and numbers | Real numbers in Path of Building 2 (PoB2), and comparing you with the guide |

The game shows a `.build` as a guideline. It never spends points or changes your character.

## Pick a guide

Choose by how you want to play, then follow **one** guide until the campaign is finished. Mixing two guides is the most common beginner mistake.

**`06-guide-cards.md` has five beginner builds** with links, checked for 1.0. If you can't decide, take the Warrior: it has the fewest buttons.

Before committing, check four things on the page:
1. The title or tag says **1.0**, and the date is 11 Dec 2026 or later. Older trees and gems may not match the game.
2. It has a **leveling** section, not only an endgame one.
3. It names no unique item you must own to start.
4. It offers **Download Build File**, **Copy Code**, or both.

## Get the data out of Mobalytics

- **Build Planner Export > Download Build File** gives the `.build` file. Some guides have several, for different stages. Start with the leveling one.
- **Path of Building Code > Copy Code** gives the PoB code.
- **The link alone isn't enough.** An AI usually sees only the first level tab of the page. Give the coach the Build File too, because it holds every stage.
- For the written advice, paste the section you're on, or send a screenshot of the tab.
- No bulk scraping. The two buttons already give clean data, and there is no need for a script.

## Install Path of Building 2

1. Go to the official releases page only: https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases
2. Take the installer, or the portable zip if you'd rather not install.
3. Don't use search ads or "download PoB2" sites. Copies carrying malware are a known risk for popular game tools.

PoB2 is a different program from the Path of Exile 1 version, and builds don't carry across.

## Import and export, step by step

**A. Guide into the game (do this first)**
1. Download the `.build` file.
2. Put it in `Documents\My Games\Path of Exile 2\BuildPlanner`. If Windows syncs Documents, look under `OneDrive\Documents\...`. Or run:
   ```
   python poe2_build.py install "guide.build"
   ```
   This checks the file first and won't replace an existing one unless you add `--force`.
3. In game, open the Passive Skill Tree, click **Build Planner** at the top left, and pick the guide.

**B. Guide into PoB2**
1. Copy the PoB code or a share link (pobb.in, poe.ninja, maxroll, pob.codes, poe2db).
2. In PoB2 press **New**, then **Import/Export Build**.
3. Paste under *To import a build, enter URL or code here*, choose **Import to a new build**, press **Import**.

Only have a `.build`? Put it in the BuildPlanner folder, then in PoB2's **In-game build planner** section use **Import Tree** and **Import Skills**.

**Send your whole character: do C, then D.**

This is the quickest way to show the coach everything: gear, gems and passives in one code. Nothing in the game itself exports your character, so Path of Building 2 does it.

**C. Your character into PoB2**
1. New build > **Import/Export Build** > **Character Import** > **Authorize with Path of Exile**. Your browser opens the official site. Sign in only there.
2. Pick your league and character.
3. Press **Passive Tree and Jewels**, then **Items and Skills**.
4. Save. Repeat whenever you want a fresh comparison.

**D. PoB2 to Claude**
1. **Import/Export Build** > **Build Sharing** > **Generate** > **Copy**.
2. Paste the code in chat, or save it as a `.txt` file and attach it. A file is safer, because a cut-off code can't be read.

The coach then runs `show` on your code, and `diff` against the guide's Build File for your stage. That compares skills and gear. To compare passives too, see the limits under "The helper tool".

**E. PoB2 to the game**

**Import/Export Build** > **In-game build planner** > choose the tree, skill set and item set > **Export Selected Sets**. **Export All Loadouts** writes one file per stage. PoB2 does this conversion, not our tool, because it needs the game's id tables.

## The helper tool

Python 3.10 or newer, nothing else to install. Each input can be a file, a pasted code, a share link, or `-` for piped text. If a link is blocked, paste the code.

```
python poe2_build.py show mine.txt               # summary in plain English
python poe2_build.py diff mine.txt guide.txt     # you compared with the guide
python poe2_build.py decode mine.txt -o mine.xml # code to XML
python poe2_build.py encode mine.xml -o mine.txt # XML to code
python poe2_build.py validate guide.build        # is this file healthy?
python poe2_build.py install guide.build         # put it in the game folder
```

Limits worth knowing:
- Stats are whatever PoB2 calculated when the code was made. The tool reads them and never recalculates.
- `.build` files contain ids, not names, so a few gem names look odd (the id *Fire Penetration* is the gem *Elemental Penetration*).
- Passives can only be compared PoB with PoB. Import the `.build` into PoB2 first, then generate a code.
- Passives are listed by number. Use PoB2's **Import as comparison** to see them on the tree.

## Reading a comparison without panicking

- **Compare like with like.** Use the guide's leveling version while leveling. A level 25 character next to a level 90 guide looks terrible and means nothing.
- **DPS is only fair if the settings match.** Different PoB configuration options can change the number a lot.
- **Don't copy the guide's exact rare items.** Copy the *type of stat* on them.

Fix gaps in this order. The first two are usually free:

1. **Wrong or missing main skill and supports.** Often the biggest gain.
2. **Unspent or off-path passives.** Follow the path in the guide's order. Refund a few points at a time.
3. **Fire, cold and lightning resistance toward 75%.** That is the normal cap. Fix the lowest first, especially before a new act.
4. **Weapon, or main skill gem level.** Attack builds want higher weapon damage. Casters want `+levels` to their spell type and spell damage.
5. **Life**, plus energy shield, armour or evasion, whichever your guide uses.
6. **Movement speed on boots.** Makes everything easier.
7. **Spirit**, only when the guide adds a skill that needs it.
8. **Uniques and perfect rolls.** After the campaign.

Two exceptions. If you keep dying, do 3 and 5 first. If you survive but bosses take forever, do 4 first.

Rule of thumb while leveling: if an item helps one of the first six and costs almost nothing, use it. Save valuable currency for after the campaign.

## When to swap skills or respec

Swap when the guide says so **and** you meet all three: the level requirement, the attributes (Strength, Dexterity, Intelligence), and the weapon type. If the new setup feels worse after a few fights, go back until your gear catches up.

## Sources

Checked: 22 Dec 2026

- `.build` format and folder: https://www.pathofexile.com/developer/docs/game
- Mobalytics Build Files: https://mobalytics.gg/poe-2/guides/build-files
- Mobalytics starter list: https://mobalytics.gg/poe-2/starter-builds, plus the guide pages linked above
- PoB2 source, v0.27.0 (`ImportTab.lua`, `Build.lua`, `BuildSiteTools.lua`, `BuildExportPoE2.lua`): https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2
- Upgrade order: general PoE2 advice, not taken from a single source. Your guide wins where it disagrees.
