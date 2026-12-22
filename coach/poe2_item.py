#!/usr/bin/env python3
"""Read Path of Exile 2 item text and explain it in plain language.

In game: hover an item, press Ctrl+C (or Ctrl+Alt+C for tiers and roll ranges),
then paste the text into a file or straight into this tool.

    python poe2_item.py item.txt          summary of every item in the file
    python poe2_item.py --json item.txt   the same as JSON
    python poe2_item.py                   reads pasted text from stdin

The verdict is a rule of thumb for beginners. It is NOT a price.
Standard library only. English game client only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SEPARATOR = "--------"
ZERO_WIDTH_SPACE = "\u200b"
CANNOT_USE = "You cannot use this item"
EM_DASH = "\u2014"
# Older Windows consoles turn the long dash into "?" or a similar character.
RE_DASH = re.compile(rf"\s[{EM_DASH}\u2013\ufffd?-]\s")
RE_UNSCALABLE = re.compile(rf"\s[{EM_DASH}\u2013\ufffd?-]\sUnscalable Value$")

MOD_SUFFIXES = {
    " (implicit)": "implicit",
    " (enchant)": "enchant",
    " (rune)": "rune",
    " (added rune)": "rune",
    " (crafted)": "crafted",
    " (fractured)": "fractured",
    " (desecrated)": "desecrated",
}
FLAG_LINES = {
    "Corrupted": "corrupted",
    "Twice Corrupted": "corrupted",
    "Mirrored": "mirrored",
    "Sanctified": "sanctified",
    "Unmodifiable": "unmodifiable",
    "Fractured Item": "fractured",
}
RE_UNIDENTIFIED = re.compile(r"^Unidentified(?:\s*\(Tier\s*(\d+)\))?$")
RE_MOD_HEADER = re.compile(
    r'^(?P<type>[^"]+?)(?:\s+"(?P<name>[^"]*)")?'
    r"(?:\s*\(Tier: (?P<tier>\d+)\))?(?:\s*\(Rank: (?P<rank>\d+)\))?$"
)
# "+161(150-174) to maximum Life" -> value 161, range 150 to 174
RE_ROLL = re.compile(r"([+-]?\d[\d,]*(?:\.\d+)?)\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")
RE_REQUIRES = re.compile(
    r"(?:(?P<level>Level)[: ]+(?P<lvl>\d+))"
    r"|(?:(?P<num>\d+)[^\d,]*?\b(?P<attr>Strength|Dexterity|Intelligence|Str|Dex|Int)\b)"
)
RE_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
RE_DAMAGE_RANGE = re.compile(r"([\d,]+)-([\d,]+)")

ALWAYS_KEEP_CLASSES = {
    "Waystones": "opens endgame maps",
    "Tablet": "adds content to endgame maps",
    "Uncut Skill Gems": "becomes a skill of your choice",
    "Uncut Spirit Gems": "becomes a permanent buff of your choice",
    "Uncut Support Gems": "becomes a support gem of your choice",
}
COMPARE_ONLY_CLASSES = {"Life Flasks", "Mana Flasks", "Charms", "Jewels", "Relics"}
ENDGAME_ITEM_LEVEL = 65

# (label, pattern, minimum value for "good" at endgame item levels)
GOOD_MODS = [
    ("life", r"^\+([\d.]+) to maximum Life$", 80),
    ("energy shield", r"^\+([\d.]+) to maximum Energy Shield$", 50),
    ("movement speed", r"^([\d.]+)% increased Movement Speed$", 25),
    ("spirit", r"^\+([\d.]+) to Spirit$", 30),
    ("spirit", r"^([\d.]+)% increased Spirit$", 40),
    ("skill levels", r"^\+([\d.]+) to Level of all .*Skills$", 2),
    ("item rarity", r"^([\d.]+)% increased Rarity of Items found$", 12),
    ("chaos resistance", r"^\+([\d.]+)% to Chaos Resistance$", 15),
    ("attack speed", r"^([\d.]+)% increased Attack Speed$", 14),
    ("cast speed", r"^([\d.]+)% increased Cast Speed$", 16),
    ("critical hits", r"^\+([\d.]+)% to Critical (?:Hit Chance|Damage Bonus)$", 3),
    ("spell damage", r"^([\d.]+)% increased Spell Damage$", 70),
    ("physical damage", r"^([\d.]+)% increased Physical Damage$", 110),
    ("extra damage", r"^Gain ([\d.]+)% of Damage as Extra .* Damage$", 20),
]
GOOD_MODS = [(label, re.compile(p), minimum) for label, p, minimum in GOOD_MODS]
RE_FILLER = re.compile(r"Light Radius|Attribute Requirements|Accuracy Rating|Stun Threshold")
RE_RESIST = re.compile(r"^\+([\d.]+)% to (.+?) Resistances?$")


class ItemError(ValueError):
    """The text is not something this tool can read."""


# ---------------------------------------------------------------- parsing

def decode_text(raw: bytes) -> str:
    """Windows tools save text in several encodings. Accept the common ones."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_input(source: str) -> str:
    """Read a file, or stdin when the source is '-'."""
    if source != "-":
        return decode_text(Path(source).read_bytes())
    if hasattr(sys.stdin, "buffer"):
        return decode_text(sys.stdin.buffer.read())
    return sys.stdin.read()


