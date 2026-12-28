"""Explore GAMSA: the walk-round 3D clinic page at /explore (Ted approved adding it, 14 Dec 2026).

build.py calls build(dist folder, list of addresses) once every other page is written. It writes:
  dist/explore.html     from explore/page.html (the same head as every page: canonical, og tags, JSON-LD)
  dist/explore/site.js  the page list and today's facts for the rooms, built from this build's own data
The 3D scene and page script are plain files in static/explore/ (copied into dist/ by build.py).
Nothing here is hand-typed: titles, descriptions, supply, prices and figures all come from the build.
"""
import datetime, hashlib, html as H, json, re
from sitegen import data, layout, parts
from sitegen.assets import EASY_ICONS

# which room and spot each page lives at. Rooms: 0 start, 1 medicines, 2 supply, 3 costs, 4 family, 5 clinicians, 6 guides.
def place(u):
    if u in ("/", "/trans", "/where-to-start", "/low-dose", "/stopping", "/diy-hormones", "/feedback", "/changes"): return 0, "desk"
    if u == "/pharmacy": return 1, "counter"
    if u in ("/health-checks", "/travel", "/related-care"): return 0, "wait"
    if u.startswith("/monitoring"): return 0, "tests"
    if u.startswith("/medicines"): return 1, "shelf"
    if u.startswith("/using"): return 1, "counter"
    if u.startswith("/doses") or u == "/add-on-therapies": return 1, "doses"
    if u in ("/supply", "/alerts"): return 2, "racks"
    if u in ("/pharmacy-reports", "/sightings"): return 2, "trolley"
    if u.startswith("/costs"): return 3, "till"
    if u.startswith("/easy/ally") or u in ("/easy/parents", "/easy/helping"): return 4, "sofa"
    if u in ("/allies", "/ally-guide", "/parents", "/terminology"): return 4, "sofa"
    if u in ("/clinicians", "/clinician-guide", "/starting-hormones"): return 5, "consult"
    if u.startswith("/easy"): return 6, "books"
    if u in ("/downloads", "/resources"): return 6, "table"
    return 6, "about"

CAT = {"oestrogen": "Oestrogen", "testosterone": "Testosterone", "anti-androgen": "Blocker", "progestogen": "Progestogen",
       "gnrh-analogue": "Puberty blocker", "adjunct": "Used alongside"}
RANK = {"discontinued": 4, "shortage": 3, "limited": 2, "delisting": 2, "unverified": 1, "in_supply": 0}
HIT = {"shortage", "limited", "delisting", "discontinued"}

def _text(s):
    s = re.sub(r"<[^>]+>", "", s or "").replace("&shy;", "").replace("­", "")
    return re.sub(r"\s+", " ", H.unescape(s)).strip()

def _first(t, n=200):   # the first sentence of a piece of site text, without links, references or bold marks
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t or "")
    t = re.sub(r"<[^>]+>|\s*\[\d+(?:[,\s]*\d+)*\]|\*\*", "", t).strip()
    q = re.search(r"^(.+?[.!?])(\s|$)", t)
    t = q.group(1) if q else t
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:") + "\u2026"

def _icons(names):   # Easy Read pictures (src/easy-icons.json, 120 x 120) as simple drawing steps for a canvas
    import xml.etree.ElementTree as ET, math
    src = EASY_ICONS
    def mul(a, b): return [a[0]*b[0] + a[2]*b[1], a[1]*b[0] + a[3]*b[1], a[0]*b[2] + a[2]*b[3], a[1]*b[2] + a[3]*b[3], a[0]*b[4] + a[2]*b[5] + a[4], a[1]*b[4] + a[3]*b[5] + a[5]]
    def tf(v):
        m = [1, 0, 0, 1, 0, 0]
        for fn, args in re.findall(r"(\w+)\(([^)]*)\)", v or ""):
            a = [float(x) for x in re.split(r"[\s,]+", args.strip()) if x]
            if fn == "translate": m = mul(m, [1, 0, 0, 1, a[0], a[1] if len(a) > 1 else 0])
            elif fn == "scale": m = mul(m, [a[0], 0, 0, a[1] if len(a) > 1 else a[0], 0, 0])
            elif fn == "rotate":
                c, s_ = math.cos(math.radians(a[0])), math.sin(math.radians(a[0])); cx, cy = (a[1], a[2]) if len(a) > 2 else (0, 0)
                m = mul(m, [1, 0, 0, 1, cx, cy]); m = mul(m, [c, s_, -s_, c, 0, 0]); m = mul(m, [1, 0, 0, 1, -cx, -cy])
        return m
    def tokc(v, cls):
        if cls in ("p", "k"): return cls
        if v == "none": return None
        return "c"
    out = {}
    for n in names:
        if n not in src: continue
        ops = []
        def walk(el, m, st):
            st = dict(st)
            for k in ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin"):
                if el.get(k) is not None: st[k] = el.get(k)
            m = mul(m, tf(el.get("transform")))
            tag = el.tag.split("}")[-1]; cls = el.get("class")
            f = tokc(st.get("fill"), cls); sk = tokc(st["stroke"], None) if st.get("stroke") not in (None, "none") else None
            o = {"m": [round(x, 3) for x in m], "f": f, "s": sk, "w": float(st.get("stroke-width", 0) or 0), "j": st.get("stroke-linecap", "")}
            num = lambda k: float(el.get(k, 0))
            if tag == "circle": ops.append(dict(o, t="c", a=[num("cx"), num("cy"), num("r")]))
            elif tag == "rect": ops.append(dict(o, t="r", a=[num("x"), num("y"), num("width"), num("height"), num("rx")]))
            elif tag == "path": ops.append(dict(o, t="p", d=el.get("d")))
            for ch in el: walk(ch, m, st)
        root = ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg">' + src[n] + "</svg>")
        walk(root, [1, 0, 0, 1, 0, 0], {})
        out[n] = ops
    return out

