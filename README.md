# PoE Companion

A Path of Exile 2 coach for complete beginners. It runs inside Claude, ChatGPT, or almost any other AI app.

- **Follows your build.** Give it a Mobalytics link and it coaches you on that exact guide.
- **Holds your hand** through Acts 1 to 6, one step at a time.
- **Checks your items and prices.** Copy an item in the game and paste it.
- **Reads your whole character.** Export it from [Path of Building 2](coach/07-path-of-building.md) and get the 3 fixes that matter most.
- **Handles several characters**, each with its own guide.

## 👉 New here? Open [START-HERE.md](START-HERE.md)

No coding. About 10 minutes.

## What's in the folder

| File | What it's for |
|---|---|
| `START-HERE.md` | Setup, step by step |
| `PASTE-INTO-INSTRUCTIONS.txt` | Paste this into your AI project's instructions |
| `coach/` | Upload everything in here to your AI project |
| `coach/07-path-of-building.md` | Import and export with Path of Building 2, step by step |
| `ALL-IN-ONE.md` | The same knowledge in one file, for apps that take few files |
| `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` | For coding agents. You can ignore them |

## Put it on your own GitHub (optional)

Do this to share the kit with friends, or to get prices that refresh by themselves. You don't need it to play.

**Without git**
1. On GitHub, click **New repository**, name it `poe-companion`, leave the rest empty, and create it.
2. Choose **uploading an existing file** and drag in everything from this folder. **Leave out your own characters:** every `character-` file except `character-TEMPLATE`, and your build files.
3. The hidden `.github` folder may not come along. If so, prices won't refresh by themselves. Everything else works.

**With git** (this skips your character and build files for you)
```
git init -b main
git add -A
git commit -m "First version"
git remote add origin https://github.com/YOUR-NAME/poe-companion.git
git push -u origin main
```

**Automatic prices**
1. Open **Actions > Update prices > Run workflow**. It saves `coach/prices.json`, then repeats every 6 hours. If the push step fails, allow write access under **Settings > Actions > General > Workflow permissions**.
2. Connect the repo to Claude: follow [3A-GitHub in START-HERE](START-HERE.md#3a-github-claude-with-your-own-github-copy). Do that instead of uploading those files by hand, not as well.

**Sharing with friends:** make the repo public and send them the link. They start at `START-HERE.md`.

## The helper scripts (optional)

The coach runs these for you. You can also run them yourself with Python 3.10 or newer, from inside `coach`:

```
python poe2_setup.py new                      add a character by answering questions
python poe2_setup.py check                    is everything in place?
python poe2_build.py diff mine.txt guide.txt  compare your build with the guide
python poe2_item.py item.txt                  explain an item
python poe2_price.py update --contact YOU     download prices (YOU = your email)
python poe2_price.py find "divine orb"        look up a price
```

If you change a file in `coach` or the instructions, go back to the main folder and run `python coach/poe2_setup.py pack` to rebuild `ALL-IN-ONE.md`. Tests, also from the main folder: `python -m unittest discover -s tests`

## Good to know

- **No automatic stash import.** The game's official stash feature for outside apps covers only Path of Exile 1. Copy items with `Ctrl+C` instead.
- **Rare items have no fixed price.** The coach tells you what to search for.
- Game facts were checked on 22 December 2026 for patch 1.0.0c.
- Fan project. Not affiliated with Grinding Gear Games or Mobalytics. Builds belong to their authors, and each one is linked.
