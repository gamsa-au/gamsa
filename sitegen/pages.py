"""Every page of the site. Each function returns HTML for the inside of <main>; build() writes them all."""
import datetime, json, re
from . import data as D, layout as L, parts as X
from .assets import easy_icon, icon
from .layout import PAGES, S, crumb_ld, crumbs
from .parts import CHECKED, HIT, MEDS, ROWS, STATUS, card, dl_card, dot, fold, grid, med_status, note, product, section, st, urgent, when
from .text import Page, day, esc, file_meta, first, href, phone_links, plain, references, sentence, slug, term_ends

C = D.content
OUT = {}      # address -> HTML
URLS = []     # addresses for the sitemap
CHANGED = {}  # address -> date of the newest entry in content/changes.json
for _c in sorted(C["changes"], key=lambda c: c["date"]):
    for _p in _c.get("pages") or []: CHANGED[_p] = _c["date"]
KIDS = {k[0]: r for r, x in D.SPL.items() for k in x["kids"]}      # "/using/gel" -> "/using"
CLASS = [("oestrogen", "Oestrogen", "patch"), ("testosterone", "Testosterone", "bottle"), ("anti-androgen", "Androgen blockers", "shield"),
         ("progestogen", "Progesterone", "tablets"), ("gnrh-analogue", "Puberty blockers", "implant"), ("adjunct", "Used alongside", "plus")]
CLASS_T = {c: t for c, t, _ in CLASS}
short = lambda m: m.get("short") or m["name"].split(" (")[0]
combined = lambda m: "+" in m.get("generic", "")


# ---------- shared pieces ----------
def head(trail, title, lede, P, area="", meta="", extra="", after=""):
    return (f'<div class="ph{" a-" + area if area else ""}"><div class="wrap">{crumbs(trail)}<h1 tabindex="-1">{esc(title)}</h1>'
            + (f'<p class="lede">{P(lede, auto=False)}</p>' if lede else "") + (f'<div class="ph-m">{meta}</div>' if meta else "") + extra + "</div>" + after + "</div>")


def toc(items, extra=""):
    if len(items) < 2: return "", ""
    li = "".join(f'<li><a href="#{i}">{esc(t)}</a></li>' for i, t in items)
    return (f'<aside class="toc"><div class="toc-in"><nav aria-label="On this page"><h2>On this page</h2><ol>{li}</ol></nav>{extra}</div></aside>',
            f'<details class="toc-m"><summary>On this page{icon("chev", "chev")}</summary><ol>{li}</ol></details>')


def layout(items, body, extra=""):
    a, b = toc(items, extra)
    return f'<div class="wrap page{" has-toc" if a else ""}">{a}<div class="prose">{b}{body}</div></div>'


def meta_line(path, reviewed=True, draft=False):
    if draft: return f'<span>{icon("clock")}Draft, waiting for the pharmacist’s review</span>'
    o, up = "", CHANGED.get(path)
    if up and (datetime.date.today() - datetime.date.fromisoformat(up)).days <= 92: o += f'<span>{icon("clock")}<a href="/changes">Updated {day(up)}</a></span>'
    if reviewed: o += f'<span>{icon("ok")}Written and reviewed by a registered pharmacist</span>'
    return o


def keep(cards, h="Where to next"):
    cards = [c for c in cards if c]
    return f'<nav class="keep no-print" aria-label="{esc(h)}"><h2>{esc(h)}</h2>{grid(cards)}</nav>' if cards else ""


HUB_NAME = {"/trans": "All guides", "/allies": "Family, friends and carers", "/clinicians": "For clinicians"}   # their names in the menus ("Start here") say nothing on a card


def page_card(r):
    r = href(r); b, _, a = r.partition("#")
    if b.startswith("/medicines/"):
        m = MEDS.get(b.split("/")[-1])
        return m and card(r, short(m), m.get("for") or first(m["summary"], 110), "pill")
    if b in PAGES: return card(r, HUB_NAME.get(b) or PAGES[b]["nav"], PAGES[b]["line"], PAGES[b]["icon"])
    if b in KIDS:
        t = next(t for s in C[D.SPL[KIDS[b]]["key"]]["sections"] for t in s.get("tiles") or [] if href(t["h"]) == b)
        return card(r, C[next(k[3] for k in D.SPL[KIDS[b]]["kids"] if k[0] == b)]["title"], t.get("d", ""), X.icon_for(b))
    if b.startswith("/easy/"):
        g = next(g for g in C["easyread"]["guides"] if "/easy/" + g["id"] == b)
        return card(r, g["title"] + " (Easy Read)", g["subtitle"], "smile")
    raise SystemExit(f"pages.py: no card for {r}")


# the Easy Read guide that covers the same ground as a page: a button under the page title, and a link back from the guide
EASY_OF = {"/where-to-start": "where-to-start", "/pharmacy": "getting", "/supply": "shortage", "/costs": "cost", "/costs/paying-less": "cost", "/doses": "doses", "/diy-hormones": "diy-hormones",
           "/using/patches": "patches-gel", "/using/gel": "patches-gel", "/using/clinic-injection": "injections", "/using/injecting-at-home": "injections", "/using/tablets-and-implants": "tablets",
           "/warning-signs": "warning-signs", "/interactions": "other-medicines", "/hospital": "hospital", "/documents": "documents", "/my-health-record": "my-health-record", "/resources": "help", "/terminology": "words", "/ally-guide": "helping", "/parents": "parents"}


def toolbar(path):
    e = f'<a class="btn ghost sm" href="/easy/{EASY_OF[path]}">{icon("smile")}Easy Read</a>' if path in EASY_OF else ""
    return (f'<div class="tools no-print">{e}<button type="button" class="btn ghost sm" data-listen>{icon("listen")}Read aloud</button><button type="button" class="btn ghost sm" data-print>{icon("print")}Print or save as PDF</button></div>')


def reviewed(txt): return f'<div class="rev">{icon("ok")}<p>{esc(txt)}</p></div>'


# "draft": true on a medicine or a page: new clinical wording the pharmacist has not signed off. The page says so, and build.py will not make the live site while any is left.
DRAFTS = []
DRAFT_TXT = "New page, waiting for the pharmacist’s review. Check anything here with your prescriber or pharmacist."
def draft_box(): return f'<div class="rev draft">{icon("clock")}<p><b>Draft.</b> {DRAFT_TXT}</p></div>'


ASK = '<p class="ask no-print">Something wrong, unclear or missing? <a href="/feedback">Tell us</a>. Every message is read.</p>'


def write(path, title, desc, body, view, area, *, noindex=False, full=None, trail=None, reviewed_iso=None, schemas=None, index=True, **k):
    desc = L.where_desc(desc)
    sc = schemas if schemas is not None else [L.schema(path, title, desc, reviewed_iso)]
    if trail: sc = list(sc) + [crumb_ld(trail)]
    OUT[path] = L.page(path, title, desc, term_ends(body if path == "/changes" else phone_links(body)), view=view, area=area, schemas=sc, noindex=noindex, full=full, **k)
    if index: URLS.append(path)


# ---------- guide pages (content/*.json) ----------
def once(secs, forms):
    """Blood test pages: the same rows and advice are in the data for every form (levels.py keeps them in step), so the page
    shows what differs under each form, and what is the same for all of them once, at the end."""
    T = [s for s in secs if s.get("table") and s.get("levels")]
    if len(T) < 2 or len(T) != len(secs): return secs
    K = lambda x: json.dumps(x, sort_keys=True)
    def split(get):
        L_ = [get(s) for s in T]; same = [x for x in L_[0] if all(K(x) in [K(y) for y in l] for l in L_[1:])]; k = {K(x) for x in same}
        return same, [[x for x in l if K(x) not in k] for l in L_]
    rows, own = split(lambda s: s["table"]["rows"]); pts, opts = split(lambda s: (s.get("read") or {}).get("points") or [])
    wr, owr = split(lambda s: (s.get("read") or {}).get("wrong") or []); cl, ocl = split(lambda s: s.get("clin") or [])
    if len(rows) < 2: return secs
    out = []
    for i, s in enumerate(T):
        n = {k: v for k, v in s.items() if k not in ("read", "clin", "note", "table", "downloads")}
        if s.get("downloads"): n["pdf"] = s["downloads"][0]
        if own[i]: n["table"] = dict(s["table"], rows=own[i])
        extra = opts[i] + owr[i]
        if extra: n["after"] = [*(n.get("after") or []), *extra]
        if ocl[i]: n["clin"] = ocl[i]
        out.append(n)
    out.append({"h": f"Other tests, whichever {forms} you use", "nav": "Other tests", "id": "other-tests", "table": dict(T[0]["table"], rows=rows), "clin": cl})
    if pts or wr: out.append({"h": "Reading your results", "id": "reading-your-results", "list": pts, "more": [], "sub": {"h": (T[0].get("read") or {}).get("listh") or "Things that can make a result look wrong", "list": wr}})
    return out


