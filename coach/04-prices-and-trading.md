# Prices and trading for beginners

Checked: 22 Dec 2026 (patch 1.0, Conquerors of Wraeclast league)

## The short version

- During the campaign, wear upgrades and keep currency. Don't spend time selling.
- Stackable items and uniques have a price you can look up.
- Rare gear has no fixed price. You estimate it from similar items for sale.
- If a deal looks far too good, assume it's a trap.

## Currency in plain words

There is no gold price between players. People trade with crafting orbs.

| Orb | What it does | How people use it |
|---|---|---|
| Exalted Orb (ex) | Adds one modifier to a rare item | Everyday small prices |
| Chaos Orb | Swaps one modifier on a rare item | Mid-range prices |
| Divine Orb (div) | Rerolls the numbers on an item | Expensive items |

On 21-22 December 2026, one Divine was worth about 300 Exalted or 25 Chaos. This moves every day, so check it before every trade.

Gold is different. You can't trade it. It pays vendors and trade fees.

## Look up a price

| What you have | Use |
|---|---|
| Currency, runes, essences, uncut gems | `python poe2_price.py find "orb of annulment"` |
| A unique | The same command with its name |
| A whole pile | `python poe2_price.py value stash.txt` |
| A rare or magic item | Exiled Exchange 2 in game, or the trade site |
| Not sure what it is | `python poe2_item.py item.txt` |

The price commands read `prices.json`. If it's missing or over 24 hours old, look the price up online.

**For the assistant:** if there is no price file, fetch this page with web tools instead:
`https://poe.ninja/poe2/api/economy/exchange/current/overview?league=Conquerors%20of%20Wraeclast&type=Currency`

`primaryValue` is in Divine Orbs. Multiply it by `core.rates.exalted` to get Exalted. Always say how old the price is. Never invent one.

The verdict from `poe2_item.py` is a rule of thumb. It isn't a price.

## What tends to sell

These are good signs, most of all on items at level 65 or higher:

- **Boots:** movement speed, plus life and resistances
- **Body armour, helmets, gloves:** life or energy shield, plus two or more resistances
- **Rings, amulets, belts:** life, resistances, Spirit, or more item rarity
- **Weapons:** high damage per second for the type
- **Caster gear:** extra levels to skills, spell damage, cast speed
- **Endgame materials:** waystones, tablets, omens and rare currency

One good modifier is rarely enough. Buyers pay for several that help the same kind of build.

## Price a rare in five steps

1. Hover the item and press `Ctrl+Alt+D` in Exiled Exchange 2.
2. Tick only the three or four modifiers a buyer would care about. Leave the rest off.
3. Set each minimum a little below your roll.
4. Look at 10 or more results. Ignore the cheapest two or three.
5. List near the price where several different sellers agree.

No results usually means you ticked too much. Untick one modifier and search again.

If it hasn't sold after a day, lower it. A low first price is a cheap lesson. A high one just sits there.

## How buying and selling works in 1.0

- **Buying:** search in the in-game Trade Market or on the [official trade site](https://www.pathofexile.com/trade2). Pick PoE 2 and your own league.
- **Instant buyout:** you travel to the seller's hideout and buy from an NPC called Ange. The seller can be offline.
- **Fee:** the buyer also pays some gold.
- **Selling:** put the item in a Merchant's Tab and set a price. You collect the money later from the Earnings tab.
- **Merchant's Tabs cost real money.** An ordinary Premium Stash Tab isn't an offline shop, though some older ones can be upgraded. Buying items from others needs no paid tab.
- **Whispers:** listings without instant buyout still need a message and a face-to-face trade.
- **Currency Exchange:** Ange also swaps currency for currency. Use it for orbs, because Merchant's Tabs don't sell currency.
- **Unlock:** guides place Ange in Kingsmarch, in Act 4.
- **Solo Self-Found:** these characters can't trade at all.

## Price fixing and other traps

**Price fixing** means someone lists an item far too cheap and never sells it. The fake price tricks you into selling yours cheap. Someone then buys it and resells it.

Protect yourself:

- Compare several sellers. Never trust one listing.
- If you get many messages within a minute, your price is probably too low. Stop and check again.
- In a face-to-face trade, hover every item before you accept. Check the name, the stack size and the rolls.
- If someone cancels and reopens the trade, check everything again.
- A Greater or Perfect orb isn't the normal one. Read the full name.
- Never buy currency for real money. It breaks the rules and can cost you the account.
- Never log in through a link that another player sends.

## When not to trade

- **Acts 1 to 3:** new gear drops fast. Anything you buy is soon out of date.
- **You're stuck on a boss:** check resistances, gem levels and your weapon first. One cheap weapon or a resistance ring can be worth buying later in the campaign.
- **You don't understand the item yet:** keep it in a "check later" tab.
- **You'd spend your last orbs:** keep some for your own crafting.

## Keep, sell or break down

| Item | First choice |
|---|---|
| Unidentified | Identify it, then decide |
| Beats what you wear | Wear it |
| Several strong modifiers, level 65+ | Check the price |
| Rare or magic, nothing useful | Disenchant it for crafting shards |
| Has quality or rune sockets, otherwise plain | Salvage it for materials |
| Short of gold | Sell it to a vendor |
| Any currency | Keep it |

Disenchanting and salvaging destroy the item, so check the price first.

## Sources

- [poe.ninja API documentation](https://poe.ninja/docs/api) and its PoE2 currency and unique weapon data, read 21-22 Dec 2026
- [PoE2 1.0 trade guide, mgn.gg](https://mgn.gg/poe2/trade): fees, tab costs, unlock point
- [Trading, pathofexile2guides.wiki](https://pathofexile2guides.wiki/mechanics/trading/): instant buyout, whispers, Solo Self-Found
- [Exiled Exchange 2 quick start](https://kvan7.github.io/Exiled-Exchange-2/quick-start)

Not checked against an official 1.0 page: orb descriptions, what sells, disenchant and salvage results, and price-fixing habits. These come from general game knowledge. If the game says something different, trust the game.
