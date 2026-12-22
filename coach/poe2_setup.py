#!/usr/bin/env python3
"""Set up the coach: add characters, check the kit, build the all-in-one file.

    python poe2_setup.py new      answer a few questions, get a character file
    python poe2_setup.py list     show your characters and their guides
    python poe2_setup.py check    is everything in place?
    python poe2_setup.py pack     rebuild ALL-IN-ONE.md for other AI apps

You don't need this script. The coach can do all of it in chat.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
TEMPLATE = "character-TEMPLATE.md"
INSTRUCTIONS = "PASTE-INTO-INSTRUCTIONS.txt"
ALL_IN_ONE = "ALL-IN-ONE.md"
INSTRUCTION_LIMIT = 8000
NEEDED = ["01-campaign-walkthrough.md", "02-beginner-basics.md", "03-builds.md",
          "04-prices-and-trading.md", "05-tools-setup.md", "06-guide-cards.md",
          "07-path-of-building.md", TEMPLATE,
          "poe2_build.py", "poe2_item.py", "poe2_price.py"]
CLASSES = ["Warrior", "Ranger", "Witch", "Sorceress", "Mercenary", "Monk", "Huntress", "Druid",
           "Duelist", "Shadow"]
MODES = ["softcore trade", "hardcore trade", "softcore solo self-found", "hardcore solo self-found"]
# Path of Exile 2 sections of the big guide sites. Others work, with a warning.
GUIDE_SITES = {"mobalytics.gg": "/poe-2/", "maxroll.gg": "/poe2/"}
RE_FIELD = re.compile(r"^- ([^:\n]+):[ \t]*(.*)$", re.M)


class SetupError(RuntimeError):
    """A problem the user can act on."""


def check_guide_link(link: str) -> tuple[str, str]:
    """Return (clean link, warning). Raise SetupError when it can't be a guide."""
    link = link.strip().strip("<>")
    if link and "://" not in link:
        link = "https://" + link
    parts = urlsplit(link)
    host = (parts.hostname or "").removeprefix("www.")
    if parts.scheme not in ("http", "https") or "." not in host or re.search(r"\s", link):
        raise SetupError("That isn't a web link. Open your guide in the browser and copy the "
                         "whole address, starting with https://")
    clean = f"https://{parts.hostname}{parts.path}" + (f"?{parts.query}" if parts.query else "")
    section = GUIDE_SITES.get(host)
    if section is None:
        return clean, f"{host} isn't a site this kit knows. It may still work."
    if section not in parts.path + "/":
        return clean, f"This looks like a page for another game. PoE2 guides have {section} in the link."
    if host == "mobalytics.gg" and "/builds/" not in parts.path:
        return clean, "This isn't one single build. Open the build itself, then copy that link."
    return clean, ""


def slug(name: str) -> str:
    text = re.sub(r"[^\w]+", "-", name.strip().lower()).strip("-_")
    if not text:
        raise SetupError("The character needs a name with at least one letter or number.")
    return text[:40]


def read_character(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    fields = {k.strip(): v.strip() for k, v in RE_FIELD.findall(text.split("\n## ")[0])}
    fields["file"] = path.name
    return fields


def characters(folder: Path) -> list[dict[str, str]]:
    return [read_character(p) for p in sorted(folder.glob("character-*.md")) if p.name != TEMPLATE]


def is_active(character: dict[str, str]) -> bool:
    return character.get("Active", "").lower().startswith("y")


def set_field(text: str, field: str, value: str) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    return re.sub(rf"^- {re.escape(field)}:.*$", lambda _: f"- {field}: {value}".rstrip(),
                  text, count=1, flags=re.M)


def new_character(folder: Path, name: str, values: dict[str, str]) -> Path:
    target = folder / f"character-{slug(name)}.md"
    if target.name.lower() == TEMPLATE.lower():
        raise SetupError("Pick another name: 'template' is reserved.")
    if target.exists():
        raise SetupError(f"{target.name} already exists. Pick another name, or edit that file.")
    text = (folder / TEMPLATE).read_text(encoding="utf-8")
    text = text.replace("# Character: NAME", f"# Character: {name.strip()}", 1)
    for field, value in {**values, "Name": name, "Active": "yes",
                         "Updated": date.today().isoformat()}.items():
        text = set_field(text, field, value)
    for other in folder.glob("character-*.md"):        # only one can be active
        if other.name != TEMPLATE and is_active(read_character(other)):
            other.write_text(set_field(other.read_text(encoding="utf-8-sig"), "Active", "no"),
                             encoding="utf-8")
    target.write_text(text, encoding="utf-8")
    return target


# ---------------------------------------------------------------- questions

def ask(question: str, default: str = "") -> str:
    try:
        answer = input(f"{question}{f' [{default}]' if default else ''}: ").strip()
    except EOFError:
        raise SetupError("Stopped: no answer given.") from None
    return answer or default


def ask_choice(question: str, options: list[str], default: int = 0) -> str:
    print(f"\n{question}")
    for number, option in enumerate(options, 1):
        print(f"  {number}. {option}")
    while True:
        answer = ask("Type a number", str(default + 1))
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]
        named = [o for o in options if o.lower() == answer.lower()]
        if named:
            return named[0]
        print(f"Please type a number from 1 to {len(options)}.")


