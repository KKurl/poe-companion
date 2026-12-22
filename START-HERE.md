# START HERE

Set up your own Path of Exile 2 coach. No coding, about 10 minutes. Do the steps in order.

**You need:** a computer, the game, and an account with an AI app. A free one is fine.

---

## Step 1. Get the kit on your computer

1. Got a ZIP file already? Skip to 2. On GitHub, click the project's name at the top of the page, then the green **Code** button, then **Download ZIP**.
2. Find the ZIP in your Downloads folder. Right-click it and choose **Extract All**.
3. Open the new folder until you see `START-HERE` and a folder called `coach`.

✅ **You should see** `PASTE-INTO-INSTRUCTIONS` and the `coach` folder. Your computer may hide endings such as `.md`. That's fine. If Windows asks how to open a file, choose **Notepad**.

⚠️ Don't work inside the ZIP itself. Extract it first.

---

## Step 2. Choose your build guide

The coach follows **one real guide**, so it needs a link.

**Know which build you want?**
1. Open the build on [Mobalytics](https://mobalytics.gg/poe-2/builds). It should say **1.0**.
2. Copy the address from the top of the browser. Keep it for Step 4.
3. On the same page, click **Download Build File** if it has one. Keep that file too. If you get several, keep them all.

**No idea?** Go to Step 3. The coach will help you pick, then come back here and do 1 to 3. The easiest starter is this [one-button Warrior](https://mobalytics.gg/poe-2/builds/spud-the-king-warrior-leveling-build).

💡 The Build File matters. A guide page hides its later levels behind tabs, and an AI often can't open them. The Build File covers them all.

---

## Step 3. Put the kit into your AI

Pick **one**.

| Your app | Go to | What you get |
|---|---|---|
| **Claude** (recommended) | [3A](#3a-claude) | Everything, including the build and item tools |
| **Claude, with your own GitHub copy** | [3A-GitHub](#3a-github-claude-with-your-own-github-copy) | The same, plus prices that refresh by themselves |
| **ChatGPT, paid** | [3B](#3b-chatgpt) | Everything the app allows |
| **ChatGPT free, Gemini, or any other** | [3C](#3c-any-other-ai-one-file) | One file. Coaching and guides, without the tools |
| **Claude Code, Codex, Cursor and similar** | [3D](#3d-coding-agents) | Everything, and it saves your progress by itself |

### 3A. Claude

1. Go to [claude.ai](https://claude.ai) on a computer and sign in.
2. Click **Projects** in the left menu, then **New project**. Call it `PoE2 Coach` and create it.
3. Open the project's **instructions**. (Look for **Set project instructions**, or the gear icon, then **Project instructions**.)
4. On your computer, open `PASTE-INTO-INSTRUCTIONS`. Press `Ctrl+A`, then `Ctrl+C`. Click into the instructions box in Claude, press `Ctrl+V`, and save.
5. In the project, click **+** next to its files or knowledge and choose to upload files.
6. Open the `coach` folder, click one file, press `Ctrl+A` to select them all, then click **Open**.
7. Turn on the tools: click your name, then **Settings > Capabilities**. Switch on **Code execution and file creation** (it may be called **Create and edit files**). If you see a switch for **web search**, turn it on too.
8. Have a Build File from Step 2? Upload it here too, so every chat can use it. If it's refused, open it in Notepad, copy everything, and paste it into your first chat instead.

✅ **You should see** at least 12 files in the project, from `01-campaign-walkthrough` to `poe2_setup`.

*If Claude refuses the files that end in `.py`, upload the rest. The coach still works, but it reads builds and items by eye.*

### 3A-GitHub. Claude, with your own GitHub copy

Only for people who have this kit in **their own** GitHub account. Everyone else, use 3A.
No copy yet? See [README](README.md#put-it-on-your-own-github-optional) first, then come back.

**First, connect GitHub to Claude (once)**
1. Open [Claude's connectors page](https://claude.ai/customize/connectors), find **GitHub**, and connect it. Sign in to GitHub and click **Authorize**.
2. Open the [Claude app on GitHub](https://github.com/apps/claude/installations/new) and pick your account.
3. Choose **Only select repositories** and tick just this one. Don't choose **All repositories**, or Claude can also reach your other projects.
4. Click the green **Install** or **Save** button at the bottom. It doesn't count until you do.

✅ **You should see** Claude in [your installed apps](https://github.com/settings/installations). Click **Configure** there to check which repositories it can reach.

**Then, make the project**
1. In Claude, click **Projects**, then **New project**. Call it `PoE2 Coach`.
2. Open [PASTE-INTO-INSTRUCTIONS.txt](PASTE-INTO-INSTRUCTIONS.txt), copy all of it into the project's instructions, and save.
3. Next to the project's files, click **+**, then **GitHub**. Pick this repository and select the `coach` folder.
4. Turn on **Code execution** as in 3A, number 7.
5. Have a Build File? Upload it to the project by hand.

✅ **You should see** the `coach` files in the project, including `prices.json`.

- **Newer prices:** press **Sync now** on the repository. It doesn't sync by itself.
- **It can't find the tools?** Upload the four files ending in `.py` from `coach` by hand.
- **Your character files** are never on GitHub. Upload them to the project by hand.

### 3B. ChatGPT

1. Go to [chatgpt.com](https://chatgpt.com) and sign in. Click **New project** in the left menu and call it `PoE2 Coach`.
2. Open the project's settings and find the instructions. Paste in everything from `PASTE-INTO-INSTRUCTIONS`, then save.
3. Add the files from the `coach` folder to the project. ChatGPT takes 10 at a time, so do it in two goes. Add your Build File too, if you have one.

✅ **You should see** at least 12 files in the project.

**Free plan?** It allows 5 files per project, so use 3C instead.

### 3C. Any other AI (one file)

1. Start a new chat in your AI app.
2. Attach the file `ALL-IN-ONE` from the main folder.
3. Send this message:

> Read the attached file. Follow Part 1 as your instructions and use Part 2 as your library. Then say: Ready.

✅ **You should see** it answer that it's ready.

Stay in that same chat. In a new chat, attach the file again, together with your newest character file. If your app has projects, put the file in one so you only do this once.

### 3D. Coding agents

1. Open the whole kit folder in your agent, not only `coach`.
2. Say `Start me off`. It reads its instructions from `AGENTS.md`, `CLAUDE.md` or `GEMINI.md`.

---

## Step 4. Say hello

**Used 3C?** Stay in the chat you already opened. **Everyone else:** open your `PoE2 Coach` project and start a chat inside it.

Copy this, fill in what you know, and send it. Used 3C and have a Build File? Attach it.

```
Start me off.
Character name:
Class and level:
Guide link:
Mode: softcore trade
Where I am in the game:
```

No guide yet? Write `help me pick`. No character yet? Write `not made yet`.
**Softcore trade** is the normal mode: you can die and carry on, and buy from other players. Keep it if you're unsure.

✅ **You should see** a line telling you which guide it locked on to (title, author, patch and date), then three steps to do next.

❌ **It named the wrong guide, or an old patch such as 0.5?** Tell it: `Wrong version. Here is the Build File.` Then attach the file.

### Already playing? Send your whole character

One code gives the coach all your gear, gems and passives, so you don't have to copy items one by one. It comes from **Path of Building 2**, a free planner.

1. Install it from the [official releases page](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases) only.
2. Open it, press **New**, then **Import/Export Build**. Under **Character Import**, press **Authorize with Path of Exile**. Sign in on the official site within 60 seconds.
3. Press **Start** if you see it, then pick your league and character.
4. **Press both import buttons:** first **Passive Tree and Jewels**, then **Items and Skills**. Picking your character doesn't load it. These two buttons do.
5. Check that PoB2 now shows your real level and gear. Only then, under **Build Sharing**, press **Generate**, then **Copy**.
6. Paste the code in your chat with `Check my build`. If it gets cut off, save it as a text file and attach that.

✅ **You should see** your level, gear and skills read back, then the 3 fixes that matter most.

**Stuck, or want to import a guide too?** See the [full Path of Building 2 guide](coach/07-path-of-building.md).

Do it again whenever your gear or passives have changed a lot. Not on a computer that can run it? Send a screenshot of your character screen (press `C`) instead.

### Quick test

Ask: `Without searching the web, which of my files covers Freythorn, and what do I get there?`

It should name the campaign walkthrough and **+30 Spirit**. If it can't, your files didn't upload. Go back to Step 3.

---

## Step 5. Show the guide inside the game (Windows)

1. Put the Build File in `Documents\My Games\Path of Exile 2\BuildPlanner`. Make the `BuildPlanner` folder if it's missing.
2. In the game, open the Passive Skill Tree and click **Build Planner** at the top left.
3. Choose your guide. The game now highlights what to pick.

Not on Windows, or no Build File? Skip this. The coach will tell you what to pick.

**One last thing:** ask the coach `Help me set up a loot filter`. It hides the junk on the ground.

**You're done. Go play.**

---

## Everyday use

| Say or send | What happens |
|---|---|
| `Next` | Your next steps |
| `Where am I? Ogham Farmlands, level 14` | What to do there, and any permanent reward you missed |
| Hover an item, press `Ctrl+C`, paste it | Wear it, check its price, or break it down |
| `45x Exalted Orb, 3 divine` | What it's worth |
| `I keep dying to Count Geonor` | The fix, starting with the cheapest |
| `Check my build` with a Path of Building code | What's different from your guide, most important first. See [Send your whole character](#already-playing-send-your-whole-character) |
| `Export my build` | The steps to get that code |
| A screenshot | It reads it |
| `Save` | Your updated character file |

---

## More than one character

You can have as many as you like. Each one has its own file and its own guide link.

- **Add one:** say `New character`, then give its name, class and guide link.
- **Change over:** say `Switch to Smashy`.
- **See them all:** say `My characters`.

Every reply starts with a tag such as `[Smashy · Warrior 24 · Act 2]`, so you always know who it's talking about.

💡 Use a separate chat for each character. It keeps things tidy and the answers sharper.

---

## Save your progress

A new chat only knows what's in the project's files. After each session:

1. Say `Save` and download the file, such as `character-smashy`. You may get two if you switched characters.
2. Upload it to the project's files. If the app offers **Replace**, choose it.
3. If you now see an old and a new copy, delete the older one. Check the new one is there first.

Downloaded it before? Your computer may call the new one `character-smashy (1)`. The highest number is the newest.

Some apps let the coach save the file itself. It will tell you when it has.

---

## Something's wrong

| Problem | Fix |
|---|---|
| It gives general advice and ignores my guide | Say `Lock on to my guide again`, with the link and the Build File |
| Claude can't see my GitHub repository | The app isn't installed on it. Do numbers 2 to 4 under **connect GitHub** in 3A-GitHub |
| It can't open the link | Normal for some pages. Attach the Build File, or a screenshot of the guide's tab for your level |
| It mixes up my characters | Say `Switch to NAME`. Use one chat per character |
| It forgot everything | You're outside the project, or you didn't save. Open the project, then say `My characters` |
| It says it can't run the tools | Claude: check **Code execution** in Step 3A. Other apps: carry on, it can still read items |
| It says my code is blank, or a level 1 character | You skipped an import button. Press **Passive Tree and Jewels**, then **Items and Skills**, then **Generate** a new code |
| My Path of Building code "can't be read" | It was cut off. Save the whole code in a text file and attach that |
| Prices look old | Ask `Search for today's price`. Always check before a trade |
| The guide doesn't show in the game | Check the folder in Step 5. If you use OneDrive, look in `OneDrive\Documents\My Games\Path of Exile 2\BuildPlanner` |
| The game was patched | Say `Check what the new patch changed for my build` |

---

## Stay safe

- The coach never needs your password, your `POESESSID`, or any login. Don't give them to anyone.
- Never buy currency for real money. It can get you banned.
- AI makes mistakes. Before you spend something valuable, check it in the game or on the guide.

---

## Optional extras

**Your own GitHub copy, with fresh prices.** See [README.md](README.md). You don't need it to play.

**Checked:** 22 Dec 2026. Button names change, so if one looks different, pick the closest match.
Claude: [projects](https://support.claude.com/en/articles/9519177-how-can-i-create-and-manage-projects), [GitHub](https://support.claude.com/en/articles/10167454-use-the-github-integration), [code execution](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude). ChatGPT: [projects](https://help.openai.com/en/articles/10169521-projects-in-chatgpt). GitHub: [download](https://docs.github.com/en/get-started/start-your-journey/downloading-files-from-github). Game: [Build Planner](https://www.pathofexile.com/developer/docs/game).
