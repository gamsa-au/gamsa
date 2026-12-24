"""Loads content/ and data/, splits the long guides into pages, fills in PBS amounts and dates, and draws the figures.
Everything here is data only: no page layout (see pages.py) and no styling (see src/css).
"""
import datetime, json, re, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
KEEP = ("id","genericName","brand","brands","form","strengthLabel","category","status","statusLabel","expectedReturn","sourceUrl")
meds = json.loads((R/"data/medicines.json").read_text())
# Supply and shortage lists (Ted, 6 Nov 2026): newest first (latest date in "since"), then A-Z; rows with no date go last, A-Z.
def _since(m):
    import datetime
    ds = []
    for d, mo, y in re.findall(r"(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})", str(m.get("since", ""))):
        ds.append(datetime.datetime.strptime(f"{d} {mo} {y}", "%d %b %Y").toordinal())
    return max(ds) if ds else 0
def _nat(t): return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", str(t or ""))]
meds["medicines"].sort(key=lambda m: (-_since(m), (m.get("genericName") or m.get("brand") or "").lower(), (m.get("brand") or "").lower(), _nat(m.get("strengthLabel"))))
payload = {"generatedAt": meds["generatedAt"],
           "medicines": [{k:m[k] for k in KEEP if k in m} for m in meds["medicines"]]}
# every guide page: content/<file>.json -> content["<file>"]
PAGES = ("dosing","administration","costs","easyread","pharmacy","clinicians","allies","resources","privacy","accessibility","disclaimer","addons",
         "monitoring","related","downloads","parents","startinghormones","terminology","wheretostart","diyhormones","healthchecks","travel","lowdose","stopping")
content = {k: json.loads((R/f"content/{k}.json").read_text()) for k in PAGES}
for _x in sorted((R/"content").glob("page-*.json")):   # newer pages carry their own address: {"route": "/sport", ...}
    _d = json.loads(_x.read_text()); content[_x.stem] = _d
from . import shared
content = {k: shared.fill(v) for k, v in content.items()}   # {{S:name}} = wording kept once in content/shared.json
# v19.9 (22 Nov 2026): /using is a short hub with choice cards; each form of medicine has its own page (/using/<slug>).
# The sections are moved out of content/administration.json in memory (the file is unchanged, so Easy Read sources still match); references are renumbered per page.
USPLIT = [("patches", "Estradiol patches", [1], "Estradot, Estraderm MX and other estradiol patches: putting on and changing a patch.", "Using estradiol patches",
           "How to use an estradiol patch in Australia: choosing your change days, where to stick it, rotating sites, showering and disposal."),
          ("gel", "Hormone gel and cream", [2], "Estrogel, Sandrena, Testogel, Testavan and AndroForte cream: applying gel or cream, and keeping it off other people.", "Using hormone gel and cream",
           "How to apply hormone gel or cream in Australia: when to use it, letting it dry, and keeping it off partners, children and pets."),
          ("clinic-injection", "Long-acting testosterone injection (at the clinic)", [3, 4], "Testosterone undecanoate (Reandron): finding the right spot, and what happens at the appointment.", "Long-acting testosterone injection",
           "What to expect with a long-acting testosterone injection in Australia: the hip injection site, the appointment, the wait afterwards and your next doses."),
          ("injecting-at-home", "Injecting testosterone at home", [5, 13, 6, 14], "Testosterone you inject yourself: learning to inject, needle sizes and supplies, doing the injection, and what to watch for.", "Injecting testosterone at home",
           "How to inject testosterone at home in Australia: needle and syringe sizes, what you need, step by step, choosing and rotating sites, and what to watch for."),
          ("tablets-and-implants", "Tablets, capsules and implants", [7, 15, 8], "Estradiol, progesterone and spironolactone tablets and capsules, and estradiol or testosterone implants.", "Tablets, capsules and implants",
           "How to take hormone tablets and capsules, and what to expect when an implant is put in, for gender-affirming care in Australia.")]
