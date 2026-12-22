"""Run from the repo root:  python -m unittest tests.test_poe2_build -v

Every fixture is synthetic: written by hand to match the save format in the
Path of Building 2 source, so no real player's build is stored here.
"""
import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "coach"))
import poe2_build as pb  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
MINE = FIXTURES / "build_mine_synthetic.xml"
GUIDE = FIXTURES / "build_guide_synthetic.xml"
PLAN = FIXTURES / "build_guide_synthetic.build"


def run(*argv, stdin=""):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
            mock.patch("sys.stdin", io.StringIO(stdin)):
        status = pb.main([str(a) for a in argv])
    return status, out.getvalue(), err.getvalue()


class Codes(unittest.TestCase):
    def test_round_trip_is_exact(self):
        xml = MINE.read_text(encoding="utf-8")
        code = pb.encode_xml(xml)
        self.assertNotRegex(code, r"[+/\s]")
        self.assertEqual(pb.decode_code(code), xml)

    def test_wrapped_or_unpadded_code_still_reads(self):
        code = pb.encode_xml("<PathOfBuilding2/>" + " " * 50)
        wrapped = "\n".join(code[i:i + 20] for i in range(0, len(code), 20)).replace("=", "")
        self.assertTrue(pb.decode_code(wrapped).startswith("<PathOfBuilding2/>"))

    def test_damaged_codes(self):
        code = pb.encode_xml(MINE.read_text(encoding="utf-8"))
        for bad in (code[:len(code) // 2], "A" * 200, "not a code! " * 20):
            with self.subTest(bad=bad[:12]), self.assertRaises(pb.BuildError):
                pb.decode_code(bad)

    def test_zip_bomb_refused(self):
        bomb = base64.urlsafe_b64encode(zlib.compress(b"a" * 200_000)).decode()
        with mock.patch.object(pb, "MAX_XML", 100_000), self.assertRaisesRegex(pb.BuildError, "too big"):
            pb.decode_code(bomb)

    def test_entities_and_wrong_roots_refused(self):
        for xml, why in (('<!DOCTYPE x [<!ENTITY a "b">]><PathOfBuilding2/>', "DOCTYPE"),
                         ("<PathOfBuilding/>", "Exile 1"), ("<Other/>", "Expected"), ("<PathOfBuilding2>", "not valid")):
            with self.subTest(xml=xml), self.assertRaisesRegex(pb.BuildError, why):
                pb.parse_xml(xml)


class Summary(unittest.TestCase):
    def test_pob_summary(self):
        info = pb.load(str(MINE))
        self.assertEqual((info["class"], info["ascendancy"], info["level"]), ("Warrior", "None", 24))
        self.assertEqual(info["stats"]["Life"], 612)
        self.assertNotIn("NetLifeRegen", info["stats"])           # inf is dropped
        self.assertEqual([g["name"] for s in info["skills"] for g in s["actives"]], ["Rolling Slam", "Earthquake"])
        self.assertEqual(info["skills"][0]["supports"][0]["name"], "Rage I")
        self.assertTrue(info["skills"][0]["main"])
        self.assertEqual(info["weapon_set_passives"], {"1": [103]})
        self.assertEqual(info["gear"]["Weapon 1"]["mods"], ["25% increased Physical Damage", "+12 to Strength"])
        self.assertEqual(info["gear"]["Belt"]["name"], "Sturdy Iron Belt of the Seal")
        self.assertTrue(info["gear"]["Belt"]["corrupted"])
        self.assertEqual(info["notes"], "First character. Bought the belt on trade.")

    def test_active_sets_are_used(self):
        info = pb.load(str(GUIDE))
        self.assertEqual(info["gear"]["Ring 1"]["name"], "Kraken Loop")
        self.assertEqual(info["passives"], [100, 101, 102, 200, 201])
        self.assertEqual(len(info["skills"]), 2)
        self.assertEqual(info["gear"]["Weapon 1"]["mods"], ["Current line that applies"])

    def test_build_file_summary(self):
        info = pb.load(str(PLAN))
        self.assertEqual(info["passives"], ["strength89", "strength90"])
        self.assertEqual(info["skills"][0]["actives"][0]["name"], "Rolling Slam")
        self.assertEqual(info["gear"]["Weapon 1"]["mods"], ["Highest physical damage", "Strength"])
        self.assertEqual(info["gear"]["Weapon 1 (option 2)"]["name"], "Synthetic Crusher")
        self.assertIn("Charm 1", info["gear"])
        self.assertIn("Not a real build.", info["notes"])

    def test_show_text_json_and_stdin(self):
        status, text, _ = run("show", MINE)
        self.assertEqual(status, 0)
        self.assertIn("Lightning resistance: -3%", text)
        self.assertIn("below the 75% cap", text)
        code = pb.encode_xml(MINE.read_text(encoding="utf-8"))
        self.assertEqual(run("show", "-", stdin=code)[1], text)
        self.assertEqual(run("show", code)[1], text)
        self.assertEqual(json.loads(run("show", MINE, "--json")[1])["level"], 24)


class NotImported(unittest.TestCase):
    """A code generated before the character was imported."""
    TREE = '<Tree activeSpec="1"><Spec nodes="{}" treeVersion="1_0"/></Tree>'
    SKILL = ('<Skills activeSkillSet="1"><SkillSet id="1"><Skill enabled="true">'
             '<Gem nameSpec="Twister" level="7"/></Skill></SkillSet></Skills>')

    def show(self, nodes, skills=""):
        return run("show", "-", stdin='<PathOfBuilding2><Build className="Huntress" level="1"/>'
                                      f"{self.TREE.format(nodes)}{skills}</PathOfBuilding2>")[1]

    def test_blank_build_names_both_buttons(self):
        out = self.show("50459")
        self.assertIn("NOT IMPORTED", out)
        self.assertIn("'Passive Tree and Jewels', then 'Items and Skills'", out)

    def test_half_import_names_the_missed_button(self):
        tree_only, items_only = self.show("1,2,3"), self.show("50459", self.SKILL)
        self.assertIn("press 'Items and Skills'", tree_only)
        self.assertNotIn("Passive Tree and Jewels", tree_only)
        self.assertIn("press 'Passive Tree and Jewels'", items_only)
        self.assertNotIn("Items and Skills", items_only)

    def test_full_import_and_build_files_stay_quiet(self):
        self.assertNotIn("NOT IMPORTED", self.show("1,2,3", self.SKILL))
        for path in (MINE, PLAN):
            self.assertNotIn("NOT IMPORTED", run("show", path)[1])


class Diff(unittest.TestCase):
    def test_pob_against_pob(self):
        result = pb.diff(pb.load(str(MINE)), pb.load(str(GUIDE)))
        self.assertEqual(result["passives"], {"matching": 3, "missing": [200, 201], "extra": [103, 900]})
        self.assertEqual(result["skills"]["missing"], ["Molten Forge"])
        self.assertEqual(result["skills"]["extra"], ["Earthquake"])
        self.assertEqual(result["skills"]["supports"],
                         [{"skill": "Rolling Slam", "missing": ["Elemental Penetration"], "extra": []}])
        gear = {row["slot"]: row["status"] for row in result["gear"]}
        self.assertEqual(gear, {"Weapon 1": "different", "Ring 1": "empty"})
        life = next(r for r in result["stats"] if r["stat"] == "Life")
        self.assertEqual(life["gap"], 612 - 2400)
        self.assertTrue(any("levelling version" in w for w in result["warnings"]))
        self.assertIn("add support Elemental Penetration", pb.render_diff(result))

    def test_pob_against_build_file(self):
        result = pb.diff(pb.load(str(MINE)), pb.load(str(PLAN)))
        self.assertIsNone(result["passives"])
        self.assertEqual(result["skills"]["missing"], [])
        self.assertEqual(result["skills"]["supports"][0]["missing"], ["Fire Penetration"])

    def test_same_build_has_no_differences(self):
        result = pb.diff(pb.load(str(GUIDE)), pb.load(str(GUIDE)))
        self.assertEqual((result["gear"], result["warnings"], result["passives"]["missing"]), ([], [], []))


class Links(unittest.TestCase):
    def test_raw_urls(self):
        for link, raw in {
            "https://pobb.in/AbC_-1": "https://pobb.in/pob/AbC_-1",
            "https://poe.ninja/poe2/pob/1a2b": "https://poe.ninja/poe2/pob/raw/1a2b",
            "https://maxroll.gg/poe2/pob/xyz": "https://maxroll.gg/poe2/api/pob/xyz",
            "https://pob.codes/b/xyz?ref=1": "https://api.pob.codes/xyz/raw",
            "https://poe2db.tw/pob/xyz": "https://poe2db.tw/pob/xyz/raw",
        }.items():
            self.assertEqual(pb.raw_url(link), raw)

    def test_other_links_refused(self):
        for link in ("http://pobb.in/abc", "https://pobb.in.evil.example/abc", "https://pobb.in/../x",
                     "https://user@pobb.in/abc", "https://example.com/"):
            with self.subTest(link=link), self.assertRaises(pb.BuildError):
                pb.raw_url(link)
        with self.assertRaisesRegex(pb.BuildError, "Copy Code"):
            pb.raw_url("https://mobalytics.gg/poe-2/builds/some-guide")

    def test_blocked_network_says_paste(self):
        opener = mock.Mock()
        opener.open.side_effect = urllib.error.URLError("blocked")
        with mock.patch("urllib.request.build_opener", return_value=opener):
            status, _, err = run("show", "https://pobb.in/abc")
        self.assertEqual(status, 2)
        self.assertIn("Paste the code instead", err)


class BuildFiles(unittest.TestCase):
    def test_valid(self):
        status, out, _ = run("validate", PLAN)
        self.assertEqual(status, 0)
        self.assertIn("2 passives, 2 skills, 3 inventory slots", out)

    def test_each_problem_is_named(self):
        bad = {"author": 5, "passives": [{"weapon_set": 4, "id": "a"}, {}, 7, {"id": "b", "level_interval": [50, 2]}],
               "skills": [{"id": "x", "support_skills": "y", "level": 3}], "inventory_slots": ["Ring1", {"slot_x": -1}]}
        text = "\n".join(pb.check_build(bad))
        for expected in ("name: missing", "author: must be text", "passives[0].weapon_set: must be 0, 1, 2 or 3",
                         "passives[1].id: missing", "passives[2]: must be", "passives[3].level_interval: range runs backwards",
                         "skills[0].support_skills: must be a list", "skills[0].level: not a field",
                         "inventory_slots[0]: must be an object", "inventory_slots[1].inventory_id: missing",
                         "inventory_slots[1].slot_x: must be a whole number"):
            self.assertIn(expected, text)

    def test_broken_json(self):
        self.assertIn("line 1", pb.check_build_text('{"name": }')[1][0])


class Install(unittest.TestCase):
    def test_install_never_overwrites_without_force(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(run("install", PLAN, "--dir", folder)[0], 0)
            target = Path(folder) / PLAN.name
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["name"], "Synthetic Slam Guide")
            target.write_text("mine", encoding="utf-8")
            status, _, err = run("install", PLAN, "--dir", folder)
            self.assertEqual((status, target.read_text(encoding="utf-8")), (2, "mine"))
            self.assertIn("--force", err)
            self.assertEqual(run("install", PLAN, "--dir", folder, "--force")[0], 0)

    def test_pob_code_and_invalid_files_are_not_installed(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIn("Export Selected Sets", run("install", MINE, "--dir", folder)[2])
            broken = Path(folder) / "broken.build"
            broken.write_text('{"author": "x"}', encoding="utf-8")
            out = Path(folder) / "out"
            out.mkdir()
            self.assertEqual(run("install", broken, "--dir", out)[0], 2)
            self.assertEqual(list(out.iterdir()), [])

    def test_folder_search_prefers_the_real_one(self):
        with tempfile.TemporaryDirectory() as folder:
            home, cloud = Path(folder) / "home", Path(folder) / "OneDrive"
            places = pb.planner_candidates({"USERPROFILE": str(home), "OneDrive": str(cloud)})
            self.assertEqual(places[0], home / "Documents" / "My Games" / "Path of Exile 2")
            with self.assertRaises(pb.BuildError):
                pb.find_planner_dir(places)
            game = cloud / "Documents" / "My Games" / "Path of Exile 2"
            game.mkdir(parents=True)
            self.assertEqual(pb.find_planner_dir(places), game / "BuildPlanner")


class Commands(unittest.TestCase):
    def test_encode_then_decode_through_files(self):
        with tempfile.TemporaryDirectory() as folder:
            code, xml = Path(folder) / "c.txt", Path(folder) / "x.xml"
            self.assertEqual(run("encode", MINE, "-o", code)[0], 0)
            self.assertEqual(run("decode", code, "-o", xml)[0], 0)
            self.assertEqual(xml.read_text(encoding="utf-8").strip(), MINE.read_text(encoding="utf-8").strip())

    def test_missing_file_message(self):
        self.assertIn("No file called", run("show", "nope.txt")[2])


if __name__ == "__main__":
    unittest.main()
