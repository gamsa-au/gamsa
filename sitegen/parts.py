"""The pieces pages are made of: sections, tables, boxes, cards, supply lines, the PBS table, figures, references."""
import datetime, re
from . import data as D
from .assets import icon
from .text import FILE_RX, Page, day, esc, file_meta, first, href, plain, references, sentence, slug  # noqa: F401  (pages.py uses them from here)

# ---------- supply ----------
STATUS = {"shortage": ("red", "Short supply", "warn"), "limited": ("amber", "Limited supply", "warn"), "delisting": ("amber", "Funding change", "coins"),
          "discontinued": ("stop", "Discontinued", "ban"), "in_supply": ("green", "No problem reported", "check"), "unverified": ("grey", "Not checked yet", "help")}
SAY = {"shortage": "In short supply across Australia. Your pharmacy may need to order it in, or supply an approved alternative.",
       "limited": "Supply of this one is limited. Speak with your pharmacist early so they can track down stock for you, rather than leaving it to the last day.",
       "delisting": "Still made, but how it is subsidised is changing. Ask your prescriber what that means for what you pay.",
       "discontinued": "No longer supplied in Australia. You will need a different brand or medicine. Speak with your prescriber.",
       "unverified": "Our daily check of the TGA’s records has not confirmed the supply of this one yet. Ask your pharmacist."}
RANK = {"discontinued": 4, "shortage": 3, "limited": 2, "delisting": 2, "unverified": 1, "in_supply": 0}
HIT = ("shortage", "limited", "delisting", "discontinued")
ROWS = {r["id"]: r for r in D.meds["medicines"]}
MED_OF = {sid: m["id"] for m in D.medinfo["medicines"] for sid in m.get("supplyIds") or []}
MEDS = {m["id"]: m for m in D.medinfo["medicines"]}
CHECKED = str(D.meds.get("generatedAt", ""))


def st(status, label=None):
    c, l, i = STATUS.get(status, STATUS["unverified"])
    return f'<span class="st st-{c}">{icon(i)}{esc(label or l)}</span>'


def rows_of(m): return [ROWS[s] for s in m.get("supplyIds") or [] if s in ROWS]


def med_status(m):
    """-> (worst current status or None, True when only some brands or strengths are affected)."""
    rows = rows_of(m); live = [r for r in rows if r.get("status") != "discontinued"] or rows
    if not live: return None, False
    top = max(live, key=lambda r: RANK.get(r.get("status"), 1))["status"]
    return top, top in HIT and any(r.get("status") not in HIT for r in live)


def med_label(m):
    """The status in a few honest words: a medicine is not "short" because one brand of four is. -> (status for its colour, words)"""
    s, some = med_status(m)
    if not s: return "unverified", "Ask your pharmacist"
    if not some or s == "delisting": return s, STATUS[s][1]
    live = [r for r in rows_of(m) if r.get("status") != "discontinued"]; by = {}
    for r in live: by.setdefault(stem(r), []).append(r.get("status") in ("shortage", "limited"))
    hit = [k for k, v in by.items() if any(v)]; word = "short" if s == "shortage" else "limited"
    c = "shortage" if s == "shortage" and len(hit) * 2 > len(by) else "limited"
    return c, (f"{len(hit)} of {len(by)} brands {word}" if all(all(by[k]) for k in hit) else f"Some strengths {word}")


def dot(m):
    s, words = med_label(m); c = STATUS[s][0]
    return f'<span class="dot {dict(red="d-red", amber="d-amber", green="", stop="d-red").get(c, "d-grey")}"></span>', words


def back(r):
    e = r.get("expectedReturn")
    return re.sub(r"\b0(\d) ", r"\1 ", e) if r.get("status") in ("shortage", "limited") and e and e != "—" else ""


def expected(r):
    q = re.search(r"shortage is expected from (.+)$", r.get("statusLabel") or "")
    return ("Shortage expected from " + q[1] + (" to " + r["expectedReturn"] if r.get("expectedReturn") and r["expectedReturn"] != "—" else "")) if q else ""


