"""PBS amounts and the year they are for (Dec 2026, full review M1). No network: a small made-up fees page.

Run from the repo root:  python3 -m unittest discover -s scraper/tests -v
"""
import contextlib, io, json, pathlib, re, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
import costs  # noqa: E402

OLD = {"general_copay": "25.00", "conc_copay": "7.70", "sn_general": "1,748.20", "sn_conc": "277.20", "year": "2026", "checkedAt": "2 Dec 2026"}


def page(sn_general):
    return ("<h2>Patient Co-payment Amounts</h2><p>General</p><p>$25.00</p><p>Concessional</p><p>$7.70</p>"
            f"<h2>Safety Net Thresholds</h2><p>General</p><p>${sn_general}</p><p>Concessional</p><p>$277.20</p>")


class PbsYear(unittest.TestCase):
    def run_costs(self, sn_general, year):
        """Runs costs.main() on a copy of a small costs.json; returns (exit code, output, the saved pbsFigures)."""
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "costs.json"
            f.write_text(json.dumps({"body": ["In {{PBS:year}}: ${{PBS:sn_general}}"], "pbsFigures": OLD}))
            real = costs.time.strftime
            stamp = lambda fmt, *a: year if fmt == "%Y" else ("2 Jan " + year if "%b" in fmt else real(fmt, *a))
            out = io.StringIO()
            with mock.patch.object(costs, "COSTS", f), mock.patch.object(costs.time, "strftime", stamp), \
                 mock.patch.object(costs.requests, "get", lambda *a, **k: mock.Mock(text=page(sn_general))), \
                 contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = costs.main()
            return code, out.getvalue(), json.loads(f.read_text())["pbsFigures"]

    def test_new_year_with_new_amounts_moves_the_year(self):
        code, out, fig = self.run_costs("1,816.40", "2027")
        self.assertEqual((code, fig["year"], fig["sn_general"], fig["checkedAt"]), (0, "2027", "1,816.40", "2 Jan 2027"))
        self.assertIn("COSTS_CHANGED", out)

    def test_new_year_with_last_years_amounts_changes_nothing(self):
        code, out, fig = self.run_costs("1,748.20", "2027")
        self.assertEqual((code, fig), (1, OLD))
        self.assertIn("still shows the 2026", out)

    def test_same_year_only_moves_the_check_date(self):
        code, out, fig = self.run_costs("1,748.20", "2026")
        self.assertEqual((code, fig["year"], fig["sn_general"]), (0, "2026", "1,748.20"))
        self.assertNotIn("COSTS_CHANGED", out)


class NoTypedYears(unittest.TestCase):
    def test_no_typed_year_beside_a_pbs_amount(self):
        """A sentence that shows a robot-kept PBS amount must take its year from {{PBS:year}} too."""
        bad = []
        for f in sorted((ROOT / "content").glob("*.json")):
            for s in re.findall(r'"((?:[^"\\]|\\.)*)"', f.read_text()):
                for part in re.split(r"(?<=[.!?])\s", s):
                    if "{{PBS:" in part and "Extracted from" not in part and re.search(r"\b20\d\d\b", part):
                        bad.append(f"{f.name}: {part[:120]}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
