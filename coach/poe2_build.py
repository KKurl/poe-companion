#!/usr/bin/env python3
"""poe2_build.py - read, compare, convert and install Path of Exile 2 builds.

Standard library only (Python 3.10+). Works on Windows, macOS, Linux and in a
Claude sandbox.

  python poe2_build.py show     mine.txt
  python poe2_build.py show     mine.txt --json
  python poe2_build.py diff     mine.txt guide.txt
  python poe2_build.py decode   mine.txt -o mine.xml
  python poe2_build.py encode   mine.xml -o mine.txt
  python poe2_build.py validate guide.build
  python poe2_build.py install  guide.build

An input can be: a file, "-" for stdin, a pasted Path of Building 2 code, or a
share link (pobb.in, poe.ninja, maxroll.gg, pob.codes, poe2db.tw).

It does NOT turn a Path of Building code into a .build file: that needs the
game's own passive and gem id tables. Path of Building 2 (v0.27+) does it
natively in Import/Export Build > "In-game build planner".
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

MAX_INPUT = 8 * 1024 * 1024       # raw input, before decompression
MAX_XML = 32 * 1024 * 1024        # after decompression (zip-bomb guard)
USER_AGENT = "poe-companion/1.0 (personal build helper)"
ROOT_TAG = "PathOfBuilding2"


class BuildError(Exception):
    """A problem worth explaining to the player in plain words."""


# --------------------------------------------------------------------------
# Reading input
# --------------------------------------------------------------------------
# (share link pattern, raw-code URL). Taken from PoB2's BuildSiteTools.lua.
_ID = r"([A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*)"
SHARE_SITES = [
    ("pobb.in", re.compile(rf"^https://pobb\.in/{_ID}/?$"), "https://pobb.in/pob/{}"),
    ("poe.ninja", re.compile(rf"^https://poe\.ninja/(?:poe2/)?pob/{_ID}/?$"),
     "https://poe.ninja/poe2/pob/raw/{}"),
    ("maxroll.gg", re.compile(rf"^https://maxroll\.gg/poe2/pob/{_ID}/?$"),
     "https://maxroll.gg/poe2/api/pob/{}"),
    ("pob.codes", re.compile(r"^https://pob\.codes/b/([A-Za-z0-9_-]+)/?$"),
     "https://api.pob.codes/{}/raw"),
    ("poe2db.tw", re.compile(rf"^https://poe2db\.tw/pob/{_ID}/?$"),
     "https://poe2db.tw/pob/{}/raw"),
]
ALLOWED_HOSTS = {"pobb.in", "poe.ninja", "maxroll.gg", "api.pob.codes", "poe2db.tw"}


def raw_url(link: str) -> str:
    """Map a share link to the URL holding its raw code. Unknown links raise."""
    clean = link.strip().split("#", 1)[0].split("?", 1)[0]
    for _, pattern, target in SHARE_SITES:
        match = pattern.match(clean)
        if match:
            return target.format(match.group(1))
    sites = ", ".join(name for name, _, _ in SHARE_SITES)
    if "mobalytics.gg" in clean:
        raise BuildError(
            "That is a Mobalytics guide page, not a build code. On the page use "
            "'Copy Code' under Path of Building Code, or 'Download Build File' under "
            "Build Planner Export, and give me that instead.")
    raise BuildError(f"I can't read that link. Supported share sites (https only): {sites}.")


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urllib.parse.urlsplit(newurl)
        if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
            raise BuildError("The share site redirected somewhere unexpected, so I stopped.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_code(link: str) -> str:
    url = raw_url(link)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.build_opener(_SafeRedirect).open(request, timeout=20) as reply:
            data = reply.read(MAX_INPUT + 1)
    except (urllib.error.URLError, OSError) as err:
        raise BuildError(
            f"I couldn't open {url} from here ({getattr(err, 'reason', err)}).\n"
            "Paste the code instead: open the link in your browser, press its Copy "
            "button, and paste the long text here (or save it as a .txt file).") from err
    if len(data) > MAX_INPUT:
        raise BuildError("That page is far too big to be a build code.")
    return data.decode("utf-8", "replace")


def read_source(source: str) -> str:
    """Turn a command-line argument into text: stdin, link, file or pasted code."""
    source = source.strip()
    if source == "-":
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")
        text = sys.stdin.read(MAX_INPUT + 1)
    elif re.match(r"^https?://", source, re.I):
        return fetch_code(source)
    else:
        path = Path(source)
        try:
            is_file = len(source) < 1024 and path.is_file()
        except (OSError, ValueError):
            is_file = False
        if is_file:
            if path.stat().st_size > MAX_INPUT:
                raise BuildError(f"{path.name} is too big to be a build.")
            raw = path.read_bytes()
            utf16 = raw.startswith((b"\xff\xfe", b"\xfe\xff"))     # PowerShell's ">" writes this
            text = raw.decode("utf-16" if utf16 else "utf-8-sig", errors="replace")
        elif len(source) < 100 and not source.startswith(("{", "<")):
            raise BuildError(f"No file called '{source}', and it is too short to be a build code.")
        else:
            text = source
    if len(text) > MAX_INPUT:
        raise BuildError("Input is too big to be a build.")
    text = text.strip().lstrip("\ufeff")
    if not text:
        raise BuildError("The input is empty.")
    if re.match(r"^https?://\S+$", text):     # a file or stdin holding just a link
        return fetch_code(text)
    return text


# --------------------------------------------------------------------------
# PoB code <-> XML
# --------------------------------------------------------------------------
def decode_code(code: str) -> str:
    """PoB code = URL-safe base64 of zlib-deflated XML."""
    compact = re.sub(r"\s+", "", code).replace("-", "+").replace("_", "/").rstrip("=")
    if not re.fullmatch(r"[A-Za-z0-9+/]+", compact):
        raise BuildError("That isn't a Path of Building code (it has characters a code never has).")
    try:
        blob = base64.b64decode(compact + "=" * (-len(compact) % 4), validate=True)
        engine = zlib.decompressobj()
        data = engine.decompress(blob, MAX_XML + 1)
    except (binascii.Error, ValueError, zlib.error) as err:
        raise BuildError("The code is damaged or incomplete. Copy the whole thing again; "
                         "a missing last character is enough to break it.") from err
    if len(data) > MAX_XML:
        raise BuildError("The code unpacks to something far too big to be a build. Refusing it.")
    if not engine.eof:
        raise BuildError("The code is cut off part-way. Copy the whole thing again.")
    return data.decode("utf-8", "replace")


def encode_xml(xml_text: str) -> str:
    packed = zlib.compress(xml_text.encode("utf-8"), 9)
    return base64.b64encode(packed).decode("ascii").replace("+", "-").replace("/", "_")


def parse_xml(xml_text: str) -> ET.Element:
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", xml_text, re.I):
        raise BuildError("This XML declares a DOCTYPE or ENTITY. Real builds never do, so I refused it.")
    # Control characters are illegal in XML 1.0 but can appear in pasted notes.
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", xml_text)
    try:
        root = ET.fromstring(cleaned)
    except ET.ParseError as err:
        raise BuildError(f"The build XML is not valid: {err}") from err
    if root.tag == "PathOfBuilding":
        raise BuildError("This is a Path of Exile 1 build. It can't be used for Path of Exile 2.")
    if root.tag != ROOT_TAG:
        raise BuildError(f"Expected a <{ROOT_TAG}> build but found <{root.tag}>.")
    return root


def detect(text: str) -> str:
    """Return 'build' (.build JSON), 'xml' or 'code'."""
    if text.startswith("{"):
        return "build"
    if text.startswith("<"):
        return "xml"
    return "code"


# --------------------------------------------------------------------------
# Summaries
# --------------------------------------------------------------------------
# (stat name in the PoB file, label, suffix). Order = display order.
KEY_STATS = [
    ("Life", "Life", ""), ("EnergyShield", "Energy shield", ""), ("Ward", "Runic Ward", ""),
    ("Mana", "Mana", ""), ("Spirit", "Spirit (total)", ""),
    ("SpiritUnreserved", "Spirit (free)", ""),
    ("FireResist", "Fire resistance", "%"), ("ColdResist", "Cold resistance", "%"),
    ("LightningResist", "Lightning resistance", "%"), ("ChaosResist", "Chaos resistance", "%"),
    ("Armour", "Armour", ""), ("Evasion", "Evasion", ""), ("DeflectChance", "Deflect chance", "%"),
    ("EffectiveBlockChance", "Block chance", "%"),
    ("PhysicalMaximumHitTaken", "Biggest physical hit survived", ""),
    ("TotalEHP", "Effective hit pool", ""),
    ("LifeRegenRecovery", "Life regen /s", ""), ("ManaRegenRecovery", "Mana regen /s", ""),
    ("FullDPS", "Full DPS", ""), ("CombinedDPS", "Combined DPS", ""),
    ("TotalDPS", "Hit DPS", ""), ("TotalDotDPS", "Damage-over-time DPS", ""),
    ("AverageDamage", "Average damage", ""), ("Speed", "Attacks/casts per second", ""),
    ("Str", "Strength", ""), ("Dex", "Dexterity", ""), ("Int", "Intelligence", ""),
]
STAT_LABEL = {key: (label, suffix) for key, label, suffix in KEY_STATS}
SLOT_IDS = {"Weapon1": "Weapon 1", "Offhand1": "Weapon 2", "Weapon2": "Weapon 1 Swap",
            "Offhand2": "Weapon 2 Swap", "Helm1": "Helmet", "BodyArmour1": "Body Armour",
            "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet", "Ring1": "Ring 1",
            "Ring2": "Ring 2", "Ring3": "Ring 3", "Belt1": "Belt", "Trinket1": "Trinket",
            "Weapon3": "Weapon 1 Set 3", "Offhand3": "Weapon 2 Set 3"}
ITEM_META = re.compile(
    r"^(?:(?:Rarity|Unique ID|Item Level|LevelReq|Quality|Sockets|Rune|Implicits|Crafted|Prefix|Suffix|"
    r"Catalyst|CatalystQuality|Base Type Id|Charm Slots|Spirit|Armour|Evasion|Energy Shield|Runic Ward|"
    r"League|Unreleased|Limited to|Radius|Source|Talisman Tier|Cluster Jewel [\w ]+|\w+BasePercentile|"
    r"(?:Selected |Has |Allow |Base )?(?:Alt |Base |Duplicate )*(?:Variants?|Version)(?: \w+)?)\s*:"
    r"|Requires (?:Class|Level)\b)", re.I)
ITEM_FLAGS = ("Corrupted", "Twice Corrupted", "Mirrored", "Sanctified")


def number(value: str | None) -> float | None:
    try:
        result = float(value) if value is not None else None
    except ValueError:
        return None
    return result if result is not None and result == result and abs(result) != float("inf") else None


def ids(text: str | None) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", text or "")]


def clean_text(text: str) -> str:
    """Drop PoB colour codes (^7, ^xRRGGBB)."""
    return re.sub(r"\^(x[0-9A-Fa-f]{6}|\d)", "", text)


def pick_active(parent: ET.Element | None, tag: str, active: str | None) -> ET.Element | None:
    """Skill sets and item sets are chosen by their id attribute."""
    if parent is None:
        return None
    options = parent.findall(tag)
    for option in options:
        if active and option.get("id") == active:
            return option
    return options[0] if options else None


def apply_roll(text: str, roll: float) -> str:
    """'(10-20)% increased X' with roll 0.5 -> '15% increased X'.

    Same formula as PoB2, but PoB also applies per-stat rounding, so the last digit can differ.
    """
    def value(match: re.Match[str]) -> str:
        low, high = match.group(1), match.group(2)
        result = float(low) + roll * (float(high) - float(low))
        return f"{result:.2f}".rstrip("0").rstrip(".") if "." in low + high else str(round(result))
    return re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", value, text)


def parse_item(raw: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in clean_text(raw).splitlines() if ln.strip()]
    item: dict[str, Any] = {"rarity": "", "name": "", "base": "", "mods": []}
    if not lines:
        return item
    if lines[0].lower().startswith("rarity:"):
        item["rarity"] = lines.pop(0).split(":", 1)[1].strip().title()
    if lines:
        item["name"] = lines.pop(0)
    if item["rarity"] in ("Rare", "Unique", "Relic") and lines and not ITEM_META.match(lines[0]):
        item["base"] = lines.pop(0)
    # Uniques carry every historical variant; keep only the lines for the selected one.
    chosen = {m.group(1) for ln in lines
              if (m := re.match(r"^Selected (?:Alt )?Variant(?: \w+)?: (\d+)$", ln))}
    for line in lines:
        if line in ITEM_FLAGS:
            item["corrupted" if "Corrupted" in line else line.lower()] = True
            continue
        variants = re.search(r"\{variant:([\d,]+)\}", line)
        if ITEM_META.match(line) or "{disabled}" in line or (
                variants and chosen and not chosen & set(variants.group(1).split(","))):
            continue
        roll = re.search(r"\{range:([\d.]+)\}", line)
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        if roll and number(roll.group(1)) is not None:
            text = apply_roll(text, float(roll.group(1)))
        if text:
            item["mods"].append(text)
    return item


def summarise_pob(root: ET.Element) -> dict[str, Any]:
    build = root.find("Build")
    if build is None:
        raise BuildError("The build has no <Build> section.")
    out: dict[str, Any] = {
        "kind": "pob", "name": "", "class": build.get("className") or "Unknown",
        "ascendancy": build.get("ascendClassName") or "None",
        "level": int(number(build.get("level")) or 0),
        "stats": {}, "skills": [], "gear": {}, "passives": [], "weapon_set_passives": {},
        "tree_version": "", "loadouts": {}, "notes": "",
    }
    for stat in build.findall("PlayerStat"):
        value = number(stat.get("value"))
        if stat.get("stat") and value is not None:
            out["stats"][stat.get("stat")] = value

    # Passive tree: activeSpec is a 1-based position, not an id.
    tree = root.find("Tree")
    specs = tree.findall("Spec") if tree is not None else []
    if specs:
        index = int(number(tree.get("activeSpec")) or 1) - 1
        spec = specs[index if 0 <= index < len(specs) else 0]
        out["passives"] = sorted(set(ids(spec.get("nodes"))))
        out["tree_version"] = (spec.get("treeVersion") or "").replace("_", ".")
        out["loadouts"]["trees"] = [clean_text(s.get("title") or "Default") for s in specs]
        for child in spec:
            if child.tag.startswith("WeaponSet"):
                out["weapon_set_passives"][child.tag[9:]] = sorted(ids(child.get("nodes")))

    skills = root.find("Skills")
    skill_set = pick_active(skills, "SkillSet", skills.get("activeSkillSet") if skills is not None else None)
    if skills is not None:
        out["loadouts"]["skill_sets"] = [clean_text(s.get("title") or "Default")
                                         for s in skills.findall("SkillSet")]
    main_group = int(number(build.get("mainSocketGroup")) or 0)
    position = 0
    for group in (skill_set.findall("Skill") if skill_set is not None else []):
        if group.get("removed") == "true":
            continue
        position += 1
        actives, supports = [], []
        for gem in group.findall("Gem"):
            entry = {"name": clean_text(gem.get("nameSpec") or gem.get("skillId") or "?"),
                     "id": gem.get("gemId") or "", "level": int(number(gem.get("level")) or 0),
                     "quality": int(number(gem.get("quality")) or 0),
                     "enabled": gem.get("enabled") != "false"}
            is_support = "/Support" in entry["id"] or (gem.get("skillId") or "").startswith("Support")
            (supports if is_support else actives).append(entry)
        if actives or supports:
            out["skills"].append({
                "label": clean_text(group.get("label") or ""), "slot": group.get("slot") or "",
                "enabled": group.get("enabled") != "false", "main": position == main_group,
                "granted_by_item": bool(group.get("source")),
                "actives": actives, "supports": supports})

    items = root.find("Items")
    if items is not None:
        catalogue = {i.get("id"): parse_item(i.text or "") for i in items.findall("Item")}
        item_set = pick_active(items, "ItemSet", items.get("activeItemSet"))
        out["loadouts"]["item_sets"] = [clean_text(s.get("title") or "Default")
                                        for s in items.findall("ItemSet")]
        for slot in (item_set.findall("Slot") if item_set is not None else []):
            item = catalogue.get(slot.get("itemId"))
            if item and slot.get("name"):
                out["gear"][slot.get("name")] = item
    notes = root.find("Notes")
    out["notes"] = clean_text((notes.text or "") if notes is not None else "").strip()
    return out


def strip_markup(text: str) -> str:
    """Game markup is <bold>{text}, possibly nested."""
    return re.sub(r"[{}]", "", re.sub(r"<[^<>{}]*>(?=\{)", "", text)).strip()


def gem_name(game_id: str) -> str:
    """Metadata/Items/Gems/SkillGemRollingSlam -> 'Rolling Slam'.

    A .build file has ids only, and an id can differ from the in-game name
    (SupportGemFirePenetration is shown as "Elemental Penetration" in game).
    """
    tail = re.sub(r"^(SkillGem|SupportGem|Support)", "", game_id.rsplit("/", 1)[-1])
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", tail) or game_id


def level_range(entry: dict[str, Any]) -> list[int] | None:
    value = entry.get("level_interval")
    if isinstance(value, list):
        return value
    return [value] if isinstance(value, int) else None


def summarise_build(data: dict[str, Any]) -> dict[str, Any]:
    def as_dict(entry: Any) -> dict[str, Any]:
        return entry if isinstance(entry, dict) else {"id": str(entry)}

    def gem(entry: Any) -> dict[str, Any]:
        info = as_dict(entry)
        return {"name": gem_name(str(info.get("id", "?"))), "id": str(info.get("id", "")), "level": 0,
                "quality": 0, "enabled": True, "levels": level_range(info),
                "note": strip_markup(str(info.get("additional_text", "")))}

    out: dict[str, Any] = {
        "kind": "build", "name": strip_markup(str(data.get("name", ""))), "class": "",
        "ascendancy": str(data.get("ascendancy", "")) or "None", "level": 0, "stats": {},
        "skills": [], "gear": {}, "passives": [], "weapon_set_passives": {}, "tree_version": "",
        "loadouts": {}, "notes": strip_markup(str(data.get("description", ""))),
        "author": str(data.get("author", "")), "link": str(data.get("link", ""))}
    for entry in data.get("passives") or []:
        info = as_dict(entry)
        out["passives"].append(str(info.get("id", "")))
        if info.get("weapon_set"):
            out["weapon_set_passives"].setdefault(str(info["weapon_set"]), []).append(str(info.get("id")))
    for entry in data.get("skills") or []:
        supports = as_dict(entry).get("support_skills") or []
        out["skills"].append({"label": "", "slot": "", "enabled": True, "main": False,
                              "granted_by_item": False, "actives": [gem(entry)],
                              "supports": [gem(s) for s in supports]})
    for entry in data.get("inventory_slots") or []:
        info = as_dict(entry)
        inventory, column = str(info.get("inventory_id", "?")), info.get("slot_x") or 0
        slot = SLOT_IDS.get(inventory, inventory)
        if inventory == "Flask1" and isinstance(column, int):
            slot = f"Flask {column + 1}" if column < 2 else f"Charm {column - 1}"
        text = strip_markup(str(info.get("additional_text", "")))
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        unique = str(info.get("unique_name", ""))
        item = {"rarity": "Unique" if unique else "", "name": unique or "Guide note", "base": "",
                "mods": lines, "levels": level_range(info)}
        key, copy = slot, 2
        while key in out["gear"]:             # several level ranges can share a slot
            key, copy = f"{slot} (option {copy})", copy + 1
        out["gear"][key] = item
    return out


def load(source: str) -> dict[str, Any]:
    text = read_source(source)
    kind = detect(text)
    if kind == "build":
        data, problems = check_build_text(text)
        if data is None:
            raise BuildError("; ".join(problems))
        try:
            return summarise_build(data)
        except (TypeError, AttributeError, ValueError, OverflowError):
            raise BuildError("This .build file is damaged. Problems found:\n  - "
                             + "\n  - ".join(problems or ["unexpected structure"])) from None
    return summarise_pob(parse_xml(text if kind == "xml" else decode_code(text)))


# --------------------------------------------------------------------------
# Printing
# --------------------------------------------------------------------------
def fmt(value: float, suffix: str = "") -> str:
    if abs(value) >= 100 or value == int(value):
        return f"{value:,.0f}{suffix}"
    return f"{value:,.2f}".rstrip("0").rstrip(".") + suffix


def gem_line(gem: dict[str, Any]) -> str:
    extra = []
    if gem.get("level"):
        extra.append(f"level {gem['level']}")
    if gem.get("quality"):
        extra.append(f"{gem['quality']}% quality")
    if gem.get("levels"):
        extra.append("character level " + "-".join(map(str, gem["levels"])))
    if not gem.get("enabled", True):
        extra.append("off")
    return gem["name"] + (f" ({', '.join(extra)})" if extra else "")


def import_warnings(info: dict[str, Any]) -> list[str]:
    """Spot a PoB code made before the character was imported."""
    if info["kind"] != "pob":
        return []
    missing, buttons = [], []
    if len(info["passives"]) <= 1:      # a new build holds only the class start node
        missing.append("passives")
        buttons.append("'Passive Tree and Jewels'")
    if not info["gear"] and not info["skills"]:
        missing.append("gear or skills")
        buttons.append("'Items and Skills'")
    if not missing:
        return []
    return [f"NOT IMPORTED: this code has no {' and no '.join(missing)}. In Path of Building 2, open "
            f"Import/Export Build, pick your character, press {', then '.join(buttons)}, "
            "then Generate a new code."]


def render_show(info: dict[str, Any]) -> str:
    lines: list[str] = []
    title = info["name"] or f"{info['class']} build"
    lines.append(f"# {title}")
    if info["kind"] == "pob":
        lines.append(f"Class: {info['class']}   Ascendancy: {info['ascendancy']}   Level: {info['level']}")
    else:
        lines.append(f"In-game Build Planner file. Ascendancy id: {info['ascendancy']}")
        if info.get("author"):
            lines.append(f"Author: {info['author']}")
        if info.get("link"):
            lines.append(f"Link: {info['link']}")
    lines += [f"! {w}" for w in import_warnings(info)]
    if info["tree_version"]:
        lines.append(f"Passive tree version: {info['tree_version']}")
    for label, names in info["loadouts"].items():
        if len(names) > 1:
            lines.append(f"{label.replace('_', ' ').capitalize()}: {', '.join(names)}")
    if info["stats"]:
        lines += ["", "## Key stats"]
        for key, label, suffix in KEY_STATS:
            if key in info["stats"]:
                lines.append(f"- {label}: {fmt(info['stats'][key], suffix)}")
        warnings = [f"{label} is {fmt(info['stats'][key], '%')}, below the 75% cap"
                    for key, label, _ in KEY_STATS
                    if key in ("FireResist", "ColdResist", "LightningResist")
                    and key in info["stats"] and info["stats"][key] < 75]
        lines += [f"  ! {w}" for w in warnings]
    lines += ["", f"## Passives: {len(info['passives'])} allocated nodes in the file"]
    for number_, nodes in sorted(info["weapon_set_passives"].items()):
        lines.append(f"- Weapon set {number_} only: {len(nodes)}")
    lines += ["", "## Skills"]
    for skill in info["skills"]:
        head = " + ".join(gem_line(g) for g in skill["actives"]) or skill["label"] or "(supports only)"
        tags = [t for t, on in (("MAIN", skill["main"]), ("off", not skill["enabled"]),
                                ("from an item", skill["granted_by_item"])) if on]
        lines.append(f"- {head}" + (f" [{', '.join(tags)}]" if tags else ""))
        if skill["supports"]:
            lines.append("    supports: " + ", ".join(gem_line(g) for g in skill["supports"]))
    if not info["skills"]:
        lines.append("- none in the file")
    elif info["kind"] == "build":
        lines.append("  (names are worked out from the file's internal ids, so a few differ from the in-game name)")
    lines += ["", "## Gear"]
    for slot, item in info["gear"].items():
        base = f", {item['base']}" if item["base"] else ""
        rarity = f" [{item['rarity']}]" if item["rarity"] else ""
        when = f" (character level {'-'.join(map(str, item['levels']))})" if item.get("levels") else ""
        lines.append(f"- {slot}: {item['name']}{base}{rarity}{when}")
        lines += [f"    {mod}" for mod in item["mods"]]
    if not info["gear"]:
        lines.append("- none in the file")
    if info["notes"]:
        lines += ["", "## Notes", info["notes"]]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Diff
# --------------------------------------------------------------------------
def gem_key(gem: dict[str, Any]) -> str:
    return gem["id"].rsplit("/", 1)[-1].lower() if gem["id"] else gem["name"].lower()


def timing(entry: dict[str, Any], level: int) -> str:
    """Is a guide entry meant for this character level? 'now', 'later' or 'past'."""
    span = entry.get("levels")
    if not span or not level:
        return "now"
    if level < span[0]:
        return "later"
    return "past" if len(span) > 1 and level > span[1] else "now"


def at_level(guide: dict[str, Any], level: int) -> tuple[dict[str, Any], list[str]]:
    """Keep only what a .build file wants at this level, and list what comes later."""
    later: list[str] = []

    def keep(entry: dict[str, Any], label: str) -> bool:
        when = timing(entry, level)
        if when == "later":
            later.append(f"{label} (level {entry['levels'][0]})")
        return when == "now"

    skills = []
    for skill in guide["skills"]:
        actives = [g for g in skill["actives"] if keep(g, g["name"])]
        if actives:
            name = actives[0]["name"]
            skills.append({**skill, "actives": actives, "supports": [
                g for g in skill["supports"] if keep(g, f"{g['name']} on {name}")]})
    gear: dict[str, Any] = {}
    for slot, item in guide["gear"].items():
        plain = re.sub(r" \(option \d+\)$", "", slot)
        if keep(item, f"{plain}: {item['name']}"):
            gear[slot if plain in gear else plain] = item
    return {**guide, "skills": skills, "gear": gear}, later


def diff(mine: dict[str, Any], guide: dict[str, Any]) -> dict[str, Any]:
    guide, later = at_level(guide, mine["level"])
    out: dict[str, Any] = {"mine": {k: mine[k] for k in ("class", "ascendancy", "level")},
                           "guide": {k: guide[k] for k in ("class", "ascendancy", "level")},
                           "warnings": import_warnings(mine), "later": later}
    same_kind = mine["kind"] == guide["kind"]
    if same_kind:
        if mine["class"] != guide["class"]:
            out["warnings"].append(f"Different classes: you are {mine['class']}, the guide is {guide['class']}.")
        elif mine["ascendancy"] != guide["ascendancy"]:
            out["warnings"].append(f"Different ascendancies: yours is {mine['ascendancy']}, "
                                   f"the guide's is {guide['ascendancy']}.")
        if mine["tree_version"] != guide["tree_version"]:
            out["warnings"].append(f"Different passive tree versions ({mine['tree_version'] or '?'} vs "
                                   f"{guide['tree_version'] or '?'}): passive differences may be misleading.")
        have, want = set(mine["passives"]), set(guide["passives"])
        out["passives"] = {"matching": len(have & want), "missing": sorted(want - have),
                           "extra": sorted(have - want)}
    else:
        out["passives"] = None
        out["warnings"].append(
            "One input is a PoB build and the other a .build file. They number passives differently, so "
            "passives were not compared. In Path of Building 2 use 'Import Tree' on the .build, then "
            "Generate a code and compare that.")
    if mine["level"] and guide["level"] and guide["level"] - mine["level"] >= 10:
        out["warnings"].append(f"The guide is level {guide['level']} and you are {mine['level']}. Compare with "
                               "the guide's levelling version if it has one; you are not behind.")

    def groups(info: dict[str, Any]) -> dict[str, tuple[str, dict[str, str]]]:
        found: dict[str, tuple[str, dict[str, str]]] = {}
        for skill in info["skills"]:
            if not skill["enabled"] or not skill["actives"]:
                continue
            supports = {gem_key(g): g["name"] for g in skill["supports"] if g["enabled"]}
            for active in skill["actives"]:
                name, existing = found.get(gem_key(active), (active["name"], {}))
                found[gem_key(active)] = (name, {**existing, **supports})
        return found

    a, b = groups(mine), groups(guide)
    out["skills"] = {"missing": [b[k][0] for k in b if k not in a],
                     "extra": [a[k][0] for k in a if k not in b], "supports": []}
    for key in b:
        if key in a:
            missing = [n for k, n in b[key][1].items() if k not in a[key][1]]
            extra = [n for k, n in a[key][1].items() if k not in b[key][1]]
            if missing or extra:
                out["skills"]["supports"].append({"skill": b[key][0], "missing": missing, "extra": extra})

    out["gear"] = []
    for slot in list(dict.fromkeys([*guide["gear"], *mine["gear"]])):
        g, m = guide["gear"].get(slot), mine["gear"].get(slot)
        if g and not m:
            out["gear"].append({"slot": slot, "status": "empty", "mine": "", "guide": g["name"], "guide_mods": g["mods"]})
        elif g and m and (g["name"], g["base"]) != (m["name"], m["base"]):
            out["gear"].append({"slot": slot, "status": "different",
                                "mine": m["name"], "guide": g["name"], "guide_mods": g["mods"]})
    out["stats"] = []
    for key, label, suffix in KEY_STATS:
        if key in guide["stats"] and key in mine["stats"]:
            m, g = mine["stats"][key], guide["stats"][key]
            out["stats"].append({"stat": key, "label": label, "suffix": suffix,
                                 "mine": m, "guide": g, "gap": m - g})
    return out


def render_diff(result: dict[str, Any], full: bool = False) -> str:
    lines = ["# You vs the guide",
             f"You:   {result['mine']['class']} / {result['mine']['ascendancy']} / level {result['mine']['level'] or '?'}",
             f"Guide: {result['guide']['class']} / {result['guide']['ascendancy']} / level {result['guide']['level'] or '?'}"]
    lines += [f"! {w}" for w in result["warnings"]]
    if result["stats"]:
        lines += ["", "## Stats (you / guide / gap)"]
        for row in result["stats"]:
            sign = "+" if row["gap"] > 0 else ""
            lines.append(f"- {row['label']}: {fmt(row['mine'], row['suffix'])} / "
                         f"{fmt(row['guide'], row['suffix'])} / {sign}{fmt(row['gap'], row['suffix'])}")
    lines += ["", "## Skills"]
    skills = result["skills"]
    if skills["missing"]:
        lines.append("- You don't have: " + ", ".join(skills["missing"]))
    for row in skills["supports"]:
        if row["missing"]:
            lines.append(f"- {row['skill']}: add support " + ", ".join(row["missing"]))
        if row["extra"]:
            lines.append(f"- {row['skill']}: guide doesn't use " + ", ".join(row["extra"]))
    if skills["extra"]:
        lines.append("- Only you use: " + ", ".join(skills["extra"]))
    if lines[-1] == "## Skills":
        lines.append("- same skills and supports")
    if result["later"]:
        lines.append("- Later, not yet: " + ", ".join(result["later"]))
    passives = result["passives"]
    if passives is not None:
        lines += ["", "## Passives",
                  f"- {passives['matching']} match, {len(passives['missing'])} missing, {len(passives['extra'])} not in the guide"]
        for label in ("missing", "extra"):
            if passives[label]:
                shown = passives[label] if full else passives[label][:40]
                more = len(passives[label]) - len(shown)
                lines.append(f"- {label} ids: " + ", ".join(map(str, shown)) + (f" (+{more} more, use --full)" if more else ""))
    lines += ["", "## Gear slots that differ"]
    for row in result["gear"]:
        mine = row["mine"] or "EMPTY"
        lines.append(f"- {row['slot']}: you {mine} -> guide {row['guide']}")
        lines += [f"    {mod}" for mod in row["guide_mods"]]
    if not result["gear"]:
        lines.append("- none")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Official .build files (pathofexile.com/developer/docs/game, version 1)
# --------------------------------------------------------------------------
BUILD_FIELDS = {"name": "string", "author": "string", "link": "string", "description": "string",
                "ascendancy": "string", "passives": "passive list", "skills": "skill list",
                "inventory_slots": "slot list"}
PASSIVE_FIELDS = {"id": "string", "level_interval": "level", "weapon_set": "weapon set",
                  "additional_text": "string"}
SUPPORT_FIELDS = {"id": "string", "level_interval": "level", "additional_text": "string"}
SKILL_FIELDS = {**SUPPORT_FIELDS, "support_skills": "support list"}
SLOT_FIELDS = {"inventory_id": "string", "slot_x": "uint", "slot_y": "uint", "level_interval": "level",
               "unique_name": "string", "additional_text": "string"}


def is_uint(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _check(where: str, value: Any, kind: str, problems: list[str]) -> None:
    lists = {"passive list": (PASSIVE_FIELDS, "id", True), "skill list": (SKILL_FIELDS, "id", True),
             "support list": (SUPPORT_FIELDS, "id", True), "slot list": (SLOT_FIELDS, "inventory_id", False)}
    if kind == "string":
        if not isinstance(value, str):
            problems.append(f"{where}: must be text, found {type(value).__name__}")
    elif kind == "uint":
        if not is_uint(value):
            problems.append(f"{where}: must be a whole number, 0 or more")
    elif kind == "weapon set":
        # GGG documents 0 to 2, but Path of Building 2 v0.27 also exports 3.
        if not is_uint(value) or value > 3:
            problems.append(f"{where}: must be 0, 1, 2 or 3")
    elif kind == "level":
        pair = value if isinstance(value, list) else [value]
        if not pair or not all(is_uint(v) for v in pair) or len(pair) > 2:
            problems.append(f"{where}: must be a level such as 20, or a range such as [0, 100]")
        elif len(pair) == 2 and pair[0] > pair[1]:
            problems.append(f"{where}: range runs backwards ({pair[0]} to {pair[1]})")
    else:
        fields, required, allow_string = lists[kind]
        if not isinstance(value, list):
            problems.append(f"{where}: must be a list, written with [ ]")
            return
        for index, entry in enumerate(value):
            spot = f"{where}[{index}]"
            if isinstance(entry, str) and allow_string:
                if not entry.strip():
                    problems.append(f"{spot}: empty id")
            elif isinstance(entry, dict):
                _check_object(spot, entry, fields, required, problems)
            else:
                problems.append(f"{spot}: must be {'an id or ' if allow_string else ''}an object, written with {{ }}")


def _check_object(where: str, value: dict[str, Any], fields: dict[str, str], required: str,
                  problems: list[str]) -> None:
    prefix = f"{where}." if where else ""
    if required not in value:
        problems.append(f"{prefix}{required}: missing (required)")
    elif isinstance(value[required], str) and not value[required].strip():
        problems.append(f"{prefix}{required}: is empty")
    for key, inner in value.items():
        if key in fields:
            _check(prefix + key, inner, fields[key], problems)
        else:
            problems.append(f"{prefix}{key}: not a field in the official format")


def check_build(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["The file must hold a single object, written with { }"]
    problems: list[str] = []
    _check_object("", data, BUILD_FIELDS, "name", problems)
    return problems


def check_build_text(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        return None, [f"Not valid JSON: {err.msg} at line {err.lineno}, column {err.colno}"]
    except (RecursionError, ValueError):
        return None, ["Not a build: the JSON is nested absurdly deep or holds an absurd number"]
    if not isinstance(data, dict):
        return None, ["The file must hold a single object, written with { }"]
    return data, check_build(data)


# --------------------------------------------------------------------------
# Installing into the game's BuildPlanner folder
# --------------------------------------------------------------------------
def planner_candidates(env: dict[str, str] | None = None, home: Path | None = None) -> list[Path]:
    env = dict(os.environ) if env is None else env
    home = home or Path(env.get("USERPROFILE") or Path.home())
    tail = Path("My Games") / "Path of Exile 2"
    roots = [home / "Documents"]
    for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if env.get(key):
            roots.append(Path(env[key]) / "Documents")
    roots.append(home / "OneDrive" / "Documents")
    # Steam Deck (Proton), per GGG's docs.
    roots.append(home / ".local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents")
    return list(dict.fromkeys(root / tail for root in roots))


def find_planner_dir(candidates: list[Path]) -> Path:
    """Prefer an existing BuildPlanner folder, then an existing game folder."""
    for game in candidates:
        if (game / "BuildPlanner").is_dir():
            return game / "BuildPlanner"
    for game in candidates:
        if game.is_dir():
            return game / "BuildPlanner"
    raise BuildError("I couldn't find the Path of Exile 2 folder in Documents. Start the game once so it "
                     "creates it, or pass the folder yourself with --dir.")


def install(source: str, directory: str | None, force: bool) -> Path:
    path = Path(source)
    if not path.is_file():
        raise BuildError(f"No file called '{source}'. install needs a .build file you downloaded.")
    text = read_source(source)
    if detect(text) != "build":
        raise BuildError("That's a Path of Building code, not a .build file. Open it in Path of Building 2, go to "
                         "Import/Export Build > In-game build planner, and press 'Export Selected Sets'.")
    data, problems = check_build_text(text)
    if data is None or problems:
        raise BuildError("Not installed. Problems found:\n  - " + "\n  - ".join(problems))
    if directory:
        target_dir = Path(directory).expanduser()
        if not target_dir.is_dir():
            raise BuildError(f"The folder {target_dir} doesn't exist.")
    else:
        target_dir = find_planner_dir(planner_candidates())
        target_dir.mkdir(exist_ok=True)
    stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", path.stem).strip(" .") or "build"
    target = target_dir / f"{stem}.build"
    if target.exists() and not force:
        raise BuildError(f"{target} already exists. Add --force to replace it, or rename your file.")
    target.write_text(text, encoding="utf-8")
    return target


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------
def write_out(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"Saved {output}")
    else:
        print(text)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles
    parser = argparse.ArgumentParser(description="Read, compare, convert and install Path of Exile 2 builds.")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("show", help="plain-English summary of a build")
    p.add_argument("source")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p = commands.add_parser("diff", help="compare your build with a guide's")
    p.add_argument("mine")
    p.add_argument("guide")
    p.add_argument("--json", action="store_true")
    p.add_argument("--full", action="store_true", help="list every passive id")
    p = commands.add_parser("decode", help="PoB code or link -> XML")
    p.add_argument("source")
    p.add_argument("-o", "--output")
    p = commands.add_parser("encode", help="PoB XML -> code you can paste into Path of Building 2")
    p.add_argument("source")
    p.add_argument("-o", "--output")
    p = commands.add_parser("validate", help="check a .build file against the official format")
    p.add_argument("source")
    p = commands.add_parser("install", help="copy a .build file into the game's BuildPlanner folder")
    p.add_argument("source")
    p.add_argument("--dir", help="BuildPlanner folder, if it isn't in the usual place")
    p.add_argument("--force", action="store_true", help="replace an existing file")
    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            info = load(args.source)
            print(json.dumps(info, indent=2, ensure_ascii=False) if args.json else render_show(info))
        elif args.command == "diff":
            if args.mine == args.guide == "-":
                raise BuildError("Only one side can come from stdin.")
            result = diff(load(args.mine), load(args.guide))
            print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else render_diff(result, args.full))
        elif args.command == "decode":
            text = read_source(args.source)
            if detect(text) != "code":
                raise BuildError("That is already readable text, not a code. Nothing to decode.")
            xml_text = decode_code(text)
            parse_xml(xml_text)
            write_out(xml_text, args.output)
        elif args.command == "encode":
            text = read_source(args.source)
            if detect(text) != "xml":
                raise BuildError("encode needs a Path of Building XML file.")
            parse_xml(text)
            write_out(encode_xml(text), args.output)
        elif args.command == "validate":
            text = read_source(args.source)
            if detect(text) != "build":
                raise BuildError("That's not a .build file (those are JSON and start with '{').")
            data, problems = check_build_text(text)
            if problems:
                print(f"INVALID: {len(problems)} problem(s)")
                print("\n".join(f"  - {problem}" for problem in problems))
                return 1
            counts = [f"{len(data.get(k) or [])} {k.replace('_', ' ')}" for k in ("passives", "skills", "inventory_slots")]
            print(f"VALID: '{data['name']}' ({', '.join(counts)})")
            print("This checks the format only. Ids from an older patch can still fail to show up in game.")
        elif args.command == "install":
            print(f"Installed: {install(args.source, args.dir, args.force)}")
            print("In game: open the Passive Skill Tree, click Build Planner (top left), and pick it from the list.")
    except (BuildError, OSError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
