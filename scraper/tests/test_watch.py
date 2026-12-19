"""The weekly clinical-update check (scraper/watch.py): is what came back the real page, and the check-by-hand fallback (Dec 2026).

Run from the repo root:  python3 -m unittest discover -s scraper/tests -v
No network: requests.get, the Internet Archive and the sleeps are replaced, and the state file lives in a temporary folder.
"""
import datetime as dt, io, json, pathlib, sys, tempfile, unittest
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import watch  # noqa: E402
import watch_topics  # noqa: E402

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


TGA_BODY = """TGA Health Professional Update - 18 December 2026
Click here to view this email in your web browser.
Health professional update
Safety warning for people taking finasteride or dutasteride: reports of persistent sexual dysfunction and suicidal thoughts.
Other news this week about something else entirely.
"""


def mail(id, frm, subject, body="", auth="spf=pass dkim=pass dmarc=pass"):
    return {"id": id, "from_addr": frm, "subject": subject, "body": body, "auth": auth}


class Topics(unittest.TestCase):
    def test_clinical_routine_and_nothing(self):
        self.assertTrue(watch.is_clinical("Safety warning for people taking finasteride or dutasteride"))
        self.assertTrue(watch.is_clinical("NHMRC updates guidelines for trans and gender diverse people"))
        self.assertTrue(watch.is_clinical("Puberty blockers: new advice"))
        for routine in ("Substitutions available during shortage of nicorandil tablets", "Growth hormone supply update", "Statement on gender equality"):
            self.assertFalse(watch.is_clinical(routine)); self.assertTrue(watch.KEYWORDS.search(routine), routine)
        self.assertFalse(watch.KEYWORDS.search("PBS subsidy arrangements for nicorandil tablets"))

    def test_pages_for_adds_supply_and_costs_only_to_clinical_items(self):
        paths = [p for p, _ in watch.pages_for("Shortage of testosterone cream", "TGA email alert")]
        self.assertIn("/medicines/testosterone-cream", paths); self.assertIn("/supply", paths)
        self.assertEqual(watch.pages_for("Shortage of nicorandil tablets", "TGA email alert"), [])
        self.assertIn("/costs/pbs-medicines", [p for p, _ in watch.pages_for("New PBS listing for oestradiol patches", "PBS news")])

    def test_every_page_exists_on_the_site(self):
        sitemap = pathlib.Path(__file__).resolve().parents[2] / "dist" / "sitemap.xml"
        if not sitemap.exists():
            self.skipTest("no built site here")
        have = set(__import__("re").findall(r"<loc>https://gamsa\.au([^<]*)</loc>", sitemap.read_text()))
        used = {path for _, _, _, pages in watch_topics.TOPICS for path, _ in pages} | {path for _, pages in watch_topics.EXTRA for path, _ in pages}
        self.assertEqual(sorted(used - have), [])


class Report(unittest.TestCase):
    TGA = watch.Item("TGA email alert", "TGA Health Professional Update - 18 December 2026", "https://gamsa.au/admin?show=mail",
                     ("Safety warning for people taking finasteride or dutasteride...",))
    NHMRC = watch.Item("NHMRC under-18 guidelines", "Guidelines for trans and gender diverse people updated", "https://www.nhmrc.gov.au/x", ())
    ROUTINE = watch.Item("TGA email alert", "Substitutions available during shortage of nicorandil tablets", "https://gamsa.au/admin?show=mail", ())

    def test_title_is_obvious(self):
        self.assertEqual(watch.issue_title([self.TGA]), "CLINICAL UPDATE: TGA email \u2013 check Finasteride page")
        self.assertEqual(watch.issue_title([self.NHMRC]), "CLINICAL UPDATE: NHMRC \u2013 check Gender-care guidance page")
        self.assertEqual(watch.issue_title([self.TGA, self.NHMRC]), "CLINICAL UPDATE: TGA email, NHMRC \u2013 check Finasteride, Gender-care guidance pages")

    def test_split_keeps_routine_out_of_the_title(self):
        clinical, routine = watch.split_items([self.ROUTINE, self.TGA])
        self.assertEqual((clinical, routine), ([self.TGA], [self.ROUTINE]))

    def test_body_names_pages_quotes_and_lists_routine_quietly(self):
        body = watch.clinical_body([self.TGA], [self.ROUTINE], dt.date(2026, 12, 19))
        self.assertIn("https://gamsa.au/medicines/finasteride", body)
        self.assertIn("Pages that may need a look:", body)
        self.assertNotIn("May affect:", body)        # one item: the line above already says it
        two = watch.clinical_body([self.TGA, self.NHMRC], [], dt.date(2026, 12, 19))
        self.assertEqual(two.count("May affect:"), 2)
        self.assertIn("From the email:", body)
        self.assertIn("<details>", body); self.assertIn("nicorandil", body)
        self.assertIn("Close this issue", body)


