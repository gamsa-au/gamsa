"""Broken-link list (data/links-state.json) and the daily re-check (Dec 2026).

Run from the repo root:  python3 -m unittest discover -s scraper/tests -v
No network: links.check is replaced, and the state file and built pages live in a temporary folder.
"""
import io, json, pathlib, sys, tempfile, unittest
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import links  # noqa: E402


class LinksState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(self.tmp.name)
        self.saved = (links.STATE, links.D, links.check, links.time.sleep)
        links.STATE, links.D = t / "data" / "links-state.json", t / "dist"
        links.D.mkdir()
        links.time.sleep = lambda s: None
        self.page('<a href="https://a.example/gone">A</a> <a href="https://b.example/x">B</a> <a href="https://c.example/">C</a>')

    def tearDown(self):
        links.STATE, links.D, links.check, links.time.sleep = self.saved
        self.tmp.cleanup()

    def page(self, html):
        (links.D / "index.html").write_text(f"<html><body>{html}</body></html>")

    def state(self):
        return json.loads(links.STATE.read_text())

    def run_quiet(self, fn):
        out = io.StringIO()
        with redirect_stdout(out):
            fn()
        return out.getvalue()

    def test_save_keeps_first_seen_day(self):
        links.save_state({"https://a.example/gone": 404})
        first = self.state()["broken"]["https://a.example/gone"]
        self.assertEqual(first["code"], "404")
        first_since = first["since"]
        links.STATE.write_text(json.dumps({"checkedAt": "2026-11-01", "broken": {"https://a.example/gone": dict(first, since="2026-11-01")}}))
        links.save_state({"https://a.example/gone": 410})
        again = self.state()["broken"]["https://a.example/gone"]
        self.assertEqual(again["since"], "2026-11-01")
        self.assertEqual(again["code"], "410")
        self.assertTrue(first_since)

    def test_save_drops_links_that_work(self):
        links.save_state({"https://a.example/gone": 404})
        links.save_state({})
        self.assertEqual(self.state()["broken"], {})

    def test_recheck_drops_working_and_removed_links(self):
        links.STATE.parent.mkdir(parents=True, exist_ok=True)
        links.STATE.write_text(json.dumps({"checkedAt": "2026-12-01", "broken": {
            "https://a.example/gone": {"code": "404", "since": "2026-12-01", "checked": "2026-12-01"},
            "https://b.example/x": {"code": "503", "since": "2026-12-01", "checked": "2026-12-01"},
            "https://old.example/moved": {"code": "404", "since": "2026-12-01", "checked": "2026-12-01"}}}))
        links.check = lambda u: {"https://a.example/gone": 404, "https://b.example/x": 200}[u]
        out = self.run_quiet(links.recheck)
        broken = self.state()["broken"]
        self.assertEqual(list(broken), ["https://a.example/gone"])   # b works again; old is no longer on any page
        self.assertNotEqual(broken["https://a.example/gone"]["checked"], "2026-12-01")
        self.assertNotIn("LINKS_CLEAR", out)

    def test_recheck_timeout_keeps_entry(self):
        links.STATE.parent.mkdir(parents=True, exist_ok=True)
        entry = {"code": "404", "since": "2026-12-01", "checked": "2026-12-01"}
        links.STATE.write_text(json.dumps({"checkedAt": "2026-12-01", "broken": {"https://a.example/gone": entry}}))
        links.check = lambda u: "ReadTimeout"
        out = self.run_quiet(links.recheck)
        self.assertEqual(self.state()["broken"], {"https://a.example/gone": entry})
        self.assertNotIn("LINKS_CLEAR", out)

    def test_recheck_all_clear(self):
        links.STATE.parent.mkdir(parents=True, exist_ok=True)
        links.STATE.write_text(json.dumps({"checkedAt": "2026-12-01", "broken": {
            "https://b.example/x": {"code": "500", "since": "2026-12-01", "checked": "2026-12-01"}}}))
        links.check = lambda u: 301
        out = self.run_quiet(links.recheck)
        self.assertEqual(self.state()["broken"], {})
        self.assertIn("LINKS_CLEAR", out)

    def test_recheck_with_no_state_is_clear(self):
        out = self.run_quiet(links.recheck)
        self.assertIn("LINKS_CLEAR", out)

    def test_blocked_is_not_broken(self):
        for code in (200, 301, 401, 403, 405, 429, "ReadTimeout"):
            self.assertFalse(links.is_broken(code), code)
        for code in (404, 410, 500, "SSLError (certificate failed)"):
            self.assertTrue(links.is_broken(code), code)


if __name__ == "__main__":
    unittest.main()