def _page(D, u):
    s = (D/"index.html" if u == "/" else D/(u.strip("/") + ".html")).read_text()
    v = re.search(r'class="view on[^"]*" id="[^"]+"', s)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s[v.end():], re.S) if v else None
    d = re.search(r'<meta name="description" content="([^"]*)"', s)
    d = re.sub(r"^GAMSA \(Gender-Affirming Medicines South Australia\):\s*", "", H.unescape(d.group(1))) if d else ""
    return (_text(h1.group(1)) if h1 else u), d

def build(D, urls):
    R, meds, medinfo, S2M, STL = data.R, data.meds, data.medinfo, parts.MED_OF, parts.STATUS
    pages = []
    for u in urls:
        t, d = _page(D, u); r, s = place(u)
        if u == "/": t = "Home page"   # its own heading is the long site name, which reads oddly in the room list and search
        pages.append({"u": u, "t": t, "d": d, "r": r, "s": s})
    rows = meds["medicines"]; GEN = str(meds.get("generatedAt", ""))
    # each medicine's supply word, as its own page shows it (build.py _hd_med)
    medlist = []
    for m in medinfo["medicines"]:
        mr = [r for sid in m.get("supplyIds", []) for r in rows if r.get("id") == sid]
        mr = [r for r in mr if r.get("status") != "discontinued"] or mr
        top = sorted(mr, key=lambda x: -RANK.get(x.get("status"), 0))[0] if mr else None
        cost = next((x for x in m.get("sections", []) if x.get("h") == "Cost and PBS"), {})
        cost = next((b for b in cost.get("body", []) if isinstance(b, str)), "")
        medlist.append({"u": "/medicines/" + m["id"], "n": m["name"], "c": CAT.get(m.get("category"), ""),
                        "st": STL.get(top.get("status"), STL["unverified"])[1] if top else "",
                        "b": m.get("brands", []), "f": _first(m.get("forms", ""), 90).rstrip("."), "p": _first(cost, 220)})
    # under a shortage notice, in the /supply page's order, one per medicine page
    hit = [r for r in rows if r.get("status") in HIT]
    short, at = [], {}
    for r in hit:
        mid = S2M.get(r["id"])
        if not mid: continue
        if mid not in at: at[mid] = len(short); short.append({"u": "/medicines/" + mid, "n": "", "_r": -1})
        x = short[at[mid]]
        if RANK.get(r["status"], 0) > x["_r"]:
            x.update(_r=RANK[r["status"]], st=STL[r["status"]][1], n=r.get("genericName") or r.get("brand") or "")
    for x in short:   # as its own page says: "Not every brand or strength" when some products are not affected
        del x["_r"]; mid = x["u"].rsplit("/", 1)[1]
        if any(r.get("status") not in HIT for r in rows if S2M.get(r.get("id")) == mid): x["some"] = 1
    # "What will I pay?": the four questions from /costs/at-the-counter, with today's PBS prices
    cp = next(s["figure"] for s in json.loads((R/"content/costs.json").read_text())["sections"] if (s.get("figure") or {}).get("id") == "counter-price")
    tok = lambda s: data._PBS_RX.sub(data._pbs_val, s)
    plain = lambda s: re.sub(r"\s*\[\d+\]", "", tok(s).replace("**", "")).strip()
    quiz = [{"q": plain(i["q"]), "a": [[plain(o["a"]).rstrip(":"), plain(o["text"])] for o in i["opts"]]} for i in cp["items"]]
    # the site's own diagrams, for the posters in each room
    route = {}
    for r, p in layout.PAGES.items(): route.setdefault(p["key"], r)
    for r, x in data.SPL.items():
        for k in x["kids"]: route[k[3]] = k[0]
    figs = []
    for k, pg in data.content.items():
        for s in (pg.get("sections", []) if isinstance(pg, dict) else []):
            f = s.get("fig"); t = re.search(r'class="gf-t"[^>]*>(.*?)</p>', (f or {}).get("html", ""))
            if f and t and route.get(k) in urls: figs.append({"id": f["id"], "t": _text(t.group(1)), "u": route[k]})
    # the guides to print (content/downloads.json, as the /downloads page lists them)
    pdfs = []
    for sec in json.loads((R/"content/downloads.json").read_text()).get("sections", []):
        for d in sec.get("downloads", []):
            if d.get("u"): pdfs.append({"t": d["t"], "u": d["u"], "h": sec.get("h", "")})
            for it in d.get("items", []):
                if it.get("u"): pdfs.append({"t": d["t"] + ": " + it["t"], "u": it["u"], "h": sec.get("h", "")})
    # Easy Read guides, each with its own picture for the book cover
    easy = []
    for eg in data.content["easyread"]["guides"]:
        ic = [b.get("icon") for x in eg.get("sections", []) for b in x.get("blocks", []) if b.get("icon")]
        ic = next((k for k in ic if k not in ("person", "question", "bold")), ic[0] if ic else "")
        if "/easy/" + eg["id"] in urls: easy.append({"u": "/easy/" + eg["id"], "t": eg["title"], "ic": ic})
    icons = _icons(sorted({e["ic"] for e in easy}))   # sorted, so the same words always give the same file
    ch = json.loads((R/"content/changes.json").read_text())
    news = [{"d": (lambda d: f"{d.day} {d:%b %Y}")(datetime.date.fromisoformat(c["date"])), "t": _first(c.get("text", ""), 110),
             "u": next((x for x in c.get("pages", []) if x in urls), "/changes")} for c in ch[:4]]
    try: changed = (lambda d: f"{d.day} {d:%B %Y}")(datetime.date.fromisoformat(ch[0]["date"]))
    except Exception: changed = ""
    live = {"short": len({S2M.get(r["id"], r["id"]) for r in hit}), "products": len(hit), "checked": GEN, "changed": changed,
            "meds": len(medinfo["medicines"]), "medlist": medlist, "shortlist": short, "quiz": quiz,
            "qnote": plain(cp.get("caption", "")), "figs": figs, "news": news, "pdfs": pdfs, "easy": easy, "icons": icons,
            "sn": {"g": tok("{{PBS:sn_general}}"), "c": tok("{{PBS:sn_conc}}")}}
    (D/"explore").mkdir(exist_ok=True)
    (D/"explore/site.js").write_text("/* Written by build.py (explore_page.py) from this build's pages and data. Do not edit by hand. */\n"
                                    "window.SITE=" + json.dumps({"pages": pages, "live": live}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n")
    # the 3D map loads a trimmed three.js (static/explore/three/three-lib.min.js, made by explore/make_three.mjs) holding only the
    # parts clinic3d.js uses: stop here if clinic3d.js now asks for a part the trimmed file does not have, or the map would not start
    lib = (R/"static/explore/three/three-lib.min.js").read_text()
    have = {x.split(" as ")[-1].strip() for x in re.findall(r"export\{([^}]*)\};?\s*$", lib)[0].split(",")}
    c3 = (R/"static/explore/clinic3d.js").read_text()
    need = set(re.findall(r"THREE\.([A-Za-z_]\w*)", c3)) | {"OrbitControls", "RoundedBoxGeometry", "RoomEnvironment", "mergeGeometries"}
    if need - have:
        raise SystemExit("FAIL: the 3D map (static/explore/clinic3d.js) uses three.js parts missing from static/explore/three/three-lib.min.js: "
                         + ", ".join(sorted(need - have)) + ". Remake it: see the note at the top of explore/make_three.mjs")
    # the page itself
    title = layout.full_title("Explore this site in 3D")
    desc = layout.where_desc("A 3D map of this website, with every page in a room: medicines, supply, costs and guides.")
    path = "/explore"
    schema = {"@context": "https://schema.org", "@type": "WebPage", "name": "Explore this site in 3D",
              "url": layout.SITE + path, "description": desc, "inLanguage": "en-AU", "publisher": layout.ORG}
    v = hashlib.sha256(b"".join((R/"static/explore"/n).read_bytes() for n in ("explore.css", "prefs.js", "explore.js", "clinic3d.js")) + (D/"explore/site.js").read_bytes()).hexdigest()[:10]
    top = layout.plain_head(title, desc, path, [schema])
    out = (R/"explore/page.html").read_text().replace("__HEAD__", top).replace("__TITLE__", H.escape(title)).replace("__V__", v)
    (D/"explore.html").write_text(out)
    return path
