"""Which pages the search engines are told about (scraper/indexnow.py). No network."""
import datetime, pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import indexnow  # noqa: E402

SITEMAP = "".join(f"  <url><loc>https://gamsa.au{p}</loc><lastmod>{d}</lastmod></url>\n" for p, d in [
    ("/", "2026-12-26"), ("/supply", "2026-12-26"), ("/costs", "2026-11-07"), ("/costs/safety-net", "2026-11-07"),
    ("/medicines/estradiol-gel", "2026-12-26"), ("/travel", "2026-12-25"), ("/doses", "2026-12-22"), ("/costs-of-care", "2026-11-07")])


class Changed(unittest.TestCase):
    def test_recent_and_data_pages_only(self):
        got = [u[len(indexnow.SITE):] for u in indexnow.changed(SITEMAP, datetime.date(2026, 12, 26))]
        self.assertEqual(got, ["/", "/supply", "/costs", "/costs/safety-net", "/medicines/estradiol-gel", "/travel"])

    def test_reads_the_sitemap_the_build_makes(self):
        f = pathlib.Path(__file__).resolve().parents[2] / "dist" / "sitemap.xml"
        if not f.exists(): self.skipTest("not built")
        self.assertIn("https://gamsa.au/supply", indexnow.changed(f.read_text(), datetime.date.today()))


if __name__ == "__main__": unittest.main()