class Alerts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(self.tmp.name)
        self.saved = (watch.requests.get, watch.requests.post, watch.ACK_FILE, watch.STATE, watch.fetch, watch.time.sleep, watch.SOURCES, dict(__import__("os").environ))
        watch.ACK_FILE, watch.STATE = t / "ack.json", t / "state.json"
        watch.time.sleep = lambda s: None
        watch.SOURCES = []
        __import__("os").environ["ADMIN_TOKEN"] = "test-token"
        self.posted = []
        self.rows = [
            mail(1, "info@tgamail.health.gov.au", "TGA Health Professional Update - 18 December 2026", TGA_BODY),
            mail(2, "info@tgamail.health.gov.au", "Medicine shortage alert: Substitutions available during shortage of nicorandil tablets", "nicorandil"),
            mail(3, "notifications@github.com", "Re: [gamsa-au/gamsa] Make the 3D map load quicker", "finasteride testosterone", auth="spf=none dkim=pass dmarc=pass"),
            mail(4, "info@tga.gov.au", "Finasteride warning", "finasteride", auth="spf=fail dkim=none dmarc=fail"),
            mail(5, "subscription@pbs.gov.au", "PBS subsidy arrangements for nicorandil tablets SSSI", "nicorandil"),
            mail(6, "info@tgamail.health.gov.au", "Medicine shortages information report for the week commencing Monday, 7 December 2026",
                 "Medicine shortages report\nprogesterone, CYCLOGEST progesterone 400 mg shortage\nisotretinoin, ISOTRETINOIN LUPIN isotretinoin 10 mg"),
        ]
        class R:
            status_code = 200
            def __init__(s, rows): s.rows = rows
            def raise_for_status(s): pass
            def json(s): return {"mail": s.rows}
        watch.requests.get = lambda url, **kw: R(self.rows)
        watch.requests.post = lambda url, **kw: (self.posted.append(kw["json"]), R([]))[1]

    def tearDown(self):
        (watch.requests.get, watch.requests.post, watch.ACK_FILE, watch.STATE, watch.fetch, watch.time.sleep, watch.SOURCES, env) = self.saved
        __import__("os").environ.clear(); __import__("os").environ.update(env)
        self.tmp.cleanup()

    def test_only_trusted_relevant_emails_become_items(self):
        out = io.StringIO()
        with redirect_stdout(out):
            got = watch.alert_emails()
        self.assertIn("WATCH_ACK", out.getvalue())
        # 1 is clinical (finasteride in its text); 2 (nicorandil shortage) and 6 (the weekly shortage report, which names
        # GAMSA medicines in its text) are routine; 3 is not a government sender, 4 fails the sender check, 5 matches nothing.
        self.assertEqual([(i.source, bool(i.detail)) for i in got], [("TGA email alert", True), ("TGA email alert", False), ("TGA email alert", False)])
        self.assertIn("finasteride", got[0].detail[0])
        self.assertEqual(json.loads(watch.ACK_FILE.read_text()), [1, 2, 3, 4, 5, 6])   # all of them are marked, later

    def test_nothing_is_marked_reported_until_ack(self):
        with redirect_stdout(io.StringIO()):
            watch.alert_emails()
        self.assertEqual(self.posted, [])
        with redirect_stdout(io.StringIO()):
            watch.ack_alerts()
        self.assertEqual(self.posted, [{"action": "mailack", "ids": [1, 2, 3, 4, 5, 6]}])
        self.assertFalse(watch.ACK_FILE.exists())

    def test_a_daily_catchup_run_reports_a_clinical_alert_and_a_routine_one_alone_does_not(self):
        watch.STATE.write_text(json.dumps({"_lastWeekly": "2026-12-14"}))
        buf = io.StringIO()
        with redirect_stdout(buf):
            watch.main(catchup=True, today=dt.date(2026, 12, 19))
        lines = buf.getvalue().split("\n")
        self.assertIn("WATCH_NEW", lines); self.assertIn("WATCH_ALLREAD", lines)
        self.assertEqual(pathlib.Path("/tmp/watch-title.txt").read_text().strip(), "CLINICAL UPDATE: TGA email \u2013 check Finasteride page")
        body = pathlib.Path("/tmp/watch.md").read_text()
        self.assertIn("nicorandil", body)            # the routine one rides along, collapsed
        self.rows = [self.rows[1], self.rows[4]]     # only routine emails
        buf = io.StringIO()
        with redirect_stdout(buf):
            watch.main(catchup=True, today=dt.date(2026, 12, 20))
        self.assertNotIn("WATCH_NEW", buf.getvalue().split("\n"))
        self.assertFalse(pathlib.Path("/tmp/watch.md").exists())


if __name__ == "__main__":
    unittest.main()