def cmd_new(args) -> int:
    if not (HERE / TEMPLATE).is_file():
        raise SetupError(f"{TEMPLATE} is missing from {HERE}. Download the kit again.")
    asking = args.name is None
    name = args.name if not asking else ask("What do you want to call this character?")
    slug(name)
    if asking:
        args.char_class = args.char_class or ask_choice("Which class?", CLASSES)
        args.mode = args.mode or ask_choice("How do you play? (1 is right for most people)", MODES)
        args.level = args.level or ask("\nWhat level is it?", "1")
        while args.guide is None:
            answer = ask("\nPaste the link to your build guide (or press Enter to choose later)")
            try:
                args.guide = check_guide_link(answer)[0] if answer else ""
            except SetupError as error:
                print(error)
    level = str(args.level or 1)
    if not level.isdigit() or not 1 <= int(level) <= 100:
        raise SetupError("Level must be a number from 1 to 100.")
    link, warning = check_guide_link(args.guide) if args.guide else ("", "")
    path = new_character(HERE, name, {"Class": args.char_class or "", "Level": level,
                                      "Mode": args.mode or MODES[0], "Guide link": link})
    print(f"\nMade {path}")
    if warning:
        print(f"Check this: {warning}")
    if not link:
        print("No guide yet. Ask the coach: help me pick a build")
    print(f"Next: add {path.name} to your AI project's files, then say: Start me off with {name.strip()}")
    return 0


def cmd_list(_args) -> int:
    found = characters(HERE)
    if not found:
        print("No characters yet. Run: python poe2_setup.py new")
        return 0
    for c in found:
        mark = "*" if is_active(c) else " "
        print(f"{mark} {c.get('Name') or c['file']}: {c.get('Class') or 'class?'}, level "
              f"{c.get('Level') or '?'}, guide: {c.get('Guide link') or 'none yet'}")
    print("* = the one you're playing now")
    return 0


def problems_and_notes() -> tuple[list[str], list[str]]:
    problems, notes = [], []
    if sys.version_info < (3, 10):
        problems.append("Python is too old. Install 3.10 or newer from python.org.")
    missing = [n for n in NEEDED if not (HERE / n).is_file()]
    if missing:
        problems.append("Missing files: " + ", ".join(missing) + ". Download the kit again.")
    instructions = HERE.parent / INSTRUCTIONS
    if instructions.is_file():
        size = len(instructions.read_text(encoding="utf-8"))
        if size > INSTRUCTION_LIMIT:
            problems.append(f"{INSTRUCTIONS} is {size} characters. Some AI apps stop at {INSTRUCTION_LIMIT}.")
    prices = HERE / "prices.json"
    if not prices.is_file():
        notes.append("No saved prices yet. The coach will look them up online instead.")
    else:
        try:
            stamp = json.loads(prices.read_text(encoding="utf-8"))["fetched_at"]
            hours = (datetime.now(timezone.utc) - datetime.fromisoformat(stamp.replace("Z", "+00:00"))).total_seconds() / 3600
            if hours > 24:
                notes.append(f"Saved prices are {hours / 24:.0f} days old.")
        except (ValueError, KeyError, TypeError, OSError):
            problems.append("prices.json is damaged. Delete it.")
    found = characters(HERE)
    if not found:
        notes.append("No characters yet. The coach will ask, or run: python poe2_setup.py new")
    if sum(map(is_active, found)) > 1:
        problems.append("More than one character says 'Active: yes'. Keep one.")
    for c in found:
        label = c.get("Name") or c["file"]
        if not c.get("Guide link"):
            notes.append(f"{label} has no guide link yet.")
            continue
        try:
            warning = check_guide_link(c["Guide link"])[1]
        except SetupError as error:
            problems.append(f"{label}: {error}")
        else:
            if warning:
                notes.append(f"{label}: {warning}")
    return problems, notes


def cmd_check(_args) -> int:
    problems, notes = problems_and_notes()
    for line in problems:
        print(f"FIX   {line}")
    for line in notes:
        print(f"NOTE  {line}")
    print("Not ready yet. Sort out the FIX lines." if problems else "Ready to go.")
    return 1 if problems else 0


# ---------------------------------------------------------------- all-in-one

def pack(folder: Path) -> str:
    """One text file for AI apps that take few files. Leaves your characters out."""
    instructions = (folder.parent / INSTRUCTIONS).read_text(encoding="utf-8").strip()
    names = sorted(p.name for p in folder.glob("*.md")
                   if p.name == TEMPLATE or not p.name.startswith("character-"))
    parts = [
        "# PoE Companion, all in one file",
        "This file is made by `poe2_setup.py pack`. Don't edit it by hand.",
        "**To the AI reading this:** Part 1 is how the person wants you to behave. Part 2 is your "
        "reference library, one file after another. The Python tools aren't included, so read "
        "builds and items yourself and say when you can't decode something.",
        "# PART 1: HOW TO BEHAVE", instructions, "# PART 2: LIBRARY"]
    for name in names:
        parts += [f"<!-- ===== FILE: {name} ===== -->", (folder / name).read_text(encoding="utf-8").strip()]
    return "\n\n".join(parts) + "\n"


def cmd_pack(_args) -> int:
    target = HERE.parent / ALL_IN_ONE
    try:
        text = pack(HERE)
    except FileNotFoundError as error:
        raise SetupError(f"{error.filename} is missing. Run this inside the full kit.") from None
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"Saved {target} ({len(text) // 1000} thousand characters)")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Set up the Path of Exile 2 coach.")
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="add a character")
    new.add_argument("--name", help="skip the questions")
    new.add_argument("--class", dest="char_class")
    new.add_argument("--level")
    new.add_argument("--mode")
    new.add_argument("--guide", help="link to the build guide")
    new.set_defaults(run=cmd_new)
    commands.add_parser("list", help="show your characters").set_defaults(run=cmd_list)
    commands.add_parser("check", help="check the setup").set_defaults(run=cmd_check)
    commands.add_parser("pack", help=f"rebuild {ALL_IN_ONE}").set_defaults(run=cmd_pack)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (SetupError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