def guide(path):
    parent = KIDS.get(path)
    if parent:
        k = next(k for k in D.SPL[parent]["kids"] if k[0] == path); c = C[k[3]]; reg = PAGES[parent]; title = c["title"]
        desc = D.SPL[parent]["_md"][[x[0] for x in D.SPL[parent]["kids"]].index(path)]
        trail = [(parent, reg["nav"]), (path, title)]
    else:
        reg = PAGES[path]; c = C[reg["key"]]; title = reg["title"]; desc = reg["desc"]
        trail = [(path, reg["nav"])]
        if reg["area"] == "family": trail.insert(0, ("/allies", "Family, friends and carers"))
        if reg["area"] == "clin": trail.insert(0, ("/clinicians", "Clinicians"))
        if reg["area"] == "guides": trail.insert(0, ("/trans", "Guides"))
    area, P = reg["area"], Page()
    intro = c.get("intro") or ""
    intro = intro if isinstance(intro, list) else [intro]
    vid = "v-" + path.strip("/").replace("/", "-")
    tabs = ""
    if parent or path in D.SPL:   # one topic over a few pages: a row of tabs, the same on each
        base = parent or path; kids = D.SPL[base]["kids"]
        names = {href(t["h"]): t["t"] for s in C[D.SPL[base]["key"]]["sections"] for t in s.get("tiles") or []}
        tabs = ('<nav aria-label="Pages in this guide" class="no-print"><ul class="tabs">' + f'<li><a href="{base}"{" aria-current=page" if path == base else ""}>Overview</a></li>'
                + "".join(f'<li><a href="{q[0]}"{" aria-current=page" if q[0] == path else ""}>{esc(names.get(q[0], q[1]))}</a></li>' for q in kids) + "</ul></nav>")
    secs = list(c.get("sections") or [])
    if parent == "/monitoring": secs = once(secs, "form" if path != "/monitoring/other-medicines" else "medicine")
    body, items, need = "".join(f"<p>{P(x)}</p>" for x in intro[1:]), [], []
    for i, s in enumerate(secs):
        idx = s.get("idx", i); need = need + [n for n in ("tools.js",) if s.get("tool")]; old = [f"sec-{vid[2:]}-{n}" for n in s.get("old", [idx])]
        if (s.get("table") or {}).get("find"): need.append("list.js")
        body += section(s, P, vid, i, old=old)
        items.append((s.get("id") or slug(s.get("nav") or s["h"]), s.get("nav") or s["h"]))
    body += X.pbs_credit(P, body)
    if c.get("references"): body += references(c["references"], body)
    rl = C["reviewlines"].get(vid[2:])
    if c.get("draft"): DRAFTS.append(path); body += draft_box()
    elif rl: body += reviewed(rl)
    body += ASK if path not in ("/privacy", "/disclaimer") else ""
    kids = D.SPL[parent]["kids"] if parent else []
    if parent:
        i = [q[0] for q in kids].index(path)
        body += keep([page_card(q[0]) for q in (kids[i + 1:] + kids[:i])[:2]] + [page_card(r) for r in RELATED_KID.get(path, [])[:2]])
    else: body += keep([page_card(r) for r in S["related"].get(path, [])])
    h = head(trail, title, intro[0], P, area, meta_line(path, bool(rl), c.get("draft")), (toolbar(path) if area not in ("about",) else "") + tabs)
    write(path, title, desc or plain(" ".join(intro)), h + layout(items, body), vid, area, trail=trail, full=reg.get("full") if not parent else None, reviewed_iso=D.REVIEW_ISO.get(path), scripts=tuple(dict.fromkeys(need)))


RELATED_KID = {"/using/patches": ["/medicines/estradiol-patches", "/easy/patches-gel"], "/using/gel": ["/medicines/estradiol-gel", "/medicines/testosterone-gel"],
               "/using/clinic-injection": ["/medicines/testosterone-undecanoate", "/easy/injections"], "/using/injecting-at-home": ["/medicines/testosterone-esters", "/easy/injections"],
               "/using/tablets-and-implants": ["/medicines/estradiol-tablets", "/easy/tablets"],
               "/doses/oestrogen": ["/monitoring/estradiol", "/medicines"], "/doses/androgen-blockers": ["/medicines/spironolactone", "/medicines/cyproterone-acetate"], "/doses/progestogens": ["/medicines/micronised-progesterone"],
               "/doses/testosterone": ["/monitoring/testosterone", "/medicines"], "/doses/puberty-blockers": ["/medicines/gnrh-analogues", "/parents"],
               "/monitoring/estradiol": ["/doses/oestrogen", "/monitoring/results"], "/monitoring/testosterone": ["/doses/testosterone", "/monitoring/results"],
               "/monitoring/blockers-and-progesterone": ["/doses/androgen-blockers", "/monitoring/results"], "/monitoring/other-medicines": ["/add-on-therapies"], "/monitoring/timing": ["/health-checks"], "/monitoring/results": ["/health-checks"],
               "/costs/at-the-counter": ["/pharmacy"], "/costs/paying-less": ["/easy/cost"], "/costs/pbs-medicines": ["/medicines"], "/costs/authority": ["/starting-hormones"], "/costs/brands": ["/pharmacy"]}


# ---------- one medicine ----------
USE = [("clinic-injection", "deep intramuscular"), ("injecting-at-home", "intramuscular injection"), ("patches", "patch"), ("gel", "gel"), ("gel", "cream"), ("tablets-and-implants", "tablet"), ("tablets-and-implants", "capsule")]
CLASS_PAGES = {"oestrogen": ["/doses/oestrogen", "/monitoring/estradiol"], "testosterone": ["/doses/testosterone", "/monitoring/testosterone"], "anti-androgen": ["/doses/androgen-blockers", "/monitoring/blockers-and-progesterone"],
               "progestogen": ["/doses/progestogens", "/monitoring/blockers-and-progesterone"], "gnrh-analogue": ["/doses/puberty-blockers", "/parents"], "adjunct": ["/add-on-therapies"]}


# the medicine to pick for you in the look-up on /interactions, when you come from its page
TAKE = {"testosterone": "t", "oestrogen": "e"}
TAKE_ID = {"spironolactone": "s", "cyproterone-acetate": "c", "micronised-progesterone": "p", "bicalutamide": "b", "gnrh-analogues": "g", "norethisterone": "n", "isotretinoin": "i"}


def use_page(m):
    if m["category"] not in ("oestrogen", "testosterone", "anti-androgen", "progestogen"): return None
    f = re.split(r"[.,—]", m.get("forms", ""))[0].lower()
    return next(("/using/" + s for s, w in USE if w in f), None)


# diagrams from the guides that also belong on a medicine page: figure -> (heading it sits under, medicines)
FIGS = {"patch-sites": ("How it is used", ["estradiol-patches"]), "estradiol-forms": ("How it is used", ["estradiol-tablets", "estradiol-gel"]), "vg-site": ("How it is used", ["testosterone-undecanoate"]),
        "sc-vs-im": ("How it is used", ["testosterone-esters"]), "injection-rotation": ("How it is used", ["testosterone-esters"]),
        "gel-sites": ("How it is used", ["testosterone-gel"]), "review-rhythm": ("What is monitored", ["cyproterone-acetate", "spironolactone", "micronised-progesterone"])}
MED_ICON = {"What it is": "info", "How it is used": "clipcheck", "Doses used in Australia": "scale", "Side effects to expect": "pulse", "Side effects that need attention": "warn", "What is monitored": "tube",
            "Storage and disposal": "thermo", "Cost and PBS": "wallet", "Supply in Australia": "truck", "Questions worth asking": "msg", "For health professionals": "steth"}
ORDER = ["What it is", "How it is used", "Doses used in Australia", "Side effects to expect", "Side effects that need attention", "What is monitored", "Cost and PBS", "Supply in Australia", "Storage and disposal", "Questions worth asking"]


def fig_for(m, h):
    o = ""
    for fid, (sec, ids) in FIGS.items():
        if sec == h and m["id"] in ids:
            f = X.fig_by_id(fid); cap = re.sub(r"\s*(\[\d+\])+", "", f["cap"] if "cap" in f else FIG_CAPS.get(fid, ""))
            x = X.figure(f, "m" + m["id"] + fid, esc(cap))
            if m["id"] == "cyproterone-acetate": x = x.replace(", two injections later for the long-acting testosterone injection", "")
            o += x
    return o


FIG_CAPS = {s["fig"]["id"]: s["fig"].get("cap", "") for c in C.values() if isinstance(c, dict) for s in c.get("sections") or [] if s.get("fig")}


def supply_card(m):
    s, words = X.med_label(m); real, some = med_status(m)
    if not real: return f'<div class="sup">{st("unverified", "Not in the daily check")}<p>Ask your pharmacist about supply.</p><p class="ck">Last check {esc(CHECKED)}. <a href="/supply">Supply today</a></p></div>'
    rows = [r for r in X.rows_of(m) if r.get("status") != "discontinued"]; bad = X.merged([r for r in rows if r["status"] in HIT]); fine = sorted({X.stem(r) for r in rows} - {X.stem(r) for r in rows if r["status"] in HIT})
    exp = next((e for e in (X.expected(r) for r in rows) if e), "")
    if exp: line = f"<p>{esc(exp)}.</p>"
    elif some: line = f'<p>{esc("; ".join(n for n, _, _ in bad[:2]))}{f" and {len(bad) - 2} more" if len(bad) > 2 else ""}.</p>' + (f'<p><b>Not affected:</b> {esc(", ".join(fine))}.</p>' if fine else "")
    else: line = f'<p>{esc(X.SAY.get(real, "Your pharmacy can still be out of stock for a day or two."))}</p>'
    return f'<div class="sup">{st(s, words)}{line}<p class="ck">{"" if real == "unverified" else f"Checked {esc(CHECKED)}. "}<a href="#supply">See each brand</a></p></div>'


def brand_list(m):
    rows = sorted(X.rows_of(m), key=lambda r: (-X.RANK.get(r.get("status"), 1), r["id"]))
    if not rows: return ""
    li = ""
    for name, r, _ in X.merged(rows):
        w = when(r); src = r.get("sourceUrl")
        w = esc(w) + (("." if w and not w.endswith(".") else "") + (" " if w else "") + f'<a href="{esc(src)}" class="ext" target="_blank" rel="noopener">Official record<span class="sr"> for {esc(name)} (opens in a new tab)</span></a>' if src and r.get("status") in HIT else "")
        li += f'<li><span class="n">{esc(name)}</span>{st(r.get("status"))}' + (f'<span class="w">{w}</span>' if w else "") + "</li>"
    return f'<ul class="brand-l">{li}</ul><p class="small muted">{"The daily check starts with the next morning’s run." if all(r.get("status") == "unverified" for r in rows) else f"Checked against TGA records on {esc(CHECKED)}, every morning."} This is the national position. Your own pharmacy may have stock when a brand is short, or none when it is not.</p>'


