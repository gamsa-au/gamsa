"""The weekly clinical-update check (scraper/watch.py): is what came back the real page, and the check-by-hand fallback (Dec 2026).

Run from the repo root:  python3 -m unittest discover -s scraper/tests -v
No network: requests.get, the Internet Archive and the sleeps are replaced, and the state file lives in a temporary folder.
"""
import datetime as dt, io, json, pathlib, sys, tempfile, unittest
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import watch  # noqa: E402

# What the TGA, NHMRC and the Health Department send GitHub's servers (14 Dec 2026): about 2.7 KB, styled text, no links.
BLOCK_PAGE = '<html><head><meta http-equiv="Content-Type" content="text/html; charset=windows-1252"><style>h1{font-size:1.7em}</style></head><body><h1>Access Denied</h1><p>Your request was blocked.</p></body></html>'
REAL_PAGE = "<html><head><title>News</title></head><body>" + "".join(
    f'<p><a href="/news/{i}">Item {i} about people</a>. A longer sentence that reads like a real news summary, number {i}, with enough words in it.</p>' for i in range(60)) + "</body></html>"
FEED = '<?xml version="1.0"?><rss version="2.0"><channel><title>TGA</title><item><title>Testosterone shortage</title><link>https://x/1</link></item></channel></rss>'
EMPTY_FEED = '<?xml version="1.0"?><rss version="2.0"><channel><title>TGA</title></channel></rss>'


class Resp:
    def __init__(self, status=200, text=""):
        self.status_code, self.text, self.headers = status, text, {}

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            e = requests.HTTPError(f"{self.status_code}")
            e.response = self
            raise e


class LooksReal(unittest.TestCase):
    def test_block_page_is_not_real(self):
        self.assertIn("block page", watch.looks_real("https://www.health.gov.au/news", BLOCK_PAGE))

    def test_real_page(self):
        self.assertEqual(watch.looks_real("https://www.health.gov.au/news", REAL_PAGE), "")

    def test_feed(self):
        self.assertEqual(watch.looks_real("https://x/feed.xml", FEED), "")
        self.assertEqual(watch.looks_real("https://x/feed.xml", EMPTY_FEED), "an empty feed")

    def test_page_where_a_feed_was_expected(self):
        self.assertEqual(watch.looks_real("https://x/feed.xml", REAL_PAGE), "a web page instead of the feed")