def split_items(text: str) -> list[str]:
    """Split pasted text into one chunk per item, using the 'Item Class:' lines."""
    text = text.replace(ZERO_WIDTH_SPACE, "").replace("\r\n", "\n").replace("\r", "\n")
    chunks: list[list[str]] = []
    for line in text.split("\n"):
        if line.strip().startswith("Item Class: "):
            chunks.append([])
        if chunks:
            chunks[-1].append(line.strip())
    if not chunks:
        raise ItemError(
            "No item found. The text should start with 'Item Class:'. "
            "Hover the item in game, press Ctrl+C, then paste again."
        )
    return ["\n".join(chunk).strip() for chunk in chunks]


def _sections(text: str) -> list[list[str]]:
    sections: list[list[str]] = [[]]
    for line in text.split("\n"):
        if line == SEPARATOR:
            sections.append([])
        elif line:
            sections[-1].append(line)
    return [s for s in sections if s]


def _number(text: str) -> float:
    match = RE_NUMBER.search(text)
    return float(match.group().replace(",", "")) if match else 0.0


def _tidy(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def _clean_mod(line: str) -> tuple[str, str | None, list[dict]]:
    """Return (readable text, kind from a suffix such as '(rune)', roll ranges)."""
    line = RE_UNSCALABLE.sub("", line)
    kind = None
    for suffix, name in MOD_SUFFIXES.items():
        if line.endswith(suffix):
            line, kind = line[: -len(suffix)], name
            break
    rolls = [
        {
            "value": _tidy(abs(float(m.group(1).replace(",", "")))),
            "min": _tidy(float(m.group(2))),
            "max": _tidy(float(m.group(3))),
        }
        for m in RE_ROLL.finditer(line)
    ]
    return RE_ROLL.sub(r"\1", line).replace("(...)", ""), kind, rolls


def _parse_mod_header(line: str) -> dict:
    parts = [p.strip() for p in RE_DASH.split(line[1:-1])]
    match = RE_MOD_HEADER.match(parts[0])
    if not match:
        return {"kind": "explicit"}
    words = match.group("type").strip()
    kind = "explicit"
    for prefix, name in (("Fractured ", "fractured"), ("Desecrated ", "desecrated"),
                         ("Crafted ", "crafted")):
        if words.startswith(prefix):
            words, kind = words[len(prefix):], name
    affix = None
    if words == "Prefix Modifier":
        affix = "prefix"
    elif words == "Suffix Modifier":
        affix = "suffix"
    elif words == "Implicit Modifier":
        kind = "implicit"
    elif words in ("Enhancement", "Corruption Enhancement"):
        kind = "enchant"
    header = {"kind": kind}
    if affix:
        header["affix"] = affix
    if match.group("name"):
        header["name"] = match.group("name")
    if match.group("tier"):
        header["tier"] = int(match.group("tier"))
    if len(parts) > 1 and not parts[1].endswith("% Increased"):
        header["tags"] = [t.strip() for t in parts[1].split(",")]
    return header


def _parse_mod_section(lines: list[str]) -> list[dict]:
    mods: list[dict] = []
    header: dict | None = None
    for line in lines:
        if line.startswith("{") and line.endswith("}"):
            header = _parse_mod_header(line)
            continue
        text, suffix_kind, rolls = _clean_mod(line)
        mod = dict(header) if header else {"kind": "explicit"}
        if suffix_kind and mod["kind"] == "explicit":
            mod["kind"] = suffix_kind
        mod["text"] = text
        if rolls:
            mod["rolls"] = rolls
        mods.append(mod)
    return mods


def _parse_requirements(text: str) -> dict:
    found: dict[str, int] = {}
    for match in RE_REQUIRES.finditer(text):
        if match.group("level"):
            found["level"] = int(match.group("lvl"))
        else:
            found[match.group("attr")[:3].lower()] = int(match.group("num"))
    return found


def _weapon_dps(props: dict[str, str]) -> dict | None:
    if "Attacks per Second" not in props:
        return None
    speed = _number(props["Attacks per Second"])

    def average(key: str) -> float:
        return sum(
            (float(a.replace(",", "")) + float(b.replace(",", ""))) / 2
            for a, b in RE_DAMAGE_RANGE.findall(props.get(key, ""))
        )

    physical = average("Physical Damage") * speed
    elemental = speed * sum(
        average(f"{k} Damage") for k in ("Elemental", "Fire", "Cold", "Lightning")
    )
    chaos = average("Chaos Damage") * speed
    return {
        "physical": round(physical, 1),
        "elemental": round(elemental, 1),
        "total": round(physical + elemental + chaos, 1),
    }


def parse_item(text: str) -> dict:
    """Parse one item. Raises ItemError when the text is not an item."""
    sections = _sections(split_items(text)[0])
    head = sections.pop(0)
    if head and head[-1].startswith(CANNOT_USE):
        if not sections:
            raise ItemError("The item text is cut off after 'You cannot use this item'.")
        head = head[:-1] + sections.pop(0)
    if len(head) < 3 or not head[1].startswith("Rarity: "):
        raise ItemError(
            "The item text is incomplete: expected 'Item Class:', 'Rarity:' and a name."
        )

    item: dict = {
        "class": head[0].removeprefix("Item Class: "),
        "rarity": head[1].removeprefix("Rarity: "),
        "name": head[2],
        "base": head[3] if len(head) > 3 else None,
        "item_level": None,
        "requirements": {},
        "quality": None,
        "sockets": 0,
        "properties": {},
        "stack_size": None,
        "stack_max": None,
        "identified": True,
        "corrupted": False,
        "grants_skill": [],
        "enchants": [], "runes": [], "implicits": [], "explicits": [],
        "note": None,
    }
    if item["base"] is None and item["rarity"] in ("Normal", "Rare", "Unique"):
        # Unidentified and Normal items show only the base type.
        item["base"] = re.sub(r"^(?:Superior|Exceptional) ", "", item["name"])

    leftovers: list[list[str]] = []
    before_item_level = True
    for section in sections:
        first = section[0]
        unidentified = RE_UNIDENTIFIED.match(first)
        if unidentified:
            item["identified"] = False
            if unidentified.group(1):
                item["unidentified_tier"] = int(unidentified.group(1))
        elif first in FLAG_LINES:
            for line in section:
                if line in FLAG_LINES:
                    item[FLAG_LINES[line]] = True
        elif first.startswith("Item Level: "):
            item["item_level"] = int(_number(first))
            before_item_level = False
        elif first.startswith("Requires: "):
            item["requirements"] = _parse_requirements(first)
        elif first.startswith("Requirements:"):
            item["requirements"] = _parse_requirements(", ".join(section[1:]))
        elif first.startswith("Sockets: "):
            item["sockets"] = len(first.removeprefix("Sockets: ").split())
        elif first.startswith("Note: "):
            item["note"] = first.removeprefix("Note: ")
        elif first.startswith("Stack Size: "):
            sizes = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", first)]
            item["stack_size"] = sizes[0] if sizes else None
            item["stack_max"] = sizes[1] if len(sizes) > 1 else None
        elif all(line.startswith("Grants Skill: ") for line in section):
            item["grants_skill"] += [s.removeprefix("Grants Skill: ") for s in section]
        elif (before_item_level and item["rarity"] != "Currency"
              and not first.startswith("{") and any(": " in s for s in section)):
            for line in section:
                key, colon, value = line.partition(": ")
                if colon:
                    item["properties"][key] = value.replace(" (augmented)", "").strip()
        else:
            leftovers.append(section)

    if "Quality" in item["properties"]:
        item["quality"] = int(_number(item["properties"].pop("Quality")))
    if "Limited to" in item["properties"]:
        item["limited_to"] = int(_number(item["properties"].pop("Limited to")))

    buckets = {"enchant": "enchants", "rune": "runes", "implicit": "implicits"}
    explicit_done = False
    for section in leftovers:
        advanced = any(s.startswith("{") and s.endswith("}") for s in section)
        mods = _parse_mod_section(section)
        marked = any(m["kind"] in buckets for m in mods)
        if not advanced and not marked:
            # Plain Ctrl+C text: the first unmarked block after the item level is the
            # explicit mods. Anything later is flavour or help text.
            if (explicit_done or not item["identified"] or item["item_level"] is None
                    or item["rarity"] not in ("Magic", "Rare", "Unique")):
                continue
        for mod in mods:
            item[buckets.get(mod["kind"], "explicits")].append(mod)
            if mod["kind"] not in buckets:
                explicit_done = True

    dps = _weapon_dps(item["properties"])
    if dps:
        item["dps"] = dps
    return item


def parse_items(text: str) -> list[dict]:
    return [parse_item(chunk) for chunk in split_items(text)]


# ---------------------------------------------------------------- verdict

def _good_mods(item: dict) -> tuple[list[str], list[str]]:
    """Return (strong points, smaller useful points)."""
    strong: list[str] = []
    useful: list[str] = []
    endgame = (item["item_level"] or 0) >= ENDGAME_ITEM_LEVEL
    elemental_total = 0.0
    elemental_kinds: set[str] = set()

    for mod in item["implicits"] + item["explicits"]:
        text = mod["text"]
        is_explicit = mod["kind"] != "implicit"
        resist = RE_RESIST.match(text)
        if resist and "Maximum" not in resist.group(2):
            value, kinds = float(resist.group(1)), resist.group(2)
            if "all Elemental" in kinds:
                elemental_total += value * 3
                elemental_kinds |= {"Fire", "Cold", "Lightning"}
            else:
                hits = {k for k in ("Fire", "Cold", "Lightning") if k in kinds}
                elemental_total += value * len(hits)
                elemental_kinds |= hits
        if not is_explicit:
            continue
        for label, pattern, minimum in GOOD_MODS:
            match = pattern.match(text)
            if not match:
                continue
            value = float(match.group(1))
            top_tier = endgame and mod.get("tier") in (1, 2)
            if value >= minimum or top_tier:
                tier = f" (tier {mod['tier']})" if mod.get("tier") else ""
                strong.append(f"{label}: {text}{tier}")
            else:
                useful.append(f"{label}: {text}")
            break

    if len(elemental_kinds) >= 2 and elemental_total >= 60:
        strong.append(f"resistances: {_tidy(elemental_total)}% elemental in total")
    elif elemental_total:
        useful.append(f"resistances: {_tidy(elemental_total)}% elemental in total")
    return strong, useful


def _high_tier_count(item: dict) -> int:
    """Count separate tier 1 and 2 modifiers, ignoring ones that rarely matter."""
    return len({
        (mod.get("affix"), mod.get("name"))
        for mod in item["explicits"]
        if mod.get("tier") in (1, 2) and not RE_FILLER.search(mod["text"])
    })


def verdict(item: dict) -> dict:
    """Beginner rule of thumb. Looks at the item alone, not at your build or the market."""
    def result(action: str, *reasons: str) -> dict:
        reasons = list(reasons)
        if item["corrupted"] and item["rarity"] in ("Magic", "Rare", "Unique"):
            reasons.append("Corrupted: it can no longer be changed with currency.")
        return {
            "action": action,
            "reasons": reasons,
            "basis": "Rule of thumb only. This is not a price.",
        }

    cls, rarity = item["class"], item["rarity"]
    if rarity == "Quest" or "Quest" in cls:
        return result("keep", "Quest item: you need it for the story.")
    if cls in ALWAYS_KEEP_CLASSES:
        return result("keep", f"{cls}: {ALWAYS_KEEP_CLASSES[cls]}.")
    if rarity == "Currency" or item["stack_size"]:
        return result("keep", "Stackable currency or material. Look up the value with "
                              "poe2_price.py before you spend or trade it.")
    if not item["identified"]:
        return result("identify first", "Its modifiers are hidden, so it can't be judged yet.")
    if rarity == "Unique":
        return result("check price", "Uniques range from worthless to very valuable. "
                                     f"Run: poe2_price.py find \"{item['name']}\"")
    if rarity == "Gem":
        return result("keep", "Skill gem: check whether your build uses it.")

    if rarity == "Normal":
        if item["name"].startswith("Exceptional ") and (item["item_level"] or 0) >= 75:
            return result("check price", "Exceptional high-level base: crafters may want it.")
        extras = []
        if item["sockets"]:
            extras.append("it has rune sockets")
        if item["quality"]:
            extras.append("it has quality")
        if extras:
            return result("sell to vendor", "Plain item, but " + " and ".join(extras)
                          + ": use the Salvage Bench instead of the vendor if you have it.")
        return result("sell to vendor", "No modifiers, so only useful as a crafting base.")

    if cls in COMPARE_ONLY_CLASSES:
        return result("keep", f"{cls} depend on your build. Compare it with your guide and "
                              "with what you use now.")

    strong, useful = _good_mods(item)
    endgame = (item["item_level"] or 0) >= ENDGAME_ITEM_LEVEL
    high_tier = _high_tier_count(item) if endgame else 0
    reasons = [f"Strong {s}" for s in strong] + [f"Useful {u}" for u in useful]
    if high_tier:
        reasons.append(f"{high_tier} modifier{'s' if high_tier > 1 else ''} at tier 1 or 2 "
                       "(tier 1 is the best).")
    slow_boots = cls == "Boots" and not any(
        "increased Movement Speed" in m["text"] for m in item["explicits"])
    if slow_boots:
        reasons.append("No movement speed: most players skip boots without it.")
    if item.get("dps"):
        reasons.append(f"Weapon damage: {item['dps']['total']} per second. Compare this number "
                       "with your current weapon of the same type.")

    disenchant_note = ("Disenchanting gives crafting shards but destroys the item. "
                       "Sell to a vendor if you need gold.")
    if item["note"]:
        return result("check price", *reasons, f"It already has a price note: {item['note']}.")

    if not endgame:
        if strong or len(useful) >= 2:
            return result("keep", *reasons, "Campaign item level: wear it if it beats what you "
                                            "have, but it is unlikely to sell for much.")
        if item.get("dps"):
            return result("keep", *reasons, "Keep it only if that beats your weapon.")
        if useful:
            return result("compare first", *reasons, "One useful modifier is often an upgrade this "
                          "early. Wear it if it beats what you have, otherwise disenchant it.")
        return result("disenchant", *(reasons or ["No modifiers from the beginner checklist."]),
                      disenchant_note)

    if rarity == "Magic" and (strong or high_tier):
        return result("check price", *reasons, "A magic item with one strong modifier can be a "
                                               "crafting base.")
    if len(strong) >= (4 if slow_boots else 3) or high_tier >= 3:
        return result("check price", *reasons, "Several strong modifiers together.")
    if strong or high_tier or len(useful) >= 2 or item.get("dps"):
        return result("keep", *reasons, "Compare it with what you are wearing before you get "
                                        "rid of it.")
    if rarity == "Rare" and not any(m.get("tier") for m in item["explicits"]):
        reasons.append("This copy has no tiers. Press Ctrl+Alt+C instead of Ctrl+C for a "
                       "better check before you destroy it.")
    return result("disenchant", *(reasons or ["No modifiers from the beginner checklist."]),
                  disenchant_note)


# ---------------------------------------------------------------- output

def _mod_line(mod: dict) -> str:
    extra = []
    if mod["kind"] in ("fractured", "desecrated", "crafted"):
        extra.append(mod["kind"])
    if mod.get("tier"):
        extra.append(f"tier {mod['tier']}")
    for roll in mod.get("rolls", []):
        if roll["min"] != roll["max"]:
            extra.append(f"rolls {roll['min']} to {roll['max']}")
    return mod["text"] + (f"  [{', '.join(extra)}]" if extra else "")


def summary(item: dict) -> str:
    title = item["name"]
    if item["base"] and item["base"] != item["name"]:
        title += f", {item['base']}"
    out = [f"{title} ({item['rarity']} {item['class']})"]
    facts = []
    if item["item_level"] is not None:
        facts.append(f"item level {item['item_level']}")
    if item["requirements"]:
        facts.append("needs " + ", ".join(
            f"level {v}" if k == "level" else f"{v} {k.title()}"
            for k, v in item["requirements"].items()))
    if item["quality"]:
        facts.append(f"quality {item['quality']}%")
    if item["sockets"]:
        facts.append(f"{item['sockets']} rune socket{'s' if item['sockets'] > 1 else ''}")
    if item["stack_size"]:
        facts.append(f"stack of {item['stack_size']}")
    if not item["identified"]:
        facts.append("unidentified")
    facts += [f for f in ("corrupted", "mirrored", "sanctified") if item.get(f)]
    if facts:
        out.append("  " + "; ".join(facts))
    for key, value in item["properties"].items():
        out.append(f"  {key}: {value}")
    if item.get("dps"):
        d = item["dps"]
        out.append(f"  DPS: {d['total']} (physical {d['physical']}, elemental {d['elemental']})")
    for skill in item["grants_skill"]:
        out.append(f"  Grants skill: {skill}")
    for heading in ("enchants", "runes", "implicits", "explicits"):
        if item[heading]:
            out.append(f"  {heading.title()}:")
            out += [f"    {_mod_line(m)}" for m in item[heading]]
    if item["note"]:
        out.append(f"  Listed at: {item['note']}")
    v = verdict(item)
    out.append(f"  Verdict: {v['action'].upper()} ({v['basis']})")
    out += [f"    - {r}" for r in v["reasons"]]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explain Path of Exile 2 item text copied with Ctrl+C.")
    parser.add_argument("file", nargs="?", default="-", help="text file, or - for stdin")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a summary")
    args = parser.parse_args(argv)
    try:
        chunks = split_items(read_input(args.file))
    except (OSError, ItemError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    results, failures = [], 0
    for number, chunk in enumerate(chunks, 1):
        try:
            item = parse_item(chunk)
        except ItemError as error:
            failures += 1
            print(f"Item {number} skipped: {error}", file=sys.stderr)
            continue
        results.append(item)
    if args.json:
        print(json.dumps([{**i, "verdict": verdict(i)} for i in results],
                         indent=2, ensure_ascii=False))
    else:
        print("\n\n".join(summary(i) for i in results))
    return 1 if failures else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