def blood_tests(m, P):
    b = m.get("bloodTests")
    if not b: return ""
    rows = [[r["t"], r["w"], r["a"] or "—"] for r in b["rows"]]
    t = X.table({"head": ["Test", "When", "Aim"], "rows": rows, "stack": True}, P)
    dls = "".join(dl_card(x["u"], x["t"], x.get("d", "")) for x in b.get("dl") or [])
    return t + (f'<ul class="dls">{dls}</ul>' if dls else "") + f'<p><a class="more" href="{esc(href(b["href"]))}">When to talk to your prescriber, and detail for clinicians{icon("arrow")}</a></p>'


def medicine(m):
    path = "/medicines/" + m["id"]; P = Page(own=m["id"])
    secs = {re.sub(r" for .*", "", s["h"]) if s["h"].startswith("For health") else s["h"]: (i, s) for i, s in enumerate(m["sections"])}
    names = [h for h in ORDER if h in secs] + [h for h in secs if h not in ORDER]
    trail = [("/medicines", "Medicines A–Z"), (path, short(m))]
    sold = f'<p class="names"><b>{esc(m["generic"])}</b>' + (f" · sold as {esc(', '.join(m['brands']))}" if m.get("brands") else "") + "</p>"
    act = '<a class="btn ghost sm act-now" href="#side-effects-that-need-attention">' + icon("warn") + "When to get help</a>" if "Side effects that need attention" in secs else ""
    tools = (f'<div class="tools no-print">{act}<button type="button" class="btn ghost sm savb" data-save="{m["id"]}" data-name="{esc(short(m))}" aria-pressed="false">{icon("save")}<span>Save</span></button>'
             f'<button type="button" class="btn ghost sm" data-listen>{icon("listen")}Read aloud</button><button type="button" class="btn ghost sm" data-print>{icon("print")}Print or save as PDF</button></div>')
    title = esc(m["name"]).replace("Medroxyprogesterone", "Medroxy&shy;progesterone")
    h = (f'<div class="ph a-meds"><div class="wrap">{crumbs(trail)}<div class="mh"><div><h1 tabindex="-1">{title}</h1>{sold}<p class="lede">{P(m["summary"], auto=False)}</p>'
         f'<div class="ph-m">{meta_line(path, draft=m.get("draft"))}</div>{tools}</div>{supply_card(m)}</div></div></div>')
    body, items = "", []
    # at a glance, and the signs to act on
    g = m.get("glance") or []
    top = ""
    if g: top += '<section class="sec" id="at-a-glance" tabindex="-1"><h2>At a glance</h2><dl class="kv">' + "".join(f'<div>{icon(x["i"])}<dt>{esc(x["k"])}</dt><dd>{P(x["v"], auto=False)}</dd></div>' for x in g) + "</dl></section>"; items.append(("at-a-glance", "At a glance"))
    u = (secs.get("Side effects that need attention") or (0, {}))[1].get("urgent") or {}
    if u.get("top"): top += f'<div class="urgent"><p class="urgent-h">{icon("warn")}<span>{P(u["top"], auto=False)} <a href="#side-effects-that-need-attention">Signs to act on</a></span></p></div>'
    if top: body += f'<div class="first">{top}</div>'
    for name in names:
        i, s = secs[name]; P.section()
        sid = "supply" if name == "Supply in Australia" else "cost" if name == "Cost and PBS" else slug(name)
        inner = X.section_body(s, P, f"m{i}")
        fig = fig_for(m, name)
        if name == "What is monitored": inner = blood_tests(m, P) + inner
        if name == "Cost and PBS":
            codes = [tuple(x) for x in m.get("pbs") or []] or X.pbs_codes([*(s.get("body") or []), s.get("note") or ""])
            t = X.pbs_table(codes, P)
            if t: P.pbs = True
            credit = X.pbs_credit_line(P, D._prem["checkedAt"]) if t else ""
            inner = t + credit + inner
        if name == "Supply in Australia": inner = brand_list(m) + inner
        if name == "Side effects that need attention":
            k = TAKE_ID.get(m["id"]) or TAKE.get(m["category"])
            if k: inner += f'<p class="no-print"><a class="more" href="/interactions#take-{k}">Check another medicine against {esc(short(m)[:1].lower() + short(m)[1:] if short(m)[:4] != "GnRH" else short(m))}{icon("arrow")}</a></p>'
        anchors = f'<span class="anchor" id="sec-med-{i}"></span>' + ('<span class="anchor" id="injection-training"></span>' if name.startswith("For health") else "")
        if name in ("Storage and disposal",) or name.startswith("For health"):
            body += anchors + fold(esc(s["h"]), inner + fig, sid, "h2", open_=False)
        else: body += f'<section class="sec" id="{sid}" tabindex="-1">{anchors}<h2>{esc(s["h"])}</h2>{inner}{fig}</section>'
        items.append((sid, {"Doses used in Australia": "Doses", "Side effects that need attention": "When to get help", "What is monitored": "Blood tests and checks", "Supply in Australia": "Supply", "Cost and PBS": "Cost and the PBS", "Questions worth asking": "Questions to ask"}.get(name, name)))
    if m.get("links"):
        li = "".join(f'<li><a class="ext" href="{esc(l["url"])}" target="_blank" rel="noopener">{esc(l["label"])}<span class="sr"> (opens in a new tab)</span></a></li>' for l in m["links"])
        body += f'<span class="anchor" id="sec-med-links"></span>' + fold("Official leaflets and records", "<p>The Consumer Medicine Information is the leaflet that comes with the medicine. The ARTG entry is its Australian registration. The PBS page shows how it is subsidised.</p><ul>" + li + "</ul>", "links", "h2")
    body += X.pbs_credit(P, body)
    body += references(m.get("references"), body)
    if m.get("draft"): DRAFTS.append(path)
    body += (draft_box() if m.get("draft") else reviewed(f"Written and reviewed by Theodore South, BPharm (Hons), registered pharmacist. Last reviewed {m.get('reviewed') or L.REVIEWED}.")) + ASK
    cards = [use_page(m)] + CLASS_PAGES.get(m["category"], [])
    cards += ["/easy/" + e for e in {"/using/patches": ["patches-gel"], "/using/gel": ["patches-gel"], "/using/clinic-injection": ["injections"], "/using/injecting-at-home": ["injections"], "/using/tablets-and-implants": ["tablets"]}.get(use_page(m) or "", [])]
    if m.get("related"): cards = m["related"] + [c for c in cards if c not in m["related"]]
    sib = [y for y in D.medinfo["medicines"] if y["category"] == m["category"] and y["id"] != m["id"] and combined(y) == combined(m)]
    body += keep([page_card(c) for c in cards if c][:4])
    if sib and m["category"] != "adjunct": body += f'<nav class="no-print" aria-labelledby="sib-h" style="margin-top:1.5rem"><h2 class="eyebrow" id="sib-h">Others in the same group</h2><ul class="chips">' + "".join(f'<li><a class="chip" href="/medicines/{y["id"]}">{esc(short(y))}</a></li>' for y in sib) + "</ul></nav>"
    seo = D.SEO.get(m["id"], {}); desc = seo.get("description") or L.where_desc(sentence(m["summary"]))
    faq = []
    for name, q in (("How it is used", "How is {n} used?"), ("Side effects that need attention", "Which side effects of {n} need urgent attention?"), ("What is monitored", "What is monitored while taking {n}?"), ("Cost and PBS", "How much does {n} cost in Australia?"), ("Supply in Australia", "Is {n} in short supply in Australia?")):
        if name in secs:
            s = secs[name][1]; us = s.get("urgent") or {}
            txt = plain(" ".join([us.get("lead") or ""] + [*(us.get("now") or [])[:4]] + [b for b in s.get("body") or [] if not b.startswith("PBS information")][:2] + [x if isinstance(x, str) else x["t"] for x in (s.get("steps") or [])][:4]))
            if txt: faq.append({"@type": "Question", "name": q.format(n=short(m)[0].lower() + short(m)[1:] if not short(m).startswith("GnRH") else short(m)), "acceptedAnswer": {"@type": "Answer", "text": sentence(txt, 500)}})
    ri = datetime.datetime.strptime(m["reviewed"], "%d %B %Y").date().isoformat() if m.get("reviewed") else None
    sc = [dict(L.schema(path, m["name"], desc, ri), about={"@type": "Drug", "name": m["name"], "nonProprietaryName": m["generic"], "alternateName": m.get("brands") or []})]
    if faq: sc.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq})
    write(path, short(m), desc, h + layout(items, body), "v-med", "meds", full=seo.get("title"), trail=trail, schemas=sc)


