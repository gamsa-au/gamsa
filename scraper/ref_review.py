#!/usr/bin/env python3
"""Quarterly reference review: does every source gamsa.au cites still say what the page says it does?

Added 21 Dec 2026 (Ted: "yes" to a regular check of every cited source, beyond the daily link check and the
weekly clinical-update watch). It works without AI: the robot does the dull part and a person does the reading.

What the robot does (.github/workflows/ref-review.yml, about the 5th of January, April, July and October):
  1. Collects every reference on every built page (dist/, numbered as readers see them), and, for each source, the
     sentences that cite it.
  2. Reads each source once (direct, or a fresh Internet Archive copy for the sites that block GitHub) and keeps a
     short fingerprint of its text: one hash per paragraph, so it can tell which paragraphs are new.
  3. Compares that with the fingerprint saved the last time a PERSON ticked the source off (data/refs-state.json),
     and sorts every source into: link gone, changed (the source's text or gamsa.au's wording citing it), due for
     its yearly read, never checked, could not be read, or no change. A source nobody has ticked yet is not left out:
     its first fingerprint is kept too, so a change shows from then on, and about a quarter of these sources are listed
     each time (rather than all 300 in the first review).
  4. Writes the review sheet docs/reference-review/ (per source: link, what changed, every page and sentence that
     cites it) and one "refreview" issue with a tick box for each source that needs a person. Unchanged sources are
     only listed: a person confirmed them before and nothing has changed on either side since.
     The leaflets for each medicine (product information and consumer medicine information) are read the same way. This
     replaced the monthly "pi" check in Dec 2026, which could read 4 of 66 leaflets.
  5. At the next quarter's run, the boxes ticked in the last issue are saved as "checked by a person" (with the
     fingerprint shown in that issue), the old issue is closed, and unticked items come round again.

It never changes the site or clinical wording. Polite: one request at a time per site, a pause between requests,
an honest User-Agent, robots.txt honoured, the sites that block GitHub read only through the Internet Archive.

Run from the repo root after build.py:
  python scraper/ref_review.py --dry-run        read everything, write the sheet and issue text to /tmp/refreview only
  python scraper/ref_review.py --collect-only   no network: list sources and citing sentences (/tmp/refreview)
  python scraper/ref_review.py                  the quarterly run (needs GITHUB_TOKEN and GITHUB_REPOSITORY)
  python scraper/ref_review.py --post           open the issue written by the run above (after the commit is pushed)
Prints REFREVIEW_SKIP when this quarter's review already exists (the workflow tries daily for a week, in case
GitHub skips a timer), REFREVIEW_READY when an issue is ready to post. Exits 1 only on a real error.
"""
import argparse, concurrent.futures as cf, datetime as dt, hashlib, html, json, os, pathlib, re, sys, time, urllib.parse, urllib.robotparser
import requests

R = pathlib.Path(__file__).resolve().parents[1]
D = R / "dist"
STATE = R / "data" / "refs-state.json"
SHEET = R / "docs" / "reference-review"   # the review sheet, one file per group
PART_MAX = 150000   # characters per sheet file, so GitHub shows each one in full
OUT = pathlib.Path("/tmp/refreview")
SITE = "https://gamsa.au"
LABEL = "refreview"
FULL_EVERY_DAYS = 365    # even with no change on either side, a person re-reads each source at least once a year
ARCHIVE_DAYS = 31        # an Internet Archive copy older than this does not count as this quarter's reading
MIN_TEXT = 500           # less text than this is a block page or a page that needs a browser: check by hand
BUDGET = 12600           # seconds for all the reading (the workflow allows 4.5 hours; it runs 4 times a year)
ISSUE_MAX = 60000        # GitHub refuses an issue or comment over 65,536 characters
AGENT = "GAMSA-reference-review"
UA = {"User-Agent": f"Mozilla/5.0 (compatible; {AGENT}; quarterly check of sources cited on gamsa.au; +https://gamsa.au/about)",
      "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8", "Accept-Language": "en-AU,en;q=0.8"}
