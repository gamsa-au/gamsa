#!/usr/bin/env python3
"""Checks on the built pages and files that need no browser (run by tools/site_check.py; run python build.py first).

Prints one line per check: "PASS name — detail", "FAIL name — detail" or "NOTE ...".
  links          every link inside the site goes to a page or file that exists, and every #anchor to something on that page;
                 no id used twice; no leftover {{...}}, [@...], "undefined" or "None"
  page basics    title, description, canonical address, one h1, share picture, structured data, the language of the page
  sitemap        every page is in it (except /search, /404) and every address in it exists; feed.xml is valid
  downloads      /downloads lists every PDF and zip in static/; a download link ends its paragraph or list item
  pdfs           every PDF opens, has the logo and few enough pages, is locked but fillable, and its QR code goes to gamsa.au
  pbs credit     every section and PDF that shows PBS figures also names www.pbs.gov.au with a date (PBS permission, 6 Nov 2026)
  wording        no US spellings, leftovers, "AusPATH ... 2026" (the standards are Version 2, 2025) or em dashes in new places
  figures        short alt text, a written description, words in HTML, <= 8 KB each, colours only from the stylesheet
  styles         every class used on a page or by a script has a rule in src/css
  weight         gzip size of each page against tools/weights.json; more than 10% bigger fails (--update-weights resets it)
  own feed       every row the feed can name has a medicine page
  review dates   NOTE when a page changed after its last review; FAIL after a year without one
  reading level  NOTE only: school grade of the words people read 
"""
import collections, datetime, gzip, html as H, json, os, pathlib, re, sys, xml.dom.minidom as MD
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT); D = ROOT / "dist"; sys.path.insert(0, str(ROOT))
SITE = "https://gamsa.au"


def out(ok, name, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""), flush=True)


def many(bad, n=8): return "; ".join(bad[:n]) + (f" (+{len(bad) - n} more)" if len(bad) > n else "")


def load():
    P = {}
    for f in sorted(D.rglob("*.html")):
        r = "/" + str(f.relative_to(D))[:-5]
        P["/" if r == "/index" else r] = f.read_text()
    return P


P = load()
WORDS = {r: re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S) for r, t in P.items()}


def main_of(r):
    m = re.search(r"<main\b.*?</main>", WORDS[r], re.S); return m[0] if m else WORDS[r]


def text(h): return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def redirects():
    o = []
    for l in (D / "_redirects").read_text().splitlines():
        p = l.split()
        if len(p) >= 2 and not l.startswith("#"): o.append((p[0], p[1]))
    return o


def links():
    ids = {r: re.findall(r'\sid="([^"]+)"', t) for r, t in P.items()}
    bad = [f"id used twice on {r}: {k}" for r, l in ids.items() for k, n in collections.Counter(l).items() if n > 1]
    miss = collections.defaultdict(list)
    for r, t in P.items():
        for h in re.findall(r'href="(/[^"]*|#[^"]*)"', t):
            h = H.unescape(h); b, _, a = h.partition("#"); b = b.split("?")[0].rstrip("/") or ("/" if h.startswith("/") else r)
            if b in P:
                if a and a not in ids[b]: miss[h].append(r)
            elif not (D / b[1:]).is_file() and b not in ("/admin", "/feed"): miss[h].append(r)
    bad += [f"{h} (on {rs[0]}{f' and {len(rs) - 1} more' if len(rs) > 1 else ''})" for h, rs in sorted(miss.items())]
    for r, t in WORDS.items():
        if (m := re.search(r".{0,30}(\{\{|\[@|\bundefined\b|>None<|href=\"#/).{0,30}", t)): bad.append(f"leftover on {r}: {m[0]}")
    real = set(P)
    for a, b in redirects():
        t = b.replace(":splat", "estradiol-patches").split("#")[0]
        if t not in real and not (D / t.strip("/")).is_file(): bad.append(f"redirect goes nowhere: {a} to {b}")
        if a.rstrip("*").rstrip("/") in real: bad.append(f"redirect hides a real page: {a}")
    out(not bad, "links", many(bad) or f"{sum(len(re.findall('href=', t)) for t in P.values())} links on {len(P)} pages, {len(redirects())} redirects")