_KORD = {"h": 0, "body": 1, "downloads": 2, "listh": 3, "list": 4, "after": 5, "table": 6, "read": 7, "clin": 8, "figure": 9, "note": 10}
_CIT = re.compile(r"\[(\d+(?:\s*,[^\]\[<>]*)*)\]")
def _renum(secs, refs, route="/using"):
    order = []
    def walk(x):
        if isinstance(x, str):
            for g in _CIT.findall(x):   # [4] and lists such as [13, 14] or [4, p33] (as cite() in template.html reads them)
                for n in (y.strip() for y in g.split(",")):
                    if n.isdigit() and int(n) not in order: order.append(int(n))
        elif isinstance(x, dict):
            for k in (x if x.get("flow") else sorted(x, key=lambda k: _KORD.get(k, 50))): walk(x[k])   # "flow": shown in file order
        elif isinstance(x, list):
            for y in x: walk(y)
    walk(secs)
    byn = {r["n"]: r for r in refs}
    missing = [n for n in order if n not in byn]
    if missing: raise SystemExit(f"FAIL: {route} split cites missing references {missing}")
    m = {o: i + 1 for i, o in enumerate(order)}
    def sub(x):
        if isinstance(x, str): return _CIT.sub(lambda g: "[" + ",".join((y[:len(y) - len(y.lstrip())] + str(m[int(y.strip())]) + y[len(y.rstrip()):]) if y.strip().isdigit() else y for y in g.group(1).split(",")) + "]", x)
        if isinstance(x, dict): return {k: sub(v) for k, v in x.items()}
        if isinstance(x, list): return [sub(v) for v in x]
        return x
    return sub(secs), [dict(byn[o], n=m[o]) for o in order]
# v20.1 (Ted, 26 Nov 2026): the same "starting page with cards, one page per topic" layout for /doses, /costs and /monitoring.
# _split() does every split from one table; SPL (passed to the page script as CONTENT.splits) feeds the routes, titles,
# old-address forwarding, menu highlight, breadcrumbs, Previous/Next and search, so template.html has no per-page lists.
SPL = {}
def _split(route, key, name, kids, keep, tiles_h, tiles_id, tiles_at, more_h, lede, label, title=None):
    """kids: (slug, card title, [section indices], card line, page title, meta description); keep: the sections that stay
    on the starting page (they keep their old ids); the cards go in at position tiles_at among them."""
    C = content[key]; S = C["sections"]; v = route[1:]
    fwd, kl = {}, []
    for slug, t, ix, d, pt, md in kids:
        ss, rr = _renum([S[i] for i in ix], C["references"], route)
        ck = v + "_" + slug.replace("-", "_")
        content[ck] = {"kicker": name, "title": pt, "intro": " ".join(x for x in (d, lede) if x), "sections": ss, "references": rr, "parent": route}
        for n, i in enumerate(ix): fwd[f"sec-{v}-{i}"] = [f"{route}/{slug}", f"sec-{v}-{slug}-{n}"]
        kl.append([f"{route}/{slug}", pt, f"v-{v}-{slug}", ck, md])
    hub = [dict(S[i], idx=i) for i in keep]
    hub.insert(tiles_at, {"h": tiles_h, "nav": tiles_h, "idx": tiles_id, "tiles": [{"t": t, "h": f"#{route}/{slug}", "d": d} for slug, t, ix, d, pt, md in kids]})
    hs, hr = _renum(hub, C["references"], route)
    content[key] = dict(C, title=title or C["title"], sections=hs, references=hr)
    SPL[route] = {"key": key, "label": label, "kids": [k[:4] for k in kl], "fwd": fwd, "_md": [k[4] for k in kl]}
_split("/using", "administration", "How to use your medicine", USPLIT, [0, 9, 16, 10, 11, 12], "Choose your medicine", "forms", 1,
       "More on using your medicine", "Your prescriber’s and pharmacist’s instructions, and your product leaflet, always come first.",
       "How-to-use guide", title="How to use your medicine")   # one page name everywhere (Ted, 22 Nov 2026)
medinfo = shared.load()   # content/medicines.json with the shared wording and references from content/shared.json filled in
# v19.5 R5b (7 Nov 2026): search titles, descriptions and extra FAQ questions per medicine page live in content/seo.json
# (so medicines.json and the Easy Read sources stay as they are). seoTitle is copied in so the app keeps the same title.
SEO = json.loads((R/"content/seo.json").read_text()).get("medicines", {}) if (R/"content/seo.json").exists() else {}
for _m in medinfo["medicines"]:
    if SEO.get(_m["id"], {}).get("title"): _m["seoTitle"] = SEO[_m["id"]]["title"]
