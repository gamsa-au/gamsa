"""Pages saved for later (saved/): each one can still be put back whole, and none of them is on the site."""
import json, pathlib, shutil, subprocess, sys, tempfile, unittest

R = pathlib.Path(__file__).resolve().parents[2]
NAMES = sorted(d.parent.name for d in (R / "saved").glob("*/put-back.json"))


class Saved(unittest.TestCase):
    def test_none_is_on_the_site_and_each_is_listed(self):
        pages = json.loads((R / "content/site.json").read_text())["pages"]; readme = (R / "saved/README.md").read_text()
        for n in NAMES:
            with self.subTest(n): self.assertNotIn(f"/{n}", pages); self.assertIn(f"`saved/{n}/`", readme)

    def test_each_comes_back_whole(self):
        for n in NAMES:
            with self.subTest(n), tempfile.TemporaryDirectory() as t:
                t = pathlib.Path(t); (t / "tools").mkdir()
                for d in ("content", "saved"): shutil.copytree(R / d, t / d)
                shutil.copy(R / "tools/saved.py", t / "tools")
                out = subprocess.run([sys.executable, t / "tools/saved.py", "back", n], capture_output=True, text=True, check=True).stdout
                back = json.loads((t / "saved" / n / "put-back.json").read_text()); site = json.loads((t / "content/site.json").read_text())
                self.assertIn(f"/{n}", site["pages"]); self.assertIn(f"/{n}", json.dumps(site["menu"])); self.assertTrue((t / f"content/page-{n}.json").exists())
                self.assertEqual(json.loads((t / f"content/page-{n}.json").read_text()).get("draft"), "yes")
                if back["easy_read"]: self.assertIn(n, [g["id"] for g in json.loads((t / "content/easyread.json").read_text())["guides"]])
                self.assertEqual([x for x in out.splitlines() if x.startswith("BY HAND") and "still saved for later" not in x], [], "a sentence in put-back.json no longer matches the page it came from: update put-back.json")


if __name__ == "__main__": unittest.main()
