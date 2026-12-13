#!/usr/bin/env python3
"""Auto-fix lane guard: may this branch go live without Ted?

Ted, 13 Dec 2026, on the card "Let non-clinical fixes go live without your approval?": "Yes, build the
auto-fix lane". A pull request from a branch named autofix-... goes live by itself only when EVERY change
is one of these:

  Page words (content/*.json and data/manual.json, but never content/review-dates.json):
    - a link changed to another link on the same site, or on a site GAMSA already cites,
    - a date changed to another date (12 Dec 2026, Dec 2026, 2026-12-12, 12/12/2026),
    - a misspelt word corrected: the old word fails the Australian English spell check and is used at most
      once on the site; the new word passes it or is already used on the site; at most 2 letters differ;
      the new word is not one that can change meaning (not, never, must, more, daily, ...),
    - a capital letter fixed, a repeated word removed ("the the"), or spacing.
    The file layout (keys, lists, numbers, true/false) must stay exactly the same.
  content/changes.json: new entries added at the top only.
  Robot files: scraper/ and tools/ (not the lane's own files).

Anything else (a number, a dose, a warning, new wording, page design, build.py, template.html, static files,
Functions, the Worker, workflow files, review dates, robot-owned data files, deleted files) is HELD for Ted as an
ordinary pull request. When unsure, it holds. Workflow files (.github/) are held because GitHub only lets a person
merge a change to them: the lane's robot token is refused (13 Dec 2026 audit).

  python3 tools/autofix_guard.py --base origin/main --head HEAD [--json out.json] [--check-links]

Exit 0 = may go live, 1 = held for Ted, 2 = the guard itself failed (also treated as held).
The workflow always runs the copy of this file on main, so a branch cannot change its own rules.
"""
import argparse, collections, difflib, json, re, shutil, subprocess, sys
from urllib.parse import urlsplit

LANE_FILES = {".github/workflows/autofix.yml", "tools/autofix_guard.py", "tools/test_autofix_guard.py"}
CONTENT = re.compile(r"^(content/[^/]+\.json|data/manual\.json)$")
NEVER = {"content/review-dates.json"}
CHANGES = "content/changes.json"
ROBOT = re.compile(r"^(scraper/.+|tools/[^/]+\.(py|json))$")

# Words that can change what a sentence tells someone to do. A "spelling fix" that lands on one is held.
MEANING = set("""not no nor never none nothing neither don't doesn't didn't can't cannot won't wouldn't shouldn't
mustn't isn't aren't wasn't weren't hasn't haven't avoid stop start must should may might can could will would
always only unless without except before after more less most least higher lower high low increase decrease
increased decreased double half twice daily weekly monthly yearly fortnightly morning night day days week
weeks month months year years hour hours male female men women one two three four five six seven eight nine
ten once all any some safe unsafe risk risks yes""".split())

MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
         r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
DATE = rf"(?:\d{{1,2}}\s{MONTH}\s\d{{4}}|{MONTH}\s\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{4}})"
# Numbers are whole tokens (13 Dec 2026 audit): with single digits, "1 0.5 mg" -> "10.5 mg" looked like a spacing fix.
TOKEN = re.compile(rf"(?P<url>https?://[^\s\"'<>)\]]+)|(?P<date>(?<![\w/]){DATE}(?![\w/]))"
                   r"|(?P<num>\d+(?:[.,]\d+)*)|(?P<word>[A-Za-z]+(?:['’][A-Za-z]+)*)|(?P<other>\S)")


def tokens(s):
    """Non-space pieces of a string, each (kind, text). Spacing is ignored, so spacing fixes always pass."""
    out = []
    for m in TOKEN.finditer(s):
        kind, text = m.lastgroup, m.group()
        if kind == "url":
            tail = re.search(r"[.,;:!?]+$", text)
            if tail:
                out.append(("url", text[:tail.start()]))
                out.extend(("other", c) for c in tail.group())
                continue
        out.append((kind, text))
    return out


def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def site(url):
    h = (urlsplit(url).hostname or "").lower()
    h = h[4:] if h.startswith("www.") else h
    p = h.split(".")
    n = 3 if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in {"gov", "org", "edu", "com", "net", "asn", "id", "nhs", "ac", "co"} else 2
    return ".".join(p[-n:])


class Speller:
    """Australian English spell check (hunspell, dictionary en_AU). Without it, no spelling fix can pass."""
    def __init__(self):
        self.ok = bool(shutil.which("hunspell"))
        self.cache = {}

    def bad(self, words):
        words = [w for w in words if w not in self.cache]
        if words and self.ok:
            r = subprocess.run(["hunspell", "-d", "en_AU", "-l"], input="\n".join(words), capture_output=True, text=True)
            if r.returncode != 0:
                self.ok = False
            flagged = set(r.stdout.split())
            for w in words:
                self.cache[w] = w in flagged
        return self.cache

    def misspelt(self, w):
        if not self.ok:
            return None
        return self.bad([w]).get(w)