# B-36 (v19.5, 7 Nov 2026): each Easy Read guide lists the content it summarises ("sources") and a fingerprint from the day it
# was last checked ("synced"); see easy_sync.py. A changed source is a WARN here and a FAIL in tools/site_check.py and quick_check.py.
import easy_sync
for _m in easy_sync.stale(content["easyread"]["guides"]): print("WARN Easy Read out of step: " + _m + " (update the guide, then python3 easy_sync.py --sync ID)")
for _g in content["easyread"]["guides"]: _g.pop("sources", None); _g["checked"] = (_g.pop("synced", None) or {}).get("date", "")

# B-14 (24 Oct 2026): ONE list of dated changes, content/changes.json: [{"date","version","pages":[...],"text"}].
# It feeds the "Updated <date>: ..." note at the top of each page and the What's changed page (/changes).
# Entries other helpers drop in ../claude/changes-entries-*.json (same shape) are merged in and written back to
# content/changes.json, so the file shipped in the release holds everything. Same date + same words = one entry.
def _changes():
    f = R/"content/changes.json"
    cur = json.loads(f.read_text()) if f.exists() else []
    norm = lambda e: (e.get("date", ""), re.sub(r"\s+", " ", e.get("text", "")).strip().lower())
    out, seen = [], {}
    extra = sorted((R.parent/"claude").glob("changes-entries-*.json")) if (R.parent/"claude").is_dir() else []
    for src in [cur] + [json.loads(x.read_text()) for x in extra]:
        for e in (src if isinstance(src, list) else []):
            if not (isinstance(e, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(e.get("date", ""))) and e.get("text")): continue
            k = norm(e)
            if k in seen:
                for p in e.get("pages", []):
                    if p not in seen[k]["pages"]: seen[k]["pages"].append(p)
                continue
            e = {"date": e["date"], "version": e.get("version", ""), "pages": list(e.get("pages", [])), "text": e["text"].strip()}
            seen[k] = e; out.append(e)
    out.sort(key=lambda e: e["date"], reverse=True)   # stable: same-day entries keep their order
    if out != cur:
        f.write_text("[\n" + ",\n".join(" " + json.dumps(e, ensure_ascii=False) for e in out) + "\n]\n")
    return out
content["changes"] = _changes()
# B-09 (24 Oct 2026): the About page, content/about.json {"title","intro":[...],"updated","sections":[{"h","paras","bullets"}]}.
# Optional: with no file (or a file that does not parse yet) the build skips /about and /about keeps redirecting to /disclaimer.
try: content["about"] = json.loads((R/"content/about.json").read_text())
except (FileNotFoundError, ValueError): pass
# B-20 (24 Oct 2026): "Sources and copyright" on the Disclaimer page, added here unless the page already has that section.
# Licence (Ted, 19 Dec 2026): GAMSA's own words, pictures and printables are CC BY-NC-SA 4.0. The footer line
# "© 2026 GAMSA. Text and printables CC BY-NC-SA 4.0" links to this section ({{COPYRIGHT_SEC}}). The PDFs still print
# "All rights reserved" until each is next redone; the first paragraph below says the licence covers them too.
_disc = content["disclaimer"]["sections"]
if not any(s.get("h") == "Sources and copyright" for s in _disc):
    _disc.append({"h": "Sources and copyright", "body": [
        "The words, pictures and printables on this site are © 2026 GAMSA, unless a page says otherwise. They are shared under the [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 licence (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/). This means you may copy, share and adapt them for non-commercial use, as long as you credit GAMSA (gamsa.au), say what you changed, and share your version under the same licence. This also covers printables that still say \"All rights reserved\".",
        "Clinics, pharmacies and community services may also print, hand out and adapt GAMSA's printables for the people they care for, even if they charge for that care, as long as they do not sell the printables themselves.",
        "The licence covers only GAMSA's own material. It does not cover the medicine companies' documents, TGA or PBS information, anything quoted from other organisations, the Aboriginal and Torres Strait Islander flags or the fonts. These belong to their owners, as set out below.",
        "The Product Information (PI) and Consumer Medicine Information (CMI) for each medicine belong to the company that supplies that medicine in Australia (the sponsor). This site does not copy them: it puts what they say into plain words, and each medicine page links to the full documents.",
        "Supply status comes from the Therapeutic Goods Administration (TGA). Prices and PBS listings come from the Pharmaceutical Benefits Scheme (PBS) Schedule, www.pbs.gov.au; that material is © Commonwealth of Australia, reproduced with permission of the Department of Health, Disability and Ageing, and is not GAMSA's own: it is shown unaltered, marked \"PBS information\", with the date it was extracted. The PBS Schedule in force on the day governs. Each page names its sources, with the date they were checked, and links to them.",
        "To ask about using something from this site, [send feedback](#/feedback)."]})