def when(r):
    """One short line about a product's supply."""
    if (x := expected(r)): return x
    if r.get("status") == "delisting": return r.get("statusLabel") or ""
    b = back(r)
    if not b: return ""
    if "not returning" in b.lower(): return "Not returning"
    if (q := re.match(r"TGA estimate (\d.*?\d{4})(?:;\s*(.+))?$", b)): return f"The TGA’s estimate for its return is {q[1]}" + (f": {q[2]}" if q[2] else "")
    return "Expected back around " + b if re.search(r"\d{4}", b) else b[0].upper() + b[1:]


_AMT = re.compile(r"^((?:[\d.,]+\s*(?:mg|mcg|%)?\s*(?:/|to|\+)\s*)*[\d.,]+\s*(?:mg|mcg|%)(?:/[\d.]*\s*(?:mL|24h))?)\s*(.*)$")


def stem(r):
    """The brand without its strength: 'Estradot 50' -> 'Estradot'. Big numbers ('Reandron 1000', 'Sustanon 250') are part of the name."""
    b = r.get("brand") or r.get("genericName") or ""; q = _AMT.match(r.get("strengthLabel") or "")
    n = re.match(r"[\d.]+", q[1]) if q else None
    return re.sub(r"\s+" + re.escape(n[0]) + r"\s*(?:mg|mcg)?$", "", b) if n and float(n[0]) < 200 else b


def product(r):
    b, s, g = r.get("brand") or r.get("genericName") or "", r.get("strengthLabel") or "", (r.get("genericName") or "").lower()
    s = re.sub(r"^" + re.escape(g) + r"(?: acetate| valerate)?[,\s]*", "", s, flags=re.I) if g else s
    b2 = re.sub(r"(\d)(mg|mcg)$", r"\1 \2", b)
    if not s or s.lower() in b.lower(): return b2
    q, st_ = _AMT.match(s), stem(r)
    if q and re.sub(r"\s", "", q[1].lower()) in re.sub(r"\s", "", b.lower()): return f"{b2} {q[2]}".strip()    # the amount is already in the name
    return f"{st_} {s}" if q and st_ != b else f"{b2}, {s}"


def merged(rows):
    """Products of one brand with the same status and date share a line: [(name, one of the rows, how many)]."""
    by, order = {}, []
    for r in rows:
        k = (stem(r), r.get("status"), when(r), (_AMT.match(r.get("strengthLabel") or "") or ["", "", r["id"]])[2])
        if k not in by: by[k] = []; order.append(k)
        by[k].append(r)
    out = []
    for k in order:
        L = sorted(by[k], key=lambda r: D._nat(r.get("strengthLabel")))
        if len(L) == 1: out.append((product(L[0]), L[0], 1)); continue
        am = [_AMT.match(r["strengthLabel"])[1] for r in L]; unit = re.sub(r"^[\d.,]+\s*", "", am[-1])
        nums = [re.match(r"[\d.,]+", a)[0] for a in am] if all(re.sub(r"^[\d.,]+\s*", "", a) == unit for a in am) else am
        out.append((f"{k[0]} {', '.join(nums[:-1])} and {nums[-1]} {unit} {k[3]}" + ("es" if k[3].endswith("patch") else "s" if k[3] else ""), L[0], len(L)))
    return out


# ---------- words ----------
def tidy(rows):  # noqa: D103
    return [r for r in rows if r]


def ul(items, P, cls=""):
    return f"<ul{' class=' + chr(34) + cls + chr(34) if cls else ''}>" + "".join(f"<li>{P(x)}</li>" for x in items) + "</ul>" if items else ""


def note(html, kind="", ic="info"):
    return f'<div class="note{" " + kind if kind else ""}">{icon(ic)}<div>{html}</div></div>'


FLAG = {"never": ("red", "ban", "Never together"), "avoid": ("red", "ban", "Do not use"), "ok": ("green", "ok", "Fine together")}      # a row's "v" key: the answer, as a label before the words