ARCHIVE_UA = {"User-Agent": f"{AGENT} (+https://gamsa.au; quarterly check of sources cited on gamsa.au)"}
CITE = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\](?!\()")
BLOCK = ["p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "dt", "dd", "blockquote", "figcaption", "caption", "pre", "div", "section", "article"]
NOISE = ["script", "style", "noscript", "svg", "nav", "header", "footer", "form", "aside", "iframe", "template", "button", "select"]
GROUPS = [  # status, heading in the issue and sheet, what to do
    ("gone", "The link no longer works", "Find the source's new address (or another source) and update the page."),
    ("changed", "Changed since a person last checked it", "Read what changed and check the sentences on gamsa.au still match."),
    ("due", "Due for its yearly read", "Nothing changed, but no one has read it for a year. Check the sentences still match."),
    ("new", "Not checked by a person yet", "Check that the source says what each sentence on gamsa.au says it does."),
    ("unread", "The robot could not read it: check by hand", "Open the link yourself and check the sentences still match."),
    ("later", "Its first read comes in a later quarter", "Nothing to do now: a new source is listed when its turn comes, or as soon as it changes."),
    ("held", "The robot could not read it, but a person checked it this year", "Nothing to do now: gamsa.au's wording that cites it has not changed since a person checked it. It comes back for its yearly read."),
    ("same", "No change", "A person checked it and nothing has changed on either side since. Nothing to do."),
]
QUIET = ("held", "same", "later")   # listed without a tick box: nothing to do this quarter
TODAY = dt.date.today()


# ---------- 1. What gamsa.au cites ----------

def pages(dist=None):
    """Each built page's words and references: {"r": address, "said": {reference number: [sentences that cite it]},
    "refs": [{"n", "text", "url"}]}."""
    from bs4 import BeautifulSoup
    root = dist or D
    for f in sorted(root.rglob("*.html")):
        raw = f.read_text(encoding="utf-8")
        if 'id="references"' not in raw:
            continue
        main = BeautifulSoup(raw, "html.parser").find("main")
        box = main and main.find(id="references")
        if not box:
            continue
        refs = []
        for li in box.find_all("li", id=re.compile(r"^ref-\d+$")):
            for x in li.select(".sr"): x.decompose()
            a = li.find("a", href=re.compile("^https?:"))
            url = a["href"] if a else ""
            if a: a.decompose()   # the link's own words are only the site's name
            refs.append({"n": int(li["id"][4:]), "text": tidy_text(li.get_text(" ")), "url": url})
        box.extract()
        for x in main.select("svg, .sr"): x.decompose()
        cites = main.select("sup.cite")
        blocks = []
        for c in cites:
            b = c.find_parent(BLOCK)
            if b is not None and not any(b is x for x in blocks): blocks.append(b)
        for c in cites:
            c.replace_with(" [" + ", ".join(re.findall(r"#ref-(\d+)", str(c))) + "]")
        said = {}
        for b in blocks:
            text = tidy_text(b.get_text(" "))
            row = b.find_parent("tr") if b.name == "td" else None
            if row is not None and row.find(["th", "td"]) is not b:   # a table cell needs its row's name to make sense
                text = tidy_text(row.find(["th", "td"]).get_text(" ")) + ": " + text
            for n, found in citing(text).items():
                for x in found:
                    if x not in said.setdefault(n, []): said[n].append(x)
        route = "/" + str(f.relative_to(root)).removesuffix(".html")
        yield {"r": "/" if route == "/index" else route, "said": said, "refs": refs}


def tidy_text(t):
    t = re.sub(r"\s+", " ", t.replace("\u2060", "")).strip()
    return re.sub(r"\s+([.,;:!?)])|(\()\s+", lambda m: m.group(1) or m.group(2), t)


def site_url(route):
    return SITE + route


def plain(s):
    """Markdown as plain words: links keep their label, bold and code marks go. Reference numbers stay."""
    s = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", s)
    s = re.sub(r"\*\*|__|`", "", s)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def sentences(t):
    out, start = [], 0
    for m in re.finditer(r"[.!?](?:\s*\[\d+(?:\s*[,–-]\s*\d+)*\])*(?=\s+[A-Z0-9\"“‘(\[]|\s*$)", t):
        out.append(t[start:m.end()].strip()); start = m.end()
    if t[start:].strip():
        out.append(t[start:].strip())
    return out


def numbers(spec):
    """"3" -> [3]; "2, 5" -> [2, 5]; "2-4" -> [2, 3, 4]."""
    out = []
    for part in re.split(r"\s*,\s*", spec):
        ends = [int(x) for x in re.split(r"\s*[–-]\s*", part) if x]
        out += list(range(ends[0], ends[-1] + 1)) if len(ends) == 2 and 0 < ends[1] - ends[0] < 30 else ends
    return out


def citing(text):
    """{reference number: [sentences that cite it]} for one piece of text."""
    found = {}
    for x in sentences(text):
        for m in CITE.finditer(x):
            for n in numbers(m.group(1)):
                if x not in found.setdefault(n, []):
                    found[n].append(x)
    return found


def norm_url(u):
    return urllib.parse.urldefrag((u or "").strip())[0]


def key_of(url, text):
    return "src-" + hashlib.sha1((url or text).encode()).hexdigest()[:6]


def short_title(text, limit=110):
    t = re.sub(r"\s*Accessed [^.]*\.?\s*$", "", plain(text)).strip()
    return t if len(t) <= limit else t[:limit - 1].rsplit(" ", 1)[0] + "…"


def collect(dist=None):
    """{key: {"url", "title", "cites": [{"route", "n", "ref", "claims"}]}} for every source cited anywhere on the site."""
    src = {}
    for pg in pages(dist):
        for ref in pg["refs"]:
            url = norm_url(ref["url"])
            s = src.setdefault(key_of(url, ref["text"]), {"url": url, "title": "", "cites": []})
            s["cites"].append({"route": pg["r"], "n": ref["n"], "ref": ref["text"], "claims": pg["said"].get(ref["n"], [])})
    for s in src.values():   # the source's name: the wording most pages use
        names = [short_title(c["ref"]) for c in s["cites"]]
        s["title"] = max(names, key=lambda t: (names.count(t), -len(t)))
    return src


_AUTO_DATES = None


def _auto_dates():
    """The dates build.py stamps into pages by itself (supply, PBS and premium checks): blanked before hashing,
    so a daily date change is not mistaken for new wording."""
    global _AUTO_DATES
    if _AUTO_DATES is None:
        ds = set()
        try:
            ds.add(json.loads((R / "data/medicines.json").read_text())["generatedAt"])
        except Exception:
            pass
        try:
            ds.add(json.loads((R / "data/premiums.json").read_text())["checkedAt"])
        except Exception:
            pass
        try:
            ds.add(json.loads((R / "content/costs.json").read_text())["pbsFigures"]["checkedAt"])
        except Exception:
            pass
        _AUTO_DATES = {d for d in ds if isinstance(d, str) and d}
    return _AUTO_DATES


def claims_hash(s):
    rows = []
    for c in s["cites"]:
        ref = re.sub(r"\s*Accessed [^.]*\.?\s*$", "", c["ref"])
        rows.append([c["route"], ref, sorted(c["claims"])])
    t = json.dumps(sorted(rows), ensure_ascii=False)
    for d in _auto_dates():
        t = t.replace(d, "<date>")
    return hashlib.sha256(t.encode()).hexdigest()[:16]


# ---------- 2. Reading each source ----------

def norm_para(t):
    t = html.unescape(t).replace("\u00a0", " ").replace("\u00ad", "")
    t = t.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    return re.sub(r"\s+", " ", t).strip()


def paras_html(data):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(data, "html.parser")
    for el in soup(NOISE):
        el.decompose()

    def leaves(root):
        out = []
        for el in root.find_all(BLOCK):
            if el.find(BLOCK) is None:
                out.append(norm_para(el.get_text(" ", strip=True)))
        return [p for p in out if len(p) >= 25]

    main = soup.find("main") or soup.find(attrs={"role": "main"}) or soup.find("article")
    ps = leaves(main) if main else []
    if sum(map(len, ps)) < MIN_TEXT:
        ps = leaves(soup.body or soup)
    return ps


def paras_pdf(data):
    try:
        import pymupdf as fitz   # PyMuPDF
    except ImportError:
        import fitz
    out = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            for b in page.get_text("blocks"):
                if len(b) > 6 and b[6] == 0:
                    p = norm_para(b[4])
                    if len(p) >= 25:
                        out.append(p)
    return out


def fingerprint(data, ctype=""):
    """(paragraphs, {"h": whole-text hash, "p": 5 hex characters per paragraph}) for a page or PDF."""
    is_pdf = data[:5] == b"%PDF-" or "pdf" in (ctype or "").lower()
    ps = paras_pdf(data) if is_pdf else paras_html(data)
    seen, uniq = set(), []
    for p in ps:
        if p not in seen:
            seen.add(p); uniq.append(p)
    uniq = uniq[:4000]
    return uniq, {"h": hashlib.sha256("\n".join(uniq).encode()).hexdigest()[:16],
                  "p": "".join(hashlib.sha1(p.encode()).hexdigest()[:5] for p in uniq), "kind": "pdf" if is_pdf else "html"}


def describe(e):
    code = getattr(getattr(e, "response", None), "status_code", None)
    return f"HTTP {code}" if code else type(e).__name__


_robots = {}


def robots_allow(url):
    p = urllib.parse.urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = requests.get(host + "/robots.txt", headers=UA, timeout=(6, 10))
            ok = r.status_code == 200 and "<html" not in r.text[:500].lower()
            rp.parse(r.text.splitlines()) if ok else None
            _robots[host] = rp if ok else None
        except Exception:
            _robots[host] = None
    return True if _robots[host] is None else _robots[host].can_fetch(AGENT, url)


class Gone(Exception):
    pass


def direct(url):
    if not robots_allow(url):
        raise PermissionError("its robots.txt asks robots not to read it")
    r = requests.get(url, headers=UA, timeout=(10, 40), allow_redirects=True)
    if r.status_code in (404, 410):
        raise Gone(f"HTTP {r.status_code}")
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "")


_IA_LAST = [0.0]
IA_GAP = 6   # seconds between requests to the Internet Archive: it shuts out callers that ask more than about 15 a minute


def ia_get(u, **kw):
    """A request to the Internet Archive, at most one every IA_GAP seconds. If it refuses the connection (its sign
    that we asked too fast), wait a minute and try once more."""
    for attempt in range(2):
        time.sleep(max(0.0, _IA_LAST[0] + IA_GAP - time.time()))
        _IA_LAST[0] = time.time()
        try:
            return requests.get(u, headers=ARCHIVE_UA, **kw)
        except (requests.ConnectionError, requests.Timeout):
            if attempt:
                raise
            time.sleep(60)


def archive(url):
    """(bytes, type, date) of an Internet Archive copy under ARCHIVE_DAYS old: the newest one it already has (a quick
    look-up), or else a fresh one made now with its "Save Page Now" service (up to a minute or two)."""
    def saved():
        try:
            r = ia_get("https://web.archive.org/save/" + url, timeout=120, allow_redirects=False)
            m = re.search(r"/web/(\d{14})", r.headers.get("Location", "") + " " + r.headers.get("Content-Location", ""))
            return [m.group(1)] if m else []
        except Exception:
            return []

    def newest():
        try:
            rows = ia_get("https://web.archive.org/cdx/search/cdx", timeout=60, params={
                "url": url, "filter": "statuscode:200", "limit": "-1", "output": "json", "fastLatest": "true"}).json()
            return [rows[-1][1]] if len(rows) > 1 else []
        except Exception:
            return []

    reason, tried = "the Internet Archive has no copy", set()
    for find in (newest, saved):
        for ts in find():
            if ts in tried:
                continue
            tried.add(ts)
            when = dt.datetime.strptime(ts, "%Y%m%d%H%M%S").date()
            if (TODAY - when).days > ARCHIVE_DAYS:
                reason = f"the newest Internet Archive copy is from {when:%-d %b %Y}"
                continue
            try:
                r = ia_get(f"https://web.archive.org/web/{ts}id_/{url}", timeout=90)
                r.raise_for_status()
                return r.content, r.headers.get("Content-Type", ""), when.isoformat()
            except Exception as e:
                reason = f"the Internet Archive copy would not load ({describe(e)})"
        time.sleep(5)
    raise RuntimeError(reason)


def read_archive(url, why):
    """The Internet Archive route, for a site that turned GitHub away."""
    try:
        data, ctype, when = archive(url)
        paras, fp = fingerprint(data, ctype)
        if sum(map(len, paras)) >= MIN_TEXT:
            return {"status": "read", "how": "archive", "copy": when, "fp": fp, "paras": paras}
        return {"status": "unread", "why": f"{why}, and the Internet Archive copy has too little text"}
    except Exception as e:
        return {"status": "unread", "why": f"{why}, and {e}"}


START = time.time()


def say(k, src, r):
    """One line per source in the run's log, as it is read."""
    host = urllib.parse.urlsplit(src[k]["url"]).netloc or "(no link)"
    how = r.get("how", "") + (" " + r["copy"] if r.get("copy") else "")
    print(f"{int(time.time() - START):>5}s {k} {r['status']:<6} {how:<18} {host} {r.get('why', '')}", flush=True)


def read_all(src, deadline):
    """Every source once: one site at a time per thread (with pauses), then the Internet Archive for what failed,
    the most-cited sources first."""
    hosts, res = {}, {}
    for k in sorted(src, key=lambda k: -len(src[k]["cites"])):
        hosts.setdefault(urllib.parse.urlsplit(src[k]["url"]).netloc, []).append(k)

    def by_host(keys):
        out, strikes, last = {}, 0, ""
        for k in keys:
            if time.time() > deadline:
                out[k] = {"status": "unread", "why": "the robot ran out of time"}
            elif strikes >= 2:   # turned GitHub away twice in a row: the rest of this site goes through the archive
                out[k] = {"status": "unread", "blocked": True, "why": last}
            else:
                out[k] = read_direct(src[k]["url"])
                strikes, last = (strikes + 1, out[k]["why"]) if out[k].get("blocked") else (0, "")
                time.sleep(1.5)
            if not out[k].get("blocked"):
                say(k, src, out[k])
        return out

    with cf.ThreadPoolExecutor(8) as ex:
        for part in ex.map(by_host, hosts.values()):
            res.update(part)
    def via_archive(k):   # then the archive, one page at a time (ia_get paces it): it is one shared, free service
        r = res[k]
        if time.time() > deadline:
            out = {"status": "unread", "why": r["why"] + ", and the robot ran out of time"}
        else:
            out = read_archive(src[k]["url"], r["why"])
        say(k, src, out)
        return k, out

    todo = sorted((k for k, r in res.items() if r.get("blocked")), key=lambda k: -len(src[k]["cites"]))
    print(f"{int(time.time() - START):>5}s read directly: {sum(1 for r in res.values() if r['status'] == 'read')}; "
          f"through the Internet Archive next: {len(todo)}", flush=True)
    for k in todo:
        res[k] = via_archive(k)[1]
    return res


def read_direct(url):
    """Direct reading only; a refusal is marked "blocked" so the archive pass picks it up."""
    if not url:
        return {"status": "unread", "why": "the reference has no link"}
    try:
        data, ctype = direct(url)
        paras, fp = fingerprint(data, ctype)
        if sum(map(len, paras)) >= MIN_TEXT:
            return {"status": "read", "how": "direct", "fp": fp, "paras": paras}
        return {"status": "unread", "blocked": True, "why": f"the site sent back too little text ({sum(map(len, paras))} characters; it may need a browser)"}
    except Gone as e:
        return {"status": "gone", "why": f"the link answers {e}"}
    except PermissionError as e:
        return {"status": "unread", "why": str(e)}
    except Exception as e:
        return {"status": "unread", "blocked": True, "why": f"the site turned GitHub away ({describe(e)})"}


# ---------- 3. Sorting ----------

def chunks(p):
    return [p[i:i + 5] for i in range(0, len(p or ""), 5)]


def classify(src, got, state):
    """Adds "status", "why", "new_paras" and "gone_count" to each source, from what was read and the saved state."""
    done, seen = state.setdefault("reviewed", {}), state.setdefault("seen", {})
    for k in [k for k in seen if k not in src or k in done]:
        del seen[k]
    for k, s in src.items():
        g, base = got.get(k, {"status": "unread", "why": "not read"}), done.get(k)
        s["claims_hash"], s["fp"] = claims_hash(s), g.get("fp")
        s["how"], s["copy"] = g.get("how", ""), g.get("copy", "")
        s["new_paras"], s["gone_count"], s["base_date"] = [], 0, (base or {}).get("date", "")
        if g["status"] == "unread" and base and base.get("claims") == s["claims_hash"] \
                and (TODAY - dt.date.fromisoformat(base["date"])).days < FULL_EVERY_DAYS:
            # Many government sites turn GitHub away. Rather than ask a person to re-read the same unreadable source every
            # quarter, a person's check stands for a year unless gamsa.au's own wording that cites it changes.
            due = dt.date.fromisoformat(base["date"]) + dt.timedelta(days=FULL_EVERY_DAYS)
            s["status"], s["why"] = "held", (f"Checked by a person on {nice(base['date'])}; due again by {nice(due.isoformat())}. "
                                             f"The robot could not read it this time: {g.get('why', '')}.")
            continue
        if g["status"] == "gone":
            s["status"], s["why"] = "gone", g.get("why", "")
            continue
        if not base:   # nobody has ticked it off yet: watch it for changes, and list it when its turn comes
            first = seen.setdefault(k, {"date": TODAY.isoformat(), "claims": s["claims_hash"]})
            if g["status"] == "read" and not first.get("h"):
                first.update(h=g["fp"]["h"], p=g["fp"]["p"])
            moved = g["status"] == "read" and first["h"] != g["fp"]["h"]
            if first.get("listed") or moved or turn(k):
                first["listed"] = True   # and again every quarter until someone ticks it
                if g["status"] == "unread":
                    s["status"], s["why"] = "unread", g.get("why", "")
                    continue
                s["status"], s["why"] = "new", "No one has ticked this source off in a review yet."
                if moved:
                    s["status"], base = "changed", first
                else:
                    continue
            else:
                s["status"], s["why"] = "later", "No one has ticked this source off in a review yet; it has not changed since the robot first read it."
                continue
        elif g["status"] == "unread":
            s["status"], s["why"] = "unread", g.get("why", "")
            continue
        reasons = []
        if base.get("h") and base["h"] != g["fp"]["h"]:
            old, new = set(chunks(base.get("p"))), chunks(g["fp"]["p"])
            added = [p for p, h in zip(g["paras"], new) if h not in old]
            s["new_paras"], s["gone_count"] = added, len(old - set(new))
            reasons.append(f"the source's text changed ({len(added)} new or changed paragraphs, {s['gone_count']} gone)"
                           if added or s["gone_count"] else "the source's text changed slightly (spacing or order)")
        if base.get("claims") != s["claims_hash"]:
            reasons.append("gamsa.au's wording that cites it changed, or a page started citing it")
        if reasons:
            s["status"], s["why"] = "changed", ("Since a person checked it on " if k in done else "Since the robot first read it on ") + nice(base["date"]) + ": " + "; ".join(reasons) + "."
        elif (TODAY - dt.date.fromisoformat(base["date"])).days >= FULL_EVERY_DAYS:
            s["status"], s["why"] = "due", f"No change, but last read by a person on {nice(base['date'])}."
        else:
            s["status"], s["why"] = "same", f"Checked by a person on {nice(base['date'])}; no change since."
            if not base.get("h"):   # first time the robot could read it since a person checked it by hand
                base.update(h=g["fp"]["h"], p=g["fp"]["p"])
    return src


def turn(k):
    """True in the one quarter of the year when an unticked source is first listed (spread evenly by its code)."""
    return int(k[-6:], 16) % 4 == (TODAY.month - 1) // 3


LEAFLET = re.compile(r"product information|consumer medicine|\bPI\b|\bCMI\b", re.I)


def leaflets(src):
    """(medicine leaflets cited, how many the robot could read this time)."""
    ks = [s for s in src.values() if LEAFLET.search(s["title"])]
    return len(ks), sum(1 for s in ks if s.get("how"))


def nice(iso):
    try:
        return dt.date.fromisoformat(iso).strftime("%-d %b %Y")
    except Exception:
        return iso or "?"


def order(src):
    rank = {g[0]: i for i, g in enumerate(GROUPS)}
    return sorted(src, key=lambda k: (rank[src[k]["status"]], -len({c["route"] for c in src[k]["cites"]}), src[k]["title"].lower()))


# ---------- 4. The sheet and the issue ----------

def quarter(d):
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def quarter_name(d):
    return f"{d:%B %Y}"


def sheet_link(repo, k=None, at=None):
    base = f"https://github.com/{repo}/blob/main/docs/reference-review/"
    return base + (f"{at[k]}#{k}" if k and at and k in at else "README.md")


def source_block(k, s):
    """The sheet's entry for one source."""
    g = s["status"]
    L = []
    routes = sorted({c["route"] for c in s["cites"]})
    L += ["", f"### {k}", "", f"**{s['title']}**", ""]
    L.append(f"Link: {s['url']}" if s["url"] else "Link: none (the reference has no web address)")
    how = (" Read through the Internet Archive copy of " + nice(s["copy"]) + ".") if s.get("how") == "archive" else ""
    L += ["", s["why"] + how, "", f"Cited on {len(routes)} page{'s' if len(routes) != 1 else ''}."]
    if g in QUIET:
        L.append("Pages: " + ", ".join(f"[{r}]({site_url(r)})" for r in routes))
        return L
    if s["new_paras"]:
        L += ["", f"<details><summary>New or changed text on the source ({len(s['new_paras'])} paragraphs)</summary>", ""]
        for p in s["new_paras"][:8]:
            L.append("> " + (p if len(p) <= 500 else p[:499] + "…").replace("\n", " "))
            L.append(">")
        if len(s["new_paras"]) > 8:
            L.append(f"> …and {len(s['new_paras']) - 8} more: open the source to see them.")
        L += ["", "</details>"]
    L += ["", "What gamsa.au says it supports:"]
    said, bare = {}, []
    for c in sorted(s["cites"], key=lambda c: (c["route"], c["n"] or 0)):
        for cl in c["claims"]:
            said.setdefault(re.sub(r"\s*\[\d+(?:\s*[,–-]\s*\d+)*\]", "", cl), []).append(c)
        if not c["claims"]:
            bare.append(c)
    for cl, cs in list(said.items())[:40]:
        L.append(f"- \"{cl if len(cl) <= 400 else cl[:399] + '…'}\" ({where(cs)})")
    if len(said) > 40:
        L.append(f"- …and {len(said) - 40} more sentences: search the pages for their reference numbers.")
    if bare:
        L.append(f"- No sentence found on {where(bare)}: look on the page for that reference number, for example in a table.")
    refs = {}
    for c in s["cites"]:
        refs.setdefault(re.sub(r"\s*Accessed [^.]*\.?\s*$", "", c["ref"]), []).append(c)
    if len(refs) > 1 or plain(next(iter(refs))) != s["title"]:
        L += ["", "The reference as written on the pages:"]
        for t, cs in sorted(refs.items(), key=lambda x: -len(x[1])):
            L.append(f"- {t[:300]} ({where(cs)})")
    return L


def write_sheet(src, run):
    """({file name: text}, {source key: file name}) for docs/reference-review/: README.md lists the groups, and each
    group has its own file (split into parts so GitHub can show each one)."""
    keys = order(src)
    when = quarter_name(dt.date.fromisoformat(run))
    files, at, index = {}, {}, []
    for i, (g, h, todo) in enumerate(GROUPS, 1):
        ks = [k for k in keys if src[k]["status"] == g]
        if not ks:
            continue
        parts, cur = [], []
        for k in ks:
            block = source_block(k, src[k])
            if cur and len("\n".join(cur + block)) > PART_MAX:
                parts.append(cur); cur = []
            cur += [""] + block
            at[k] = len(parts)
        parts.append(cur)
        names = [f"{i}-{g}.md" if len(parts) == 1 else f"{i}-{g}-part-{n}.md" for n in range(1, len(parts) + 1)]
        for k in ks:
            at[k] = names[at[k]]
        done = 0
        for n, (name, part) in enumerate(zip(names, parts), 1):
            count = sum(1 for x in ks if at[x] == name)
            head = [f"# {h}" + (f", part {n} of {len(parts)}" if len(parts) > 1 else ""), "",
                    f"Reference review, {when}. {todo} [Back to the list of groups](README.md).", ""]
            files[name] = "\n".join(head + part) + "\n"
            index.append(f"| [{h}]({name})" + (f", part {n} (sources {done + 1} to {done + count})" if len(parts) > 1 else "") + f" | {count} | {todo} |")
            done += count
    files["README.md"] = "\n".join([
        f"# Reference review sheet, {when}", "",
        f"Made by the quarterly reference review robot on {nice(run)}: {len(keys)} sources cited on gamsa.au. It goes with "
        "the GitHub issue labelled `refreview`. Check each source in the issue's list, then tick it there. Steps are in "
        "the handover guide, job 21. Do not edit these files: the robot rewrites them each quarter.", "",
        "For each source the sheet gives its link, why it is listed (and any new text on it since a person last checked "
        "it), and every sentence on gamsa.au that cites it, with the page and reference number.", "",
        "| Group | Sources | What to do |", "| --- | --- | --- |"] + index) + "\n"
    return files, at


def where(cites, most=8):
    """"/doses ref 3, /med/x ref 12" as links, shortened when a source is cited on many pages."""
    seen = []
    for c in cites:
        t = f"[{c['route']}]({site_url(c['route'])}) ref {c['n']}"
        if t not in seen:
            seen.append(t)
    return ", ".join(seen[:most]) + (f" and {len(seen) - most} more pages" if len(seen) > most else "")


def item_line(repo, k, s, at):
    pages = len({c["route"] for c in s["cites"]})
    t = s["title"] if len(s["title"]) <= 80 else s["title"][:79] + "…"
    return f"- [ ] [{k}]({sheet_link(repo, k, at)}) {t} · {pages} page{'s' if pages != 1 else ''}"


def write_issue(src, run, repo, at):
    """(title, body, [more comment bodies]). The body ends with a marker so the next run can find this issue."""
    keys = order(src)
    todo = [k for k in keys if src[k]["status"] not in QUIET]
    head = [f"The quarterly reference review for {quarter_name(dt.date.fromisoformat(run))}: {len(todo)} of {len(keys)} sources "
            "cited on gamsa.au need a person to check that they still say what the page says they do.", "",
            f"**How:** open the [review sheet]({sheet_link(repo)}). Each source has its link, "
            "what changed and every sentence on gamsa.au that cites it. Check them, fix any page that no longer matches "
            "(handover guide, job 13), then tick the source here. Close this issue when you are done. Anything not ticked "
            "comes round again next quarter. Steps: handover guide, job 21.", "",
            "Ticks are saved at the next quarterly run, so the next review only lists what changed since you checked."]
    n, read = leaflets(src)
    if n:
        head += ["", f"**Medicine leaflets:** the robot could read {read} of the {n} product and consumer information leaflets. "
                 + ("A new revision of one it can read shows under \"Changed\"." if read * 2 >= n else
                    "That is fewer than half, so a revised leaflet could be missed: please open the ones listed as \"could not read\".")]
    parts, cur = [], "\n".join(head)
    for g, h, todo_text in [x for x in GROUPS if x[0] not in QUIET]:
        ks = [k for k in todo if src[k]["status"] == g]
        if not ks:
            continue
        block = f"\n\n### {h} ({len(ks)})\n" + todo_text + "\n\n"
        for line in [item_line(repo, k, src[k], at) for k in ks]:
            if len(cur) + len(block) + len(line) > ISSUE_MAX:
                parts.append(cur + block.rstrip()); cur, block = "(continued)", f"\n\n### {h}, continued\n\n"
            block += line + "\n"
        cur += block.rstrip()
    for g, h, _ in [x for x in GROUPS if x[0] in QUIET]:
        ks = [k for k in keys if src[k]["status"] == g]
        if not ks:
            continue
        tail = (f"\n\n<details><summary>{h}: nothing to do ({len(ks)})</summary>\n\n"
                + "\n".join(f"- [{k}]({sheet_link(repo, k, at)}) {src[k]['title'][:80]}" for k in ks) + "\n\n</details>")
        if len(cur) + len(tail) > ISSUE_MAX:
            parts.append(cur); cur = "(continued)"
        cur += tail
    parts.append(cur)
    marker = f"\n\n<!-- refreview run={run} -->"
    # "Needs a look: " keeps the email in the inbox (the Gmail filter files other GitHub mail as read; Dec 2026)
    title = f"Needs a look: Reference review, {quarter_name(dt.date.fromisoformat(run))}: {len(todo)} source{'s' if len(todo) != 1 else ''} to check"
    if not todo:
        title = f"Reference review, {quarter_name(dt.date.fromisoformat(run))}: nothing changed"
    return title, parts[0] + marker, parts[1:]


# ---------- 5. GitHub ----------

def gh(method, path, **kw):
    r = requests.request(method, "https://api.github.com" + path, timeout=60, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}, **kw)
    r.raise_for_status()
    return r.json() if r.text else {}