COPYRIGHT_SEC = "sec-disclaimer-" + str(next(i for i, s in enumerate(_disc) if s.get("h") == "Sources and copyright"))
# /clinicians (and /allies) downloads: file type and size from the files themselves, e.g. "PDF, 182 KB" (24 Oct 2026)
def _files():
    out = {}
    for f in sorted((R/"static").glob("*/*")):
        if f.parent.name in ("clinicians", "allies", "guides") and f.suffix.lower() in (".pdf", ".zip"):
            n = f.stat().st_size
            size = f"{n/1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n/1e3))} KB"
            out[f"/{f.parent.name}/{f.name}"] = {"type": f.suffix[1:].upper(), "size": size}
            if f.suffix.lower() == ".pdf":   # real page count from the file itself (7 Nov 2026), never typed
                try:
                    import fitz
                    out[f"/{f.parent.name}/{f.name}"]["pages"] = len(fitz.open(f))
                except Exception: pass
    return out
FILES = _files()
# Dec 2026: outside links the link check found broken (data/links-state.json: found monthly by scraper/links.py,
# re-checked daily). The pages put a small "This link isn't working right now" note after each one; a link that
# works again (or is changed) drops off the list, so its note goes at the next rebuild.
def _downlinks():
    import datetime
    try:
        broken = json.loads((R/"data"/"links-state.json").read_text()).get("broken", {})
    except Exception:
        return {}
    out = {}
    for u, info in broken.items():
        try:
            d = datetime.date.fromisoformat(str(info.get("checked")))
            out[u.replace("&amp;", "&")] = f"{d.day} {d:%b %Y}"
        except Exception:
            continue
    return out
DOWNLINKS = _downlinks()
# R4 (Ted, 7 Nov 2026): /downloads lists every file GAMSA made. Groups come from content/downloads.json; any PDF or zip in
# static/ that no group names is added at the end ("More downloads", title from the PDF itself), so a new file shows up by itself.
def _dl_listed(secs):
    for s in secs:
        for x in s.get("downloads", []):
            if x.get("u"): yield x["u"]
            for y in x.get("items", []): yield y["u"]
def _dl_auto():
    have, extra = set(_dl_listed(content["downloads"]["sections"])), []
    for u in sorted(FILES):
        if u in have: continue
        t = u.rsplit("/", 1)[1].rsplit(".", 1)[0].replace("-", " ").capitalize()
        try:
            import fitz
            t = (fitz.open(R/("static" + u)).metadata.get("title") or t).split(" — ")[0]
        except Exception: pass
        extra.append({"t": t, "u": u})
    if extra: content["downloads"]["sections"].append({"h": "More downloads", "downloads": extra})
_dl_auto()
CFG = json.loads((R/"site-config.json").read_text()) if (R/"site-config.json").exists() else {}
# Dec 2026: a notice strip on every page, set in site-config.json "notice" (empty = no strip). Plain text only.
import html as _html
def _why_attr():
    """data/status.json (written by every refresh run) says why the last supply refresh failed: "tga-down" lets the
    strip name the TGA database as the cause. Anything else gives the plain wording."""
    try:
        st = json.loads((R/"data"/"status.json").read_text())
    except Exception:
        return ""
    return ' data-why="tga"' if "supply" in (st.get("failedSteps") or []) and st.get("supplyWhy") == "tga-down" else ""