# ---------- medicines A to Z ----------
def az():
    P = Page(link=False); path = "/medicines"; p = PAGES[path]
    q = (f'<div class="fl" style="max-width:36rem;margin-top:1.25rem"><label class="sr" for="mq">Find a medicine or brand</label>{icon("search")}<input id="mq" type="search" placeholder="Find a medicine or brand" autocomplete="off"></div>'
         '<ul class="chips" id="mchips"><li><button type="button" class="chip" data-f="all" aria-pressed="true">All</button></li>' + "".join(f'<li><button type="button" class="chip" data-f="{c}" aria-pressed="false">{esc(t)}</button></li>' for c, t, _ in CLASS) + '</ul><p class="sr" id="mc" role="status"></p>')
    h = head([(path, p["nav"])], p["title"], f"The {len(MEDS)} medicines used in gender-affirming hormone therapy in Australia, and the ones often used alongside. Each has its own page: how to use it, side effects, blood tests, cost and supply.", P, "meds", "", q)
    o = ""
    for c, t, ic in CLASS:
        ms = [m for m in D.medinfo["medicines"] if m["category"] == c]
        a = [m for m in ms if not combined(m)]; b = [m for m in ms if combined(m)]
        def cards(L_): return '<ul class="az">' + "".join(
            f'<li data-c="{c}" data-s="{esc(" ".join([m["name"], m["generic"], *m.get("brands", []), m.get("alt", "")]).lower())}"><a class="card" href="/medicines/{m["id"]}"><span class="t">{esc(short(m))}</span><span class="d">{esc(m.get("for") or first(m["summary"], 120))}</span>'
            + (f'<span class="b">{esc(", ".join(m.get("brands") or []))}</span>' if m.get("brands") else "") + st(*X.med_label(m)).replace('class="st st-green"', 'class="st st-green ok"') + "</a></li>" for m in L_) + "</ul>"
        o += f'<section class="sg a-meds" data-g="{c}"><h2><span class="ic">{icon(ic)}</span>{esc(t)}</h2>{cards(a)}' + (f'<h3 id="combined" style="margin:1.4rem 0 0">Oestrogen with a progestogen in one product</h3><p class="muted small" style="margin:.2rem 0 0">Made for menopause. Sometimes used when a progestogen is wanted too. <a href="/doses/oestrogen">More about the forms</a></p>{cards(b)}' if b else "") + "</section>"
    o += '<p id="mnone" hidden>Nothing matches that. Try the generic name, like estradiol or testosterone, or <a href="/search" data-open="search">search the whole site</a>.</p>'
    o += f'<p class="small muted" style="margin-top:1.75rem">Supply checked against TGA records on {esc(CHECKED)}.</p>'
    write(path, p["title"], p["desc"], h + f'<div class="wrap">{o}</div>', "v-medicines", "meds", trail=[(path, p["nav"])], scripts=("list.js",))


# ---------- supply ----------
def groups(rows):
    """Notices for the same medicine, strength and form share one entry; every brand keeps its own line."""
    by, order = {}, []
    for r in rows:
        k = X.MED_OF.get(r["id"]) or (r.get("genericName") or r["brand"]).lower()
        if k not in by: by[k] = []; order.append(k)
        by[k].append(r)
    return [(k, by[k]) for k in order]


def affected(rows):
    """Worst first (short, limited, funding change, discontinued), then the core hormones before the medicines used alongside."""
    order = {m["id"]: i for i, m in enumerate(D.medinfo["medicines"])}; sev = {"shortage": 0, "limited": 1, "delisting": 2, "discontinued": 3}
    return sorted(groups(rows), key=lambda g: (min(sev[r["status"]] for r in g[1]), order.get(g[0], 99)))


def under(nm, title):
    """A product's name under its medicine's name, without saying the name twice."""
    x = re.sub(rf"^{re.escape(title)},\s*", "", nm, flags=re.I); return x[:1].upper() + x[1:] if x != nm else nm


def hits(): return [r for r in D.meds["medicines"] if r.get("status") in HIT]


def supply():
    P = Page(link=False); path = "/supply"; p = PAGES[path]
    H, ok, unk = hits(), [r for r in D.meds["medicines"] if r.get("status") not in (*HIT, "unverified")], [r for r in D.meds["medicines"] if r.get("status") == "unverified"]
    G = affected(H)
    n = {s: len({X.MED_OF.get(r["id"], r["id"]) for r in H if r["status"] in ss}) for s, ss in (("short", ("shortage",)), ("lim", ("limited", "delisting")))}
    stats = (f'<ul class="stats"><li><b>{n["short"]}</b>medicine{"s" if n["short"] != 1 else ""} with a brand in short supply</li><li><b>{n["lim"]}</b>with limited supply or a funding change</li>'
             f'<li><b>{len(ok)}</b>products with no problem reported</li></ul>')
    find = (f'<div class="fl" style="max-width:36rem;margin-top:1.25rem"><label class="sr" for="mq">Find your medicine or brand</label>{icon("search")}<input id="mq" type="search" placeholder="Find your medicine or brand" autocomplete="off"></div><p class="sr" id="mc" role="status"></p>')
    h = head([(path, p["nav"])], p["title"], "Which medicines are hard to get in Australia right now, and what to do about it.", P, "supply", f'<span>{icon("clock")}Checked against TGA records on {esc(CHECKED)}, every morning</span>', find + stats)
    li = ""
    for k, rs in G:
        m = MEDS.get(k); top = max(rs, key=lambda r: X.RANK[r["status"]] if r["status"] != "discontinued" else .5); s = top["status"]; c = STATUS[s][0]
        name = esc(short(m)) if m else esc(rs[0].get("genericName") or rs[0]["brand"])
        others = [r for r in X.rows_of(m) if r.get("status") not in HIT] if m else []
        label = X.med_label(m)[1] if m and s != "discontinued" else STATUS[s][1]
        say = {"shortage": "Your pharmacist may need to order it in" + (", or supply a brand that is not affected." if others else ", or supply an approved alternative."), "limited": X.SAY["limited"], "discontinued": X.SAY["discontinued"] if not others else "This brand is no longer supplied. Other brands are."}.get(s) or plain(rs[0].get("statusLabel") or "") + "."
        pr = "".join(f'<li><span class="n">{esc(nm)}</span><span class="w">{esc(when(r) if s != "delisting" else "")}' + (f' <a class="ext" href="{esc(r["sourceUrl"])}" target="_blank" rel="noopener">Official record<span class="sr"> for {esc(nm)} (opens in a new tab)</span></a>' if r.get("sourceUrl") else "") + f'</span>{st(r["status"])}</li>' for nm, r, _ in X.merged(sorted(rs, key=lambda r: (-X.RANK[r["status"]], r["id"]))))
        if others: pr += f'<li class="ok"><span class="n">Not affected</span><span class="w">{esc("; ".join(nm for nm, _, _ in X.merged(others)))}</span>{st("in_supply", "No problem reported")}</li>'
        text = " ".join([name, k] + [f'{r.get("brand")} {r.get("strengthLabel")} {r.get("genericName")} {" ".join(r.get("brands") or [])}' for r in rs + others]).lower()
        li += (f'<li class="c-{c}" data-s="{esc(text)}"><h3>' + (f'<a href="/medicines/{k}">{name}</a>' if m else name) + f'<span class="lab">{esc(label)}</span></h3><p class="say2">{esc(say)}</p><ul class="pr-l">{pr}</ul></li>')
    byk = {}
    for r in ok: byk.setdefault(X.MED_OF.get(r["id"]) or (r.get("genericName") or r["brand"]), []).append(r)
    okl = "".join(f'<li data-s="{esc((k + " " + " ".join(product(r) + " " + str(r.get("genericName")) + " " + " ".join(r.get("brands") or []) for r in rs)).lower())}">' + (f'<a href="/medicines/{k}">{esc(short(MEDS[k]))}</a>' if k in MEDS else f"<b>{esc(k)}</b>")
                  + f'<span class="d">{esc("; ".join(under(nm, short(MEDS[k]) if k in MEDS else k) + (f" ({X.expected(r)})" if X.expected(r) else "") for nm, r, _ in X.merged(rs)))}</span></li>' for k, rs in sorted(byk.items(), key=lambda x: (short(MEDS[x[0]]) if x[0] in MEDS else x[0]).lower()) if k not in [g[0] for g in G])
    unk = ('<p class="muted">Not checked yet, so ask your pharmacist: ' + ", ".join(f'<a href="/medicines/{X.MED_OF[r["id"]]}">{esc(short(MEDS[X.MED_OF[r["id"]]]))}</a>' if r["id"] in X.MED_OF else esc(r["brand"]) for r in unk) + ".</p>") if unk else ""
    what = X.steps([{"t": "Ask your pharmacist first.", "d": "They can check other suppliers and order it in. For estradiol patches, a [TGA substitution rule](https://www.tga.gov.au/safety/shortages-and-supply-disruptions/medicine-shortages/medicine-shortage-alerts/substitution-approval-extended-hrt-patch-shortages) lets them supply another brand or strength without a new prescription, if appropriate, while the rule is in force. Fill your script a few days early, rather than on the last day."},
                    {"t": "Ring other pharmacies before you travel.", "d": "Sightings of stock on this page are unverified, so call first."},
                    {"t": "Talk to your prescriber if there is no alternative.", "d": "Do not stop your medicine or change your dose without asking your pharmacist or prescriber first."},
                    {"t": "Get told when something changes.", "d": "The [shortage alerts feed](#/alerts) covers all medicines, or only yours."}], P)
    body = (f'<section class="sec" id="now" tabindex="-1"><span class="anchor" id="sup-now"></span><h2>Affected now</h2><ul class="sl" id="aff">{li}</ul><p id="mnone" hidden>No current notice matches that. It may be in the “no problem reported” list below, or not in the daily check: ask your pharmacist.</p></section>'
            f'<section class="sec" id="what-to-do" tabindex="-1"><span class="anchor" id="sup-affected"></span><h2>If your medicine is affected</h2>{what}</section>'
            f'<section class="sec" id="pharmacists" tabindex="-1"><span class="anchor" id="sup-pharm"></span><h2>Reported by pharmacists</h2><p>What pharmacists say is on their shelves. Each registration number is checked on the Ahpra register before a first report shows. Stock moves quickly, so ring first.</p><div data-feed="pharmacy" data-max="6"><p class="muted">Loading reports…</p></div><p class="btns"><a class="btn ghost sm" href="/pharmacy-reports">All pharmacist reports</a><a class="btn ghost sm" href="/pharmacy-reports#post">Pharmacists: post a report</a></p></section>'
            f'<section class="sec" id="seen" tabindex="-1"><span class="anchor" id="sup-seen"></span><h2>Seen it in stock, or missed out?</h2><p>Reports from other people about what their pharmacy had. They are unverified, so ring first.</p><div data-feed="reports" data-max="6"><p class="muted">Loading sightings…</p></div><p><a class="more" href="/sightings">All sightings{icon("arrow")}</a></p>{sighting_form()}</section>'
            f'<section class="sec" id="no-problem" tabindex="-1"><span class="anchor" id="clearBox"></span><h2>No supply problem reported</h2><p class="muted">No current notice for any brand of these. Your pharmacy can still be out of stock for a day or two.</p><ul class="okl" id="okl">{okl}</ul>{unk}</section>'
            + keep([page_card(r) for r in ("/pharmacy", "/costs", "/easy/shortage")]))
    items = [("now", "Affected now"), ("what-to-do", "If your medicine is affected"), ("pharmacists", "Reported by pharmacists"), ("seen", "Seen by the community"), ("no-problem", "No supply problem reported")]
    write(path, p["title"], p["desc"], h + layout(items, body), "v-supply", "supply", trail=[(path, p["nav"])], scripts=("list.js", "forms.js"))