def strings(x, path="$"):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from strings(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from strings(v, f"{path}[{i}]")
    elif isinstance(x, str):
        yield path, x


class Guard:
    def __init__(self, known_words, known_sites, speller):
        self.words, self.sites, self.sp = known_words, known_sites, speller
        self.fixes, self.held, self.new_urls = [], [], []

    def hold(self, where, why):
        self.held.append(f"{where}: {why}")

    # ---- one changed string -------------------------------------------------------------
    def string(self, where, old, new):
        a, b = tokens(old), tokens(new)
        if a == b:
            self.fixes.append(f"{where}: spacing only")
            return
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            olds, news = a[i1:i2], b[j1:j2]
            if op == "delete" and self.repeated(a, i1, i2):
                self.fixes.append(f"{where}: repeated word removed ({' '.join(t for _, t in olds)})")
                continue
            if op != "replace" or len(olds) != len(news):
                self.hold(where, f"wording changed: \"{' '.join(t for _, t in olds)}\" -> \"{' '.join(t for _, t in news)}\"")
                continue
            for (ka, ta), (kb, tb) in zip(olds, news):
                self.pair(where, ka, ta, kb, tb)

    def repeated(self, a, i1, i2):
        # deleting words that just repeat the word(s) next to them: "the the" -> "the"
        gone = [t.lower() for k, t in a[i1:i2]]
        if any(k != "word" for k, _ in a[i1:i2]):
            return False
        n = len(gone)
        before = [t.lower() for _, t in a[max(0, i1 - n):i1]]
        after = [t.lower() for _, t in a[i2:i2 + n]]
        return gone == before or gone == after

    def pair(self, where, ka, ta, kb, tb):
        if ka == kb == "url":
            ok_site = site(tb) == site(ta) or site(tb) in self.sites
            if not tb.startswith("https://"):
                self.hold(where, f"new link is not https: {tb}")
            elif not ok_site:
                self.hold(where, f"link moves to a site GAMSA does not cite yet: {tb}")
            else:
                self.fixes.append(f"{where}: link {ta} -> {tb}")
                self.new_urls.append(tb)
        elif ka == kb == "date":
            self.fixes.append(f"{where}: date {ta} -> {tb}")
        elif ka == kb == "word":
            why = self.typo(ta, tb)
            if why:
                self.hold(where, f"\"{ta}\" -> \"{tb}\": {why}")
            else:
                self.fixes.append(f"{where}: spelling {ta} -> {tb}")
        else:
            self.hold(where, f"\"{ta}\" -> \"{tb}\" is not a link, date or spelling fix")

    def typo(self, old, new):
        lo, ln = old.lower(), new.lower()
        if lo == ln:
            return None                                    # capital letter fixed
        if ln.replace("’", "'") in MEANING:
            return "the new word can change meaning"
        if lev(lo, ln) > 2:
            return "more than 2 letters differ"
        if self.words.get(lo, 0) > 1:
            return "the old word is used elsewhere on the site, so it may be a name or term"
        bad_old = self.sp.misspelt(old)
        if bad_old is None:
            return "no spell checker here, so this cannot be proved a typo"
        if not bad_old:
            return "the old word is a real word"
        bad_new = self.sp.misspelt(new)
        if bad_new is None:
            return "no spell checker here, so this cannot be proved a typo"
        if bad_new and self.words.get(ln, 0) < 2:
            return "the new word fails the spell check and is not used on the site"
        return None

    # ---- whole files ------------------------------------------------------------------------
    def content(self, path, old_text, new_text):
        try:
            old, new = json.loads(old_text), json.loads(new_text)
        except Exception as e:
            self.hold(path, f"not valid JSON ({e})")
            return
        if path == CHANGES:
            self.changes(old, new)
            return
        self.same_shape(path, "$", old, new)

    def same_shape(self, path, at, old, new):
        if type(old) is not type(new):
            self.hold(f"{path} {at}", "the file layout changed")
        elif isinstance(old, dict):
            if list(old) != list(new):
                self.hold(f"{path} {at}", "keys were added, removed or moved")
            else:
                for k in old:
                    self.same_shape(path, f"{at}.{k}", old[k], new[k])
        elif isinstance(old, list):
            if len(old) != len(new):
                self.hold(f"{path} {at}", "a list gained or lost items")
            else:
                for i, (o, n) in enumerate(zip(old, new)):
                    self.same_shape(path, f"{at}[{i}]", o, n)
        elif isinstance(old, str):
            if old != new:
                self.string(f"{path} {at}", old, new)
        elif old != new:
            self.hold(f"{path} {at}", f"a value changed ({old!r} -> {new!r})")

    def changes(self, old, new):
        if not (isinstance(old, list) and isinstance(new, list)) or len(new) < len(old) or new[len(new) - len(old):] != old:
            self.hold(CHANGES, "old entries changed; only new entries at the top are allowed")
            return
        for e in new[:len(new) - len(old)]:
            good = (isinstance(e, dict) and set(e) <= {"date", "version", "pages", "text"}
                    and isinstance(e.get("text"), str) and len(e["text"]) <= 300
                    and all(isinstance(p, str) and p.startswith("/") for p in e.get("pages", [])))
            if good:
                self.fixes.append(f"{CHANGES}: new entry \"{e['text']}\"")
            else:
                self.hold(CHANGES, f"a new entry is not a plain date/version/pages/text line: {e!r:.120}")


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout


def show(ref, path):
    r = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def known(ref):
    """Words and sites already used on the site, from the content files on main."""
    words, sites = collections.Counter(), set()
    for path in git("ls-tree", "-r", "--name-only", ref).split():
        if CONTENT.match(path):
            try:
                data = json.loads(show(ref, path) or "null")
            except Exception:
                continue
            for _, s in strings(data):
                for k, t in tokens(s):
                    if k == "word":
                        words[t.lower()] += 1
                    elif k == "url":
                        sites.add(site(t))
    return words, sites


def check_links(urls):
    """Every new link must answer. Government sites that refuse robots (401/403/405/429) or time out are
    noted, not failed: the robot cannot see them, but readers can."""
    import requests
    bad, notes = [], []
    ua = {"User-Agent": "Mozilla/5.0 (compatible; GAMSA auto-fix check; +https://gamsa.au)"}
    for u in dict.fromkeys(urls):
        try:
            r = requests.get(u, headers=ua, timeout=20, allow_redirects=True, stream=True)
            r.close()
            if r.status_code in (401, 403, 405, 429):
                notes.append(f"{u} refuses robots ({r.status_code}); not counted as broken")
            elif r.status_code >= 400:
                bad.append(f"{u} answers {r.status_code}")
        except Exception as e:
            name = type(e).__name__
            if "Timeout" in name or "ConnectionError" in name:
                notes.append(f"{u} could not be reached from GitHub ({name}); not counted as broken")
            else:
                bad.append(f"{u} failed ({name})")
    return bad, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--json")
    ap.add_argument("--check-links", action="store_true")
    a = ap.parse_args()

    base = git("merge-base", a.base, a.head).strip()
    words, sites = known(base)
    g = Guard(words, sites, Speller())
    changed = [l.split("\t") for l in git("diff", "--no-renames", "--name-status", base, a.head).splitlines() if l]
    if not changed:
        g.hold("branch", "no changes")
    for status, path in changed:
        if path in LANE_FILES:
            g.hold(path, "the auto-fix lane's own files only change through Ted")
        elif path.startswith(".github/"):
            g.hold(path, "GitHub only lets a person merge changes to workflow files")
        elif status == "D":
            g.hold(path, "deleting a file")
        elif path in NEVER:
            g.hold(path, "review dates say a page was checked clinically")
        elif CONTENT.match(path):
            if status != "M":
                g.hold(path, "a new page file")
            else:
                g.content(path, show(base, path), show(a.head, path))
        elif ROBOT.match(path):
            g.fixes.append(f"{path}: robot file {'added' if status == 'A' else 'changed'}")
        else:
            g.hold(path, "not page words or a robot file (design, build, data or other files wait for Ted)")

    notes = []
    if a.check_links and g.new_urls and not g.held:
        bad, notes = check_links(g.new_urls)
        for b in bad:
            g.hold("new link", b)

    ok = not g.held
    lines = (["May go live by itself. Changes:"] if ok else ["Held for Ted. Reasons:"] + [f"- {h}" for h in g.held] + ["", "Changes that would have been fine:"])
    lines += [f"- {f}" for f in g.fixes] or ["- (none)"]
    lines += [f"- note: {n}" for n in notes]
    print("\n".join(lines))
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"ok": ok, "held": g.held, "fixes": g.fixes, "new_urls": g.new_urls, "notes": notes}, f, indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # the guard failing must never let a change through
        print(f"Held for Ted. The guard itself failed: {type(e).__name__}: {e}")
        sys.exit(2)
