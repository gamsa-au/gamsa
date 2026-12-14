"""Explore GAMSA: the walk-round 3D clinic page at /explore (Ted approved adding it, 14 Dec 2026).

build.py calls build(globals()) once every other page is written. It writes:
  dist/explore.html     from explore/page.html (the same head as every page: canonical, og tags, JSON-LD)
  dist/explore/site.js  the page list and today's facts for the rooms, built from this build's own data
The 3D scene and page script are plain files in static/explore/ (copied into dist/ by build.py).
Nothing here is hand-typed: titles, descriptions, supply, prices and figures all come from the build.
"""
import datetime, hashlib, html as H, json, re

# which room and spot each page lives at. Rooms: 0 start, 1 medicines, 2 supply, 3 costs, 4 family, 5 clinicians, 6 guides.
def place(u):
    if u in ("/", "/trans", "/where-to-start", "/pharmacy", "/low-dose", "/stopping", "/diy-hormones"): return 0, "desk"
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

def _page(D, u):
    s = (D/"index.html" if u == "/" else D/(u.strip("/") + ".html")).read_text()
    v = re.search(r'class="view on[^"]*" id="[^"]+"', s)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s[v.end():], re.S) if v else None
    d = re.search(r'<meta name="description" content="([^"]*)"', s)
    d = re.sub(r"^GAMSA \(Gender-Affirming Medicines South Australia\):\s*", "", H.unescape(d.group(1))) if d else ""
    return (_text(h1.group(1)) if h1 else u), d

def build(g):
    R, D, meds, medinfo, S2M, STL = g["R"], g["D"], g["meds"], g["medinfo"], g["_S2M"], g["_STL"]
    pages = []
    for u in g["urls"]:
        t, d = _page(D, u); r, s = place(u)
        pages.append({"u": u, "t": t, "d": d, "r": r, "s": s})
    rows = meds["medicines"]; GEN = str(meds.get("generatedAt", ""))
    # each medicine's supply word, as its own page shows it (build.py _hd_med)
    medlist = []
    for m in medinfo["medicines"]:
        mr = [r for sid in m.get("supplyIds", []) for r in rows if r.get("id") == sid]
        mr = [r for r in mr if r.get("status") != "discontinued"] or mr
        top = sorted(mr, key=lambda x: -RANK.get(x.get("status"), 0))[0] if mr else None
        medlist.append({"u": "/medicines/" + m["id"], "n": m["name"], "c": CAT.get(m.get("category"), ""),
                        "st": STL.get(top.get("status"), STL["unverified"])[1] if top else ""})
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
    tok = lambda s: g["_PBS_RX"].sub(g["_pbs_val"], s)
    plain = lambda s: re.sub(r"\s*\[\d+\]", "", tok(s).replace("**", "")).strip()
    quiz = [{"q": plain(i["q"]), "a": [[plain(o["a"]).rstrip(":"), plain(o["text"])] for o in i["opts"]]} for i in cp["items"]]
    # the site's own diagrams, for the posters in each room
    route = {}
    for r, k in g["_RKEY"].items(): route.setdefault(k, r)
    figs = []
    for k, pg in g["content"].items():
        for s in (pg.get("sections", []) if isinstance(pg, dict) else []):
            f = s.get("fig"); t = re.search(r'class="gf-t"[^>]*>(.*?)</p>', (f or {}).get("html", ""))
            if f and t and route.get(k) in g["urls"]: figs.append({"id": f["id"], "t": _text(t.group(1)), "u": route[k]})
    ch = json.loads((R/"content/changes.json").read_text())
    try: changed = (lambda d: f"{d.day} {d:%B %Y}")(datetime.date.fromisoformat(ch[0]["date"]))
    except Exception: changed = ""
    live = {"short": len({S2M.get(r["id"], r["id"]) for r in hit}), "products": len(hit), "checked": GEN, "changed": changed,
            "meds": len(medinfo["medicines"]), "medlist": medlist, "shortlist": short, "quiz": quiz,
            "qnote": plain(cp.get("caption", "")), "figs": figs}
    (D/"explore").mkdir(exist_ok=True)
    (D/"explore/site.js").write_text("/* Written by build.py (explore_page.py) from this build's pages and data. Do not edit by hand. */\n"
                                    "window.SITE=" + json.dumps({"pages": pages, "live": live}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n")
    # the page itself
    title = g["full_title"]("Explore the clinic")
    desc = g["where_desc"]("Walk round a drawn clinic to find every page: medicines, supply, costs and guides. A plain list is below.")
    path = "/explore"
    schema = {"@context": "https://schema.org", "@type": "WebPage", "name": "Explore the clinic",
              "url": g["SITE"] + path, "description": desc, "inLanguage": "en-AU", "publisher": g["ORG"]}
    v = hashlib.sha256(b"".join((R/"static/explore"/n).read_bytes() for n in ("explore.css", "explore.js", "clinic3d.js")) + (D/"explore/site.js").read_bytes()).hexdigest()[:10]
    top = g["head"](title, desc, path, g["ld"](schema)).replace("__ROUTING__", "")
    out = (R/"explore/page.html").read_text().replace("__HEAD__", top).replace("__TITLE__", H.escape(title)).replace("__V__", v)
    (D/"explore.html").write_text(out)
    return path