# ---------- forms ----------
TS = '<div class="ts" data-ts></div><p class="say bad" data-tsmsg role="status"></p>'
NOJS = '<noscript><p class="say bad">This form needs JavaScript. You can email enquiries@gamsa.au instead.</p></noscript>'


def field(i, label, inner, hint="", opt=False):
    return f'<div class="f"><label for="{i}">{label}{" <span class=meta>(optional)</span>" if opt else ""}</label>{inner}' + (f'<span class="hint" id="{i}-h">{hint}</span>' if hint else "") + "</div>"


def honeypot(i): return f'<div class="hp" aria-hidden="true"><label for="{i}">Leave this empty</label><input id="{i}" name="website" tabindex="-1" autocomplete="off"></div>'


def med_list(i): return f'<datalist id="{i}">' + "".join(f'<option value="{esc(x)}">' for x in sorted({short(m) for m in MEDS.values()} | {b for m in MEDS.values() for b in m.get("brands") or []}, key=str.lower)) + "</datalist>"


def sighting_form():
    pick = "".join(f'<label><input type="radio" name="status" value="{v}"{" checked" if not i else ""}>{t}</label>' for i, (v, t) in enumerate((("in_stock", "In stock"), ("limited_qty", "Only a little left"), ("out_of_stock", "They had none"))))
    return ('<form class="form" id="repForm" data-form="reports" novalidate><h3>Share what you saw</h3><div class="row">' + field("rMed", "Medicine or brand", '<input id="rMed" name="medicine" required maxlength="60" autocomplete="off" list="meds" placeholder="Estradot 50">')
            + field("rLoc", "Suburb or postcode", '<input id="rLoc" name="region" required maxlength="40" autocomplete="off" placeholder="Norwood 5067">') + f'</div><fieldset><legend>What happened</legend><div class="pick">{pick}</div></fieldset><div class="row">'
            + field("rPharm", "Pharmacy", '<input id="rPharm" name="pharmacy" maxlength="60" autocomplete="off">', opt=True) + field("rNote", "Anything useful to add", '<input id="rNote" name="note" maxlength="140" autocomplete="off" placeholder="More arriving Thursday">', opt=True) + "</div>" + honeypot("rSite") + med_list("meds")
            + TS + f'<div><button class="btn" type="submit">Share this</button></div><p class="say" data-say role="status"></p><p class="small muted">Anonymous. No account and no personal details. Please don’t put a person’s name in the note. A report with a note is checked before it shows.</p>{NOJS}</form>')


def sightings():
    P = Page(link=False); path = "/sightings"; p = PAGES[path]; t = [("/supply", "Supply today"), (path, p["nav"])]
    h = head(t, p["title"], "What people have reported seeing on pharmacy shelves, newest first. Every report here is unverified: always ring the pharmacy before you travel.", P, "supply")
    b = f'<div class="wrap page"><div class="prose"><div class="fl" style="max-width:36rem"><label class="sr" for="fq">Search sightings</label>{icon("search")}<input id="fq" type="search" placeholder="Medicine, brand or suburb" autocomplete="off"></div><div data-feed="reports" data-group="1"><p class="muted">Loading sightings…</p></div><p>To have a report removed, use the <a href="/feedback">contact page</a> or email enquiries@gamsa.au.</p><p class="btns"><a class="btn" href="/supply#seen">Share a sighting</a></p></div></div>'
    write(path, p["title"], p["desc"], h + b, "v-sightings", "supply", trail=t, scripts=("forms.js",))


def pharmacy_reports():
    P = Page(link=False); path = "/pharmacy-reports"; p = PAGES[path]; t = [("/supply", "Supply today"), (path, p["title"])]
    h = head(t, p["title"], "Stock reports from registered pharmacists, newest first. Each registration number is checked on the Ahpra register before a first report shows. Stock moves quickly, so ring first.", P, "supply", "", f'<p class="btns"><a class="btn" href="#post">{icon("steth")}Post a report</a></p>')
    pick = "".join(f'<label><input type="radio" name="status" value="{v}"{" checked" if not i else ""}>{x}</label>' for i, (v, x) in enumerate((("in_stock", "In stock now"), ("low", "Low: a few packs left"), ("order", "None, but can order within a few days"), ("none", "None, and unable to order"))))
    f = ('<form class="form" id="prForm" data-form="pharmacy" novalidate><div class="row">' + field("prAhpra", "Ahpra registration number", '<input id="prAhpra" name="ahpra" required autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="PHA0001234567" maxlength="13" style="text-transform:uppercase" aria-describedby="prAhpra-h">', "Never shown on the site.") + field("prName", "Pharmacist name", '<input id="prName" name="name" required maxlength="80" autocomplete="name">')
         + '</div><div class="row">' + field("prPharm", "Pharmacy", '<input id="prPharm" name="pharmacy" required maxlength="80" autocomplete="organization">') + field("prLoc", "Suburb or postcode", '<input id="prLoc" name="suburb" required maxlength="40" autocomplete="off" placeholder="Norwood 5067">') + "</div>"
         + field("prMed", "Medicine or brand", '<input id="prMed" name="medicine" required maxlength="80" autocomplete="off" list="meds" placeholder="Estradot 50">') + f'<fieldset><legend>Stock position</legend><div class="pick">{pick}</div></fieldset>'
         + field("prNote", "Note", '<input id="prNote" name="note" maxlength="200" autocomplete="off" placeholder="3 boxes, holding one for a regular">', opt=True) + '<div class="row">' + field("prEmail", "Work email", '<input id="prEmail" name="email" type="email" maxlength="200" autocomplete="email" aria-describedby="prEmail-h">', "Only used if there is a question about your registration.", True)
         + field("prKey", "Report key", '<input id="prKey" name="key" maxlength="40" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="ABCDE-FGHJK-LMNPQ-RSTVW" style="text-transform:uppercase" aria-describedby="prKey-h">', "Sent to you after your first approved report. Leave it empty the first time.", True) + "</div>" + honeypot("prSite") + med_list("meds")
         + '<p class="small muted" data-me hidden>Your registration number, name, pharmacy, suburb and report key are remembered on this device for next time. The report itself is not. <button type="button" class="btn ghost sm" data-forget>Forget them</button></p>'
         '<p class="small muted"><strong>Stock facts only, not for promoting your pharmacy.</strong> By posting you confirm you are a registered pharmacist, or are posting with one’s permission, and that the report is accurate now. Reports expire after 14 days.</p>' + TS
         + f'<div><button class="btn" type="submit">Post report</button></div><p class="say" data-say role="status"></p>{NOJS}</form>')
    b = (f'<section class="sec" id="reports" tabindex="-1"><h2>Latest reports</h2><div data-feed="pharmacy" data-group="1"><p class="muted">Loading reports…</p></div></section>'
         f'<section class="sec" id="post" tabindex="-1"><h2>Post a report</h2><p>For pharmacists, and pharmacy staff posting on a pharmacist’s behalf. Your name, registration number and work email are stored, and only the author can see them. The pharmacy, suburb, medicine, stock position and note are public. To correct or remove a report, use the <a href="/feedback">contact page</a> or email enquiries@gamsa.au.</p>{f}</section>')
    write(path, p["title"], p["desc"], h + f'<div class="wrap page"><div class="prose">{b}</div></div>', "v-pharmacy-reports", "supply", trail=t, scripts=("forms.js",))


def feedback():
    P = Page(link=False); path = "/feedback"; p = PAGES[path]
    h = head([(path, p["nav"])], p["title"], "Spotted something wrong, out of date or missing? Tell us here. Every message is read, and mistakes are corrected as quickly as possible.", P, "about")
    pick = "".join(f'<label><input type="radio" name="topic" value="{v}"{" checked" if not i else ""}>{x}</label>' for i, (v, x) in enumerate((("wrong", "Something is wrong or out of date"), ("safety", "A safety concern about medicine information"), ("missing", "Something is missing"), ("access", "An accessibility problem"), ("other", "Something else"))))
    f = (f'<form class="form" id="fbForm" data-form="feedback" novalidate><fieldset><legend>What is it about?</legend><div class="pick">{pick}</div></fieldset><div data-safe hidden>{note("<p>This form is not watched around the clock. In an emergency, call <a href=tel:000>000</a>. For other health worries, call 1800MEDICARE on <a href=tel:1800633422>1800 633 422</a>.</p>", "warn", "warn")}</div>'
         + field("fbMsg", "Your message", '<textarea id="fbMsg" name="message" rows="6" maxlength="4000" required aria-describedby="fbMsg-h"></textarea>', "Please leave out personal health details.") + field("fbEmail", "Email", '<input id="fbEmail" name="email" type="email" maxlength="200" autocomplete="email" aria-describedby="fbEmail-h">', "Only if you would like a reply.", True) + honeypot("fbSite") + TS
         + f'<div><button class="btn" type="submit">Send</button></div><p class="say" data-say role="status"></p><p class="small muted">Messages are stored privately and never shared. No tracking cookies are used. If you cannot use this form, email <a href="mailto:enquiries@gamsa.au">enquiries@gamsa.au</a>.</p>{NOJS}</form>')
    write(path, p["title"], p["desc"], h + f'<div class="wrap page"><div class="prose">{f}</div></div>', "v-feedback", "about", trail=[(path, p["nav"])], scripts=("forms.js",))


