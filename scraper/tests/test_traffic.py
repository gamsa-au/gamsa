"""The visitor-numbers robot (tools/traffic.py): which days it reads, what it saves, and that a rounded figure never
replaces an exact one (Dec 2026). No network: Cloudflare's answers are made up and SQLite stands in for the database."""
import datetime as dt, os, pathlib, sqlite3, sys, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import traffic  # noqa: E402


def node(views, visits, every=1):
    g = lambda n, v, **d: {"count": n, "sum": {"visits": v}, "dimensions": d}
    return {"total": [{"count": views, "sum": {"visits": visits}, "avg": {"sampleInterval": every}}] if views else [],
            "k_page": [g(views, visits, requestPath="/doses"), g(1, 0, requestPath="/a?b=<x>")],
            "k_from": [g(2, 0, refererHost="gamsa.au"), g(3, 3, refererHost=""), g(1, 1, refererHost="www.google.com")],
            "k_country": [g(views, visits, countryName="AU")], "k_device": [g(views, visits, deviceType="mobile")]}


class Traffic(unittest.TestCase):
    def test_rows(self):
        rows = traffic.rows_of(node(5, 4), "2026-12-27")
        self.assertEqual(rows[0], ["2026-12-27", "total", "", 5, 4, 0])
        self.assertEqual([r[2] for r in rows if r[1] == "page"], ["/doses"])            # odd addresses are left out
        self.assertEqual([r[2] for r in rows if r[1] == "from"], ["", "www.google.com"])  # moving inside the site is not a visit
        self.assertEqual(traffic.rows_of(node(0, 0), "2026-12-27"), [])

    def test_days(self):
        days = [d.isoformat() for d in traffic.days_to_read(dt.date(2026, 12, 27), {"2026-12-24": 0, "2026-12-23": 0})]
        self.assertEqual(days[:4], ["2026-12-27", "2026-12-26", "2026-12-25", "2026-12-22"])
        self.assertEqual(min(traffic.days_to_read(dt.date(2026, 12, 17), {})), traffic.MOVED)

    def test_the_query_is_filled_in(self):
        q = traffic.QUERY % {"f": "{X}"}
        self.assertEqual(q.count("filter: {X}"), 5)
        self.assertNotIn("%", q)

    def run_robot(self, db, answer):
        def d1(token, account, sql, params=()):
            cur = db.execute(sql, params)
            names = [c[0] for c in cur.description or []]
            out = [dict(zip(names, r)) for r in cur.fetchall()]
            db.commit()
            return out
        env = {"CLOUDFLARE_ANALYTICS_TOKEN": "a", "CLOUDFLARE_API_TOKEN": "b", "CLOUDFLARE_ACCOUNT_ID": "c"}
        ok = {"data": {"viewer": {"accounts": [answer]}}}
        with mock.patch.dict(os.environ, env), mock.patch.object(traffic, "d1", d1), \
                mock.patch.object(traffic.wa, "post", lambda t, b: ok), mock.patch("builtins.print"):
            self.assertEqual(traffic.main([]), 0)
        return db.execute("SELECT views, visits, est FROM traffic WHERE kind='total' ORDER BY day DESC").fetchone()

    def test_exact_beats_rounded(self):
        db = sqlite3.connect(":memory:")
        self.assertEqual(self.run_robot(db, node(20, 10, 10)), (20, 10, 1))   # rounded is better than nothing
        self.assertEqual(self.run_robot(db, node(8, 7)), (8, 7, 0))           # the exact figure replaces it, even when smaller
        self.assertEqual(self.run_robot(db, node(9, 7)), (9, 7, 0))           # the day goes on
        self.assertEqual(self.run_robot(db, node(30, 30, 10)), (9, 7, 0))     # rounded never replaces exact

    def test_a_rounded_list_beside_an_exact_total(self):
        """28 Dec 2026: the total was exact, but one list came rounded (tens) and its figures stuck."""
        db = sqlite3.connect(":memory:")
        lists = lambda *rows: {**node(9, 7), "k_country": [
            {"count": n, "sum": {"visits": n}, "avg": {"sampleInterval": every}, "dimensions": {"countryName": c}} for c, n, every in rows]}
        got = lambda: dict(db.execute("SELECT key, views FROM traffic WHERE kind = 'country' AND day = (SELECT max(day) FROM traffic)"))
        self.run_robot(db, lists(("AU", 6, 1), ("US", 3, 1)))
        self.run_robot(db, lists(("AU", 20, 10), ("ES", 10, 10)))
        self.assertEqual(got(), {"AU": 6, "US": 3})                           # the rounded list is left out
        db.execute("INSERT INTO traffic SELECT day, 'country', 'ES', 10, 10, 0 FROM traffic WHERE kind = 'total'")
        db.execute("UPDATE traffic SET views = 20 WHERE key = 'AU'")
        self.assertEqual(len(db.execute(traffic.WRONG).fetchall()), db.execute("SELECT count(*) FROM traffic WHERE kind='total'").fetchone()[0])
        self.run_robot(db, lists(("AU", 6, 1), ("US", 3, 1)))
        self.assertEqual(got(), {"AU": 6, "US": 3})                           # what was saved wrong is put right, and ES goes
        self.assertEqual(db.execute(traffic.WRONG).fetchall(), [])

    def test_a_day_that_does_not_add_up_is_read_again(self):
        saved = {"2026-12-%02d" % d: 0 for d in range(15, 32)}
        self.assertEqual(len(traffic.days_to_read(dt.date(2026, 12, 31), saved)), traffic.FRESH)
        self.assertIn(dt.date(2026, 12, 27), traffic.days_to_read(dt.date(2026, 12, 31), saved, {"2026-12-27"}))

    def test_no_secrets_no_work(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch("builtins.print"):
            self.assertEqual(traffic.main([]), 0)

    def test_database(self):
        self.assertRegex(traffic.database_id(), r"^[0-9a-f-]{36}$")


if __name__ == "__main__":
    unittest.main()
