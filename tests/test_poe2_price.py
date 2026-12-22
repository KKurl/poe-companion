import copy
import io
import json
import sys
import tempfile
import threading
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "coach"))
import poe2_price as pp  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeNinja(BaseHTTPRequestHandler):
    agents: list = []
    queries: list = []
    currency_status = 200
    broken_types: set = {"Runes"}

    def do_GET(self):  # noqa: N802
        url, query = urlparse(self.path), parse_qs(urlparse(self.path).query)
        FakeNinja.agents.append(self.headers["User-Agent"])
        FakeNinja.queries.append(query)
        kind = query.get("type", [""])[0]
        status, body = 200, {"core": load("ninja_exchange_currency.json")["core"], "lines": []}
        if url.path.endswith("/leagues"):
            body = load("ninja_leagues.json")
        elif kind == "Currency":
            status, body = self.currency_status, load("ninja_exchange_currency.json")
        elif kind == "UniqueWeapons":
            body = load("ninja_stash_unique_weapons.json")
        elif kind in self.broken_types:
            status = 500
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *args):
        pass


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = pp.main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


class PriceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeNinja)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        FakeNinja.agents, FakeNinja.queries = [], []
        FakeNinja.currency_status, FakeNinja.broken_types = 200, {"Runes"}
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "prices.json"

    def update(self, *extra):
        return run("--data", self.data, "update", "--contact", "test@example.com",
                   "--delay", "0", "--base-url", self.url, *extra)

    def snapshot(self):
        self.assertEqual(self.update()[0], 0)
        return pp.load_snapshot(self.data)

    def test_update_writes_snapshot(self):
        snap = self.snapshot()
        self.assertEqual(snap["league"], "Conquerors of Wraeclast")
        self.assertEqual(snap["core"], {"primary": "divine",
                                        "rates": {"exalted": 300, "chaos": 24.6}})
        self.assertEqual(snap["failed"], ["Runes"])
        self.assertEqual(len(snap["items"]), 10)
        self.assertEqual(set(FakeNinja.agents), {"poe-companion/1.0 (contact: test@example.com)"})
        self.assertEqual(len(FakeNinja.queries), 1 + len(pp.EXCHANGE_TYPES) + len(pp.UNIQUE_TYPES))
        self.assertEqual(FakeNinja.queries[1]["league"], ["Conquerors of Wraeclast"])

    def test_unchanged_prices_leave_the_file_alone(self):
        self.snapshot()
        before = self.data.read_bytes()
        self.assertIn("not changed", self.update()[1])
        self.assertEqual(self.data.read_bytes(), before)

    def test_failed_category_keeps_previous_prices(self):
        self.snapshot()
        FakeNinja.broken_types = {"UniqueWeapons", "Runes"}
        # A failed category that had data keeps it and is flagged as older.
        original = FakeNinja.do_GET

        def broken(handler):
            if "UniqueWeapons" in handler.path:
                handler.send_response(500)
                handler.end_headers()
            else:
                original(handler)

        FakeNinja.do_GET = broken
        self.addCleanup(setattr, FakeNinja, "do_GET", original)
        self.assertEqual(self.update()[0], 0)
        snap = pp.load_snapshot(self.data)
        self.assertEqual(snap["carried_over"], ["UniqueWeapons"])
        self.assertTrue(any(i["name"] == "Makoto" for i in snap["items"]))
        self.assertIn("older: UniqueWeapons", pp.snapshot_header(snap))

    def test_currency_failure_and_429_save_nothing(self):
        for status in (500, 429):
            FakeNinja.currency_status = status
            code, _, err = self.update()
            self.assertEqual(code, 1)
            self.assertIn("othing was saved", err)
            self.assertFalse(self.data.exists())

    def test_contact_and_league_are_checked(self):
        with unittest.mock.patch.dict("os.environ", {"POE2_CONTACT": ""}):
            code, _, err = run("--data", self.data, "update", "--base-url", self.url)
        self.assertEqual(code, 1)
        self.assertIn("contact", err)
        self.assertIn("Available", self.update("--league", "Nope")[2])

    def test_rate_direction(self):
        core = load("ninja_exchange_currency.json")["core"]
        self.assertAlmostEqual(pp.convert(0.003333, core, "exalted"), 1, places=3)
        self.assertAlmostEqual(pp.convert(0.04065, core, "chaos"), 1, places=2)
        self.assertEqual(pp.convert(2, core, "divine"), 2)
        flipped = {"primary": "divine", "rates": {"exalted": 1 / 300}}
        with self.assertRaises(pp.PriceError):
            pp.check_rates(flipped, [{"name": "Exalted Orb", "primary": 0.003333}])

    def test_find(self):
        self.snapshot()
        code, out, _ = run("--data", self.data, "find", "orb", "of", "annulment")
        self.assertEqual(code, 0)
        self.assertIn("104 exalted / 0.35 divine", out)
        self.assertIn("1.00 divine", run("--data", self.data, "find", "div")[1])
        self.assertIn("Closest names", run("--data", self.data, "find", "anulment")[1])
        self.assertIn("too few", run("--data", self.data, "find", "test relic blade")[1])
        code, out, _ = run("--data", self.data, "find", "zzzzzz")
        self.assertEqual(code, 1)
        self.assertIn("trade2", out)

    def test_value_list_and_pasted_items(self):
        snap = self.snapshot()
        text = ("# my stash\n300x Exalted Orb\n2 Divine Orbs\nChaos Orb x246\n"
                "Orb of Annulment, 10\nGreatr Exalted Orb\n"
                + (FIXTURES / "item_currency_stack.txt").read_text(encoding="utf-8") + "\n"
                + (FIXTURES / "item_rare_boots_plain.txt").read_text(encoding="utf-8") + "\n"
                + "Item Class: Quarterstaves\nRarity: Unique\nRuneseeker's Call\nRunic Fork\n"
                  "--------\nItem Level: 90\n")
        result = pp.value_entries(snap, pp.parse_entries(text))
        totals = {p["name"]: p["total"] for p in result["priced"] if p["rarity"] is None}
        self.assertAlmostEqual(totals["Exalted Orb"], 1, places=2)
        self.assertAlmostEqual(totals["Divine Orbs"], 2)
        self.assertAlmostEqual(totals["Chaos Orb"], 10, places=1)
        self.assertAlmostEqual(totals["Orb of Annulment"], 3.468)
        pasted = {p["name"]: p for p in result["priced"] if p["rarity"]}
        self.assertEqual(pasted["Exalted Orb"]["count"], 1240)
        self.assertEqual(pasted["Runeseeker's Call"]["total"], 335.4)
        reasons = {e["name"]: why for e, why in result["unpriced"]}
        self.assertIn("did you mean Greater Exalted Orb", reasons["Greatr Exalted Orb"])
        self.assertIn("no fixed price", reasons["Test Stride"])

    def test_list_line_formats(self):
        for line, expected in {
            "12x Exalted Orb": ("Exalted Orb", 12), "12 Exalted Orb": ("Exalted Orb", 12),
            "Exalted Orb x12": ("Exalted Orb", 12), "Exalted Orb: 1,200": ("Exalted Orb", 1200),
            "- Exalted Orb": ("Exalted Orb", 1),
            "Uncut Skill Gem (Level 19)": ("Uncut Skill Gem (Level 19)", 1),
        }.items():
            with self.subTest(line=line):
                self.assertEqual(pp.parse_list_line(line), expected)

    def test_age_warning(self):
        snap = copy.deepcopy(self.snapshot())
        now = datetime.now(timezone.utc)
        self.assertNotIn("WARNING", pp.snapshot_header(snap, now))
        self.assertIn("over 24 hours", pp.snapshot_header(snap, now + timedelta(hours=25)))

    def test_missing_file(self):
        code, _, err = run("--data", self.data, "find", "divine")
        self.assertEqual(code, 1)
        self.assertIn("update --contact", err)


if __name__ == "__main__":
    unittest.main()