def table(t, P, cls="", caption="", num=()):
    head = t["head"]      # " || " inside a cell makes it a short list
    stack = t.get("stack", len(head) > 2)
    h = "".join(f'<th scope="col"{" class=num" if i in num else ""}>{P(x, auto=False)}</th>' if x else "<td></td>" for i, x in enumerate(head))
    b, find = "", t.get("find")
    for r in t["rows"]:
        at = flag = ""
        if isinstance(r, dict):
            if r.get("v"): flag = '<span class="st st-{}">{}{}</span> '.format(FLAG[r["v"]][0], icon(FLAG[r["v"]][1]), FLAG[r["v"]][2])
            at = f' data-k="{" ".join(r["k"])}" data-s="{esc((plain(r["r"][0]) + " " + r.get("w", "")).lower())}"'; r = r["r"]
        b += f"<tr{at}>" + "".join((f'<th scope="row">{P(c)}</th>' if not i else f'<td{" class=num" if i in num else ""} data-l="{esc(plain(head[i]))}">{flag if i == len(head) - 1 else ""}{ul(c.split(" || "), P, "cell") if " || " in str(c) else P(c)}</td>') for i, c in enumerate(r)) + "</tr>"
    if t.get("cls"): cls = (cls + " " + t["cls"]).strip()
    if len(head) == 4 and not num: cls = (cls + " n4").strip()
    return (finder(find, len(t["rows"]), P) if find else "") + (f'<div class="tblw" role="region" tabindex="0" aria-label="{esc(caption) if caption else "%TABLE%"}"><table class="tbl{" stk" if stack else ""}{" " + cls if cls else ""}">'
            + (f"<caption>{esc(caption)}</caption>" if caption and t.get("caption", True) else "") + f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>")


def finder(f, n, P):
    """The search box and buttons that narrow the table under them (src/js/list.js). Without JavaScript the whole table shows."""
    chips = "".join(f'<li><button type="button" class="chip" id="take-{k}" data-f="{k}" aria-pressed="false">{esc(t)}</button></li>' for k, t in f["chips"])
    return (f'<div class="tool finder no-print" data-finder data-n="{n}" hidden><div class="fl"><label class="sr" for="fi-q">{esc(f["label"])}</label>{icon("search")}<input id="fi-q" type="search" placeholder="{esc(f["label"])}" autocomplete="off"></div>'
            f'<p class="lab" id="fi-l">{esc(f["chipsLabel"])}</p><ul class="chips" aria-labelledby="fi-l">{chips}</ul><div class="say" data-none hidden>{P(f["none"], auto=False)}</div><p class="fi-n"><span class="muted" data-count role="status"></span><button type="button" class="btn ghost sm" data-all hidden>Show all {n}</button></p></div>')


def figure(f, uid, cap=None):
    """A diagram from figures.py. Its ids are made unique on the page; the caption comes from the content file."""
    if not f: return ""
    x = f["html"].replace("gfU", "gf" + re.sub(r"[^a-z0-9]", "", uid.lower()))
    if cap is not None: x = re.sub(r"<figcaption>.*?</figcaption>", lambda m: f"<figcaption>{cap}</figcaption>", x, flags=re.S)
    if "gf-plain" not in x.split(">", 1)[0]:   # a drawing, not only words
        x = re.sub(r"(<figure\b[^>]*>)", r'\1<button type="button" class="fz" data-zoom>' + icon("zoom") + "Enlarge</button>", x, count=1)
    return x


def fig_by_id(i): return next((dict(f, id=i) for f in [D._FIGS.get(i)] if f), None)


def dl_card(u, t, d=""):
    u = href(u); m = file_meta(u)
    ic = "package" if u.endswith(".zip") else "file"
    ext = u.startswith("http")
    a = ' target="_blank" rel="noopener"' if ext else " download"
    return (f'<li><a class="dl" href="{esc(u)}"{a}><span class="ic">{icon(ic)}</span><span><b>{esc(t)}</b>'
            + (f'<span class="d">{esc(d)}</span>' if d else "") + (f'<span class="meta">{esc(m)}</span>' if m else "") + f"</span>{icon('ext' if ext else 'dl')}</a></li>")


def downloads(L, P):
    out, run = "", ""
    for x in L:
        if x.get("u"): run += dl_card(x["u"], x["t"], x.get("d", ""))
        elif x.get("items"):
            if run: out += f'<ul class="dls">{run}</ul>'; run = ""
            out += f'<h3>{esc(x["t"])}</h3>' + (f'<p>{P(x["d"])}</p>' if x.get("d") else "") + '<ul class="dls">' + "".join(dl_card(y["u"], y["t"], y.get("d", "")) for y in x["items"]) + "</ul>"
        elif x.get("link"):
            if run: out += f'<ul class="dls">{run}</ul>'; run = ""
            out += f'<p><a class="more" href="{esc(href(x["link"]))}">{esc(x["t"])}{icon("arrow")}</a></p>'
    return out + (f'<ul class="dls">{run}</ul>' if run else "")


def card(h, t, d="", ic="", extra="", cls=""):
    return (f'<li><a class="card{" " + cls if cls else ""}" href="{esc(href(h))}"' + (" download" if FILE_RX.search(h) else "") + ">" + (f'<span class="ic">{icon(ic)}</span>' if ic else "")
            + f'<span><span class="t">{esc(t)}</span>' + (f'<span class="d">{esc(d)}</span>' if d else "") + extra + "</span></a></li>")


def grid(cards, cls=""): return f'<ul class="grid{" " + cls if cls else ""}">' + "".join(cards) + "</ul>"


def grid3(cards): return grid(cards, "g3")     # three across, two on a phone


def fold(title, body, idn="", tag="h3", cls="", open_=False):
    return (f'<details class="fold{" " + cls if cls else ""}"' + (f' id="{idn}"' if idn else "") + (" open" if open_ else "") + f'><summary><{tag}>{title}</{tag}>{icon("chev", "chev")}</summary><div class="fold-b">{body}</div></details>')


def urgent(lead, items, P, kind="", ic="phone"):
    if not items: return ""
    return f'<div class="urgent{" " + kind if kind else ""}"><p class="urgent-h">{icon(ic)}<span>{P(lead, auto=False)}</span></p><div class="urgent-b">{ul(items, P)}</div></div>'


AFTER_HOURS = '<p class="meta">Clinic closed? Call 1800MEDICARE on <a href="tel:1800633422">1800 633 422</a>, any time, day or night. It is free, and a nurse can tell you where to go.</p>'


def steps(items, P, pics=None):
    pics = pics or []
    li = ""
    for i, x in enumerate(items):
        if isinstance(x, dict): t = f'<b class="sh">{P(x["t"], auto=False)}</b>' + (f'<span class="sd">{P(x["d"])}</span>' if x.get("d") else "")
        else: t = P(x)
        li += f"<li><div>{t}</div>" + (f'<span class="gf">{pics[i]}</span>' if i < len(pics) else "") + "</li>"
    return f'<ol class="steps{" pics" if pics else ""}">{li}</ol>'


def do_dont(do, dont, P):
    if not (do or dont): return ""
    a = f'<div><h3>Do</h3>{ul(do, P)}</div>' if do else ""
    b = f'<div class="no"><h3>Do not</h3>{ul(dont, P)}</div>' if dont else ""
    return f'<div class="do">{a}{b}</div>'


# ---------- PBS prices ----------
_num = lambda x: float(re.sub(r"[^\d.]", "", str(x)) or 0)
PRICES = D._prem.get("items") or {}


def pbs_codes(texts):
    """PBS item numbers named in the text, in order: [(code, label)]. The label is blank when only the number is given."""
    out = []
    for t in texts:
        for c in re.findall(r"\b\d{4,5}[A-Z]\b", str(t)):
            if c in PRICES and c not in [x[0] for x in out]: out.append((c, ""))
    return out


def pbs_table(codes, P):
    """The PBS items on a page, with what a general patient pays (data/premiums.json, read from the PBS each month)."""
    also = [f"{t} (item {c})" if t else f"item {c}" for c, t in codes if c not in PRICES]
    codes = [(c, t) for c, t in codes if c in PRICES]
    also = f'<p class="small muted">Also on the PBS: {esc("; ".join(also))}.</p>' if also else ""
    if not codes: return also
    rows, ex, cheap = [], [], False
    for c, label in codes:
        it = PRICES[c]; g, q = it.get("general") or "", it.get("dpmq") or ""
        if g == "-": ex.append(f"Item {c}: " + ("Repatriation PBS (veterans) only." if re.match("Repatriation", it.get("schedule") or "", re.I) else "every brand has a premium on top of the co-payment."))
        elif g and q and _num(g) > _num(q): cheap = True
        rows.append([f"{label} (item {c})" if label else f"Item {c}", ", ".join(b["name"] for b in it.get("brands", [])) or "—", it.get("authority") or it.get("schedule") or "—", g if g and g != "-" else "—"])
    t = table({"head": ["Medicine and strength" if any(l for _, l in codes) else "PBS item", "Brands", "PBS listing", "General patient charge"], "rows": rows, "stack": True}, P, caption="On the PBS", num=(3,))
    nosub = [f"{b['name']} ({c})" for c, _ in codes for b in PRICES[c].get("brands", []) if not b.get("sub") and len(PRICES[c]["brands"]) > 1]
    if cheap: ex.append("Where the medicine itself costs less than the co-payment, the general patient charge is the most you pay.")
    ex.append("The PBS marks brands of the same item as equivalent, so a pharmacist can give you any of them unless your prescriber has written that substitution is not permitted." + (f" Not marked as equivalent: {', '.join(nosub)}." if nosub else "") if any(len(PRICES[c].get("brands", [])) > 1 for c, _ in codes) else "")
    return t + also + f'<p class="small muted">{esc(" ".join(x for x in ex if x))}</p>'


# ---------- a content section ----------
def triage(u, P):
    """When to call 000, and when to see someone the same day."""
    return ((f'<p>{P(u["lead"])}</p>' if u.get("lead") else "") + urgent(u.get("nowh") or "Call 000 or go to an emergency department for", u.get("now"), P)
            + urgent(u.get("soonh") or "See a doctor the same day for", u.get("soon"), P, "soon", "steth") + (AFTER_HOURS if u.get("soon") else ""))


def sec_figure(s, uid, P):
    """A section's figure. "figFold" gives the title of a closed box to put it in: for pictures of steps already given in words."""
    f = figure(s["fig"], uid, P(s["fig"]["cap"], auto=False))
    return fold(esc(s["figFold"]), f) if s.get("figFold") else f


def section_body(s, P, uid, deep=False):
    """Everything inside one section of a content file, in reading order. The keys are listed in README.md."""
    o = ""
    if s.get("flow"):   # newer pages: everything shows in the order it has in the file
        for k, v in s.items():
            if k == "urgent": o += triage(v, P)
            elif k in ("body", "after"): o += "".join(P.para(b) for b in v)
            elif k == "list": o += (f'<h3>{esc(s["listh"])}</h3>' if s.get("listh") else "") + ul(v, P)
            elif k == "steps": o += (f'<h3>{esc(s["stepsh"])}</h3>' if s.get("stepsh") else "") + steps(v, P)
            elif k == "table": o += table(v, P, caption=v.get("caption") or "")
            elif k == "tool": o += TOOLS[v]()
            elif k == "premiums": o += premium_list(P)
            elif k == "note": o += note(f"<p>{P(v)}</p>")
            elif k == "downloads": o += downloads(v, P)
            elif k == "tiles": o += grid([card(t["h"], t["t"], t.get("d", ""), icon_for(t["h"])) for t in v])
            elif k == "fig": o += sec_figure(s, uid, P)
            if k in ("do", "dont") and not (k == "dont" and "do" in s): o += do_dont(s.get("do"), s.get("dont"), P)
        o += "".join(fold(esc(x["h"]), section_body(x, P, uid + slug(x["h"])), slug(x["h"]) if s.get("moreIds") else "") for x in s.get("more") or [])
        return o + "".join(P.para(b) for b in s.get("credit") or [])   # where PBS wording or prices came from
    if s.get("urgent"): o += triage(s["urgent"], P)
    bd = s.get("body") or s.get("paras") or []
    li = s.get("list") or s.get("bullets") or []
    at = s.get("listAt")
    lst = ""
    if li:
        lst = (f'<h3>{esc(s["listh"])}</h3>' if s.get("listh") else "") + (steps(li, P, s["listpics"]) if s.get("listpics") else ul(li, P))
    if s.get("premiums"): o += premium_list(P)
    if s.get("tool"): o += TOOLS[s["tool"]]()
    o += "".join(P.para(b) for b in (bd if at is None else bd[:at]))
    if s.get("tiles"): o += grid([card(t["h"], t["t"], t.get("d", ""), icon_for(t["h"])) for t in s["tiles"]])
    if s.get("steps"): o += (f'<h3>{esc(s["stepsh"])}</h3>' if s.get("stepsh") else "") + steps(s["steps"], P)
    o += do_dont(s.get("do"), s.get("dont"), P)
    if s.get("downloads"): o += downloads(s["downloads"], P)
    if s.get("fig") and s.get("figTop"): o += figure(s["fig"], uid, P(s["fig"]["cap"], auto=False))
    if at is not None:
        o += lst + (note(f"<p>{P(s['note'])}</p>") if s.get("note") else "") + "".join(P.para(b) for b in bd[at:])
    else: o += lst
    o += "".join(P.para(b) for b in s.get("after") or [])
    if s.get("table"): o += table(s["table"], P, caption=s["table"].get("caption") or "")
    if s.get("read"):
        r = s["read"]
        inner = ul(r["points"], P) + (f'<h3>{esc(r["listh"])}</h3>' + ul(r["wrong"], P) if r["wrong"] else "")
        o += fold("Reading your results", inner) if deep else f'<div class="rd"><h3>Reading your results</h3>{inner}</div>'
    if s.get("fig") and not s.get("figTop"): o += sec_figure(s, uid, P)
    if s.get("sub") and s["sub"]["list"]: o += f'<h3>{esc(s["sub"]["h"])}</h3>' + ul(s["sub"]["list"], P)
    for x in s.get("more") or []: o += fold(esc(x["h"]), section_body(x, P, uid + slug(x["h"])))
    if s.get("clin"): o += fold("For clinicians: detail and sources", "<ul>" + "".join(f'<li><strong>{esc(c["t"])}:</strong> {P(c["x"], auto=False)}</li>' for c in s["clin"]) + "</ul>", cls="clin")
    if s.get("note") and at is None: o += note(f"<p>{P(s['note'])}</p>")
    return o


def premium_list(P):
    rows = D._prem.get("rows") or []
    if not rows: return '<p class="muted">No premium-priced brands are listed for these medicines at the moment.</p>'
    strength = lambda p: re.sub(r",\s*\d+\s*$", "", str(p or ""))
    prem, by = {}, {}
    for r in rows:
        prem.setdefault(strength(r["product"]), set()).add(r["brand"]); by.setdefault((r["brand"], r["product"]), []).append(r)
    out = []
    for (b, p), rs in by.items():
        none = [x for x in rs[0].get("benchmark") or [] if x not in prem.get(strength(p), ())]
        out.append([b, p, "; ".join(f"${r['premium']}" + (f" for {r['packs']} pack{'' if r['packs'] == '1' else 's'}" if len(rs) > 1 else "") for r in rs), ", ".join(none) or "Every brand of this item has a premium"])
    P.pbs = True
    return (table({"head": ["Brand", "Product", "Premium on top of the co-payment", "Brands with no premium"], "rows": out, "stack": True}, P)
            + f'<p class="pbs-credit"><strong>From the PBS:</strong> the brands and premium amounts above. Source: Pharmaceutical Benefits Scheme (PBS) Schedule, www.pbs.gov.au, extracted {esc(D._prem["checkedAt"])} (checked monthly); '
            "reproduced with permission of the Australian Government Department of Health, Disability and Ageing.</p>")


TOOLS = {}      # filled by pages.py: name -> function returning the tool's HTML
ICON_OF = {}    # filled by layout.py: route -> icon


def icon_for(h):
    h = href(h).split("#")[0]
    if FILE_RX.search(h): return "file"
    if h.startswith("/medicines/"): return "pill"
    if h.startswith("/using"): return {"patches": "patch", "gel": "gel", "clinic-injection": "syringe", "injecting-at-home": "syringe", "tablets-and-implants": "tablets"}.get(h.split("/")[-1], "patch")
    if h.startswith("/doses"): return {"oestrogen": "patch", "androgen-blockers": "shield", "progestogens": "tablets", "testosterone": "bottle", "puberty-blockers": "pause"}.get(h.split("/")[-1], "scale")
    if h.startswith("/monitoring"): return {"estradiol": "patch", "blockers-and-progesterone": "shield", "testosterone": "bottle", "other-medicines": "plus", "timing": "clock", "results": "eye"}.get(h.split("/")[-1], "tube")
    if h.startswith("/costs/"): return {"at-the-counter": "coins", "paying-less": "handheart", "pbs-medicines": "list", "authority": "clipcheck", "brands": "compare"}.get(h.split("/")[-1], "wallet")
    if h.startswith("/costs"): return "wallet"
    if h.startswith("/easy"): return "smile"
    return ICON_OF.get(h, "arrow")


def section(s, P, uid, i, tag="h2", old=()):
    """One <section> with its heading; `old` are earlier ids that links elsewhere may still use."""
    P.section()
    sid = s.get("id") or slug(s.get("nav") or s["h"])
    anchors = "".join(f'<span class="anchor" id="{a}"></span>' for a in old if a != sid)
    head = f'<{tag}>{esc(s["h"])}</{tag}>'
    if s.get("pdf"):        # a guide to print that belongs to this section, as a button beside the heading
        head = f'<div class="sec-h">{head}<a class="btn ghost sm no-print" href="{esc(s["pdf"]["u"])}" download>{icon("print")}Print guide<span class="sr">: {esc(s["pdf"]["t"])}</span> <span class="meta">{esc(file_meta(s["pdf"]["u"]).split(",")[0])}</span></a></div>'
    return f'<section class="sec" id="{sid}" tabindex="-1">{anchors}{head}{section_body(s, P, uid + str(i))}</section>'


_PBS_FIG = re.compile(r"\$\d[\d,]*\.\d\d\b|\b\d{4,5}[A-Z]\b|criteri(?:on|a) reads?|restriction reads")


def pbs_credit(P, body):
    """The PBS credit at the end of a page that quotes PBS amounts, item numbers or wording and does not have one yet."""
    if "pbs-credit" in body: return ""
    t = re.sub(r"<[^>]+>", " ", body)
    return P.pbs_credit([] if P.pbs_dates or not ("PBS" in t and _PBS_FIG.search(t)) else [("", D._longdate(D._PBS.get("checkedAt", "")))])


def pbs_credit_line(P, date):
    """The dated credit the PBS asks for, under the price table (permission of 6 Nov 2026)."""
    return (f'<p class="pbs-credit"><strong>From the PBS:</strong> the items, brands, listings and prices above, and the item numbers, listings and restriction wording quoted on this page. Source: Pharmaceutical Benefits Scheme (PBS) Schedule, www.pbs.gov.au, extracted {esc(date)} (checked monthly); '
            "reproduced with permission of the Australian Government Department of Health, Disability and Ageing. The rest of this page is GAMSA’s own explanation.</p>")


def short(m): return m.get("short") or m["name"].split(" (")[0]


def pbs_codes_of(m):
    """The PBS items on one medicine page: the page's own list ("pbs": [["1270W", "50 mg, 50 tablets"], ...]), or the item numbers named in its text."""
    if m.get("pbs"): return [tuple(x) for x in m["pbs"]]
    s = next((s for s in m["sections"] if s["h"] == "Cost and PBS"), {})
    return pbs_codes([*(s.get("body") or []), s.get("note") or ""])