class Fetch(unittest.TestCase):
    def setUp(self):
        self.saved = (watch.requests.get, watch.time.sleep, dict(watch._robots))
        watch.time.sleep = lambda s: None
        watch._robots.clear()
        self.now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
        self.pages = {}

    def tearDown(self):
        watch.requests.get, watch.time.sleep = self.saved[0], self.saved[1]
        watch._robots.clear(); watch._robots.update(self.saved[2])

    def get(self, url, **kw):
        if url.endswith("/robots.txt"):
            return Resp(403, BLOCK_PAGE)
        if url.startswith("https://web.archive.org/save/"):
            r = Resp(302); r.headers = {"Location": f"/web/{self.now}/{url[len('https://web.archive.org/save/'):]}"}
            return r
        if url.startswith("https://web.archive.org/web/"):
            return Resp(200, self.pages["archive"])
        return self.pages["direct"]

    def test_direct_page_is_used_when_real(self):
        self.pages["direct"] = Resp(200, REAL_PAGE)
        watch.requests.get = self.get
        text, how, copy = watch.fetch("https://auspath.org.au/standards-of-care/")
        self.assertEqual((how, copy), ("direct", ""))

    def test_blocked_site_is_read_through_the_archive(self):
        self.pages.update(direct=Resp(403, BLOCK_PAGE), archive=REAL_PAGE)
        watch.requests.get = self.get
        text, how, copy = watch.fetch("https://www.health.gov.au/news")
        self.assertEqual(how, "archive")
        self.assertEqual(copy, dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"))

    def test_200_block_page_counts_as_blocked(self):
        self.pages.update(direct=Resp(200, BLOCK_PAGE), archive=REAL_PAGE)
        watch.requests.get = self.get
        self.assertEqual(watch.fetch("https://www.health.gov.au/news")[1], "archive")

    def test_archive_copy_that_is_a_block_page_is_not_a_reading(self):
        self.pages.update(direct=Resp(403, BLOCK_PAGE), archive=BLOCK_PAGE)
        watch.requests.get = self.get
        with self.assertRaises(RuntimeError) as cm:
            watch.fetch("https://www.health.gov.au/news")
        self.assertIn("is a block page", str(cm.exception))


class HandCheck(unittest.TestCase):
    URL = watch.SOURCES[0][1]

    def test_recent_read_needs_no_hand_check(self):
        today = dt.date(2026, 12, 14)
        state = {self.URL: {"checked": "2026-12-07"}}
        self.assertEqual(watch.hand_list(state, today), [])

    def test_unread_for_21_days_needs_a_person(self):
        today = dt.date(2026, 12, 14)
        state = {self.URL: {"checked": "2026-11-23"}}
        self.assertEqual([n for n, _, _ in watch.hand_list(state, today)], [watch.SOURCES[0][0]])
        state = {self.URL: {"checked": "2026-11-24"}}
        self.assertEqual(watch.hand_list(state, today), [])

    def test_never_read_counts_from_the_first_failed_try(self):
        today = dt.date(2026, 12, 14)
        self.assertEqual(watch.hand_list({"_firstFailed": {self.URL: "2026-12-10"}}, today), [])
        self.assertEqual(len(watch.hand_list({"_firstFailed": {self.URL: "2026-11-01"}}, today)), 1)
        self.assertEqual(watch.hand_list({}, today), [])   # never tried: nothing to say yet


class Main(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (watch.STATE, watch.fetch, watch.alert_emails, watch.time.sleep, watch.SOURCES)
        watch.STATE = pathlib.Path(self.tmp.name) / "watch-state.json"
        watch.alert_emails = lambda: []
        watch.time.sleep = lambda s: None
        watch.SOURCES = [("Good", "https://good.example/"), ("Blocked", "https://blocked.example/feed.xml")]
        self.blocked = True
        def fake(url):
            if "blocked" in url and self.blocked:
                raise RuntimeError("the site turned GitHub away (HTTP 403), and the Internet Archive has no copy")
            return (FEED if url.endswith(".xml") else REAL_PAGE), "direct", ""
        watch.fetch = fake

    def tearDown(self):
        watch.STATE, watch.fetch, watch.alert_emails, watch.time.sleep, watch.SOURCES = self.saved
        self.tmp.cleanup()

    def run_main(self, today, catchup=False):
        out = io.StringIO()
        with redirect_stdout(out):
            watch.main(catchup=catchup, today=today)
        return out.getvalue().split("\n")

    def test_unread_source_becomes_a_hand_check_after_21_days_and_clears(self):
        d = dt.date(2026, 11, 1)
        first = self.run_main(d)
        self.assertIn("WATCH_UNREAD", first); self.assertIn("WATCH_HANDCLEAR", first)
        self.assertNotIn("WATCH_HAND", first)
        mid = self.run_main(d + dt.timedelta(days=7))
        self.assertNotIn("WATCH_HAND", mid)
        late = self.run_main(d + dt.timedelta(days=21))
        self.assertIn("WATCH_HAND", late); self.assertIn("WATCH_UNREAD", late)
        self.assertIn("https://blocked.example/feed.xml", pathlib.Path("/tmp/watch-hand.md").read_text())
        self.blocked = False
        fixed = self.run_main(d + dt.timedelta(days=22), catchup=True)
        self.assertIn("WATCH_HANDCLEAR", fixed); self.assertIn("WATCH_ALLREAD", fixed)
        self.assertEqual(json.loads(watch.STATE.read_text())["_firstFailed"], {})

    def test_missed_sunday_makes_the_daily_run_do_the_full_pass(self):
        d = dt.date(2026, 12, 6)
        self.blocked = False
        self.run_main(d)
        seen_before = json.loads(watch.STATE.read_text())["_lastWeekly"]
        self.assertEqual(seen_before, "2026-12-06")
        out = self.run_main(d + dt.timedelta(days=8), catchup=True)   # Monday after a missed Sunday
        self.assertTrue(any("does the full pass" in l for l in out))
        self.assertEqual(json.loads(watch.STATE.read_text())["_lastWeekly"], "2026-12-14")

    def test_catchup_within_the_week_reads_only_the_unread_source(self):
        d = dt.date(2026, 12, 6)
        self.run_main(d)                       # Blocked is unread
        self.blocked = False
        out = self.run_main(d + dt.timedelta(days=2), catchup=True)
        self.assertIn("WATCH_ALLREAD", out)
        self.assertFalse(any("does the full pass" in l for l in out))

    def test_dropped_source_is_forgotten(self):
        watch.STATE.write_text(json.dumps({"https://old.example/": {"checked": "2026-12-01", "seen": ["a"]}}))
        self.blocked = False
        self.run_main(dt.date(2026, 12, 6))
        self.assertNotIn("https://old.example/", json.loads(watch.STATE.read_text()))


if __name__ == "__main__":
    unittest.main()
