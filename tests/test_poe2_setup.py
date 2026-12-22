import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "coach"))
import poe2_setup as ps  # noqa: E402

LINK = "https://mobalytics.gg/poe-2/builds/spud-the-king-warrior-leveling-build"


class Setup(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.coach = self.root / "coach"
        shutil.copytree(ROOT / "coach", self.coach, ignore=lambda d, names: [
            n for n in names if n == "__pycache__" or (n.startswith("character-") and n != ps.TEMPLATE)])
        shutil.copy(ROOT / ps.INSTRUCTIONS, self.root)
        patch = mock.patch.object(ps, "HERE", self.coach)
        patch.start()
        self.addCleanup(patch.stop)

    def run_cli(self, *args, answers=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch("builtins.input", side_effect=answers or EOFError):
            code = ps.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_questions_make_a_character(self):
        code, out, _ = self.run_cli("new", answers=["Smashy Boi", "warrior", "", "24", "not a link", LINK])
        self.assertEqual(code, 0)
        self.assertIn("isn't a web link", out)
        c = ps.read_character(self.coach / "character-smashy-boi.md")
        self.assertEqual((c["Name"], c["Class"], c["Level"], c["Mode"], c["Guide link"], c["Active"]),
                         ("Smashy Boi", "Warrior", "24", "softcore trade", LINK, "yes"))

    def test_only_the_newest_is_active(self):
        for name in ("One", "Two", "Three"):
            self.assertEqual(self.run_cli("new", "--name", name, "--guide", LINK)[0], 0)
        active = [c["Name"] for c in ps.characters(self.coach) if ps.is_active(c)]
        self.assertEqual(active, ["Three"])
        self.assertEqual(self.run_cli("list")[1].count("*"), 2)      # the character and the legend

    def test_never_overwrites_or_escapes(self):
        self.run_cli("new", "--name", "One")
        self.assertEqual(self.run_cli("new", "--name", "one")[0], 1)
        self.assertEqual(self.run_cli("new", "--name", "template")[0], 1)
        self.assertEqual(self.run_cli("new", "--name", "!!!")[0], 1)
        self.run_cli("new", "--name", "../../evil")
        self.assertEqual([p for p in self.root.rglob("*evil*") if p.parent != self.coach], [])

    def test_guide_links(self):
        self.assertEqual(ps.check_guide_link(LINK), (LINK, ""))
        self.assertEqual(ps.check_guide_link("mobalytics.gg/poe-2/builds/x")[0], "https://mobalytics.gg/poe-2/builds/x")
        self.assertIn("another game", ps.check_guide_link("https://mobalytics.gg/diablo-4/builds/x")[1])
        self.assertIn("one single build", ps.check_guide_link("https://mobalytics.gg/poe-2/starter-builds")[1])
        for bad in ("", "warrior", "javascript:alert(1)", "file:///c:/x"):
            with self.assertRaises(ps.SetupError):
                ps.check_guide_link(bad)

    def test_check_reports_problems(self):
        self.assertEqual(self.run_cli("check")[0], 0)
        (self.coach / "03-builds.md").unlink()
        code, out, _ = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("03-builds.md", out)

    def test_pack_leaves_characters_out(self):
        self.run_cli("new", "--name", "Secretname")
        self.assertNotIn("Secretname", ps.pack(self.coach))


class Kit(unittest.TestCase):
    def test_instructions_fit_the_smallest_box(self):
        self.assertLess(len((ROOT / ps.INSTRUCTIONS).read_text(encoding="utf-8")), ps.INSTRUCTION_LIMIT)

    def test_all_in_one_is_up_to_date(self):
        self.assertEqual((ROOT / ps.ALL_IN_ONE).read_text(encoding="utf-8"), ps.pack(ROOT / "coach"),
                         "Run: python coach/poe2_setup.py pack")


if __name__ == "__main__":
    unittest.main()
