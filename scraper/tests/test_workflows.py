"""Every robot file in .github/workflows is sound, so a slip shows up in a test and not on the day the robot is due.

Checks: the file reads, every step it refers to exists, its shell and JavaScript parse, and a job that uses a shared script
from .github/scripts gets the files first. Needs PyYAML, bash and Node; skipped where one is missing.
"""
import pathlib, re, shutil, subprocess, tempfile, unittest
try: import yaml
except ImportError: yaml = None

ROOT = pathlib.Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / ".github" / "workflows").glob("*.yml"))


@unittest.skipUnless(yaml and shutil.which("node") and shutil.which("bash"), "needs PyYAML, Node and bash")
class Workflows(unittest.TestCase):
    def steps(self):
        for f in FILES:
            for name, job in yaml.safe_load(f.read_text())["jobs"].items():
                yield f.name, name, job, job.get("steps", [])

    def test_steps_referred_to_exist(self):
        for f, name, job, steps in self.steps():
            ids = {s["id"] for s in steps if "id" in s}
            used = set(re.findall(r"\bsteps\.(\w+)\.(?:outputs|outcome|conclusion)", str(job)))
            self.assertEqual(used - ids, set(), f"{f}, job {name}")

    def test_shell_and_javascript_parse(self):
        with tempfile.TemporaryDirectory() as t:
            for f, name, job, steps in self.steps():
                for s in steps:
                    where = f"{f}, job {name}: {s.get('name', s.get('id', '?'))}"
                    if "run" in s:   # ${{ ... }} is filled in by GitHub before the shell sees it
                        r = subprocess.run(["bash", "-n"], input=re.sub(r"\$\{\{.*?\}\}", "x", s["run"]), capture_output=True, text=True)
                        self.assertEqual(r.returncode, 0, where + "\n" + r.stderr)
                    if "github-script" in s.get("uses", ""):
                        js = pathlib.Path(t) / "step.cjs"
                        js.write_text("async (github, context, core, require) => {\n" + re.sub(r"\$\{\{.*?\}\}", "x", s["with"]["script"]) + "\n}")
                        r = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
                        self.assertEqual(r.returncode, 0, where + "\n" + r.stderr)

    def test_shared_scripts_are_there(self):
        for f, name, job, steps in self.steps():
            have = False
            for s in steps:
                have = have or "actions/checkout" in s.get("uses", "")
                for script in re.findall(r'require\("\./(\.github/scripts/[^"]+)"\)', str(s.get("with", {}).get("script", ""))):
                    self.assertTrue(have, f"{f}, job {name}: no checkout before {script}")
                    self.assertTrue((ROOT / script).exists(), f"{f}: {script} is missing")

    def test_every_robot_the_helper_starts_can_be_started(self):
        table = (ROOT / "workers/helper/src/timetable.js").read_text()
        for f in re.findall(r'^\s*\["([\w-]+\.yml)"', table, re.M):
            on = yaml.safe_load((ROOT / ".github/workflows" / f).read_text())[True]   # YAML reads the key "on" as true
            self.assertIn("workflow_dispatch", on, f); self.assertIn("started_by", on["workflow_dispatch"]["inputs"], f)

    def test_the_full_check_runs_every_browser_part_once(self):
        """GitHub runs the parts of tools/browser_checks.py side by side: a new part that no machine runs would be skipped quietly."""
        parts = re.findall(r'"(\w+)": \w+', re.search(r"^ALL = \{(.*)\}", (ROOT / "tools/browser_checks.py").read_text(), re.M)[1])
        jobs = yaml.safe_load((ROOT / ".github/workflows/full-check.yml").read_text())["jobs"]["check"]["strategy"]["matrix"]["include"]
        run = [x for j in jobs if j["args"].startswith("--parts=") for x in j["args"][8:].split(",")]
        self.assertEqual(sorted(run), sorted(parts)); self.assertEqual([j["args"] for j in jobs].count("--quick"), 1)


if __name__ == "__main__": unittest.main()