def basics():
    bad, titles, descs = [], collections.defaultdict(list), collections.defaultdict(list)
    for r, t in P.items():
        if r in ("/404", "/explore"): continue
        ti = H.unescape((re.search(r"<title>(.*?)</title>", t) or [0, ""])[1]); de = H.unescape((re.search(r'name="description" content="([^"]*)"', t) or [0, ""])[1])
        titles[ti].append(r); descs[de].append(r)
        if not 10 <= len(ti) <= 65: bad.append(f"title is {len(ti)} long on {r}")
        if r != "/search" and not 70 <= len(de) <= 175: bad.append(f"description is {len(de)} long on {r}")
        if f'rel="canonical" href="{SITE}{r}"' not in t: bad.append(f"canonical address on {r}")
        if len(re.findall(r"<h1\b", t)) != 1: bad.append(f"{len(re.findall('<h1', t))} h1 on {r}")
        if '<html lang="en-AU"' not in t: bad.append(f"language on {r}")
        if 'class="view on"' not in t: bad.append(f'class="view on" missing on {r} (the live check and saved copies look for it)')
        for u in re.findall(rf'og:image" content="{SITE}/([^"]+)"', t):
            if not (D / u).exists(): bad.append(f"share picture {u} on {r}")
        for u in set(re.findall(r'<(?:link|script)[^>]*(?:href|src)="/([^"#?]+)"', t)):
            if not (D / u).is_file() and "/" + u not in P: bad.append(f"file missing: /{u} on {r}")
        if re.search(r'(?:src|href)="https?://(?!gamsa\.au)[^"]+"[^>]*>', " ".join(re.findall(r"<(?:script|link|img|iframe)[^>]+>", t))): bad.append(f"loads something from another site: {r}")
        for js in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
            try: json.loads(js)
            except ValueError: bad.append(f"structured data on {r}")
            if (m := re.search(r'"@type": "(Product\w*|Drug|DietarySupplement)"', js)): bad.append(f"structured data on {r} says {m[1]}: Google reads that as something for sale and asks for a price or rating")
        if r.startswith("/medicines/") and '"FAQPage"' not in t: bad.append(f"no questions-and-answers data on {r}")
        if (m := re.search(r'<a\b(?=[^>]*target="_blank")(?![^>]*rel="[^"]*noopener)[^>]*>', t)): bad.append(f"noopener on {r}: {m[0][:60]}")
        last = 0
        for n in re.findall(r"<h([1-6])\b", main_of(r)):
            if int(n) > last + 1 and last: bad.append(f"heading jumps from h{last} to h{n} on {r}"); break
            last = int(n)
    bad += [f"same title: {v}" for v in titles.values() if len(v) > 1] + [f"same description: {v}" for v in descs.values() if len(v) > 1]
    csp = re.search(r"^\s*Content-Security-Policy: (.*)$", (D / "_headers").read_text(), re.M)
    if not csp or "'sha256-" not in csp[1]: bad.append("security policy without the script's hash")
    for k in ("favicon.ico", "apple-touch-icon.png", "mask-icon.svg", "og-image.png"):
        if not (D / k).exists(): bad.append(f"{k} missing")
    if not [k for k in D.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}\.txt", k.name)]: bad.append("IndexNow key file missing")
    out(not bad, "page basics", many(bad) or f"titles, descriptions, addresses, one h1, heading order, share pictures, structured data on {len(P)} pages")


def sitemap():
    sm = re.findall(rf"<loc>{SITE}(/[^<]*)</loc>", (D / "sitemap.xml").read_text()); bad = [f"in the sitemap but missing: {u}" for u in sm if u not in P]
    for r, t in P.items():
        no = 'name="robots" content="noindex"' in t
        if no and r in sm: bad.append(f"{r} is in the sitemap but hidden from search")
        if not no and r not in sm: bad.append(f"{r} is not in the sitemap")
    ids = {m["id"] for m in json.loads((ROOT / "content/medicines.json").read_text())["medicines"]}; items = []
    try:
        items = MD.parse(str(D / "feed.xml")).getElementsByTagName("item")
        for it in items:
            c = it.getElementsByTagName("category"); s = c[0].firstChild.data if c and c[0].firstChild else ""
            if s not in ids: bad.append(f"feed item without a medicine: {s or '(none)'}")
    except Exception as e: bad.append(f"feed.xml: {e}")
    out(not bad, "sitemap and feed", many(bad) or f"{len(sm)} addresses, {len(items)} feed items")


FILE = re.compile(r'<a\b[^>]*href="(/(?:clinicians|allies|guides)/[^"]+\.(?:pdf|zip))"[^>]*>.*?</a>', re.S)


