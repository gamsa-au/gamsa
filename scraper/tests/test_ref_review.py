"""Quarterly reference review (scraper/ref_review.py, Dec 2026).

Run from the repo root:  python3 -m unittest discover -s scraper/tests -v
No network: pages are written to a temporary dist/, and sources are given as already read.
"""
import datetime as dt, json, pathlib, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import ref_review as rr  # noqa: E402

PAGE_HTML = ("<html><body><nav>Menu Home About Contact us today</nav><main><h1>Oestradiol patches guide</h1>"
             + "".join(f"<p>Paragraph {i}: patches are changed twice a week and the dose is set by your prescriber.</p>" for i in range(12))
             + "</main><footer>Copyright 2026 and other footer words here</footer></body></html>")


def cite(*ns):
    """A reference mark the way sitegen/text.py writes it."""
    return '<sup class="cite">\u2060' + '<span aria-hidden="true">,</span>'.join(f'<a data-p="p{n}" href="#ref-{n}" aria-label="Reference {n}">{n}</a>' for n in ns) + "</sup>"


def built(body, *refs):
    items = "".join(f'<li id="ref-{n}" tabindex="-1">{text}' + (f' <a href="{url}" class="ext">site<span class="sr"> (opens in a new tab)</span></a>' if url else "") + "</li>" for n, text, url in refs)
    return f'<html><body><nav><p>Menu {cite(1)}</p></nav><main>{body}<details class="refs" id="references"><summary>References</summary><ol>{items}</ol></details></main></body></html>'


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dist = pathlib.Path(self.tmp.name)
        (self.dist / "medicines").mkdir()
        (self.dist / "doses.html").write_text(built(
            f'<p>Patches are changed twice a week{cite(1)}. See <a href="/using">the guide</a> for more.</p>'
            f"<p>Tablets are taken daily{cite(2)}. Some people's{cite(3)} doses differ; it's fine{cite(1, 3)}.</p>"
            f"<table><tr><th>Form</th><th>Dose</th></tr><tr><th>Gel</th><td>One sachet{cite(2)}</td></tr></table>",
            (1, "Maker A. Patch PI. Accessed 1 May 2026.", "https://a.example/pi#page=3"), (2, "Maker B. Tablet PI.", "https://b.example/pi"), (3, "A book with no link.", "")))
        (self.dist / "medicines/x.html").write_text(built(f"<ul><li>Patches work{cite(4)}.</li></ul>", (4, "Maker A. Patch PI. Accessed 2 June 2026.", "https://a.example/pi")))
        (self.dist / "about.html").write_text("<html><body><main><p>No references here.</p></main></body></html>")

    def tearDown(self):
        self.tmp.cleanup()

    def test_sources_grouped_by_link_with_their_sentences(self):
        src = rr.collect(self.dist)
        self.assertEqual(len(src), 3)
        a = src[rr.key_of("https://a.example/pi", "")]
        self.assertEqual(sorted(c["route"] for c in a["cites"]), ["/doses", "/medicines/x"])
        doses = next(c for c in a["cites"] if c["route"] == "/doses")
        self.assertEqual(doses["claims"], ["Patches are changed twice a week [1].", "Some people's [3] doses differ; it's fine [1, 3]."])
        self.assertEqual(doses["ref"], "Maker A. Patch PI. Accessed 1 May 2026.")
        self.assertEqual(rr.site_url("/medicines/x"), "https://gamsa.au/medicines/x")
        self.assertIn("Gel: One sachet [2]", src[rr.key_of("https://b.example/pi", "")]["cites"][0]["claims"])
        book = src[rr.key_of("", "A book with no link.")]
        self.assertEqual(book["url"], "")
        self.assertEqual(len(book["cites"][0]["claims"]), 1)

    def test_access_dates_do_not_count_as_new_wording(self):
        a = rr.collect(self.dist)[rr.key_of("https://a.example/pi", "")]
        h = rr.claims_hash(a)
        for c in a["cites"]:
            c["ref"] = c["ref"].replace("Accessed 1 May 2026.", "Accessed 9 September 2026.")
        self.assertEqual(rr.claims_hash(a), h)
        a["cites"][0]["claims"] = ["Patches are changed once a week [1]."]
        self.assertNotEqual(rr.claims_hash(a), h)

    def test_numbers(self):
        self.assertEqual(rr.numbers("3"), [3])
        self.assertEqual(rr.numbers("2, 5"), [2, 5])
        self.assertEqual(rr.numbers("2–4"), [2, 3, 4])


