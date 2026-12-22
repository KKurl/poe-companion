# Path of Building 2: import, export, and what the coach does with it

**Checked: 22 Dec 2026.** Button names are from v0.27.0, and a guide written for v0.25.0 names the same ones.

Path of Building 2 (PoB2) is a free planner for Windows. The game can't export your character by itself, so PoB2 does it. One code holds your level, gear, gems and passives.

| You want to | Go to |
|---|---|
| Show the coach your whole character | Parts 1, 2 and 3 |
| Look at your guide inside PoB2 | Part 4 |
| Compare yourself with the guide | Part 5 |
| Send a PoB2 build into the game | Part 6 |

## 1. Install it

1. Go to the official releases page only: https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases
2. Take the installer, or the portable zip if you'd rather not install.
3. Already have it? Update it first. Versions older than 0.25.0 don't have the 1.0 passive tree.

Don't use search ads or "download PoB2" sites. Copies carrying malware are a known risk for popular game tools. The Path of Exile 1 version is a different program, and builds don't carry across.

## 2. Import your character

1. Press **New**, then open **Import/Export Build**.
2. Under **Character Import**, press **Authorize with Path of Exile**. Your browser opens the official site. Sign in only there, and approve within 60 seconds.
3. Back in PoB2, keep the realm on **PoE2** and press **Start** if you see it.
4. Pick your league, then your character.
5. **Press both import buttons.** Picking your character doesn't load it. These do:
   - **Passive Tree and Jewels**. If it asks to overwrite the current tree, say yes in a new build.
   - **Items and Skills**.
6. Save.

⚠️ **Check before you export.** PoB2 should show your real level, class and gear. If it shows level 1 or empty gear slots, go back to number 5.

PoB2 doesn't follow your character by itself. Repeat step 5 whenever your gear or passives have changed.

## 3. Export it to the coach

1. Did you press both import buttons in Part 2? If not, the code will be blank.
2. In **Import/Export Build**, find **Build Sharing**. Press **Generate**, then **Copy**.
3. Paste the code in your chat with `Check my build`.
4. If the code is cut off, paste it into Notepad, save it as a `.txt` file, and attach that.

You can also pick a site there and press **Share** to get a short link. Anyone with the link can open it, and some AI apps can't, so the code is safer.

✅ **You should see** the coach read back your class, level and main skill. If they're wrong, you imported the wrong character.

## 4. Import a guide

**You have a Path of Building code or a share link** (pobb.in, poe.ninja, maxroll, pob.codes, poe2db):
1. Press **New**, then **Import/Export Build**.
2. Paste it under *To import a build, enter URL or code here*.
3. Choose **Import to a new build** and press **Import**.

**You only have a `.build` file:**
1. Put it in the game's `BuildPlanner` folder. `03-builds.md` says where that is.
2. In PoB2, press **New**, then find **In-game build planner** under **Import/Export Build**.
3. Use **Import Tree** and **Import Skills**.

## 5. Compare yourself with the guide

- **Easiest:** send the coach your code. It compares your skills and gear with the guide's Build File for your stage.
- **Passives too:** import the guide's `.build` as in Part 4, generate a code from that, and send both codes. The two file types number passives differently, so the coach can't compare them directly.
- **By eye:** use PoB2's **Import as comparison** to see the differences on the tree.

## 6. From PoB2 into the game

**Import/Export Build** > **In-game build planner** > choose the tree, skill set and item set > **Export Selected Sets**. **Export All Loadouts** writes one file per stage.

PoB2 does this conversion, not our tool, because it needs the game's id tables.

## If something goes wrong

| Problem | Fix |
|---|---|
| The sign-in timed out | You have 60 seconds. Press **Authorize with Path of Exile** again |
| It's signed in but won't import | Press **Logout from Path of Exile API**, then sign in again |
| Import fails after a game patch | Update PoB2, then try again |
| It asks to convert the build | The build is from an older version. Update PoB2 first |
| The coach says the code is blank or level 1 | You skipped an import button. Press **Passive Tree and Jewels**, then **Items and Skills**, then **Generate** again. An old code never updates itself |
| Gear is missing or old | Press **Items and Skills** again |
| The coach can't read the code | It was cut off. Attach it as a `.txt` file |
| You can't run PoB2 | Send a screenshot of your character screen (press `C`), and `Ctrl+C` text for each item |

PoB2 never needs your password typed into it, and the coach never needs any login.

## For the coach

**Ask for this first.** Anyone who already has a character should send a code before you ask for screenshots or single items. Walk them through Parts 1 to 3, with the button names above.

When a code or link arrives:
1. Save it as a text file, then run `python poe2_build.py show mine.txt`. If a link is blocked, ask for the code.
2. If the tool prints **NOT IMPORTED**, stop. Name the button they missed and ask for a new code. Don't compare a blank build.
3. Check the class, ascendancy and level against the character file. If they don't match, stop and say so.
4. Choose the guide file for their level stage, never the endgame one. Run `python poe2_build.py diff mine.txt guide.build`.
5. The diff skips passives when one side is a `.build`. Say so, and use Part 5 if they matter.
6. Reply with the 3 fixes that matter most, in the order in `03-builds.md`. Name the source of each.
7. Update the character file: level, stats, gear and the date.

The code can't show permanent quest rewards, currency or stash items. Ask about those separately. Stats in it are what PoB2 calculated when the code was made. If you can't run the tools, the code can't be read by eye, so use the last row of the table above.

## Sources

- PoB2 source, v0.27.0 (`ImportTab.lua`, `Build.lua`, `BuildSiteTools.lua`, `BuildExportPoE2.lua`): https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2
- Sign-in time limit, **Start**, and most fixes: https://conquestcapped.com/guides/path-of-exile-2/path-of-building/ (updated 13 Dec 2026, one source)