def downloads():
    files = {"/" + str(x.relative_to(ROOT / "static")) for x in (ROOT / "static").glob("*/*") if x.suffix.lower() in (".pdf", ".zip")}
    on = {m[1] for m in FILE.finditer(P["/downloads"])}; bad = [f"not on /downloads: {u}" for u in sorted(files - on)]
    if "More downloads" in P["/downloads"]: bad.append('some files only show under "More downloads": add them to content/downloads.json')
    for r, t in P.items():
        for m in FILE.finditer(t):
            if " download" not in m[0].split(">")[0] and "_blank" not in m[0]: bad.append(f"{r}: {m[1]} neither downloads nor opens in a new tab")
        for _, s in re.findall(r"<(p|li|dd)\b[^>]*>((?:(?!<(?:p|li|dd|ul|ol|div)\b).)*?)</\1>", main_of(r), re.S):
            ms = list(FILE.finditer(s))
            if ms and (x := text(s[ms[-1].end():])): bad.append(f"{r}: text after the download link: {x[:40]}")
    out(not bad, "downloads", many(bad) or f"all {len(files)} files listed; every download link ends its line")


def pdfs():
    try: import fitz
    except ImportError: return print("NOTE pdfs — not checked (pip install pymupdf)")
    try: import cv2, numpy
    except ImportError: cv2 = None
    bad, n = [], 0
    for f in sorted((ROOT / "static").rglob("*.pdf")):
        n += 1; d = fitz.open(f); limit = 10 if "sop" in f.name else 3 if f.name == "inclusive-environment.pdf" else 2
        if len(d) > limit: bad.append(f"{f.name} has {len(d)} pages")
        if not re.search(r"gamsa-(brand|logo)-5b", (d.metadata or {}).get("keywords") or ""): bad.append(f"no logo on {f.name}: run python3 tools/brand.py")
        pm = d.permissions
        if d.needs_pass or not (d.metadata or {}).get("encryption") or (pm & fitz.PDF_PERM_MODIFY) or not (pm & fitz.PDF_PERM_PRINT) or not (pm & fitz.PDF_PERM_FORM): bad.append(f"{f.name} is not locked but fillable")
        if cv2:
            data = ""
            for z in (2, 3, 4):
                for pg in d:
                    px = pg.get_pixmap(matrix=fitz.Matrix(z, z)); im = numpy.frombuffer(px.samples, numpy.uint8).reshape(px.h, px.w, px.n)
                    data = data or cv2.QRCodeDetector().detectAndDecode(im[:, :, :3].copy())[0]
                if data: break
            if not data.startswith(SITE + "/"): bad.append(f"QR code on {f.name}: {data or 'not found'}")
            else:
                r = data[len(SITE):].split("#")[0].split("?")[0].rstrip("/") or "/"
                if r not in P and not any(a.rstrip("*") == r or a == r for a, _ in redirects()) and not (D / r[1:]).is_file(): bad.append(f"QR code on {f.name} goes to a page that does not exist: {r}")
        for pg in d:
            for l in pg.get_links():
                u = l.get("uri") or ""
                if u.startswith(SITE):
                    r = u[len(SITE):].split("#")[0].split("?")[0].rstrip("/") or "/"
                    if r not in P and not any(a == r for a, _ in redirects()) and not (D / r[1:]).is_file(): bad.append(f"link in {f.name}: {r}")
    out(not bad, "pdfs", many(bad) or f"{n} PDFs open, few enough pages, logo, locked but fillable" + (", QR codes go to real pages" if cv2 else " (QR codes not checked: pip install opencv-python-headless)"))


FIG = re.compile(r"\$\s?\d[\d,]*\.\d\d\b|\bitems? \d{4,5}[A-Z]\b|\(\d{4,5}[A-Z]\)|\b\d{4,5}[A-Z] \(|criteri(?:on|a) reads?|restriction reads|instructions? add")
SRC = re.compile(r"pbs\.gov\.au.{0,400}?\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* 20\d\d", re.S)


def pbs():
    """The PBS lets GAMSA use its figures if each use names www.pbs.gov.au and the date they were taken."""
    bad, n = [], 0
    for r in P:
        m = main_of(r); refs = m.split('id="references"')[0]
        parts = re.split(r'(?=<section\b)|(?=<h2\b)', refs); credit = bool(SRC.search(text(refs)))
        for x in parts:
            t = text(x)
            if "PBS" not in t or not FIG.search(t): continue
            n += 1
            if not SRC.search(t) and not credit: bad.append(f"{r}: {t[:50]}")
    try:
        import fitz
        for f in sorted((ROOT / "static").glob("*/*.pdf")):
            t = re.sub(r"\s+", " ", "".join(pg.get_text() for pg in fitz.open(f)))
            if "PBS" in t and FIG.search(t):
                n += 1
                if not SRC.search(t): bad.append(f"{f.parent.name}/{f.name}")
    except ImportError: pass
    out(not bad, "PBS credit", many(bad) or f"{n} sections and PDFs with PBS figures name the source and date")


