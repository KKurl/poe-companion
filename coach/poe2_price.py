#!/usr/bin/env python3
"""Path of Exile 2 price lookups from a saved poe.ninja snapshot.

    python poe2_price.py update --contact you@example.com   refresh prices.json
    python poe2_price.py find "orb of annulment"            look up one item
    python poe2_price.py value stash.txt                    total a list or pasted items

`find` and `value` work offline from the snapshot. Only `update` uses the network.
Uses the documented poe.ninja economy API: https://poe.ninja/docs/api
Rare and magic gear has no fixed price, so it is never priced here.
Standard library only.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.0"
BASE_URL = "https://poe.ninja"
EXCHANGE_TYPES = [
    "Currency", "Fragments", "Abyss", "UncutGems", "LineageSupportGems", "Essences",
    "SoulCores", "Idols", "Runes", "Ritual", "Expedition", "Delirium", "Breach",
    "Verisium", "Forgemarks",
]
UNIQUE_TYPES = [
    "UniqueWeapons", "UniqueArmours", "UniqueAccessories", "UniqueFlasks", "UniqueCharms",
    "UniqueJewels", "UniqueSanctumRelics", "UniqueTablets", "PrecursorTablets",
]
STALE_HOURS = 24
FEW_LISTINGS = 5
RARE_HELP = (
    "Rare and magic gear has no fixed price. Use Exiled Exchange 2 (Ctrl+D over the item) "
    "or search for similar items at https://www.pathofexile.com/trade2"
)
ALIASES = {
    "ex": "exalted orb", "exalt": "exalted orb", "exalted": "exalted orb",
    "div": "divine orb", "divine": "divine orb",
    "chaos": "chaos orb", "c": "chaos orb",
    "alch": "orb of alchemy", "annul": "orb of annulment", "regal": "regal orb",
    "vaal": "vaal orb", "aug": "orb of augmentation", "transmute": "orb of transmutation",
}


class PriceError(RuntimeError):
    """A problem the user can act on."""


# ---------------------------------------------------------------- snapshot file

def default_data_path() -> Path:
    """prices.json sits beside this script. Also look where the command was run."""
    here = Path(__file__).resolve().parent
    options = [here / "prices.json", Path("prices.json"), Path("coach/prices.json")]
    return next((p for p in options if p.is_file()), options[0])


def load_snapshot(path: Path) -> dict:
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PriceError(
            "No saved prices yet. Look the price up at https://poe.ninja/poe2/economy, or run: "
            "python poe2_price.py update --contact you@example.com"
        ) from None
    except (OSError, ValueError) as error:
        raise PriceError(f"Could not read {path}: {error}") from None
    if not isinstance(snapshot, dict) or not snapshot.get("items") or "core" not in snapshot:
        raise PriceError(f"{path} is not a price snapshot made by this tool.")
    return snapshot


def dump_snapshot(snapshot: dict) -> str:
    """One item per line, so git history shows small, readable changes."""
    head = {k: v for k, v in snapshot.items() if k != "items"}
    lines = ",\n".join("    " + json.dumps(i, ensure_ascii=False) for i in snapshot["items"])
    body = json.dumps(head, indent=2, ensure_ascii=False)
    return body[:-2] + ',\n  "items": [\n' + lines + "\n  ]\n}\n"


def age_hours(snapshot: dict, now: datetime | None = None) -> float:
    fetched = datetime.fromisoformat(snapshot["fetched_at"].replace("Z", "+00:00"))
    return ((now or datetime.now(timezone.utc)) - fetched).total_seconds() / 3600


def snapshot_header(snapshot: dict, now: datetime | None = None) -> str:
    hours = age_hours(snapshot, now)
    if hours < 1:
        age = "less than an hour old"
    elif hours < 48:
        age = f"{hours:.0f} hours old"
    else:
        age = f"{hours / 24:.0f} days old"
    out = f"Prices: {snapshot['league']}, {age} (poe.ninja, {snapshot['fetched_at']})"
    if hours > STALE_HOURS:
        out += "\nWARNING: over 24 hours old. Prices move fast, so refresh before you trade."
    if snapshot.get("carried_over"):
        out += ("\nWARNING: the last update failed for these categories, so their prices are "
                "older: " + ", ".join(sorted(snapshot["carried_over"])))
    return out


# ---------------------------------------------------------------- conversion

def convert(primary_value: float, core: dict, currency: str) -> float | None:
    """Turn a primaryValue into another currency.

    primaryValue is in core.primary. core.rates says how many of a currency equal ONE
    primary, so the conversion is a multiplication. Example: primary divine, exalted 300,
    Exalted Orb primaryValue 0.003333 -> 0.003333 * 300 = 1 exalted.
    """
    if currency == core["primary"]:
        return primary_value
    rate = core["rates"].get(currency)
    return None if rate is None else primary_value * rate


def check_rates(core: dict, items: list[dict]) -> None:
    """Stop if poe.ninja ever flips the meaning of its rates."""
    for currency, name in (("exalted", "Exalted Orb"), ("divine", "Divine Orb"),
                           ("chaos", "Chaos Orb")):
        row = next((i for i in items if i["name"] == name), None)
        value = convert(row["primary"], core, currency) if row else None
        if value is not None and not 0.5 <= value <= 2:
            raise PriceError(
                f"Rate check failed: 1 {name} came out as {value:.4g} {currency}. "
                "poe.ninja may have changed its format, so nothing was saved."
            )


def _amount(value: float) -> str:
    if value >= 100:
        return f"{value:,.0f}"
    if value >= 10:
        return f"{value:.1f}"
    if value >= 0.01:
        return f"{value:.2f}"
    return "under 0.01"


def price_text(primary_value: float, core: dict) -> str:
    parts = []
    for currency, label in (("exalted", "exalted"), ("divine", "divine")):
        value = convert(primary_value, core, currency)
        if value is not None:
            parts.append(f"{_amount(value)} {label}")
    return " / ".join(parts) or f"{_amount(primary_value)} {core['primary']}"


# ---------------------------------------------------------------- update

def user_agent(contact: str) -> str:
    contact = re.sub(r"[^\x20-\x7e]", "", contact).strip()
    if not contact:
        raise PriceError(
            "poe.ninja asks for a contact in the User-Agent. Add --contact you@example.com "
            "(or a link to your repo), or set POE2_CONTACT."
        )
    return f"poe-companion/{VERSION} (contact: {contact})"


def fetch_json(url: str, agent: str, timeout: float = 30) -> object:
    request = urllib.request.Request(
        url, headers={"User-Agent": agent, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _names_by_id(payload: dict) -> dict[str, str]:
    """Item names can sit in payload.items or payload.core.items, as a list or a map."""
    names: dict[str, str] = {}
    for source in ((payload.get("core") or {}).get("items"), payload.get("items")):
        if isinstance(source, dict):
            source = [{"id": key, **value} for key, value in source.items()
                      if isinstance(value, dict)]
        for entry in source or []:
            if entry.get("id") is not None and entry.get("name"):
                names[str(entry["id"])] = entry["name"]
    return names


def rows_from_exchange(payload: dict, category: str) -> list[dict]:
    names = _names_by_id(payload)
    rows = []
    for line in payload.get("lines") or []:
        name, value = names.get(str(line.get("id"))), line.get("primaryValue")
        if name and isinstance(value, (int, float)) and value > 0:
            rows.append({"name": name, "category": category, "primary": value,
                         "volume": line.get("volumePrimaryValue")})
    return rows


def rows_from_stash(payload: dict, category: str) -> list[dict]:
    rows = []
    for line in payload.get("lines") or []:
        name, value = line.get("name"), line.get("primaryValue")
        if name and isinstance(value, (int, float)) and value > 0:
            row = {"name": name, "base": line.get("baseType"), "category": category,
                   "primary": value, "listings": line.get("listingCount")}
            if line.get("variant"):
                row["variant"] = line["variant"]
            if line.get("corrupted"):
                row["corrupted"] = True
            rows.append(row)
    return rows


def build_snapshot(contact: str, league: str | None, base_url: str, delay: float,
                   previous: dict | None = None, log=print) -> dict:
    """Fetch every category one after another. A failed category does not stop the rest."""
    agent = user_agent(contact)
    leagues = fetch_json(f"{base_url}/poe2/api/economy/leagues", agent)
    if not isinstance(leagues, list) or not leagues:
        raise PriceError("poe.ninja returned no leagues.")
    if league:
        chosen = next((x for x in leagues
                       if league.lower() in (str(x.get("id")).lower(),
                                             str(x.get("name")).lower())), None)
        if not chosen:
            raise PriceError(f"League '{league}' not found. Available: "
                             + ", ".join(str(x.get("name")) for x in leagues))
    else:
        chosen = leagues[0]  # documented: the first entry is the current challenge league
    log(f"League: {chosen['name']}")

    same_league = bool(previous) and previous.get("league_id") == chosen["id"]
    core: dict | None = None
    items: list[dict] = []
    carried: list[str] = []
    failed: list[str] = []
    jobs = [("exchange/current/overview", t, rows_from_exchange) for t in EXCHANGE_TYPES]
    jobs += [("stash/current/item/overview", t, rows_from_stash) for t in UNIQUE_TYPES]
    for path, category, read_rows in jobs:
        time.sleep(delay)
        query = urllib.parse.urlencode({"league": chosen["id"], "type": category},
                                       quote_via=urllib.parse.quote)
        try:
            payload = fetch_json(f"{base_url}/poe2/api/economy/{path}?{query}", agent)
            rows = read_rows(payload, category)
            if core is None:
                source = payload["core"]
                core = {"primary": source["primary"], "rates": dict(source["rates"])}
        except urllib.error.HTTPError as error:
            if error.code == 429:
                raise PriceError("poe.ninja asked us to slow down (429). Nothing was saved. "
                                 "Try again in an hour.") from None
            rows, problem = None, f"HTTP {error.code}"
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            rows, problem = None, f"{type(error).__name__}: {error}"
        if rows is None:
            if category == "Currency":
                raise PriceError(f"The Currency category failed ({problem}). Nothing was saved.")
            failed.append(category)
            old = [i for i in previous["items"] if i["category"] == category] \
                if same_league else []
            if old:
                carried.append(category)
                items += old
            log(f"  {category}: failed ({problem})"
                + (", kept the previous prices" if old else ""))
            continue
        items += rows
        log(f"  {category}: {len(rows)}")

    if core is None or not any(i["category"] == "Currency" for i in items):
        raise PriceError("No currency prices came back. Nothing was saved.")
    check_rates(core, items)
    items.sort(key=lambda i: (i["category"], i["name"], i.get("base") or "",
                              str(i.get("variant") or ""), i["primary"]))
    return {
        "schema": 1,
        "source": "https://poe.ninja/docs/api",
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "league": chosen["name"],
        "league_id": chosen["id"],
        "core": core,
        "failed": failed,
        "carried_over": carried,
        "items": items,
    }


def save_if_changed(snapshot: dict, previous: dict | None, path: Path) -> bool:
    def without_time(data: dict) -> dict:
        return {k: v for k, v in data.items() if k != "fetched_at"}

    if previous and without_time(previous) == without_time(snapshot):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(dump_snapshot(snapshot), encoding="utf-8", newline="\n")
    temporary.replace(path)
    return True


# ---------------------------------------------------------------- lookup

def normalise(name: str) -> str:
    name = name.lower().replace("\u2019", "'").strip().strip("\"'")
    name = re.sub(r"[^\w\s()]", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    name = re.sub(r"\borbs\b", "orb", name)
    return ALIASES.get(name) or ALIASES.get(name.removesuffix("s")) or name


def find(snapshot: dict, query: str, limit: int = 8) -> tuple[list[dict], bool]:
    """Return (rows, exact). Not exact means the rows are only suggestions."""
    wanted = normalise(query)
    if not wanted:
        return [], False
    index: dict[str, list[dict]] = {}
    for row in snapshot["items"]:
        index.setdefault(normalise(row["name"]), []).append(row)
    if wanted in index:
        return index[wanted], True
    words = wanted.split()
    names = sorted((n for n in index if all(w in n for w in words)), key=len)
    close = difflib.get_close_matches(wanted, index, n=limit, cutoff=0.7)
    close += [n for n in sorted(index, key=len)  # one misspelt word of a longer name
              if all(difflib.get_close_matches(w, n.split(), n=1, cutoff=0.8) for w in words)]
    names += [n for n in dict.fromkeys(close) if n not in names]
    return [row for name in names[:limit] for row in index[name]][:limit * 2], False


def row_text(row: dict, core: dict) -> str:
    label = row["name"]
    if row.get("base"):
        label += f", {row['base']}"
    if row.get("variant"):
        label += f" ({row['variant']})"
    if row.get("corrupted"):
        label += " [corrupted]"
    text = f"{label}: {price_text(row['primary'], core)}  [{row['category']}]"
    listings = row.get("listings")
    if listings is not None:
        text += f", {listings} listed"
        if listings < FEW_LISTINGS:
            text += " (too few to trust this price)"
    return text


# ---------------------------------------------------------------- value a list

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

# "45x Exalted Orb", "45 exalted", "45ex", "x5 Divine Orb"
RE_COUNT_FIRST = re.compile(r"^x?\s*(\d[\d,]*)\s*(?:x(?=[\sA-Z]))?\s*([^\W\d].*)$")
# "Exalted Orb x45", "Exalted Orb: 45", "Exalted Orb (45)", "Exalted Orb 1,250"
RE_COUNT_LAST = re.compile(
    r"^(.*?[^\s,:;x*(\d])(?:\s*[,:;\t]\s*|\s*\(\s*|\s+[x*]?\s*)x?(\d[\d,]*)\s*\)?$", re.I)
# "Uncut Skill Gem Level 19" names a gem level, not 19 gems
RE_NOT_A_COUNT = re.compile(r"\b(?:level|tier|lvl|t)$", re.I)


def split_count(line: str) -> tuple[str, int] | None:
    """Return (name, count), or None when the line holds no count."""
    line = line.strip().lstrip("-*").strip()
    match = RE_COUNT_FIRST.match(line)
    if match:
        return match.group(2).strip(), int(match.group(1).replace(",", ""))
    match = RE_COUNT_LAST.match(line)
    if match and not RE_NOT_A_COUNT.search(match.group(1)):
        return match.group(1).strip(), int(match.group(2).replace(",", ""))
    return None


def parse_list_line(line: str) -> tuple[str, int]:
    return split_count(line) or (line.strip().lstrip("-*").strip(), 1)


def parse_list_lines(line: str) -> list[tuple[str, int]]:
    """Like parse_list_line, but also splits '45 exalted, 3 divine'."""
    parts = [p for p in re.split(r"[,;](?!\d{3}\b)\s*", line) if p.strip()]
    if len(parts) > 1:
        # A count is only a separator's other half when it stands with a name.
        counted = [split_count(p) for p in parts]
        if all(counted):
            return counted
    return [parse_list_line(line)]


def split_item_block(block: str) -> tuple[list[str], list[str]]:
    """Separate one pasted item from list lines typed underneath it."""
    lines = [x.strip() for x in block.strip().split("\n")]
    last_rule = max((i for i, x in enumerate(lines) if x == "--------"), default=0)
    gap = next((i for i in range(last_rule + 1, len(lines)) if not lines[i]), len(lines))
    double_spaced = "" in lines[:last_rule]
    item, extra = [], []
    for i, line in enumerate(lines):
        typed = re.match(r"^\d[\d,]*\s*x\s", line)       # '12x ...' never occurs in item text
        after_gap = i > gap and (not double_spaced or split_count(line))
        if line:
            (extra if i > last_rule and (typed or after_gap) else item).append(line)
    return item, extra


def parse_entries(text: str) -> list[dict]:
    """Read a mix of list lines and items pasted from the game with Ctrl+C."""
    text = text.replace("\u200b", "").replace("\r\n", "\n").replace("\r", "\n")
    entries: list[dict] = []

    def add_list(lines: list[str]) -> None:
        for line in lines:
            if line.strip() and not line.strip().startswith("#"):
                for name, count in parse_list_lines(line):
                    entries.append({"name": name, "count": count, "rarity": None, "base": None})

    plain, *blocks = re.split(r"(?m)^(?=[ \t]*Item Class: )", text)
    add_list(plain.split("\n"))
    for block in blocks:
        lines, extra = split_item_block(block)
        lines = [x for i, x in enumerate(lines)
                 if not x.startswith("You cannot use this item")
                 and not (i == 3 and x == "--------" and
                          lines[2].startswith("You cannot use this item"))]
        if len(lines) < 3 or not lines[1].startswith("Rarity: "):
            entries.append({"name": lines[0], "count": 1, "rarity": "unreadable", "base": None})
            add_list(extra)
            continue
        base = lines[3] if len(lines) > 3 and lines[3] != "--------" else None
        stack = next((x for x in lines if x.startswith("Stack Size: ")), None)
        count = int(re.search(r"\d[\d,]*", stack).group().replace(",", "")) if stack else 1
        entries.append({
            "name": lines[2], "base": base, "count": count,
            "rarity": lines[1].removeprefix("Rarity: "),
            "unidentified": any(x.startswith("Unidentified") for x in lines),
            "corrupted": "Corrupted" in lines,
        })
        add_list(extra)
    return entries


def value_entries(snapshot: dict, entries: list[dict]) -> dict:
    """Total only exact name matches. Everything else is reported, never guessed."""
    priced, unpriced = [], []
    for entry in entries:
        rarity = entry["rarity"]
        if rarity == "unreadable":
            unpriced.append((entry, "the item text is incomplete"))
            continue
        if entry.get("unidentified"):
            unpriced.append((entry, "unidentified, so identify it first"))
            continue
        if rarity in ("Rare", "Magic", "Normal"):
            unpriced.append((entry, f"{rarity.lower()} gear has no fixed price"))
            continue
        rows, exact = find(snapshot, entry["name"])
        if not exact:
            hints = list(dict.fromkeys(r["name"] for r in rows))[:3]
            unpriced.append((entry, "no exact match"
                             + (f", did you mean {' / '.join(hints)}?" if hints else "")))
            continue
        same_base = [r for r in rows if entry["base"] and r.get("base") == entry["base"]]
        rows = same_base or rows
        if rarity == "Unique":
            rows = [r for r in rows if bool(r.get("corrupted")) == entry["corrupted"]] or rows
        # Several variants share a name: use the cheapest so the total is not inflated.
        row = min(rows, key=lambda r: r["primary"])
        priced.append({**entry, "row": row, "variants": len(rows),
                       "total": row["primary"] * entry["count"]})
    priced.sort(key=lambda p: -p["total"])
    return {"priced": priced, "unpriced": unpriced, "total": sum(p["total"] for p in priced)}


# ---------------------------------------------------------------- commands

def cmd_update(args) -> int:
    path = args.data or default_data_path()
    previous = None
    if path.is_file():
        try:
            previous = load_snapshot(path)
        except PriceError as error:
            print(f"Ignoring the old price file: {error}", file=sys.stderr)
    try:
        snapshot = build_snapshot(args.contact or os.environ.get("POE2_CONTACT", ""),
                                  args.league, args.base_url.rstrip("/"), args.delay, previous)
    except (OSError, ValueError) as error:
        raise PriceError(f"Could not reach poe.ninja: {error}") from None
    try:
        saved = save_if_changed(snapshot, previous, path)
    except OSError as error:
        # An uploaded project folder can be read-only. Keep the download anyway.
        fallback = Path("prices.json").resolve()
        if args.data or fallback == path.resolve():
            raise PriceError(f"Could not save {path}: {error}") from None
        try:
            saved, path = save_if_changed(snapshot, None, fallback), fallback
        except OSError:
            raise PriceError(f"Could not save {path}: {error}. Pass --data with a folder "
                             "you can write to.") from None
    if saved:
        print(f"Saved {len(snapshot['items'])} prices to {path}")
    else:
        print("Prices have not changed. The file was left alone.")
    if snapshot["failed"]:
        print("Failed categories: " + ", ".join(snapshot["failed"]), file=sys.stderr)
    return 0


def cmd_find(args) -> int:
    snapshot = load_snapshot(args.data or default_data_path())
    query = " ".join(args.name)
    rows, exact = find(snapshot, query)
    print(snapshot_header(snapshot))
    if not rows:
        print(f"No price for '{query}'. {RARE_HELP}")
        return 1
    if not exact:
        print(f"No exact match for '{query}'. Closest names:")
    for row in rows:
        print("  " + row_text(row, snapshot["core"]))
    if any(r["category"].startswith("Unique") for r in rows):
        print("Rolls change what a unique is worth, so compare yours with live listings.")
    return 0


def cmd_value(args) -> int:
    try:
        text = read_input(args.file)
    except OSError as error:
        raise PriceError(f"Could not read {args.file}: {error}") from None
    snapshot = load_snapshot(args.data or default_data_path())
    entries = parse_entries(text)
    if not entries:
        raise PriceError("Nothing to value. Add lines such as '12x Exalted Orb', or paste "
                         "items copied in game with Ctrl+C.")
    result, core = value_entries(snapshot, entries), snapshot["core"]
    print(snapshot_header(snapshot))
    for p in result["priced"]:
        note = f"  (cheapest of {p['variants']} versions)" if p["variants"] > 1 else ""
        if (p["row"].get("listings") or FEW_LISTINGS) < FEW_LISTINGS:
            note += "  (very few listings, so don't trust this)"
        print(f"  {p['count']:,}x {p['row']['name']}: {price_text(p['total'], core)}{note}")
    print(f"Total: {price_text(result['total'], core)}")
    if result["unpriced"]:
        print("Not included in the total:")
        for entry, reason in result["unpriced"]:
            print(f"  {entry['count']:,}x {entry['name']}: {reason}")
        if any("no fixed price" in reason for _, reason in result["unpriced"]):
            print(RARE_HELP)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Path of Exile 2 prices from poe.ninja.")
    parser.add_argument("--data", type=Path, help="price file (default: prices.json)")
    commands = parser.add_subparsers(dest="command", required=True)

    update = commands.add_parser("update", help="download fresh prices")
    update.add_argument("--contact", help="your email or repo link, sent to poe.ninja")
    update.add_argument("--league", help="default: the current challenge league")
    update.add_argument("--delay", type=float, default=1.5, help="seconds between requests")
    update.add_argument("--base-url", default=BASE_URL, help=argparse.SUPPRESS)
    update.set_defaults(run=cmd_update)

    lookup = commands.add_parser("find", help="look up one item by name")
    lookup.add_argument("name", nargs="+")
    lookup.set_defaults(run=cmd_find)

    value = commands.add_parser("value", help="total a list of items")
    value.add_argument("file", nargs="?", default="-", help="text file, or - for stdin")
    value.set_defaults(run=cmd_value)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except PriceError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