# A typed notice always wins. With no typed notice, an empty strip waits for the page script: it shows by itself
# when the TGA supply data is more than 2 days old (the daily refresh has stopped, for example because the TGA
# site is down) and stays hidden once a refresh succeeds. "autoNotice": false in site-config.json turns that off.
SITE_NOTICE = (('<div class="site-notice" role="status"><strong>Notice:</strong> ' + _html.escape(CFG["notice"].strip()) + '</div>')
               if str(CFG.get("notice") or "").strip() else
               ('<div class="site-notice" id="autoNotice" role="status"' + _why_attr() + ' hidden></div>' if CFG.get("autoNotice", True) is not False else ""))
# Dec 2026: saved copies for returning visitors when gamsa.au can't be reached (static/sw.js). "savedCopy": false in
# site-config.json switches them off: sw.js is then replaced by one that deletes the saved copies and removes itself.
SAVED_COPY = CFG.get("savedCopy", True) is not False
SW_OFF = """/* site-config.json "savedCopy" is false: delete the saved copies and remove this worker. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(caches.keys()
  .then((ks) => Promise.all(ks.filter((k) => k.startsWith("gamsa-")).map((k) => caches.delete(k))))
  .then(() => self.registration.unregister())));
"""
_prem = json.loads((R/"data/premiums.json").read_text())
_dates = {"{{PBS_CHECKED}}": content["costs"].get("pbsFigures", {}).get("checkedAt", "recently"),
          "{{PREMIUMS_CHECKED}}": _prem.get("checkedAt", "recently"),
          "{{SUPPLY_CHECKED}}": meds["generatedAt"],
          "{{REVIEWED}}": medinfo.get("reviewed", "October 2026")}
_AUTO_REFS = [  # sources the scrapers fetch: their "Accessed" date is stamped with that check's date
    (re.compile(r"pbs\.gov\.au/(medicine/item/|browse/brand-premium)"), _dates["{{PREMIUMS_CHECKED}}"]),
    (re.compile(r"pbs\.gov\.au/healthpro/explanatory-notes/front/fee"), _dates["{{PBS_CHECKED}}"]),
    (re.compile(r"apps\.tga\.gov\.au/(shortages|prod/msi)|tga\.gov\.au/safety/shortages-and-supply-disruptions/medicine-shortages$"), _dates["{{SUPPLY_CHECKED}}"]),
]
_MONTHS = {"Jan":"January","Feb":"February","Mar":"March","Apr":"April","Jun":"June","Jul":"July","Aug":"August","Sep":"September","Oct":"October","Nov":"November","Dec":"December"}
def _longdate(d):
    p = d.split(); return " ".join(_MONTHS.get(x, x) for x in p)
def _stamp_refs(obj):
    if isinstance(obj, dict):
        url, text = obj.get("url", ""), obj.get("text", "")
        if url and isinstance(text, str) and "Accessed" in text:
            for rx, d in _AUTO_REFS:
                if rx.search(url):
                    obj["text"] = re.sub(r"Accessed [^.]*\.?$", "Accessed " + _longdate(d) + ".", text.strip()); break
        for v in obj.values(): _stamp_refs(v)
    elif isinstance(obj, list):
        for v in obj: _stamp_refs(v)
    return obj
# D-03 (v19.4, 6 Nov 2026): PBS amounts in content/*.json are written as {{PBS:field}} and filled from
# content/costs.json "pbsFigures", which the monthly scraper/costs.py updates, so a new PBS year needs no text edits.
# Fields: general_copay, conc_copay, sn_general, sn_conc (numbers without "$", e.g. "25.00"; write "$" before the
# placeholder), year (the calendar year the amounts are for: write "In {{PBS:year}}", never a typed year), scripts_general
# and scripts_conc (scripts to reach the Safety Net), checkedAt ("9 Oct 2026") and checkedAtLong ("9 October 2026"). An unknown field stops the build, and the
# build fails if any {{NAME}} placeholder is left anywhere in dist/ (check at the end of this file).
_PBS = content["costs"].get("pbsFigures", {})
_PBS_RX = re.compile(r"\{\{PBS:([A-Za-z_]+)\}\}")
def _pbs_val(m):
    k = m.group(1)
    if k == "checkedAtLong" and _PBS.get("checkedAt"): return _longdate(_PBS["checkedAt"])
    # Dec 2026 (full review M1): how many scripts reach the Safety Net, worked out from the amounts
    if k in ("scripts_general", "scripts_conc"):
        net, copay = ("sn_general", "general_copay") if k == "scripts_general" else ("sn_conc", "conc_copay")
        return str(round(float(_PBS[net].replace(",", "")) / float(_PBS[copay])))
    if isinstance(_PBS.get(k), str) and _PBS[k]: return _PBS[k]
    raise SystemExit(f"FAIL: {{{{PBS:{k}}}}} has no value in content/costs.json pbsFigures (fields: {', '.join(sorted(_PBS))}, checkedAtLong)")