US = r"colors?|behavior|favorite|labeled|analyze|pediatric|hemoglobin|anemia|center|fiber|liter|gray|estradiol valerate tablets USP"


def wording():
    bad = []
    for r in P:
        t = text(re.sub(r'<ol\b[^>]*class="[^"]*ref.*?</ol>|id="references".*', "", main_of(r), flags=re.S)); t = re.sub(r"“[^”]*”", "", t)
        for m in re.finditer(rf"\b({US})\b|this session|\bour clinic\b|at this clinic|lorem ipsum|\bTODO\b|\bTBD\b", t, re.I): bad.append(f"{r}: …{t[max(0, m.start() - 25):m.end() + 15]}…")
        for m in re.finditer(r"AusPATH[^.]{0,60}\b2026\b|\b2026\b[^.]{0,20}AusPATH (?:standard|guideline)", t):
            if re.search(r"standard|Version", m[0], re.I): bad.append(f"{r}: AusPATH standards are 2025: {m[0][:60]}")
        if re.search(r"not interchangeable", t, re.I) and "progesterone" in r: bad.append(f"{r}: \"not interchangeable\" (Ted, 22 Dec 2026: leave it out)")
        for _, x in re.findall(r"<(p|li|td|dd|h[1-6]|summary)\b[^>]*>((?:(?!<(?:p|li|td|dd|ul|ol|div)\b).)*?)</\1>", main_of(r), re.S):
            for m in re.finditer(r"\b([A-Za-z][\w’'-]*) \1\b", text(re.sub(r"<sup.*?</sup>|<span class=\"(?:meta|sr|n)\".*?</span>", " ", x, flags=re.S))):
                if m[1].lower() not in ("that", "had"): bad.append(f"{r}: word twice: …{text(x)[:60]}… ({m[0]})")
    out(not bad, "wording", many(bad) or "no leftovers, US spellings or doubled words")


def figures():
    from sitegen import data as S   # draws every figure, with this month's amounts
    import figures as F
    bad = []
    for i, g in S._FIGS.items():
        a = re.search(r'<title id="[^"]+">([^<]*)</title>|aria-label="([^"]*)"', g["html"]); a = (a[1] or a[2]) if a else ""
        if not a: bad.append(f"{i}: no alt text")
        elif len(a) > F.ALT_MAX: bad.append(f"{i}: alt text is {len(a)} long")
        if not re.search(r'id="gfU-[^"]+-d"[^>]*>[^<]{20,}', g["html"]): bad.append(f"{i}: no written description")
        for v, x in (("page", g["html"]), ("Easy Read", g["er"])):
            if "<text" in x: bad.append(f"{i} {v}: words drawn in the picture")
            if len(x.encode()) > F.LIMIT: bad.append(f"{i} {v}: {len(x.encode())} bytes")
            if re.search(r'(fill|stroke|stop-color)="#|style="[^"]*(?:fill|stroke|background)', x): bad.append(f"{i} {v}: fixed colour")
    out(not bad, "figures", many(bad) or f"{len(S._FIGS)} figures")


def styles():
    """Every class a page or script uses has a rule in src/css, or is a hook on this list. (Two tools once shipped with no spacing.)"""
    hooks = re.compile(r"^(gf-|b-|hg-)|^(view|ts|file|gf|hero-t|k-on|st-grey|rr|zw-[bs])$")
    have = set(re.findall(r"\.([A-Za-z][\w-]*)", "".join(re.sub(r"/\*.*?\*/", "", f.read_text(), flags=re.S) for f in (ROOT / "src/css").glob("*.css")))); used = {}
    for r in P:
        if r == "/explore": continue  # the 3D map has its own stylesheet
        for m in re.finditer(r'class="([^"]*)"', P[r]):
            for c in m[1].split(): used.setdefault(c, r)
    for f in (ROOT / "src/js").glob("*.js"):
        for m in re.finditer(r'class="([a-z][\w -]*)"', f.read_text()):
            for c in m[1].split(): used.setdefault(c, f.name)
    bad = [f"{c} ({r})" for c, r in sorted(used.items()) if c not in have and not hooks.search(c)]
    out(not bad, "styles", many(bad) or f"all {len(used)} classes in use have a style")


