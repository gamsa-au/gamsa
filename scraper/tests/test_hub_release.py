"""The robot that writes each release into the hub (tools/hub_release.py): what gets a note, in which words, and that
nothing is written twice or over someone else's change (Jan 2027). No network: SQLite stands in for the database."""
import json, os, pathlib, sqlite3, sys, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import hub_release as hub  # noqa: E402

TODAY = "2027-01-03"


def commit(n, subject, who="teds096", body="", day="2027-01-02"):
    return {"sha": "%07x" % n + "0" * 33, "parent": "%07x" % (n - 1) + "0" * 33, "day": day, "who": who, "subject": subject, "body": body}


def entries(*by_commit):
    table = {c["sha"]: e for c, e in by_commit}
    return lambda c: table.get(c["sha"], [])


V16 = commit(1, "v22.0.16: January PBS check (#129)")
E16 = [{"date": "2027-01-02", "version": "v22.0.16", "text": "Costs: the new figures for 2027. No clinical wording has changed."}]


class Notes(unittest.TestCase):
    def test_what_gets_a_note(self):
        rows = [commit(1, "Refresh data (2027-01-01T19:02Z)", "site-bot"), commit(2, "v22.0.16: January PBS check (#129)"),
                commit(3, "Helper packages: Bump postal-mime from 4.3.0 to 4.3.1 (#126)", "dependabot[bot]"),
                commit(4, "Merge pull request #130 from gamsa-au/claude/x", body="leave robots out of the counts\n\nMore."),
                commit(5, "Fix a typo on the Costs page", "gamsa-admin")]
        got = hub.notes(rows, entries((rows[1], E16)))
        self.assertEqual([(n["version"], n["ref"], n["title"]) for n in got], [
            ("v22.0.16", "PR 129", "January PBS check"), ("", "PR 126", "Robot parts updated"),
            ("", "PR 130", "Leave robots out of the counts"), ("", "0000005", "Fix a typo on the Costs page")])

    def test_an_undone_release(self):
        rows = [commit(1, "Menu fix (#130)"), commit(2, "v22.0.17: new boxes (#131)"),
                commit(3, "Undo release: put gamsa.au back as it was at 0000001", "github-actions[bot]")]
        got = hub.notes(rows, entries((rows[1], [{"date": "2027-01-02", "version": "v22.0.17", "text": "New boxes."}])))
        self.assertEqual([(n["title"], n["ok"]) for n in got], [("Menu fix", True), ("Release undone", False)])
        self.assertIn("Undone: New boxes (PR 131).", got[1]["text"])
        status, _ = hub.add_status({}, got, "h", "v22.0.16", TODAY)
        self.assertEqual([h["s"] for h in status["history"]], ["bad", "ok"])
        plan, _ = hub.add_plan({"done": []}, got, "h", "v22.0.16", TODAY)
        self.assertEqual(len(plan["done"]), 1)
        # released again later under the same number: it still gets its note
        again = hub.notes([commit(9, "v22.0.17: new boxes, fixed (#132)")], lambda c: [{"version": "v22.0.17", "text": "New boxes."}])
        self.assertEqual(hub.add_status(status, again, "h", "v22.0.17", TODAY)[0]["history"][0]["v"], "v22.0.17 live")

    def test_words(self):
        found = hub.notes([V16], entries((V16, E16)))
        status, _ = hub.add_status({"history": [{"d": "2026-12-29", "s": "ok", "v": "v22.0.15 live", "t": "x"}], "live": {"version": "v22.0.15"}}, found, "h", "v22.0.16", TODAY)
        self.assertEqual(status["history"][0], {"d": "2027-01-02", "s": "ok", "v": "v22.0.16 live",
                         "t": "Costs: the new figures for 2027. No clinical wording has changed. PR 129. Live check passed."})
        self.assertEqual(status["live"], {"date": "2027-01-02", "version": "v22.0.16"})
        self.assertEqual(status["last_release"]["note"], "v22.0.16 live (PR 129): January PBS check.")
        release, _ = hub.add_release({"summary": ["v22.0.15: x"], "version": "22.0.15", "files": 5}, found, "h", "v22.0.16", TODAY)
        self.assertEqual((release["version"], release["summary"][0], release["files"]), ("22.0.16", "v22.0.16: January PBS check (PR 129)", 5))
        plan, _ = hub.add_plan({"blocks": [1], "done": [{"when": "29 Dec", "text": "a"}]}, found, "h", "v22.0.16", TODAY)
        self.assertEqual(plan, {"blocks": [1], "done": [{"when": "29 Dec", "text": "a"}, {"when": "2 Jan", "text": "January PBS check (v22.0.16, PR 129)"}]})

    def test_long_words_are_cut_at_a_sentence(self):
        self.assertEqual(hub.clip("One two. Three four. Five six seven.", 24), "One two. Three four.")
        self.assertEqual(hub.clip("One two three four five", 12), "One two...")
        self.assertEqual(hub.clip("Short.", 24), "Short.")

    def test_notes_written_by_hand_are_not_repeated(self):
        found = hub.notes([V16], entries((V16, E16)))
        for line in ({"v": "v22.0.16 live", "t": "Ted approved."}, {"v": "January check", "t": "Ted approved (PR 129)."}):
            self.assertEqual(hub.add_status({"history": [line]}, found, "h", "v22.0.16", TODAY)[1], [])
        self.assertEqual(hub.add_release({"summary": ["v22.0.16: by hand"], "version": "22.0.16"}, found, "h", "v22.0.16", TODAY)[1], [])
        self.assertEqual(hub.add_plan({"done": [{"text": "Costs checked (v22.0.16)"}]}, found, "h", "v22.0.16", TODAY)[1], [])
        # PR 12 is not PR 129, and v22.0.1 is not v22.0.16
        self.assertEqual(len(hub.add_plan({"done": [{"text": "x (v22.0.1, PR 12)"}]}, found, "h", "v22.0.16", TODAY)[1]), 1)

    def test_lists_stay_short(self):
        found = hub.notes([V16], entries((V16, E16)))
        status, _ = hub.add_status({"history": [{"v": str(i), "t": ""} for i in range(80)]}, found, "h", "v22.0.16", TODAY)
        plan, _ = hub.add_plan({"done": [{"text": str(i)} for i in range(40)]}, found, "h", "v22.0.16", TODAY)
        self.assertEqual((len(status["history"]), status["history"][0]["v"]), (hub.KEEP_HISTORY, "v22.0.16 live"))
        self.assertEqual((len(plan["done"]), plan["done"][-2]["text"]), (hub.KEEP_DONE, "39"))


