#!/usr/bin/env python3
"""The full local check. Run from the repo root:  python3 tools/site_check.py   (about 15 minutes)

  1. the data is sound (scraper/check.py) and the site builds
  2. files: links, page basics, sitemap, downloads, PDFs, PBS credit, wording, Easy Read in step, page weight,
     review dates, reading level (tools/static_checks.py)
  3. code: the forms, admin and feed (tools/test_functions.mjs), what the robots tell people (tools/test_robots.mjs) and the
     robots themselves (scraper/tests)
  4. browser: every page for accessibility, screen sizes, words on words, windows and menus, diagrams, behaviour, search, forms, keyboard, print,
     scripts off, speed, Safari and Firefox (tools/browser_checks.py)
Prints PASS, FAIL, SKIP and NOTE lines, then "N/N checks passed"; ends with an error if anything failed.
Flags: --quick leaves out part 4; --parts=pages,sizes runs only those parts of 4 (the names are in tools/browser_checks.py; GitHub
runs them side by side, .github/workflows/full-check.yml); --update-weights accepts the new page sizes after an intended change.
Needs the packages in requirements-robots.txt, Playwright's Chromium (or CHROME=/path), Node, and axe-core (fetched if missing).
The live site is checked by tools/live_check.py."""
import os, pathlib, re, subprocess, sys, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT); PY = sys.executable; done = []


def step(ok, name, detail=""):
    done.append((ok, name)); print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""), flush=True)


def run(cmd, timeout=1800):
    try: p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout); return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired: return 1, f"stopped after {timeout // 60} minutes"
    except FileNotFoundError as e: return 1, str(e)


def simple(name, cmd, good=None):
    """One command, one line: its last line of output (or the first that `good` matches)."""
    c, o = run(cmd); m = good and re.search(good, o, re.M); L = [x for x in o.splitlines() if x.strip()] or [""]
    step(c == 0 and (not good or bool(m)), name, m[0] if m and c == 0 else " | ".join(L[-3:])[-400:]); return c == 0


def several(name, cmd, least):
    """A script that prints its own PASS and FAIL lines. Fewer lines than expected means it stopped part way."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); n, last = 0, []
    for l in p.stdout:
        l = l.rstrip(); k = l[:5]
        if k in ("PASS ", "FAIL "): a, _, b = l[5:].partition(" — "); step(k == "PASS ", a, b); n += 1
        elif k in ("SKIP ", "NOTE "): print(l, flush=True); n += 1
        elif l.strip(): last = (last + [l])[-6:]
    if p.wait() or n < least: step(False, name, f"{n} of at least {least} results; " + " | ".join(last)[-500:])


def main():
    if not pathlib.Path("node_modules/axe-core/axe.min.js").exists(): run(["npm", "i", "--no-save", "--silent", "axe-core"])
    simple("data", [PY, "scraper/check.py"])
    if not simple("build", [PY, "-W", "ignore", "build.py"], r"^Built .*"): return
    parts = [x for a in sys.argv[1:] if a.startswith("--parts=") for x in a[8:].split(",") if x]
    if not parts: files()
    if "--quick" not in sys.argv: browser(parts)


def files():
    several("file checks", [PY, "tools/static_checks.py"] + [a for a in sys.argv[1:] if a == "--update-weights"], 12)
    simple("form, admin, feed and robot message tests", ["node", "--test", "tools/test_functions.mjs", "tools/test_robots.mjs"], r"pass \d+$")
    simple("robot tests", [PY, "-W", "ignore", "-m", "unittest", "discover", "-s", "scraper/tests"], r"^Ran \d+ tests.*")


def browser(parts):
    env = {**os.environ, "PORT": "8791"}; os.environ["BASE"] = "http://127.0.0.1:8791"
    srv = subprocess.Popen([PY, "tools/pages_gz.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try: urllib.request.urlopen(os.environ["BASE"] + "/", timeout=2); break
            except OSError: time.sleep(.25)
        several("browser checks", [PY, "tools/browser_checks.py", *parts], len(parts) or 12)
    finally: srv.terminate()


if __name__ == "__main__":
    main(); bad = [n for ok, n in done if not ok]
    print(f"\n{len(done) - len(bad)}/{len(done)} checks passed" + (": fix " + ", ".join(bad) if bad else ""))
    sys.exit(1 if bad else 0)