def find_issue(repo, run):
    """The review issue made by the run on `run` (open or closed), found by its marker."""
    for page in range(1, 4):
        for i in gh("GET", f"/repos/{repo}/issues", params={"labels": LABEL, "state": "all", "per_page": 100, "page": page}):
            if f"<!-- refreview run={run} -->" in (i.get("body") or ""):
                return i
    return None


TICK = re.compile(r"^\s*[-*] \[[xX]\] .*?\b(src-[0-9a-f]{6,8})\b", re.M)


def ticked(repo, issue):
    text = [issue.get("body") or ""]
    for c in gh("GET", f"/repos/{repo}/issues/{issue['number']}/comments", params={"per_page": 100}):
        if (c.get("user") or {}).get("type") == "Bot":
            text.append(c.get("body") or "")
    return set(TICK.findall("\n".join(text)))


def record(state, keys):
    """Saves the ticked sources as checked by a person, with the fingerprint that was shown to them."""
    pend = state.get("pending") or {}
    n = 0
    for k in keys:
        p = (pend.get("items") or {}).get(k)
        if p is not None:
            state.setdefault("reviewed", {})[k] = {"date": pend["run"], "h": p.get("h"), "p": p.get("p", ""), "claims": p["claims"]}
            n += 1
    return n


# ---------- main ----------