class Review(unittest.TestCase):
    """New -> ticked -> no change -> changed -> due, as the quarters go by."""

    def source(self, claims=("Patches are changed twice a week [1].",)):
        return {"url": "https://a.example/pi", "title": "Patch PI", "cites": [
            {"route": "/doses", "n": 1, "ref": "Maker A. Patch PI.", "claims": list(claims)}]}

    def read(self, html):
        paras, fp = rr.fingerprint(html.encode())
        return {"status": "read", "how": "direct", "fp": fp, "paras": paras}

    KEY = "src-aaaaa8"   # its turn is the first quarter of the year

    def run_once(self, state, got, src=None, today=dt.date(2027, 1, 5)):
        rr.TODAY = today
        src = {self.KEY: src or self.source()}
        rr.classify(src, {self.KEY: got}, state)
        s = src[self.KEY]
        state["pending"] = {"run": today.isoformat(), "items": {self.KEY: {"h": (s["fp"] or {}).get("h"), "p": (s["fp"] or {}).get("p", ""), "claims": s["claims_hash"]}}}
        return s

    def tearDown(self):
        rr.TODAY = dt.date.today()

    def test_html_keeps_the_main_text_only(self):
        paras, fp = rr.fingerprint(PAGE_HTML.encode())
        self.assertEqual(len(paras), 12)   # the 24-character heading is too short to count
        self.assertNotIn("Copyright", " ".join(paras))
        self.assertEqual(len(fp["p"]), 12 * 5)

    def test_quarters(self):
        state = {}
        s = self.run_once(state, self.read(PAGE_HTML))
        self.assertEqual(s["status"], "new")
        self.assertEqual(rr.record(state, {"src-aaaaa8"}), 1)
        self.assertEqual(state["reviewed"]["src-aaaaa8"]["date"], "2027-01-05")

        s = self.run_once(state, self.read(PAGE_HTML), today=dt.date(2027, 4, 5))
        self.assertEqual(s["status"], "same")

        changed = PAGE_HTML.replace("Paragraph 3: patches are changed twice a week", "Paragraph 3: patches are now changed once a week")
        s = self.run_once(state, self.read(changed), today=dt.date(2027, 7, 5))
        self.assertEqual(s["status"], "changed")
        self.assertEqual(len(s["new_paras"]), 1)
        self.assertIn("once a week", s["new_paras"][0])
        self.assertEqual(s["gone_count"], 1)
        # not ticked: still compared with what a person last saw, so it stays listed
        s = self.run_once(state, self.read(changed), today=dt.date(2027, 10, 5))
        self.assertEqual(s["status"], "changed")

        s = self.run_once(state, self.read(PAGE_HTML), src=self.source(["Patches are changed once a week [1]."]), today=dt.date(2027, 10, 6))
        self.assertEqual(s["status"], "changed")
        self.assertIn("wording", s["why"])

        s = self.run_once(state, self.read(PAGE_HTML), today=dt.date(2028, 1, 6))
        self.assertEqual(s["status"], "due")

    def test_a_source_nobody_has_ticked_waits_its_turn_but_a_change_shows_at_once(self):
        state = {}
        s = self.run_once(state, self.read(PAGE_HTML), today=dt.date(2027, 4, 5))
        self.assertEqual(s["status"], "later")
        files, at = rr.write_sheet({self.KEY: s}, "2027-04-05")
        self.assertNotIn("- [ ]", rr.write_issue({self.KEY: s}, "2027-04-05", "gamsa-au/gamsa", at)[1])
        changed = PAGE_HTML.replace("Paragraph 3: patches are changed twice", "Paragraph 3: patches are now changed once")
        s = self.run_once(state, self.read(changed), today=dt.date(2027, 7, 5))
        self.assertEqual(s["status"], "changed")
        self.assertIn("first read it on 5 Apr 2027", s["why"])
        s = self.run_once({}, self.read(PAGE_HTML), today=dt.date(2027, 1, 5))   # its turn
        self.assertEqual(s["status"], "new")

    def test_once_listed_it_stays_listed_until_ticked(self):
        state = {}
        self.assertEqual(self.run_once(state, self.read(PAGE_HTML))["status"], "new")
        self.assertEqual(self.run_once(state, self.read(PAGE_HTML), today=dt.date(2027, 4, 5))["status"], "new")
        rr.record(state, {self.KEY})
        self.assertEqual(self.run_once(state, self.read(PAGE_HTML), today=dt.date(2027, 7, 5))["status"], "same")
        self.assertEqual(state["seen"], {})

    def test_gone_and_unread(self):
        state = {"reviewed": {"src-aaaaa8": {"date": "2027-01-05", "h": "x", "p": "", "claims": "y"}}}
        self.assertEqual(self.run_once(state, {"status": "gone", "why": "the link answers HTTP 404"})["status"], "gone")
        self.assertEqual(self.run_once(state, {"status": "unread", "why": "blocked"})["status"], "unread")

    def test_unreadable_source_waits_for_its_yearly_read(self):
        state = {}
        self.run_once(state, self.read(PAGE_HTML))
        rr.record(state, {"src-aaaaa8"})
        blocked = {"status": "unread", "why": "the site turned GitHub away (HTTP 403)"}
        s = self.run_once(state, blocked, today=dt.date(2027, 4, 5))
        self.assertEqual(s["status"], "held")
        self.assertIn("5 Jan 2028", s["why"])
        s = self.run_once(state, blocked, src=self.source(["Patches are changed once a week [1]."]), today=dt.date(2027, 7, 5))
        self.assertEqual(s["status"], "unread")   # gamsa.au's wording changed: a person must look
        s = self.run_once(state, blocked, today=dt.date(2028, 1, 6))
        self.assertEqual(s["status"], "unread")   # a year on: a person must look again
        files, at = rr.write_sheet({"src-aaaaa8": s}, "2028-01-06")
        title, body, more = rr.write_issue({"src-aaaaa8": dict(s, status="held")}, "2028-01-06", "gamsa-au/gamsa", at)
        self.assertNotIn("- [ ]", body)

    def test_checked_by_hand_then_read_later_sets_the_baseline(self):
        state = {}
        self.run_once(state, {"status": "unread", "why": "blocked"})
        rr.record(state, {"src-aaaaa8"})
        self.assertIsNone(state["reviewed"]["src-aaaaa8"]["h"])
        s = self.run_once(state, self.read(PAGE_HTML), today=dt.date(2027, 4, 5))
        self.assertEqual(s["status"], "same")
        self.assertTrue(state["reviewed"]["src-aaaaa8"]["h"])


