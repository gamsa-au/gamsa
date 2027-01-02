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


class WhatChanged(unittest.TestCase):
    """Jan 2027: the alert printed every premium, so one brand leaving one item read as if every premium had moved."""
    ROW = {"brand": "Aldactone", "product": "spironolactone 25 mg tablet, 100", "packs": "1", "premium": "7.33", "benchmark": ["Spiractin 25"]}
    ITEM = {"name": "BICALUTAMIDE", "schedule": "General Schedule", "authority": "Streamlined", "dpmq": "$52.27", "general": "$25.00",
            "brands": [{"name": "Calutex", "sub": True}, {"name": "Cosudex", "sub": True}]}

    def lines(self, rows=None, items=None, missing=()):
        old = {"rows": [self.ROW], "items": {"8094B": self.ITEM}}
        return premiums.what_changed(old, [self.ROW] if rows is None else rows, {"8094B": self.ITEM} if items is None else items, missing)

    def test_nothing_changed_says_nothing(self):
        self.assertEqual(self.lines(), [])

    def test_a_brand_leaving_an_item_is_the_only_line(self):
        self.assertEqual(self.lines(items={"8094B": {**self.ITEM, "brands": self.ITEM["brands"][1:]}}),
                         ["item 8094B BICALUTAMIDE: brand no longer listed: Calutex"])

    def test_premiums_up_new_and_gone(self):
        name = "Aldactone | spironolactone 25 mg tablet, 100 | 1 pack(s)"
        self.assertEqual(self.lines(rows=[{**self.ROW, "premium": "8.00"}]), [f"premium: {name}: $7.33 -> $8.00"])
        self.assertEqual(self.lines(rows=[]), [f"premium gone: {name} (was $7.33)"])
        self.assertEqual(self.lines(rows=[self.ROW, {**self.ROW, "packs": "2", "premium": "14.66"}]),
                         ["new premium: Aldactone | spironolactone 25 mg tablet, 100 | 2 pack(s): $14.66"])

    def test_item_details_brand_swaps_and_missing_items(self):
        brands = [{"name": "Calutex", "sub": False}, {"name": "Cosudex", "sub": True}, {"name": "Bicalox", "sub": True}]
        self.assertEqual(self.lines(items={"8094B": {**self.ITEM, "dpmq": "$50.00", "brands": brands}}),
                         ["item 8094B BICALUTAMIDE: full price: $52.27 -> $50.00", "item 8094B BICALUTAMIDE: new brand: Bicalox",
                          "item 8094B BICALUTAMIDE: pharmacist can no longer swap: Calutex"])
        self.assertEqual(self.lines(items={}, missing=["8094B"]), ["item 8094B BICALUTAMIDE: not on the PBS site any more"])
        self.assertEqual(self.lines(items={}), ["item 8094B BICALUTAMIDE: GAMSA no longer mentions it"])
        self.assertEqual(self.lines(items={"8094B": self.ITEM, "1111A": {**self.ITEM, "name": "NEW"}}), ["item 1111A NEW: checked for the first time"])

    def test_any_difference_gets_a_line(self):
        """The alert opens on any difference, so none may come out as an empty list."""
        self.assertTrue(self.lines(rows=[{**self.ROW, "benchmark": ["Other"]}]))
        self.assertTrue(self.lines(items={"8094B": {**self.ITEM, "brands": self.ITEM["brands"][::-1]}}))


if __name__ == "__main__":
    unittest.main()