class Saving(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("CREATE TABLE hub_docs (coll TEXT, id TEXT, data TEXT, version INTEGER, updated TEXT, PRIMARY KEY (coll, id));"
                              "CREATE TABLE hub_log (id INTEGER PRIMARY KEY, at TEXT, who TEXT, coll TEXT, doc TEXT, op TEXT, before TEXT, patch TEXT);")
        for doc, data in (("status", {"history": [], "search": None}), ("release", {"summary": [], "version": "22.0.15"}), ("plan", {"blocks": ["mine"], "done": []})):
            self.db.execute("INSERT INTO hub_docs VALUES ('meta', ?, ?, 1, '')", (doc, json.dumps(data)))
        self.meddle = None

    def ask(self, token, account, steps):
        if len(steps) > 1 and self.meddle:
            self.meddle, go = None, self.meddle
            go()
        out = []
        for sql, params in steps:
            cur = self.db.execute(sql, params)
            names = [c[0] for c in cur.description or []]
            out.append(([dict(zip(names, r)) for r in cur.fetchall()], max(cur.rowcount, 0)))
        return out

    def run_robot(self, rows, ancestor=True):
        with mock.patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": "a", "CLOUDFLARE_ACCOUNT_ID": "b"}), \
                mock.patch.object(hub, "query", self.ask), mock.patch.object(hub, "commits", lambda since: rows), \
                mock.patch.object(hub, "changes_at", lambda sha: E16 if sha in (V16["sha"], "HEAD") else []), \
                mock.patch.object(hub, "git", lambda *a: "h" * 40), mock.patch.object(hub, "is_ancestor", lambda s: bool(s) and ancestor), mock.patch("builtins.print"):
            return hub.main([])

    def doc(self, name):
        data, version = self.db.execute("SELECT data, version FROM hub_docs WHERE id = ?", (name,)).fetchone()
        return json.loads(data), version

    def test_saved_once_and_logged(self):
        self.assertEqual(self.run_robot([V16]), 0)
        self.assertEqual(self.run_robot([V16]), 0)      # the same release again: nothing new
        status, version = self.doc("status")
        self.assertEqual(([h["v"] for h in status["history"]], version, status["noted_to"]), (["v22.0.16 live"], 2, "h" * 40))
        self.assertEqual(self.doc("plan")[0]["blocks"], ["mine"])
        log = self.db.execute("SELECT who, doc, before FROM hub_log ORDER BY id").fetchall()
        self.assertEqual([x[:2] for x in log], [("robot", "release"), ("robot", "plan"), ("robot", "status")])
        self.assertEqual(json.loads(log[2][2]), {"history": [], "search": None})

    def test_someone_else_saves_at_the_same_moment(self):
        self.meddle = lambda: self.db.execute("UPDATE hub_docs SET version = 2, data = ? WHERE id = 'release'", (json.dumps({"summary": ["v22.0.15: theirs"], "version": "22.0.15"}),))
        self.assertEqual(self.run_robot([V16]), 0)
        self.assertEqual(self.doc("release")[0]["summary"], ["v22.0.16: January PBS check (PR 129)", "v22.0.15: theirs"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM hub_log WHERE doc = 'release'").fetchone()[0], 1)

    def test_says_so_when_it_cannot_work(self):
        self.assertEqual(self.run_robot([V16], ancestor=False), 1)
        with mock.patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": "", "CLOUDFLARE_ACCOUNT_ID": ""}), mock.patch("builtins.print"):
            self.assertEqual(hub.main([]), 0)


if __name__ == "__main__":
    unittest.main()