class Issue(unittest.TestCase):
    def src(self, n, status="new"):
        return {f"src-{i:06x}": {"url": f"https://x.example/{i}", "title": f"Source number {i} " + "x" * 60, "status": status,
                                 "why": "", "new_paras": [], "gone_count": 0, "how": "direct", "copy": "",
                                 "cites": [{"route": "/doses", "n": 1, "ref": "r", "claims": ["A sentence [1]."]}]} for i in range(n)}

    def test_long_lists_go_on_into_comments_and_ticks_are_read_back(self):
        src = self.src(600)
        files, at = rr.write_sheet(src, "2027-01-05")
        self.assertIn("README.md", files)
        self.assertTrue(all(len(t) < rr.PART_MAX + 5000 for t in files.values()))
        title, body, more = rr.write_issue(src, "2027-01-05", "gamsa-au/gamsa", at)
        self.assertIn("600 sources to check", title)
        self.assertTrue(more)
        self.assertTrue(all(len(x) <= 65536 for x in [body] + more))
        self.assertIn("<!-- refreview run=2027-01-05 -->", body)
        text = "\n".join([body] + more)
        self.assertEqual(text.count("- [ ] "), 600)
        ticked = text.replace("- [ ] [src-000001]", "- [x] [src-000001]").replace("- [ ] [src-0000ff]", "- [X] [src-0000ff]")
        self.assertEqual(set(rr.TICK.findall(ticked)), {"src-000001", "src-0000ff"})
        self.assertIn(f"docs/reference-review/{at['src-000001']}#src-000001", body)

    def test_unchanged_sources_have_no_tick_box(self):
        src = self.src(3, "same")
        files, at = rr.write_sheet(src, "2027-01-05")
        title, body, more = rr.write_issue(src, "2027-01-05", "gamsa-au/gamsa", at)
        self.assertIn("nothing changed", title)
        self.assertNotIn("- [ ]", body)


if __name__ == "__main__":
    unittest.main()