def weight(update):
    f = ROOT / "tools/weights.json"; now = {r: len(gzip.compress(t.encode(), 6)) for r, t in P.items()}; base = json.loads(f.read_text()) if f.exists() and not update else {}
    grew = [f"{r}: {base[r] // 1024} to {n // 1024} KB" for r, n in now.items() if r in base and n > base[r] * 1.10 and n - base[r] > 1024]
    if update or not base: f.write_text(json.dumps(now, indent=0, sort_keys=True) + "\n")
    css = sum(len(gzip.compress(x.read_bytes(), 6)) for x in (D / "css").glob("*.css")); big = max(now, key=now.get)
    out(not grew and css < 26000, "weight", many(grew) or f"largest page {big} {now[big] // 1024} KB, styles {css // 1024} KB (compressed)" + (", new baseline saved" if update or not base else ""))


def review_dates():
    d = lambda s: datetime.datetime.strptime(s, "%d %B %Y").date(); today = datetime.date.today()
    r = json.loads((ROOT / "content/medicines.json").read_text()).get("reviewed", "")
    try: age = (today - d(r)).days
    except ValueError: return out(False, "review dates", f"content/medicines.json \"reviewed\" is {r!r}, not like 3 October 2026")
    out(age <= 365, "review dates", f"medicine pages last reviewed {r}, {age} days ago")
    if age > 90: print("NOTE review dates — the medicine pages are due their quarterly review")
    seen = json.loads((ROOT / "content/review-dates.json").read_text())["reviewed"]; ch = json.loads((ROOT / "content/changes.json").read_text()); late = []
    for p, v in seen.items():
        new = max([c["date"] for c in ch if p in c.get("pages", [])] or [""])
        if new > v["date"]: late.append(f"{p} (reviewed {v['date']}, changed {new})")
    if late: print("NOTE review dates — changed since a person last reviewed them: " + "; ".join(late))


def grade(t):
    """Flesch-Kincaid school grade. Syllables are counted by vowel groups, which is close enough to compare pages."""
    w = re.findall(r"[A-Za-z][A-Za-z’'-]*", t); n = len(re.findall(r"[.?!](?:\s|$)", t)) or 1
    syl = lambda x: max(1, len(re.findall(r"[aeiouy]+", re.sub(r"(?:[^laeiouy]es|[^dt]ed|[^l]e)$", lambda m: m[0][0], x.lower()))))
    return .39 * len(w) / n + 11.8 * sum(map(syl, w)) / max(1, len(w)) - 15.59


def reading():
    rows = []
    for r in P:
        if r in ("/404", "/explore", "/search", "/downloads", "/changes"): continue
        t = re.sub(r'<(?:table|sup|nav|figure|form|h[1-6])\b.*?</(?:table|sup|nav|figure|form|h[1-6])>', " ", main_of(r).split('id="references"')[0], flags=re.S)
        s = " ".join(x if x[-1:] in ".?!" else x + "." for x in (text(y) for y in re.findall(r"<(?:p|li|dd)\b[^>]*>(.*?)</(?:p|li|dd)>", t, re.S)) if len(x.split()) > 3)
        if len(s.split()) > 120: rows.append((grade(s), r))
    clin = ("/clinician-guide", "/starting-hormones", "/clinicians"); er = [x for x in rows if x[1].startswith("/easy")]; pt = [x for x in rows if not x[1].startswith("/easy") and x[1] not in clin]
    f = lambda l: ", ".join(f"{r} {g:.1f}" for g, r in sorted(l, reverse=True)[:8]); avg = lambda l: sum(g for g, _ in l) / max(1, len(l))
    print(f"NOTE reading level — patient pages average grade {avg(pt):.1f}, above 9: {f([x for x in pt if x[0] > 9]) or 'none'} | Easy Read average {avg(er):.1f}, above 6: {f([x for x in er if x[0] > 6]) or 'none'}")


def easy():
    import easy_sync; s = easy_sync.stale()
    out(not s, "Easy Read in step", many(s, 4) + (" (update the guide, then python3 easy_sync.py --sync ID)" if s else ""))


if __name__ == "__main__":
    links(); basics(); sitemap(); downloads(); pdfs(); pbs(); wording(); figures(); styles(); easy(); weight("--update-weights" in sys.argv); review_dates(); reading()