def _tok(obj):
    s = json.dumps(obj, ensure_ascii=False)
    for k, v in _dates.items(): s = s.replace(k, v)
    s = _PBS_RX.sub(_pbs_val, s)
    return _stamp_refs(json.loads(s))
content = _tok(content); medinfo = _tok(medinfo)
# B-34 (v19.5, 7 Nov 2026): blood-test tables on /monitoring and the "Blood tests" box on medicine pages come from
# content/monitoring-levels.json (see levels.py); reference numbers are worked out here, never typed.
import levels
levels.apply(content["monitoring"], medinfo, json.loads((R/"content/monitoring-levels.json").read_text()))
import figures   # figure definitions in content/*.json -> HTML + inline SVG (page view + Easy Read view); see figures.py
def _premium_example(costs, prem):
    """B-11 (24 Oct 2026): figure F10 "What a brand premium adds" is drawn from the monthly PBS brand-premium data
    (data/premiums.json) and the PBS co-payment (content/costs.json pbsFigures), not fixed text. Example: one script
    (one pack) of spironolactone 25 mg if it carries a premium, else the first single-pack premium on the list; the
    no-premium bar is a benchmark brand without its own premium on that strength (as template.html premiumList() does).
    With no usable row the figure keeps its written example."""
    sec = next((x for x in costs.get("sections", []) if (x.get("figure") or {}).get("id") == "brand-premium"), None)
    rows = (prem or {}).get("rows", [])
    strength = lambda pr: re.sub(r",\s*\d+\s*$", "", pr or "")
    own = {}
    for r in rows: own.setdefault(strength(r.get("product")), set()).add(r.get("brand"))
    ok = [r for r in rows if r.get("packs") == "1" and r.get("premium")
          and [b for b in r.get("benchmark", []) if b not in own.get(strength(r.get("product")), ())]]
    if not sec or not ok:
        print("NOTE: brand-premium figure keeps its written example (no usable row in data/premiums.json)"); return
    r = next((x for x in ok if x["product"].startswith("spironolactone 25 mg")), ok[0])
    bench = [b for b in r["benchmark"] if b not in own[strength(r["product"])]][0]
    cp, pr = costs["pbsFigures"]["conc_copay"], "%.2f" % float(r["premium"])
    to = max(15, 5 * -(-(float(cp) + float(pr)) // 5))
    f = sec["figure"]
    f["sub"] = f"Example only: one script of {strength(r['product'])}, with a concession card (PBS list checked {prem.get('checkedAt', 'monthly')})"
    f["axis"]["to"] = int(to)
    f["long"] = (f"Two bars on one dollar scale from $0 to ${int(to)}. {bench}, a brand with no premium, costs the ${cp} co-payment. "
                 f"{r['brand']} costs the same co-payment plus a ${pr} brand premium, {{t2}} in all; the premium part is hatched.")
    f["rows"] = [
        {"label": bench + ":", "segs": [{"k": "bar", "v": "$" + cp}], "text": f"**${cp}**, the co-payment. No premium: it is a benchmark brand."},
        {"label": r["brand"] + ":", "segs": [{"k": "bar", "v": "$" + cp}, {"k": "acc", "v": "$" + pr}],
         "text": f"${cp} co-payment + **${pr}** brand premium = **{{total}}**."}]
_premium_example(content["costs"], _prem)
# v20.1 splits: after levels.apply (monitoring tables and references) and the brand-premium example (costs), before figures render
_split("/doses", "dosing", "Doses and formulations", [
    ("oestrogen", "Oestrogen (estradiol)", [1], "Estradiol tablets, patches and gel: the forms, and the dose ranges prescribers work within.", "Oestrogen (estradiol) doses",
     "Estradiol doses for gender-affirming hormone therapy in Australia: tablets, patches and gel, and the dose ranges prescribers work within."),
    ("androgen-blockers", "Androgen blockers", [2], "Spironolactone and cyproterone acetate: what they do and how they are dosed.", "Androgen blocker doses",
     "Androgen blocker doses for gender-affirming care in Australia: spironolactone and cyproterone acetate, what they do and how they are used."),
    ("progestogens", "Progestogens", [3], "Micronised progesterone and other progestogens some people take with oestrogen.", "Progestogen doses",
     "Progestogens in gender-affirming hormone therapy in Australia: micronised progesterone, when it is used and what the evidence says."),
    ("testosterone", "Testosterone", [4], "Long-acting and shorter-acting injections, gel and cream: the forms and dose ranges.", "Testosterone doses and forms",
     "Testosterone doses for gender-affirming care in Australia: the long-acting injection, shorter-acting injections, daily gel and cream."),
    ("puberty-blockers", "Puberty blockers", [5], "Medicines that pause puberty, given as an implant or injection under specialist care.", "Puberty blockers (GnRH analogues)",
     "Puberty blockers (GnRH analogues) in Australia: goserelin, leuprorelin and triptorelin, given under specialist care as an implant or injection.")],
    [0, 6, 7], "Choose a medicine", "medicines", 1, "More on doses", "The dose is yours, and only your prescriber sets it.", "Doses and formulations")
_split("/costs", "costs", "Costs and the PBS", [
    ("at-the-counter", "What you pay at the counter", [1], "PBS co-payments with and without a concession card, and private prices.", "What you pay at the counter",
     "What gender-affirming hormones cost at the pharmacy counter in South Australia: PBS co-payments for general patients and concession card holders."),
    ("paying-less", "Ways to pay less", [2, 3, 4], "The PBS Safety Net, Closing the Gap and 60-day prescriptions.", "Ways to pay less for your medicine",
     "Ways to pay less for medicines in Australia: the PBS Safety Net, Closing the Gap for Aboriginal and Torres Strait Islander people, and 60-day scripts."),
    ("pbs-medicines", "Which medicines the PBS covers", [5, 8], "Which gender-affirming medicines are subsidised, and what a private script costs.", "Which medicines the PBS covers",
     "Which gender-affirming medicines the PBS subsidises in Australia, which need a private script, and what a private script costs."),
    ("authority", "Testosterone and PBS Authority", [6, 7], "The Authority pathway for testosterone, and the wording that does not describe you.", "Testosterone and PBS Authority scripts",
     "How testosterone is subsidised on the PBS in Australia: the Authority prescription pathway, and the androgen deficiency wording it uses."),
    ("brands", "Brands, generics and premiums", [9, 10], "What is different between brands, and the brand premiums some of them carry.", "Brands, generics and brand premiums",
     "Brands and generics of gender-affirming medicines in Australia: what is actually different, and the PBS brand premiums some brands carry.")],
    [0, 11, 12], "Choose a topic", "topics", 1, "More on costs and the PBS", "", "Costs guide")
_split("/monitoring", "monitoring", "Blood tests and monitoring", [
    ("estradiol", "Estradiol", [2, 3, 4, 5, 6], "Blood tests for estradiol tablets, patches, gel, implants and injections.", "Blood tests for estradiol",
     "Blood tests for estradiol in gender-affirming care in Australia: what is checked for tablets, patches, gel, implants and injections, and when."),
    ("blockers-and-progesterone", "Androgen blockers and progesterone", [7, 8, 9, 10], "Blood tests for spironolactone, cyproterone acetate, bicalutamide and micronised progesterone.", "Blood tests for blockers and progesterone",
     "Blood tests for spironolactone, cyproterone acetate, bicalutamide and micronised progesterone in gender-affirming care in Australia."),
    ("testosterone", "Testosterone", [11, 12, 13, 14], "Blood tests for testosterone injections, gel and cream.", "Blood tests for testosterone",
     "Blood tests for testosterone in gender-affirming care in Australia: long-acting and short-acting injections, gel and cream, and when to test."),
    ("other-medicines", "Puberty blockers and other medicines", [15, 16], "Blood tests for GnRH analogues and for medicines used alongside hormones.", "Blood tests for puberty blockers and other medicines",
     "Blood tests for GnRH analogues (puberty blockers) and for other medicines used alongside gender-affirming hormones in Australia."),
    ("timing", "Timing your blood test", [17], "When to have the sample taken for your medicine.", "Timing your blood test",
     "Getting the timing of a blood test right for gender-affirming hormones in Australia: when to have the sample taken for your medicine."),
    ("results", "Reading your results", [18, 19], "How to read your blood test numbers, and what to check first.", "Reading your blood test results",
     "Reading blood test results for gender-affirming hormones in Australia: what the numbers mean, and what to check first if one looks wrong.")],
    [0, 1], "Choose a topic", "topics", 2, "More on blood tests", "", "Blood tests guide")
# links to a section that moved go straight to its new page (content files are already updated; this also covers links that are
# made in the build, such as the medicine pages' "Blood tests" box from levels.py). PDFs and old bookmarks use the forwarding in route().
_FWD = {f"#{r}#{a}": f"#{b[0]}#{b[1]}" for r, x in SPL.items() for a, b in x["fwd"].items()}
_FWD_RX = re.compile(r"#/(?:using|doses|costs|monitoring)#sec-[a-z-]+-\d+(?![\w-])")
def _relink(o):
    if isinstance(o, str): return _FWD_RX.sub(lambda m: _FWD.get(m.group(0), m.group(0)), o)
    if isinstance(o, list): return [_relink(x) for x in o]
    if isinstance(o, dict): return {k: _relink(x) for k, x in o.items()}
    return o
content = _relink(content); medinfo = _relink(medinfo)
content["splits"] = {r: {k: x[k] for k in ("key", "label", "kids", "fwd")} for r, x in SPL.items()}
_SIZES = figures.render_content(content)
_FIGS = {s["fig"]["id"]: s["fig"] for pg in content.values() if isinstance(pg, dict) for s in pg.get("sections") or [] if s.get("fig")}   # figure id -> {"html", "er", "cap", ...}
for _pg in content.values():   # v21 (Ted, 26 Nov 2026, look B): "listpics" = one pictogram name per list item -> inline SVG for the page script
    for _s in (_pg.get("sections", []) if isinstance(_pg, dict) else []):
        if _s.get("listpics") and not _s["listpics"][0].startswith("<svg"):
            if len(_s["listpics"]) != len(_s.get("list") or []): raise SystemExit(f"listpics: {_s.get('h')!r} has {len(_s['listpics'])} pictures for {len(_s.get('list') or [])} list items")
            _s["listpics"] = [figures.picto(_n) for _n in _s["listpics"]]
# v21.0 item 11: one review line per guide page. "Last reviewed" only where content/review-dates.json holds a dated check for the page (or its starting page);
# every other page says "Last updated" with the newest content/changes.json entry that names it, never today's date.
_RD = json.loads((R/"content/review-dates.json").read_text())["reviewed"]
_KID_PARENT = {_k[0]: _r for _r, _x in SPL.items() for _k in _x["kids"]}
REVIEW_PAGES = {"/doses", "/monitoring", "/related-care", "/add-on-therapies", "/using", "/pharmacy", "/costs", "/clinician-guide", "/ally-guide", "/parents", "/starting-hormones",
                "/where-to-start", "/diy-hormones", "/health-checks", "/travel", "/low-dose", "/stopping"}   # v19.7 B4: same foot line as medicine pages; v21.0 adds the patient guides
REVIEW_PAGES |= set(_KID_PARENT)   # v19.9 using split, v20.1 splits
REVIEW_TXT, REVIEW_ISO = {}, {}
for _p in sorted(REVIEW_PAGES):
    _b = _KID_PARENT.get(_p, _p); _rv = _RD.get(_b)
    if _rv:
        REVIEW_ISO[_p] = _rv["date"]
        REVIEW_TXT[_p] = "Written and reviewed by Theodore South, BPharm (Hons), registered pharmacist. Last reviewed " + datetime.date.fromisoformat(_rv["date"]).strftime("%-d %B %Y") + "."
    else:
        _u = max([e["date"] for e in content["changes"] if _p in e["pages"] or _b in e["pages"]] or [""])
        REVIEW_TXT[_p] = "Written by Theodore South, BPharm (Hons), registered pharmacist." + (" Last updated " + datetime.date.fromisoformat(_u).strftime("%-d %B %Y") + "." if _u else "")
content["reviewlines"] = {_p[1:].replace("/", "-"): _t for _p, _t in REVIEW_TXT.items()}
