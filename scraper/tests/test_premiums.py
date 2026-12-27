"""Brand premium parser against saved PBS pages (fixtures/, fetched 17 Oct 2026).

Run from the repo root:  python3 -m unittest discover -s scraper/tests -v
The schedule is split by the brand's first letter; the bare URL shows only "A".
Before 17 Oct 2026 the scraper read that page alone, so Spiractin, Provera, Doryx
and Mayne Pharma Doxycycline never reached the costs page (fact check row P39).
"""
import pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import premiums  # noqa: E402

FIX = HERE / "fixtures"
WORDS = ["spironolactone", "cyproterone acetate", "medroxyprogesterone acetate", "doxycycline",
         "levonorgestrel", "estradiol", "testosterone"]
EMPTY = "<html><body><p>No records found. Try another initial instead.</p></body></html>"


def fake_get(url):
    name = "pbs-brand-premium" + ("-" + url.split("initial=")[1] if "initial=" in url else "") + ".html"
    f = FIX / name
    return f.read_text() if f.exists() else EMPTY


class PremiumRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        premiums.time.sleep = lambda s: None
        cls.rows = premiums.premium_rows(WORDS, get=fake_get)
        cls.by = {}
        for r in cls.rows:
            cls.by.setdefault(r["brand"], []).append(r)

    def test_reads_every_letter(self):
        for brand in ("Aldactone", "Androcur", "Spiractin 25", "Spiractin 100", "Provera", "Doryx", "Mayne Pharma Doxycycline"):
            self.assertIn(brand, self.by, brand + " missing: only the A page was read?")

    def test_known_premiums(self):
        sp = {r["packs"]: r["premium"] for r in self.by["Spiractin 25"]}
        self.assertEqual(sp, {"1": "4.42", "2": "8.84"})
        self.assertIn("4.74", [r["premium"] for r in self.by["Doryx"]])
        self.assertIn("2.41", [r["premium"] for r in self.by["Mayne Pharma Doxycycline"]])

    def test_excludes_rows_the_site_does_not_cover(self):
        self.assertNotIn("Levlen ED", self.by)                     # combined pill, matched only on levonorgestrel
        self.assertFalse([r for r in self.rows if "doxycycline 100 mg" in r["product"]])
        self.assertNotIn("Advantan", self.by)                      # unrelated medicine on the same page

    def test_no_duplicates_from_default_and_a(self):
        self.assertEqual(len(self.by["Aldactone"]), len({(r["product"], r["packs"]) for r in self.by["Aldactone"]}))

    def test_letters_come_from_the_page(self):
        ls = premiums.letters((FIX / "pbs-brand-premium.html").read_text())
        self.assertIn("s", ls); self.assertIn("q", ls); self.assertNotIn("x", ls)

    def test_layout_change_fails_loudly(self):
        bad = lambda url: "<html><body><p>Maintenance</p></body></html>" if "initial=s" in url else fake_get(url)
        with self.assertRaises(SystemExit):
            premiums.premium_rows(WORDS, get=bad)



class ListingCodes(unittest.TestCase):
    """Dec 2026 (full review M2): the monthly check must look up every PBS item number a page shows."""

    def test_every_item_number_on_a_page_is_checked(self):
        import re
        rx = re.compile(r"(?<![#\w])\d{4,5}[A-Z]\b")
        shown = set()
        for f in (HERE.parent.parent / "content").glob("*.json"):
            if f.name != "changes.json": shown |= set(rx.findall(f.read_text()))
        self.assertEqual(shown - premiums.DELISTED, set(premiums.listing_codes()))

    def test_the_eleven_items_once_missed(self):
        missed = {"8763F", "8764G", "8765H", "8140K", "8312L", "13924W", "13983Y", "14025E", "14563L", "1454M", "8093Y"}
        self.assertLessEqual(missed, set(premiums.listing_codes()))

    def test_delisted_items_are_not_looked_up(self):
        self.assertNotIn("2114G", premiums.listing_codes())

    def test_a_colour_is_not_an_item_number(self):
        self.assertIn("#24408E", (HERE.parent.parent / "content/site.json").read_text())   # the blue in the pride flag
        self.assertNotIn("24408E", premiums.listing_codes())

    def test_the_boxes_on_medicine_pages_are_all_checked(self):
        boxes = {c for m in premiums.shared.load(HERE.parent.parent)["medicines"] for c, _ in m.get("pbs") or []}
        self.assertTrue(boxes)
        self.assertLessEqual(boxes, set(premiums.listing_codes()))


class ItemPages(unittest.TestCase):
    """Dec 2026 (FR-9): one page that does not answer must not take its prices off the site."""

    def test_timeouts_keep_the_old_details_and_only_a_real_404_is_missing(self):
        class Page:
            def __init__(self, status, text=""): self.status_code, self.text = status, text
        asked = []

        def get(url):
            c = url.rsplit("/", 1)[1]; asked.append(c)
            if c == "1111A": return Page(200, "<h1>ESTRADIOL</h1> 1111A")
            if c == "2222B": raise OSError("timeout")
            if c == "3333C": return Page(404)
            if c == "4444D": return Page(200, "<h1>Page not found</h1>")
            return Page(200, "<h1>ESTRADIOL</h1> 5555E") if asked.count(c) == 3 else Page(503)
        items, missing, unread = premiums.check_listings(["1111A", "2222B", "3333C", "4444D", "5555E"], {"2222B": {"name": "OLD"}}, get, 0)
        self.assertEqual((set(items), missing, unread), ({"1111A", "2222B", "5555E"}, ["3333C", "4444D"], ["2222B"]))
        self.assertEqual(items["2222B"], {"name": "OLD"})


if __name__ == "__main__":
    unittest.main()
