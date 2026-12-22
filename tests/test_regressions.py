"""Defects found in review. Each test failed before its fix."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "coach"))
import poe2_build as pb  # noqa: E402
import poe2_item as pi  # noqa: E402
import poe2_price as pp  # noqa: E402


def item(cls, rarity, mods, level=13, names=("Doom Loop", "Iron Ring")):
    return "\n".join([f"Item Class: {cls}", f"Rarity: {rarity}", *names, "--------",
                      f"Item Level: {level}", "--------", *mods])


class ItemVerdicts(unittest.TestCase):
    def test_single_useful_mod_is_not_destroyed_in_the_campaign(self):
        for text in (item("Boots", "Magic", ["10% increased Movement Speed"], names=("Swift Boots",)),
                     item("Rings", "Rare", ["+38 to maximum Life"]),
                     item("Staves", "Magic", ["+1 to Level of all Fire Spell Skills"], names=("Hot Staff",))):
            self.assertNotEqual(pi.verdict(pi.parse_item(text))["action"], "disenchant", text)

    def test_mangled_dash_keeps_tier(self):
        for dash in ("\u2014", "?", "\ufffd", "\u2013"):
            text = item("Rings", "Rare", [
                f'{{ Prefix Modifier "Virile" (Tier: 1) {dash} Life }}', "+119(100-119) to maximum Life"], 80)
            self.assertEqual(pi.parse_item(text)["explicits"][0].get("tier"), 1, dash)

    def test_file_encodings(self):
        text = item("Rings", "Rare", ["+38 to maximum Life"]) + "\n\u2014"
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
            self.assertEqual(pi.decode_text(text.encode(encoding)), text)

    def test_piped_input_ignores_console_encoding(self):
        text = item("Rings", "Rare", [
            '{ Prefix Modifier "Virile" (Tier: 1) \u2014 Life }', "+119(100-119) to maximum Life"], 80)
        run = subprocess.run([sys.executable, str(ROOT / "coach/poe2_item.py")], input=text.encode(),
                             capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertIn(b"tier 1", run.stdout)


class PriceLists(unittest.TestCase):
    def test_count_formats(self):
        for line in ("45x Exalted Orb", "45 Exalted Orb", "45xExalted Orb", "Exalted Orb x45",
                     "Exalted Orb 45", "Exalted Orb (45)", "Exalted Orb: 45", "x45 Exalted Orb", "- 45 Exalted Orb"):
            self.assertEqual(pp.parse_list_line(line), ("Exalted Orb", 45), line)
        self.assertEqual(pp.parse_list_line("Exalted Orb 1,250"), ("Exalted Orb", 1250))
        self.assertEqual(pp.parse_list_line("45ex"), ("ex", 45))
        self.assertEqual(pp.parse_list_lines("45 exalted, 3 divine"), [("exalted", 45), ("divine", 3)])
        self.assertEqual(pp.parse_list_lines("1,250 Exalted Orb"), [("Exalted Orb", 1250)])

    def test_names_that_hold_numbers_or_commas(self):
        for name in ("Uncut Skill Gem (Level 19)", "Uncut Skill Gem Level 19", "Hand of Wisdom, Again"):
            self.assertEqual(pp.parse_list_lines(name), [(name, 1)])
        self.assertEqual(pp.parse_list_line("3x Uncut Skill Gem (Level 19)"), ("Uncut Skill Gem (Level 19)", 3))

    def test_plural_aliases(self):
        self.assertEqual({pp.normalise(n) for n in ("divines", "Divine Orbs", "div", "divs")}, {"divine orb"})

    def test_list_after_a_pasted_item_is_counted(self):
        stack = ("Item Class: Stackable Currency\nRarity: Currency\nExalted Orb\n--------\n"
                 "Stack Size: 1,240/20\n--------\nShift click to unstack.\n")
        for gap in ("", "\n"):
            found = {e["name"]: e["count"] for e in pp.parse_entries(stack + gap + "12x Chaos Orb\n3x Divine Orb\n")}
            self.assertEqual(found, {"Exalted Orb": 1240, "Chaos Orb": 12, "Divine Orb": 3})

    def test_double_spaced_item_adds_no_noise(self):
        stack = "Item Class: Stackable Currency\nRarity: Currency\nExalted Orb\n--------\nStack Size: 4/20\n--------\nShift click to unstack."
        self.assertEqual(len(pp.parse_entries(stack.replace("\n", "\n\n"))), 1)


class BuildFiles(unittest.TestCase):
    def write(self, data):
        handle = tempfile.NamedTemporaryFile("w", suffix=".build", delete=False)
        self.addCleanup(os.unlink, handle.name)
        with handle:
            handle.write(data if isinstance(data, str) else json.dumps(data))
        return handle.name

    def test_pob2_weapon_set_three(self):
        self.assertEqual(pb.check_build({"name": "x", "passives": [{"id": "strength89", "weapon_set": 3}]}), [])

    def test_malformed_files_give_a_message(self):
        for data in ({"name": "x", "passives": 5}, {"name": "x", "skills": True},
                     {"name": "x", "skills": [{"id": "a", "support_skills": 7}]}):
            with self.assertRaises(pb.BuildError):
                pb.load(self.write(data))
        self.assertIsNone(pb.check_build_text('{"name": ' + "9" * 5000 + "}")[0])

    def test_diff_uses_level_ranges(self):
        def skill(name, *levels, supports=()):
            return {"id": f"Metadata/Items/Gems/SkillGem{name}", "level_interval": list(levels), "support_skills": list(supports)}
        guide = pb.load(self.write({"name": "g", "skills": [
            skill("Early", 1, 14), skill("Late", 65, 100),
            skill("Now", 1, 100, supports=[{"id": "Metadata/Items/Gems/SupportGemBig", "level_interval": [70, 100]}])]}))
        mine = pb.load(str(ROOT / "tests/fixtures/build_mine_synthetic.xml"))
        result = pb.diff(mine, guide)
        self.assertEqual(result["skills"]["missing"], ["Now"])
        self.assertEqual(len(result["later"]), 2)
        self.assertIn("Later, not yet: Late (level 65)", pb.render_diff(result))


if __name__ == "__main__":
    unittest.main()