def search():
    P = Page(link=False); path = "/search"; p = PAGES[path]
    h = head([(path, p["nav"])], "Search this site", "Every page, guide and medicine, searched on your device. What you type is not sent anywhere.", P, "about", "",
             f'<div class="fl" style="max-width:40rem;margin-top:1.25rem"><label class="sr" for="srq">Search GAMSA</label>{icon("search")}<input id="srq" type="search" placeholder="Medicine, brand or question" autocomplete="off" enterkeyhint="search"></div>')
    write(path, p["title"], p["desc"], h + '<div class="wrap page"><div class="prose"><p class="sr" id="srn" role="status"></p><div id="srout" class="srout"></div><noscript><p>The search needs JavaScript. Try the <a href="/medicines">Medicines A–Z</a> or <a href="/trans">all guides</a>.</p></noscript></div></div>', "v-search", "about", noindex=True, index=False, scripts=("search.js",))


def alerts():
    P = Page(link=False); path = "/alerts"; p = PAGES[path]; t = [("/supply", "Supply today"), (path, p["title"])]
    H = hits()
    h = head(t, p["title"], "Every medicine on this site under a current TGA shortage notice, as a feed you can subscribe to. It is rebuilt each morning.", P, "supply", f'<span>{icon("clock")}TGA records checked {esc(CHECKED)}</span>')
    f = "".join(f'<fieldset><legend>{esc(tt)}</legend>' + "".join(f'<label><input type="checkbox" name="fbm" value="{m["id"]}">{esc(short(m))}</label>' for m in D.medinfo["medicines"] if m["category"] == c) + "</fieldset>" for c, tt, _ in CLASS)
    li = "".join(f'<li><a href="/medicines/{X.MED_OF.get(r["id"], "")}"><strong>{esc(product(r))}</strong></a>: {esc(STATUS[r["status"]][1])}{esc(". " + when(r) if when(r) else "")}</li>' for r in H)
    body = (f'<section class="sec" id="subscribe" tabindex="-1"><span class="anchor" id="al-how"></span><h2>How to subscribe</h2>' + X.steps(["Tick the medicines you use below, or leave every box clear to follow them all.", "Copy the address.", "Paste it into a feed reader (Feedly, Inoreader, NetNewsWire), into Outlook under RSS Feeds, or into a Teams or Slack RSS connector."], P)
            + note("<p>New entries appear when a product’s status changes. Nothing is emailed and no account is needed. Opening the address in a browser shows the raw feed text, which is normal.</p>") + "</section>"
            f'<section class="sec" id="make" tabindex="-1"><span class="anchor" id="al-make"></span><h2>Make your own feed</h2><div class="tool" id="feedMake"><div class="fbg">{f}</div><div class="out"><p id="feedLbl" style="margin:0 0 .3rem;font-weight:700">Your feed (all medicines)</p><p style="margin:0 0 .8rem;overflow-wrap:anywhere"><code id="feedUrl">https://gamsa.au/feed.xml</code></p><button type="button" class="btn sm" id="feedCopy">{icon("copy")}<span>Copy address</span></button></div></div><p class="small muted">With special thanks to Darcy, who suggested the customisable feed.</p></section>'
            f'<section class="sec" id="current" tabindex="-1"><span class="anchor" id="al-now"></span><h2>Current alerts ({len(H)})</h2>' + (f"<ul>{li}</ul>" if li else "<p>No shortage notices today.</p>") + f'<p><a class="more" href="/supply">Full detail on Supply today{icon("arrow")}</a></p></section>')
    write(path, p["title"], p["desc"], h + layout([("subscribe", "How to subscribe"), ("make", "Make your own feed"), ("current", "Current alerts")], body), "v-alerts", "supply", trail=t, scripts=("list.js",))


# ---------- Easy Read ----------
ER_ICON = {"start": "book", "where-to-start": "people", "diy-hormones": "shield", "getting": "pharmacy", "shortage": "warn", "cost": "money", "patches-gel": "patch", "injections": "doc", "tablets": "pills", "doses": "question", "help": "phone", "helping": "people", "ally-medicines": "pills", "ally-problems": "warn", "ally-support": "speak", "warning-signs": "warn", "other-medicines": "pills", "hospital": "help", "documents": "nametag", "my-health-record": "shield"}


def er_text(t):
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(t))
    return re.sub(r"(?<![\w/@.])(www\.gamsa\.au)", r'<a href="/">\1</a>', s)


def er_rows(blocks):
    o = ""
    for b in blocks:
        x, on = "", False
        for l in b["lines"]:
            if l.startswith("- "):
                if not on: x += "<ul>"; on = True
                x += f"<li>{er_text(l[2:])}</li>"
            else:
                if on: x += "</ul>"; on = False
                x += f"<p>{er_text(l)}</p>"
        o += f'<div class="er-row">{easy_icon(b["icon"])}<div class="er-tx">{x}{"</ul>" if on else ""}</div></div>'
    return o


def words(ws): return '<dl class="er-words">' + "".join(f'<dt>{esc(w["w"])}</dt><dd>{esc(w["d"])}</dd>' for w in ws) + "</dl>"


def easy_index():
    E, path = C["easyread"], "/easy"; p = PAGES[path]
    o = f'<div class="er-cover a-guides"><div class="wrap">{crumbs([(path, p["nav"])])}<h1 tabindex="-1">{esc(E["title"])}</h1><p class="er-sub">Short guides in easy to read words, with pictures. Pick the one you need.</p></div></div><div class="wrap">'
    for a, t, i, old in (("you", "For you", "for-you", "er-you"), ("allies", "For family, friends and carers", "for-helpers", "er-allies")):
        o += f'<section class="sg" id="{i}" tabindex="-1"><span class="anchor" id="{old}"></span><h2>{t}</h2><ul class="er-list">' + "".join(f'<li><a class="card" href="/easy/{g["id"]}">{easy_icon(ER_ICON.get(g["id"], "book"))}<span><span class="t">{esc(g["title"])}</span><span class="d">{esc(g["subtitle"])}</span></span></a></li>' for g in E["guides"] if g.get("audience", "you") == a) + "</ul></section>"
    o += f'<section class="er er-sec" id="word-list" tabindex="-1"><h2>Word list</h2><p>Words written in <b>bold</b> in the guides are explained here.</p>{words(E["wordlist"])}</section></div>'
    write(path, p["title"], p["desc"], o, "v-easy", "guides", trail=[(path, p["nav"])])


def easy_guide(g):
    E, path = C["easyread"], "/easy/" + g["id"]; d = g.get("checked") or g.get("updated")
    full = next((f'<a class="btn ghost" href="{k}">The full page</a>' for k, v in EASY_OF.items() if v == g["id"]), "")
    act = (f'<div class="btns no-print"><button type="button" class="btn" data-listen>{icon("listen")}Listen to this guide</button><button type="button" class="btn ghost" data-print>{icon("print")}Print or save as PDF</button>{full}<a class="btn ghost" href="/easy">All Easy Read guides</a></div>')
    o = (f'<div class="er-cover a-guides"><div class="wrap">{crumbs([("/easy", "Easy Read guides"), (path, g["title"])])}<h1 tabindex="-1">{esc(g["title"])}</h1><p class="er-sub">{esc(g["subtitle"])}</p>' + ('<p class="er-upd">Draft, waiting for the pharmacist’s review</p>' if g.get("draft") else f'<p class="er-upd">Last checked {day(d)}</p>' if d else "") + f"{act}</div></div>"
         '<div class="wrap er"><section class="er-sec no-print" aria-label="Help with this guide"><div class="er-row" style="background:var(--ac-s)">' + easy_icon("help") + '<div class="er-tx"><p>You can ask someone to help you read this guide.</p><p>You can press <b>Listen to this guide</b> to hear it read out.</p><p>If you need an interpreter, ring TIS National on <b>131 450</b>. It is free.</p></div></div></section>')
    if g.get("draft"): DRAFTS.append(path); o += draft_box()
    for s in g["sections"]:
        f = D._FIGS.get(s["figure"]) if s.get("figure") else None
        o += f'<section class="er-sec"><h2>{esc(s["h"])}</h2>{er_rows(s["blocks"])}' + (f["er"].replace("gfU", "gfer" + re.sub(r"[^a-z]", "", g["id"])) if f else "") + "</section>"
    lines = [l for s in g["sections"] for b in s["blocks"] for l in b["lines"]]
    ws = [w for w in E["wordlist"] if any(re.search(r"\*\*" + re.escape(w["w"]) + r"[a-z]*\*\*", l, re.I) for l in lines)]
    if ws: o += f'<section class="er-sec"><h2>Word list</h2>{words(ws)}</section>'
    o += act + "</div>"
    desc = g["title"] + " — " + g["subtitle"] + ". An Easy Read guide in short sentences with pictures."
    write(path, g["title"] + " (Easy Read)", desc, o, "v-easy-guide", "guides", trail=[("/easy", "Easy Read guides"), (path, g["title"])])


