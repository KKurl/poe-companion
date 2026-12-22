import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "coach"))
import poe2_item as pi  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def load(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


class Parsing(unittest.TestCase):
    def test_advanced_crossbow(self):
        item = pi.parse_item(load("item_rare_crossbow_advanced.txt"))
        self.assertEqual((item["class"], item["rarity"], item["name"], item["base"]),
                         ("Crossbows", "Rare", "Dragon Core", "Siege Crossbow"))
        self.assertEqual(item["item_level"], 82)
        self.assertEqual(item["quality"], 29)
        self.assertEqual(item["sockets"], 2)
        self.assertEqual(item["requirements"], {"level": 79, "str": 89, "dex": 89})
        self.assertEqual([m["text"] for m in item["runes"]], ["36% increased Physical Damage"])
        self.assertEqual(len(item["implicits"]), 1)
        first = item["explicits"][0]
        self.assertEqual((first["tier"], first["affix"], first["name"]),
                         (1, "prefix", "Merciless"))
        self.assertEqual(first["text"], "173% increased Physical Damage")
        self.assertEqual(first["rolls"], [{"value": 173, "min": 170, "max": 179}])
        kinds = {m["kind"] for m in item["explicits"]}
        self.assertEqual(kinds, {"explicit", "desecrated", "fractured"})
        self.assertAlmostEqual(item["dps"]["total"], (414 + 1043) / 2 * 2.07, delta=0.1)

    def test_kind_in_header(self):
        item = pi.parse_item(load("item_rare_amulet_advanced.txt"))
        self.assertEqual(item["enchants"][0]["text"], "Allocates Cooked")
        kinds = [m["kind"] for m in item["explicits"]]
        self.assertIn("fractured", kinds)
        self.assertIn("desecrated", kinds)

    def test_plain_copy(self):
        item = pi.parse_item(load("item_rare_boots_plain.txt"))
        self.assertEqual(len(item["explicits"]), 5)
        self.assertEqual(len(item["runes"]), 1)
        self.assertTrue(item["corrupted"])
        self.assertEqual(item["note"], "~price 5 exalted")
        self.assertEqual(item["requirements"], {"level": 65, "int": 78})

    def test_flavour_text_is_not_a_modifier(self):
        item = pi.parse_item(load("item_unique_focus_advanced.txt"))
        self.assertEqual(len(item["explicits"]), 5)
        self.assertFalse(any("stormcloud" in m["text"] for m in item["explicits"]))

    def test_stack_size_with_thousands(self):
        item = pi.parse_item(load("item_currency_stack.txt"))
        self.assertEqual((item["name"], item["stack_size"]), ("Exalted Orb", 1240))
        self.assertEqual(item["explicits"], [])

    def test_many_items(self):
        items = pi.parse_items(load("item_many.txt"))
        self.assertEqual(len(items), 5)
        self.assertEqual([i["identified"] for i in items], [True, False, True, False, True])
        self.assertEqual(items[3]["unidentified_tier"], 4)

    def test_blank_lines_and_windows_newlines(self):
        text = load("item_rare_boots_plain.txt").replace("\n", "\r\n\r\n")
        self.assertEqual(len(pi.parse_item(text)["explicits"]), 5)

    def test_cannot_use_banner(self):
        text = load("item_rare_boots_plain.txt").replace(
            "Rarity: Rare\n",
            "Rarity: Rare\nYou cannot use this item. Its stats will be ignored\n--------\n")
        item = pi.parse_item(text)
        self.assertEqual((item["name"], item["base"]), ("Test Stride", "Dunerunner Sandals"))

    def test_bad_text(self):
        for text in ("", "hello", "Item Class: Boots", "Item Class: Boots\nRarity: Rare"):
            with self.subTest(text=text), self.assertRaises(pi.ItemError):
                pi.parse_item(text)


class Verdicts(unittest.TestCase):
    def action(self, name):
        return pi.verdict(pi.parse_item(load(name)))["action"]

    def test_never_destroys_a_chest_with_top_tiers(self):
        text = load("item_rare_chest_advanced.txt").replace("Note: ~b/o 10 divine", "")
        self.assertEqual(pi.verdict(pi.parse_item(text))["action"], "check price")

    def test_expected_actions(self):
        self.assertEqual(self.action("item_rare_crossbow_advanced.txt"), "check price")
        self.assertEqual(self.action("item_unique_focus_advanced.txt"), "check price")
        self.assertEqual(self.action("item_currency_stack.txt"), "keep")
        actions = [pi.verdict(i)["action"] for i in pi.parse_items(load("item_many.txt"))]
        self.assertEqual(actions, ["keep", "identify first", "keep", "identify first", "keep"])

    def test_good_boots(self):
        text = load("item_rare_boots_plain.txt").split("Note:")[0]
        found = pi.verdict(pi.parse_item(text))
        self.assertEqual(found["action"], "check price")
        self.assertTrue(any("movement speed" in r for r in found["reasons"]))

    def test_campaign_junk_and_plain_copy_hint(self):
        junk = ("Item Class: Gloves\nRarity: Rare\nBad Grip\nTorn Gloves\n--------\n"
                "Item Level: {}\n--------\n+5 to Strength\n10% increased Light Radius\n")
        self.assertEqual(pi.verdict(pi.parse_item(junk.format(20)))["action"], "disenchant")
        late = pi.verdict(pi.parse_item(junk.format(80)))
        self.assertTrue(any("Ctrl+Alt+C" in r for r in late["reasons"]))

    def test_always_labelled_as_not_a_price(self):
        for item in pi.parse_items(load("item_many.txt")):
            self.assertIn("not a price", pi.verdict(item)["basis"])


class CommandLine(unittest.TestCase):
    def test_json(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = pi.main(["--json", str(FIXTURES / "item_many.txt")])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out.getvalue())), 5)

    def test_stdin_and_error(self):
        err = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("nonsense")), redirect_stderr(err):
            self.assertEqual(pi.main([]), 1)
        self.assertIn("Item Class", err.getvalue())


if __name__ == "__main__":
    unittest.main()
