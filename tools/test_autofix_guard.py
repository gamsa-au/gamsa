"""Tests for the auto-fix lane guard.  Run from the repo root:  python3 -m unittest tools/test_autofix_guard.py -v"""
import collections, json, os, pathlib, subprocess, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import autofix_guard as ag  # noqa: E402


class FakeSpeller:
    BAD = {"recieve", "teh", "nto", "oestrodiol", "perscriber"}
    ok = True

    def misspelt(self, w):
        return w.lower() in self.BAD


def guard(words=None):
    w = collections.Counter({"oestradiol": 40, "prescriber": 12, "sandrena": 5, "the": 900})
    w.update(words or {})
    return ag.Guard(w, {"tga.gov.au", "health.gov.au", "pbs.gov.au"}, FakeSpeller())


def run(old, new, words=None):
    g = guard(words)
    g.same_shape("content/x.json", "$", old, new)
    return g


class Strings(unittest.TestCase):
    def ok(self, old, new, **kw):
        g = run({"t": old}, {"t": new}, **kw)
        self.assertEqual(g.held, [], g.held)
        return g

    def held(self, old, new, **kw):
        g = run({"t": old}, {"t": new}, **kw)
        self.assertTrue(g.held, f"should be held: {old!r} -> {new!r}")
        return g

    def test_link_same_site(self):
        g = self.ok("See https://www.tga.gov.au/old-page.", "See https://www.tga.gov.au/new-page.")
        self.assertEqual(g.new_urls, ["https://www.tga.gov.au/new-page"])

    def test_link_to_cited_site(self):
        self.ok("https://example.org/a", "https://www.health.gov.au/a")

    def test_link_to_new_site_held(self):
        self.held("https://www.tga.gov.au/a", "https://unknown-site.com/a")

    def test_link_not_https_held(self):
        self.held("https://www.tga.gov.au/a", "http://www.tga.gov.au/a")

    def test_dates(self):
        self.ok("Due back 31 Dec 2026.", "Due back 15 January 2027.")
        self.ok("Checked 2026-12-01", "Checked 2026-12-13")
        self.ok("Since March 2026", "Since April 2026")

    def test_number_held(self):
        self.held("Take 2 mg a day", "Take 4 mg a day")
        self.held("Costs $31.60", "Costs $25.00")

    def test_typo(self):
        self.ok("You will recieve a script", "You will receive a script")
        self.ok("Ask teh pharmacist", "Ask the pharmacist")
        self.ok("Ask your perscriber", "Ask your prescriber")

    def test_typo_into_meaning_word_held(self):
        self.held("Do nto take it", "Do not take it")

    def test_real_word_swap_held(self):
        self.held("It is now available", "It is not available")
        self.held("Take it in the morning", "Take it in the evening")

    def test_term_used_elsewhere_held(self):
        self.held("Sandrena gel", "Sandrina gel")

    def test_capital_letter(self):
        self.ok("ask the pharmacist", "Ask the pharmacist")

    def test_repeated_word(self):
        self.ok("Ask the the pharmacist", "Ask the pharmacist")

    def test_new_words_held(self):
        self.held("Ask the pharmacist", "Ask the pharmacist first")
        self.held("Do not stop suddenly", "Do stop suddenly")

    def test_punctuation_held(self):
        self.held("Stop, then call", "Stop then call")

    def test_spacing(self):
        self.ok("Ask  the pharmacist", "Ask the pharmacist")
        self.ok("Take 0.5 mg", "Take 0.5  mg")

    def test_numbers_joined_by_spacing_held(self):
        # 13 Dec 2026 audit: digits used to be single tokens, so these passed as "spacing only"
        self.held("Take 1 0.5 mg tablet", "Take 10.5 mg tablet")
        self.held("every 2 4 hours", "every 24 hours")
        self.held("1,000 units", "1 000 units")


class Shape(unittest.TestCase):
    def test_key_added_held(self):
        self.assertTrue(run({"a": "x"}, {"a": "x", "b": "y"}).held)

    def test_list_length_held(self):
        self.assertTrue(run({"a": ["x"]}, {"a": ["x", "y"]}).held)

    def test_value_changed_held(self):
        self.assertTrue(run({"a": True}, {"a": False}).held)
        self.assertTrue(run({"a": 1}, {"a": 2}).held)

    def test_changes_json(self):
        old = [{"date": "2026-12-12", "version": "v1", "pages": ["/x"], "text": "Old."}]
        g = guard(); g.changes(old, [{"date": "2026-12-13", "version": "auto", "pages": ["/x"], "text": "Fixed a link."}] + old)
        self.assertEqual(g.held, [])
        g = guard(); g.changes(old, [{"date": "2026-12-12", "version": "v1", "pages": ["/x"], "text": "Changed."}])
        self.assertTrue(g.held)


class WholeBranch(unittest.TestCase):
    """Runs the guard as the workflow does, on a small git repo."""
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.d.name)
        for c in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
            subprocess.run(["git", *c], check=True)
        os.makedirs("content"); os.makedirs("tools"); os.makedirs("scraper")
        self.write("content/page.json", {"t": "See https://www.tga.gov.au/a and ask the pharmacist."})
        self.write("content/review-dates.json", {"page": "2026-12-01"})
        pathlib.Path("template.html").write_text("<p>hi</p>")
        pathlib.Path("scraper/robot.py").write_text("x = 1\n")
        subprocess.run(["git", "add", "-A"], check=True)
        subprocess.run(["git", "commit", "-qm", "base"], check=True)
        subprocess.run(["git", "checkout", "-qb", "autofix-test"], check=True)

    def tearDown(self):
        os.chdir(self.cwd)
        self.d.cleanup()

    def write(self, p, data):
        pathlib.Path(p).write_text(json.dumps(data, indent=1))

    def guard(self):
        subprocess.run(["git", "commit", "-qam", "fix"], check=True)
        r = subprocess.run([sys.executable, str(pathlib.Path(ag.__file__)), "--base", "main", "--head", "HEAD"], capture_output=True, text=True)
        return r.returncode, r.stdout

    def test_link_and_robot_pass(self):
        self.write("content/page.json", {"t": "See https://www.tga.gov.au/b and ask the pharmacist."})
        pathlib.Path("scraper/robot.py").write_text("x = 2\n")
        code, out = self.guard()
        self.assertEqual(code, 0, out)

    def test_design_held(self):
        pathlib.Path("template.html").write_text("<p>hello</p>")
        code, out = self.guard()
        self.assertEqual(code, 1, out)

    def test_review_dates_held(self):
        self.write("content/review-dates.json", {"page": "2026-12-13"})
        code, out = self.guard()
        self.assertEqual(code, 1, out)

    def test_lane_file_held(self):
        pathlib.Path("tools/autofix_guard.py").write_text("# changed\n")
        subprocess.run(["git", "add", "-A"], check=True)
        code, out = self.guard()
        self.assertEqual(code, 1, out)

    def test_workflow_file_held(self):
        # GitHub refuses the robot's merge of a workflow change, so the guard holds it for Ted
        os.makedirs(".github/workflows")
        pathlib.Path(".github/workflows/x.yml").write_text("name: x\n")
        subprocess.run(["git", "add", "-A"], check=True)
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        self.assertIn("workflow", out)

    def test_delete_held(self):
        subprocess.run(["git", "rm", "-q", "scraper/robot.py"], check=True)
        code, out = self.guard()
        self.assertEqual(code, 1, out)


if __name__ == "__main__":
    unittest.main()