# ---------- hubs ----------
def hub_cards(rs): return grid([page_card(r) if isinstance(r, str) else card(r[0], r[1], r[2], r[3]) for r in rs], "hub")


def trans():
    path = "/trans"; p = PAGES[path]; P = Page(link=False)
    h = head([(path, "Guides")], "Your medicines, in plain language", "Everything written for the person taking the medicine: what each one does, what it costs, how to use it, and whether your pharmacy can get it.", P, "guides")
    o = '<ul class="grid hub top3">' + "".join(card(*x) for x in (("/medicines", "Look up your medicine", "One page for each: how to use it, side effects, blood tests, cost and supply.", "pill"), ("/supply", "Check supply today", f"Which medicines are hard to get. Checked {CHECKED}.", "box"), ("/where-to-start", "Thinking of starting?", PAGES["/where-to-start"]["line"], "sprout"))) + "</ul>"
    cols = {c["h"]: list(c["l"]) for c in L.MENU[0]["cols"]}
    cols["Other formats"].append(("/explore", "This site in 3D", "A 3D map with every page set out in rooms.", "cube"))
    two = [h for h in cols if len(cols[h]) == 2]; rest = [h for h in cols if h not in two]   # groups of two sit side by side
    o += '<div class="hubs">' + "".join(f'<section class="sg{" half" if h in two else ""}"><h2>{esc(h)}</h2>{hub_cards(cols[h])}</section>' for h in rest[:2] + two + rest[2:]) + "</div>"
    write(path, p["title"], p["desc"], h + f'<div class="wrap">{o}</div>', "v-trans", "guides", trail=[(path, "Guides")])


def allies():
    path = "/allies"; p = PAGES[path]; P = Page(link=False)
    h = head([(path, p["title"])], "Supporting someone on hormone therapy", "What the medicines are, what tends to go wrong in practice, and how to help with the medicines side without taking over.", P, "family")
    o = f'<section class="sg a-family" style="margin-top:2rem"><h2>Start with these</h2>{hub_cards(["/ally-guide", "/parents", "/terminology"])}</section>'
    o += '<section class="sg a-family"><h2>Easy Read, for helpers</h2>' + hub_cards(["/easy/" + g["id"] for g in C["easyread"]["guides"] if g.get("audience") == "allies"]) + "</section>"
    o += f'<section class="sg a-family"><h2>Useful for both of you</h2><ul class="dls">{dl_card("/allies/pharmacy-visit-checklist.pdf", "Pharmacy visit checklist", "What to take, what to ask, and what to do if the medicine is out of stock.")}</ul>{hub_cards(["/supply", "/costs", "/resources"])}</section>'
    write(path, p["title"], p["desc"], h + f'<div class="wrap">{o}</div>', "v-allies", "family", trail=[(path, p["title"])])


def clinicians():
    path = "/clinicians"; p = PAGES[path]; P = Page(link=False)
    h = head([(path, "Clinicians")], p["title"], "The tools behind the patient pages: prescribing and monitoring references, PBS Authority wording, a training package for the long-acting testosterone injection, and a stock register for pharmacists.", P, "clin")
    tu = "/clinicians/testosterone-undecanoate-im-"
    o = f'<section class="sg" style="margin-top:2rem"><h2>Prescribing and monitoring</h2>{hub_cards(["/starting-hormones", "/clinician-guide", ("/clinician-guide#monitoring-schedule", "Monitoring schedule", "Baseline, first year and ongoing monitoring for both hormone paths in one table.", "calplus"), "/monitoring", "/doses", ("/costs/authority", "PBS Authority explained", "How testosterone scripts are worded, and who can write them.", "clip")])}</section>'
    o += f'<section class="sg"><h2>At the counter</h2>{hub_cards(["/pharmacy-reports", "/alerts", "/supply"])}</section>'
    o += '<section class="sg" id="to-print" tabindex="-1"><h2>To print or save</h2><h3>PBS and practice</h3><ul class="dls">' + dl_card("/clinicians/pbs-authority-wording-card.pdf", "PBS Authority wording card", "How PBS testosterone scripts are worded, and what to say at the counter.") + dl_card("/guides/inclusive-environment.pdf", "Inclusive environment checklist", "Practical checks for clinics and pharmacies.") + "</ul>"
    o += "<h3>Long-acting testosterone injection (testosterone undecanoate)</h3><ul class=\"dls\">" + "".join(dl_card(tu + f, t, d) for f, t, d in (("sop-and-training-guide.pdf", "SOP and training guide", ""), ("treatment-room-card.pdf", "Treatment-room card", "One page for the wall."), ("competency-checklist.pdf", "Competency checklist", ""), ("adverse-event-form.pdf", "Adverse event form", "For POME and anaphylaxis."), ("clinic-audit-tool.pdf", "Clinic audit tool", ""), ("after-injection-handout.pdf", "After-injection handout", "To give patients: what is normal, when to ring 000, and the next dose."), ("training-package.zip", "The whole package", "Every file above in one download."))) + "</ul></section>"
    write(path, p["title"], p["desc"], h + f'<div class="wrap">{o}</div>', "v-clinicians", "clin", trail=[(path, "Clinicians")])


def changes():
    path = "/changes"; p = PAGES[path]; P = Page(link=False); by = {}
    for e in C["changes"]: by.setdefault(e["date"], []).append(e)
    h = head([(path, p["nav"])], p["title"], "Dated changes to the information on this site, newest first.", P, "about")
    nm = lambda r: "3D map" if r == "/explore" else (HUB_NAME.get(r) or PAGES[r]["nav"]) if r in PAGES else short(MEDS[r.split("/")[-1]]) if r.startswith("/medicines/") and r.split("/")[-1] in MEDS else next((g["title"] + " (Easy Read)" for g in C["easyread"]["guides"] if "/easy/" + g["id"] == r), None) or (C[next(k[3] for k in D.SPL[KIDS[r]]["kids"] if k[0] == r)]["title"] if r in KIDS else r)
    def item(e):
        """A long entry shows its first sentence or two; the rest, and a long list of pages, opens on a tap."""
        t = e["text"]; pp = e.get("pages") or []; on = '<span class="meta">On: ' + ", ".join(f'<a href="{esc(r)}">{esc(nm(r))}</a>' for r in pp) + "</span>" if pp else ""
        ss = re.split(r"(?<=[.!?])\s+(?=[A-Z])", t); n = 1
        while n < len(ss) and len(" ".join(ss[:n]).split()) < 14: n += 1
        long = len(t.split()) >= 45 and n < len(ss); fold_ = lambda w, x: f' <details class="rest"><summary>{w}<span class="sr"> about this change</span></summary>{x}</details>'
        if long: return f'<li>{P(" ".join(ss[:n]))}' + fold_("More", P(" ".join(ss[n:])) + " " + on) + "</li>"
        return f"<li>{P(t)}" + (fold_(f"{len(pp)} pages", on) if len(pp) > 3 else " " + on if on else "") + "</li>"
    lst = lambda ds: '<ol class="chg">' + "".join(f'<li><h3>{day(d, True)}</h3><ul>' + "".join(item(e) for e in by[d]) + "</ul></li>" for d in ds) + "</ol>"
    new, months, items = list(by)[:4], {}, [("latest", "Latest")]   # the newest four days are open, older ones fold by month
    for d in list(by)[4:]: months.setdefault(d[:7], []).append(d)
    o = f'<section class="sec" id="latest" tabindex="-1"><h2>Latest</h2>{lst(new)}</section>'
    for mth, ds in months.items():
        t = ("Earlier in " if any(d[:7] == mth for d in new) else "") + datetime.date.fromisoformat(mth + "-01").strftime("%B %Y"); idn = slug(t.replace("Earlier in ", "")); items.append((idn, t)); inner = lst(ds)
        o += fold(f"{t} <span class=count>{sum(len(by[d]) for d in ds)}</span>", inner, idn, "h2")
    write(path, p["title"], p["desc"], h + layout(items, o), "v-changes", "about", trail=[(path, p["nav"])])


# ---------- home ----------
def mine_box():
    """Empty until site.js finds saved medicines on this device; it then lists them with today's supply."""
    now = {m["id"]: [STATUS.get(s, STATUS["unverified"])[0], w or STATUS.get(s, STATUS["unverified"])[1]] for m in D.medinfo["medicines"] for s, w in [X.med_label(m)]}
    return f'<section id="mine" class="mine" aria-labelledby="mine-h" hidden data-now="{esc(json.dumps(now, ensure_ascii=False, separators=(",", ":")))}"><div class="mine-t"><h2 id="mine-h">Your medicines</h2><button type="button" class="linkish" data-unsave>Clear this list</button></div><ul></ul><p class="small muted">Saved on this device only. Supply checked {esc(CHECKED)}.</p></section>'