def load_state(path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return {"reviewed": {}}


def write_files(folder, files):
    """Replaces the sheet's files (last quarter's parts are removed)."""
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("*.md"):
        f.unlink()
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--collect-only", action="store_true")
    ap.add_argument("--post", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    repo = os.environ.get("GITHUB_REPOSITORY", "gamsa-au/gamsa")
    OUT.mkdir(parents=True, exist_ok=True)
    state = load_state(STATE)
    run = TODAY.isoformat()

    if a.post:
        return post(repo, state)

    last, remake = (state.get("pending") or {}).get("run", ""), False
    if not (a.dry_run or a.collect_only or a.force) and last and quarter(dt.date.fromisoformat(last)) == quarter(TODAY):
        made = find_issue(repo, last)
        if made:
            print(f"This quarter's review is #{made['number']} (made {nice(last)}).\nREFREVIEW_SKIP")
            return 0
        print(f"The review of {nice(last)} has no issue (its run stopped early): making it again.")
        remake = True

    src = collect()
    if not src:
        print("No references found: run build.py first.", file=sys.stderr)
        return 1
    print(f"{len(src)} sources cited {sum(len(s['cites']) for s in src.values())} times on {len({c['route'] for s in src.values() for c in s['cites']})} pages")
    if a.collect_only:
        for s in src.values():
            s.update(status="new", why="(collect only: not read)", new_paras=[], gone_count=0, how="", copy="")
        files, at = write_sheet(src, run)
        write_files(OUT / "reference-review", files)
        title, body, more = write_issue(src, run, repo, at)
        (OUT / "issue.md").write_text(f"# {title}\n\n{body}" + "".join(f"\n\n---\n\n{m}" for m in more))
        print(f"Sheet {sum(map(len, files.values())) // 1024} KB in {len(files)} files (largest {max(map(len, files.values())) // 1024} KB), "
              f"issue {len(body)} characters + {len(more)} more comments")
        return 0

    after = (state.get("pending") or {}).get("after") if remake else None   # last quarter's issue, to close once the new one is open
    if not a.dry_run and last and not remake:
        prev = find_issue(repo, last)
        if prev:
            n = record(state, ticked(repo, prev))
            print(f"Last review (#{prev['number']}): {n} sources ticked and saved as checked by a person.")
            after = prev["number"]

    got = read_all(src, time.time() + BUDGET)
    classify(src, got, state)
    counts = {g: sum(1 for s in src.values() if s["status"] == g) for g, _, _ in GROUPS}
    print("Sources: " + ", ".join(f"{g} {n}" for g, n in counts.items()))
    print(f"Read directly {sum(1 for s in src.values() if s['how'] == 'direct')}, through the Internet Archive {sum(1 for s in src.values() if s['how'] == 'archive')}")

    state["pending"] = {"run": run, "after": after, "items": {k: {"h": (s["fp"] or {}).get("h"), "p": (s["fp"] or {}).get("p", ""), "claims": s["claims_hash"]}
                                             for k, s in src.items()}}
    state["checkedAt"] = run
    files, at = write_sheet(src, run)
    title, body, more = write_issue(src, run, repo, at)
    (OUT / "issue.json").write_text(json.dumps({"title": title, "body": body, "more": more,
                                                "todo": sum(1 for s in src.values() if s["status"] not in QUIET)}))
    summary = "| Group | Sources |\n| --- | --- |\n" + "\n".join(f"| {h} | {counts[g]} |" for g, h, _ in GROUPS)
    byhost = {}
    for s in src.values():
        h = byhost.setdefault(urllib.parse.urlsplit(s["url"]).netloc or "(no link)", {"direct": 0, "archive": 0, "not read": 0, "why": set()})
        h[s["how"] or "not read"] += 1
        if not s["how"] and s.get("why"):
            h["why"].add(re.sub(r"\d+ characters", "few characters", s["why"])[:120])
    hosts = "| Site | Direct | Internet Archive | Not read | Why not read |\n| --- | --- | --- | --- | --- |\n" + "\n".join(
        f"| {n} | {h['direct']} | {h['archive']} | {h['not read']} | {'; '.join(sorted(h['why']))[:300]} |"
        for n, h in sorted(byhost.items(), key=lambda x: -(x[1]["direct"] + x[1]["archive"] + x[1]["not read"])))
    (OUT / "summary.md").write_text(f"### Reference review {run}\n\n{summary}\n\n#### How each site was read\n\n{hosts}\n")
    print(hosts)
    if a.dry_run:
        write_files(OUT / "reference-review", files)
        save_state(OUT / "refs-state.json", state)
        print(f"Dry run: sheet ({len(files)} files) and issue text in {OUT}; nothing saved or posted.")
        return 0
    write_files(SHEET, files)
    save_state(STATE, state)
    print("REFREVIEW_READY")
    return 0


def post(repo, state):
    """Opens this quarter's issue (after the sheet is on GitHub, so its links work) and closes the last one."""
    j = json.loads((OUT / "issue.json").read_text())
    issue = gh("POST", f"/repos/{repo}/issues", json={"title": j["title"], "body": j["body"], "labels": [LABEL]})
    for m in j["more"]:
        gh("POST", f"/repos/{repo}/issues/{issue['number']}/comments", json={"body": m})
    print(f"Opened #{issue['number']}: {j['title']}")
    if not j.get("todo", 1):   # nothing for a person: keep it as the quarter's record, closed (closing sends no email)
        gh("PATCH", f"/repos/{repo}/issues/{issue['number']}", json={"state": "closed", "state_reason": "completed"})
    old = (state.get("pending") or {}).get("after")
    if old and gh("GET", f"/repos/{repo}/issues/{old}").get("state") == "open":
        gh("POST", f"/repos/{repo}/issues/{old}/comments", json={"body":
           f"This quarter's review is #{issue['number']}. The sources ticked here are saved as checked; the rest are listed again there. Closing."})
        gh("PATCH", f"/repos/{repo}/issues/{old}", json={"state": "closed", "state_reason": "completed"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