def home():
    """The front page: the drawing, the ribbon (src/js/home.js) and the guide cards of the first design, with the tasks, medicine list and tools set out as in the menus."""
    live = [r for r in hits() if r["status"] != "discontinued"]; G = affected(live); li = ""
    for k, rs in G[:5]:
        m = MEDS.get(k); s, words = X.med_label(m) if m else (rs[0]["status"], STATUS[rs[0]["status"]][1])
        li += f'<li><a href="/medicines/{k}#supply"><span>{esc(short(m)) if m else esc(rs[0]["brand"])}</span>{st(s, words)}</a></li>'
    rest = len(G) - 5
    today = ('<section class="today" aria-labelledby="td"><h2 id="td">Supply today</h2>' + (f"<ul>{li}</ul>" if li else "<p>No shortage notices today.</p>")
             + f'<div class="today-f"><a class="more" href="/supply">{"See all, and " + str(rest) + " more" if rest > 0 else "See every medicine"}{icon("arrow")}</a><p>TGA records checked {esc(CHECKED).replace(' ', chr(160))}</p></div></section>')
    hero = ('<section class="hero"><div class="wrap hero-in"><div class="hero-t"><h1 tabindex="-1">Your medicines, clearly explained.</h1>'
            '<p class="lede">What is in stock, what it costs, how to use it and what to watch for.</p>'
            '<p class="ours"><span>For our community, and the people who care, prescribe and dispense.</span></p>'
            f'<a class="hs" href="/search" data-open="search">{icon("search")}<span class="t">Medicine, brand or question</span><span class="go">Search</span></a>'
            '<ul class="try"><li>Popular</li>' + "".join(f'<li><a href="{h}">{t}</a></li>' for h, t in (("/medicines/estradiol-patches", "Patches"), ("/medicines/testosterone-undecanoate", "Reandron"), ("/costs/paying-less#the-safety-net", "Safety Net"), ("/monitoring", "Blood tests"))) + "</ul></div>"
            f'<div class="shelf"><div class="hero-a">{(D.R/"src/home-art.svg").read_text().strip()}</div>{today}</div></div></section>')
    six = '<section class="lift" aria-labelledby="need"><h2 class="sr" id="need">What do you need today?</h2><ul class="six" id="tasks">' + "".join(card(*x[:4], cls="a-" + x[4]) for x in (
        ("/where-to-start", "I want to start hormones", "The first steps, the first visit and your first script.", "sprout", "guides"), ("/supply", "My medicine is out of stock", "What is short right now, and what your pharmacist can do.", "box", "supply"),
        ("/costs", "What will it cost?", "PBS prices, the Safety Net and ways to pay less.", "wallet", "meds"), ("/using", "How do I use it?", "Patches, gel, injections, tablets and implants.", "patch", "meds"),
        ("/monitoring", "What do my blood tests mean?", "Which tests, when, and how to read the results.", "tube", "clin"), ("/pharmacy", "I need help at the pharmacy", "Running out, scripts, and the name on your label.", "store", "family"))) + "</ul>" + mine_box() + "</section>"
    def path(area, ic, t, d, btn, links):
        return (f'<div class="a-{area}"><span class="ic">{icon(ic)}</span><h3>{t}</h3><p>{d}</p><a class="more" href="{btn[0]}">{btn[1]}{icon("arrow")}</a><ul>'
                + "".join(f'<li><a href="{h}"' + (" download" if h.endswith(".pdf") else "") + f">{x}</a></li>" for h, x in links) + "</ul></div>")
    guides = ('<section class="hsec" aria-labelledby="guides-h"><h2 id="guides-h">Guides</h2><div class="paths">'
              + path("meds", "pill", "Your medicines", "What they are, what they cost and how to use them.", ("/trans", "All guides"), [(r, PAGES[r]["nav"]) for r in ("/where-to-start", "/doses", "/interactions", "/warning-signs", "/costs", "/monitoring")] + [("/easy", "Easy Read guides")])
              + path("supply", "box", "Supply", "What is short today, and where people have found stock.", ("/supply", "Shortages"), [("/sightings", "Stock seen by the community"), ("/pharmacy-reports", "Reported by pharmacists"), ("/pharmacy", "If you are running out"), ("/alerts", "Shortage alerts (feed)")])
              + path("family", "users", "Family &amp; carers", "How to help with someone’s medicines without taking over.", ("/allies", "Start here"), [("/ally-guide", "Helping an adult"), ("/parents", "Parents and carers of under-18s"), ("/terminology", "Words and terms"), ("/easy#for-helpers", "Easy Read for helpers"), ("/allies/pharmacy-visit-checklist.pdf", "Pharmacy visit checklist (PDF)")])
              + path("clin", "steth", "Clinicians", "For prescribers, nurses and pharmacists: references and training tools.", ("/clinicians", "Start here"), [("/starting-hormones", "Starting hormones: a GP guide"), ("/clinician-guide", "Clinician reference"), ("/clinician-guide#monitoring-schedule", "Monitoring schedule"), ("/medicines/testosterone-undecanoate#injection-training", "Injection training package"), ("/clinicians/pbs-authority-wording-card.pdf", "PBS Authority wording card (PDF)")])
              + "</div></section>")
    def rows(c): return "".join(f'<li><a href="/medicines/{m["id"]}">{dot(m)[0]}<span>{esc(short(m))}<span class="sr">: {esc(dot(m)[1])}</span></span></a></li>' for m in D.medinfo["medicines"] if m["category"] == c and not combined(m))
    kind = lambda ic, t, body, cls="": f'<div class="kind{cls}"><h3><span class="ic">{icon(ic)}</span>{esc(t)}</h3>{body}</div>'
    kinds = (kind("patch", "Oestrogen", f'<ul>{rows("oestrogen")}<li><a href="/medicines#combined"><span class="dot d-none"></span><span>Oestrogen with a progestogen</span></a></li></ul>')
             + kind("bottle", "Testosterone", f'<ul>{rows("testosterone")}</ul>')
             + kind("shield", "Blockers and progesterone", f'<ul>{rows("anti-androgen")}{rows("gnrh-analogue")}{rows("progestogen")}</ul>') + kind("plus", "Used alongside", f'<ul>{rows("adjunct")}</ul>', " wide"))
    meds = (f'<section class="hsec" aria-labelledby="find"><div class="band-h"><div><h2 id="find">Find your medicine</h2><p>Every medicine has its own page. The marker shows today’s supply.</p></div><a class="more" href="/medicines">Medicines A–Z{icon("arrow")}</a></div><div class="kinds">{kinds}</div>'
            '<ul class="key"><li><span class="dot"></span>No problem reported</li><li><span class="dot d-amber"></span>Some brands or strengths affected</li><li><span class="dot d-red"></span>In short supply</li><li><span class="dot d-grey"></span>Ask your pharmacist</li></ul></section>')
    tools = ('<section class="hsec" aria-labelledby="tools"><div class="band-h"><div><h2 id="tools">Handy tools</h2><p>They work on your device. Nothing you enter is sent anywhere.</p></div></div>' + X.grid3([
        card("/costs/at-the-counter#calc", "What will I pay?", "Work out the cost of a script, with or without a concession card.", "coins"), card("/using#planner", "When is my next dose?", "Plan patch changes and injection dates, and add discreet reminders.", "calplus"),
        card("/interactions#look-up", "Can I take these together?", "Look up another medicine, supplement or drug next to your hormones.", "blend"), card("/downloads", "Guides to print", "Checklists, logs and blood test guides.", "print"), card("/questions", "Common questions", "Short answers to what people ask most.", "help"),
        card("https://transhealthsa.com/directory/", "Find a prescriber", "The Trans Health SA directory (another website).", "mappin")]) + "</section>")
    x3 = ('<section class="hsec" aria-label="3D map"><a class="x3d" href="/explore"><img src="/explore/thumb.webp" width="640" height="360" alt="" loading="lazy"><span><b>Explore this site in 3D</b><span>A 3D map of this website, with every page set out in rooms. Cap the capsule shows you round.</span></span>' + icon("arrow") + "</a></section>")
    trust = ('<section class="hsec rely" aria-labelledby="rely"><h2 class="sr" id="rely">Why you can rely on it</h2><ul class="trust">' + "".join(f'<li>{icon(i)}<span><b>{t}</b><span>{d}</span></span></li>' for i, t, d in (
        ("steth", "Written by a pharmacist", "Theodore South, BPharm (Hons), registered in South Australia. <a href=\"/about\">About GAMSA</a>"), ("book", "Sources on every page", "Australian product information, the AusPATH standards of care, the TGA and the PBS."), ("refresh", "Kept current", f"Supply checked {esc(CHECKED)}. PBS prices checked {esc(D._prem['checkedAt'])}. <a href=\"/changes\">What’s changed</a>"),
        ("shield", "Private and independent", "No ads, no account, no tracking cookies, no payment from medicine companies. <a href=\"/privacy\">Privacy</a>"))) + "</ul></section>")
    sc = [{"@context": "https://schema.org", "@graph": [dict(L.ORG, **{"@id": L.SITE + "/#org"}), {"@type": "WebSite", "name": L.ORG["name"], "url": L.SITE + "/", "inLanguage": "en-AU", "publisher": {"@id": L.SITE + "/#org"}}]}]
    write("/", PAGES["/"]["title"], L.BASE_DESC, hero + '<div class="wrap">' + six + guides + meds + tools + x3 + trust + "</div>", "v-home", "meds", schemas=sc, scripts=["home.js"], cls="home")


def not_found():
    b = ('<div class="ph"><div class="wrap"><h1 tabindex="-1">That page isn’t here</h1><p class="lede">The address may have changed, or have a typing mistake in it. Nothing is wrong with your device.</p>'
         f'<a class="hs" style="margin-top:1.5rem;border:1.5px solid var(--line-2);box-shadow:none" href="/search" data-open="search">{icon("search")}<span class="t">Medicine, brand or question</span><span class="go">Search</span></a></div></div><div class="wrap page">' + grid([page_card(r) for r in ("/medicines", "/supply", "/trans", "/allies", "/clinicians", "/feedback")]) + "</div>")
    desc = L.where_desc("This page could not be found.")
    OUT["/404"] = L.page("/404", "Page not found", desc, b, view="v-404", schemas=(), noindex=True)


def build():
    home()
    for r, p in PAGES.items():
        if p["key"] and p["key"] in C: guide(r)
        for k in (D.SPL.get(r) or {}).get("kids", []): guide(k[0])
    az(); supply(); sightings(); pharmacy_reports(); alerts(); feedback(); search(); trans(); allies(); clinicians(); changes(); easy_index()
    for m in D.medinfo["medicines"]: medicine(m)
    for g in C["easyread"]["guides"]: easy_guide(g)
    not_found()
