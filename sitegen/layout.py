"""The frame round every page: <head>, top strip, header and menus, footer, and the small windows (search, display options, help)."""
import datetime, json, os, re
from . import assets, data as D
from .assets import icon
from .text import day, esc, href, sentence
from . import parts

SITE = "https://gamsa.au"
S = json.loads((D.R/"content/site.json").read_text())
PAGES, MENU, FOOTER = S["pages"], S["menu"], S["footer"]
parts.ICON_OF.update({r: p["icon"] for r, p in PAGES.items()})
AREA = {r: p["area"] or "meds" for r, p in PAGES.items()}

BASE_DESC = ("Independent, referenced information on gender-affirming medicines in South Australia: "
             "supply and shortages, PBS costs, doses and how to use each form.")
REVIEWED = D.medinfo.get("reviewed", "3 October 2026")
REVIEWED_ISO = datetime.datetime.strptime(REVIEWED, "%d %B %Y").date().isoformat()
AUTHOR = {"@type": "Person", "name": "Theodore South", "jobTitle": "Registered pharmacist", "hasCredential": "BPharm (Hons)"}
ORG = {"@type": "Organization", "name": "Gender-Affirming Medicines South Australia", "alternateName": "GAMSA", "url": SITE + "/", "logo": SITE + "/og-image.png",
       "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "email": "enquiries@gamsa.au", "availableLanguage": "en-AU"}}

HEAD_JS = assets.build_js("head.js").strip()                     # the one inline script: its hash is in the security policy
CSS_URL, CSS = assets.hashed("css", "site", "css", assets.build_css())
LOGO = (D.R/"static/logo.svg").read_text().strip().replace("<svg ", '<svg aria-hidden="true" focusable="false" ')


def full_title(name):
    if "South Australia" in name: return "GAMSA · " + name
    for t in (name + " · Gender-affirming medicines, South Australia · GAMSA", name + " · Gender-Affirming Medicines South Australia", name + " · GAMSA, South Australia"):
        if len(t) <= 60: return t
    return name + " · GAMSA"


WHERE = "GAMSA (Gender-Affirming Medicines South Australia): "


def where_desc(d, n=158):
    if "gender-affirming" in d.lower() and "south australia" in d.lower(): return d
    return WHERE + sentence(d, n - len(WHERE))


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"


def schema(path, title, desc, reviewed=None, **more):
    r = reviewed or REVIEWED_ISO
    return {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": title, "url": SITE + path, "description": desc, "inLanguage": "en-AU",
            "author": AUTHOR, "publisher": ORG, "reviewedBy": AUTHOR, "lastReviewed": r, "dateModified": r, **more}


def _nav_link(x, here):
    if isinstance(x, str): h, t = x, PAGES[x]["nav"]
    else: t, h = x
    dl = " download" if re.search(r"\.(pdf|zip)$", h) else ""
    cur = ' aria-current="page"' if h == here else ""
    return f'<li><a href="{esc(h)}"{cur}{dl}>{esc(t)}' + (f' <span class="meta">PDF</span>' if dl else "") + "</a></li>"


def nav(here):
    base = "/" + here.strip("/").split("/")[0]
    area = AREA.get(base, "")
    top = lambda h, t, on: f'<li><a class="top a-meds{" here" if on else ""}" href="{h}"{" aria-current=page" if here == h else ""}>{t}</a></li>'
    o = top("/medicines", "Medicines", base == "/medicines") + top("/supply", "Supply", base in ("/supply", "/sightings"))
    for m in MENU:
        a = {"guides": "guides", "family": "family", "clin": "clin"}[m["id"]]
        cols = "".join(f'<div><p id="mh-{m["id"]}-{i}">{esc(c["h"])}</p><ul aria-labelledby="mh-{m["id"]}-{i}">' + "".join(_nav_link(x, here) for x in c["l"]) + "</ul></div>" for i, c in enumerate(m["cols"]))
        h, t = m["all"]; p = PAGES[h]
        o += (f'<li class="a-{a}"><button type="button" class="top{" here" if area == a or (a == "clin" and base == "/pharmacy-reports") else ""}" aria-expanded="false" aria-controls="m-{m["id"]}">{esc(m["t"])}{icon("chev")}</button>'
              f'<div class="mega" id="m-{m["id"]}"><div class="wrap mega-in"><div class="mega-side"><p class="mega-h">{esc(p["title"])}</p><p>{esc(p["line"])}</p><a class="more" href="{h}">{esc(t)}{icon("arrow")}</a></div>'
              f'<div class="mega-cols">{cols}<div class="mega-all"><ul><li><a href="{h}"><strong>{esc(t)}: {esc(p["title"])}</strong></a></li></ul></div></div></div></div></li>')
    x = [("/", "home", "Home"), ("/easy", "smile", "Easy Read"), ("/resources", "globe", "Other services"), ("/downloads", "print", "Guides to print"), ("/feedback", "msg", "Contact"), ("/about", "info", "About GAMSA")]
    extra = "".join(f'<li><a href="{h}">{icon(i)}{esc(t)}</a></li>' for h, i, t in x) + f'<li><button type="button" data-open="display">{icon("access")}Accessibility options</button></li>'
    return f'<nav class="nav" id="nav" aria-label="Main"><ul>{o}</ul><div class="nav-x"><ul>{extra}</ul></div></nav>'


def header(here):
    return (f'<a class="skip" href="#main">Skip to the main content</a>'
            f'<header class="top-h"><div class="strip"><div class="wrap"><p>Gender-Affirming Medicines South Australia</p>'
            f'<ul><li><a href="/easy">Easy Read</a></li><li><a href="/resources">Other services</a></li><li><a href="/changes">What’s changed</a></li><li><a href="/about">About</a></li><li><a href="/feedback">Contact</a></li></ul>'
            f'<button type="button" class="strip-a" data-open="display">{icon("access")}<span class="t" aria-hidden="true">Accessibility</span><span class="sr">Accessibility options</span></button></div></div>'
            f'<div class="hdr" id="hdr"><div class="wrap hdr-in"><a class="logo" href="/" aria-label="GAMSA home">{LOGO}<span>GAMSA</span></a>{nav(here)}'
            f'<div class="acts"><a class="act search" href="/search" data-open="search">{icon("search")}<span class="t">Search</span><span class="sr"> this site</span></a>'
            f'<button type="button" class="act disp" data-open="display" title="Accessibility options">{icon("access")}<span class="sr">Accessibility options</span></button>'
            f'<a class="act help" href="#help-lines" data-open="help">{icon("life")}<span class="t">Need help now?</span><span class="lbl-s">Help</span><span class="sr"> Crisis and support lines</span></a>'
            f'<a class="act exit" id="exit" href="https://www.bom.gov.au/" rel="noreferrer" title="Leave this site quickly (or press Esc twice). The weather opens instead.">{icon("exit")}<span class="lbl">Quick exit</span><span class="lbl-s">Exit</span><span class="sr"> Leave this site quickly</span></a>'
            f'<a class="act menu" id="menu" href="#site-map" role="button" aria-expanded="false" aria-controls="nav">{icon("menu")}<span class="t">Menu</span><span class="sr"> Site menu</span></a></div></div></div></header>')


def crumbs(trail):
    """trail: [(address, words), ...]; the last one is this page."""
    li = '<li><a href="/">Home</a></li>' + "".join(f'<li><a href="{h}">{esc(t)}</a></li>' for h, t in trail[:-1]) + f'<li aria-current="page">{esc(trail[-1][1])}</li>'
    return f'<nav class="crumb" aria-label="You are here"><ol>{li}</ol></nav>'


def crumb_ld(trail):
    L = [("/", "Home")] + trail
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": t, "item": SITE + h} for i, (h, t) in enumerate(L)]}


# ---------- windows ----------
HELP = [("000", "000", "Emergency", "Police, fire or ambulance. If someone’s life is in danger.", "top000"),
        ("131465", "13 14 65", "SA Mental Health Triage", "Mental health crisis support in South Australia, 24 hours.", ""),
        ("131114", "13 11 14", "Lifeline", "Crisis support, 24 hours. Text and online chat too.", ""),
        ("1800184527", "1800 184 527", "QLife", "LGBTIQA+ peer support, 3 pm to 9 pm, every day.", ""),
        ("139276", "13 92 76", "13YARN", "Crisis support for Aboriginal and Torres Strait Islander people, 24 hours.", ""),
        ("131126", "13 11 26", "Poisons Information Centre", "Too much medicine, or the wrong one. 24 hours.", "")]
help_list = '<ul class="hl">' + "".join(f'<li{" class=" + c if c else ""}><div><b>{esc(n)}</b><span>{esc(d)}</span></div><a class="tel" href="tel:{t}">{s}</a></li>' for t, s, n, d, c in HELP) + "</ul>"
help_more = ('<p class="small muted">Deaf, or find it hard to hear or speak on the phone? Use the <a href="https://www.accesshub.gov.au/about-the-nrs/how-to-make-an-emergency-call-using-the-nrs" class="ext" target="_blank" rel="noopener">National Relay Service<span class="sr"> (opens in a new tab)</span></a>. '
             'More places are on <a href="/resources">Other services and links</a>.</p>')


def _seg(key, label, hint, opts):
    return (f'<div class="opt w"><div><b id="o-{key}">{label}</b><span>{hint}</span></div><div class="seg" role="group" aria-labelledby="o-{key}" data-seg="{key}">'
            + "".join(f'<button type="button" data-v="{v}" aria-pressed="{"true" if not i else "false"}">{t}</button>' for i, (v, t) in enumerate(opts)) + "</div></div>")


def _sw(key, label, hint):
    return f'<div class="opt"><div><b id="o-{key}">{label}</b><span id="d-{key}">{hint}</span></div><button type="button" class="sw-t" data-sw="{key}" aria-pressed="false" aria-labelledby="o-{key}" aria-describedby="d-{key}"></button></div>'


def windows():
    close = f'<button type="button" class="x" data-close>{icon("x")}<span class="sr">Close</span></button>'
    display = ('<p class="opt-g">Text</p>' + _seg("ts", "Text size", "On top of your browser’s own zoom.", [("1", "100%"), ("1.25", "125%"), ("1.5", "150%"), ("1.75", "175%")])
               + _seg("lh", "Line height", "More space between lines.", [("0", "Default"), ("1", "Relaxed"), ("2", "Extra")]) + _seg("sp", "Text spacing", "More space between letters and words.", [("0", "Default"), ("1", "Medium"), ("2", "Maximum")])
               + _sw("dyslexic", "Dyslexia-friendly text", "Rounder letters, wider spacing, shorter lines and an off-white page.") + _sw("easyread", "Bigger text and shorter lines", "Larger type on every page.")
               + '<p class="opt-g">Colour</p>' + _seg("theme", "Light or dark", "Auto follows your device.", [("auto", "Auto"), ("light", "Light"), ("dark", "Dark")])
               + _sw("hc", "High contrast", "Black on white, or white on black, with strong borders.") + _sw("cb", "Colour-blind friendly", "Reds and greens change to colours that stay easy to tell apart.") + _sw("ul", "Underline every link", "So links never depend on colour.")
               + '<p class="opt-g">Moving and reading</p>' + f'<div class="opt"><div><b>Read this page aloud</b><span>Your device reads it out. Pause or stop any time.</span></div><button type="button" class="btn sm ghost" data-listen>{icon("listen")}Read</button></div>'
               + _seg("cur", "Pointer size", "A larger mouse pointer.", [("0", "Default"), ("1", "Large")]) + _sw("rm", "Reduce motion", "No animations or smooth scrolling.")
               + '<div class="opt"><div><b>Easy Read guides</b><span>Short guides in easy words with pictures. Each one prints or saves as a PDF.</span></div><a class="btn sm ghost" href="/easy">Open</a></div>'
               + '<p class="opt-g">Privacy</p>' + _sw("dm", "Discreet browsing", "Turn it on before you look around: this tab then keeps no trail of GAMSA pages. It ends when you close the tab.")
               + f'<div class="btns"><button type="button" class="btn ghost sm" data-reset>{icon("refresh")}Back to the defaults</button></div><p class="small muted">This does not change Discreet browsing.</p>'
               '<p class="small muted">Your choices stay on this device and are never sent anywhere. <a href="/accessibility">Accessibility statement</a></p>')
    return (f'<dialog class="win sw" id="w-search" aria-label="Search GAMSA"><form class="sw-f" role="search" method="dialog"><label class="sr" for="sq">Search GAMSA</label>{icon("search")}<input id="sq" type="search" placeholder="Medicine, brand or question" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search" aria-controls="sr" aria-describedby="sq-n">{close}</form>'
            f'<div class="sw-r" id="sr"></div><p class="sr" id="sq-n" aria-live="polite"></p><div class="sw-foot"><span>Your search stays on your device.</span><a href="/search">All results on one page</a></div></dialog>'
            f'<dialog class="win side" id="w-display" aria-labelledby="t-display"><div class="win-h"><h2 id="t-display">Accessibility options</h2>{close}</div><div class="win-b">{display}</div></dialog>'
            f'<dialog class="win" id="w-help" aria-labelledby="t-help"><div class="win-h"><h2 id="t-help">Need help now?</h2>{close}</div><div class="win-b">{help_list}{help_more}</div></dialog>')


# ---------- footer ----------
def footer(year):
    cols = ""
    for c in FOOTER:
        cols += f'<div><h2>{esc(c["h"])}</h2><ul>' + "".join(_nav_link(x, "") for x in c["l"]) + "</ul></div>"
    return (f'<footer class="foot" id="site-map"><div class="wrap foot-in"><div><a class="logo" href="/" aria-label="GAMSA home">{LOGO}<span>GAMSA</span></a>'
            '<p>Gender-Affirming Medicines South Australia. Independent, referenced information about the medicines used in gender-affirming hormone therapy. It is general information, not medical advice: your prescriber and pharmacist know your situation.</p>'
            f'<p>Supply checked {esc(parts.CHECKED)}. PBS prices checked {esc(D._prem["checkedAt"])}.</p>'
            f'<p id="help-lines"><strong>In an emergency call <a href="tel:000">000</a>.</strong> Lifeline <a href="tel:131114">13 11 14</a> · QLife <a href="tel:1800184527">1800 184 527</a> · 13YARN <a href="tel:139276">13 92 76</a></p></div>{cols}</div>'
            f'<div class="wrap foot-b"><div class="ack"><span class="flags" aria-hidden="true">{S["flags"]}</span><p>{esc(S["ack"])}</p></div><p class="small">{esc(S["flagCredit"])}</p><p>© {year} GAMSA. Text and printables <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" rel="license noopener" target="_blank">CC BY-NC-SA 4.0</a>. <a href="/disclaimer">Disclaimer</a> · <a href="/privacy">Privacy</a> · <a href="/accessibility">Accessibility</a></p></div></footer>'
            f'<a class="up" href="#main" id="up">{icon("up")}<span class="sr">Back to the top</span></a>')


def preview_bar():
    """On a test copy (any branch but main), a strip on every page says so, so nobody mistakes it for the live site."""
    b = os.environ.get("CF_PAGES_BRANCH") or ("" if os.environ.get("CF_PAGES") else "local")
    return "" if b in ("main", "local", "") else f'<div class="bar-n prev" role="note"><div class="wrap">{icon("info")}<p><strong>Test copy, not the live site.</strong> Forms don’t send from here. The live site is <a href="{SITE}/">gamsa.au</a>.</p></div></div>'


def notices():
    """The strip under the header: a hand-written notice (site-config.json "notice"), or the automatic one that site.js
    shows by itself when the supply data is more than 2 days old ("autoNotice": false turns that off)."""
    box = lambda attrs, t: f'<div class="bar-n" role="status"{attrs}><div class="wrap">{icon("info")}<p>{t}</p></div></div>'
    if str(D.CFG.get("notice") or "").strip(): return box("", "<strong>Notice:</strong> " + esc(D.CFG["notice"].strip()))
    if D.CFG.get("autoNotice", True) is False: return ""
    return box(f' id="autoNotice" data-checked="{esc(parts.CHECKED)}"{D._why_attr()} hidden', "")


def plain_head(full, desc, path, schemas=(), noindex=False):
    """The part of <head> every page shares: title, description, address, sharing picture, icons, structured data."""
    t, d, url = esc(full), esc(desc), SITE + path
    o = D.R/"static/og"/((path.strip("/").replace("/", "-") or "home") + ".jpg")
    if not o.exists(): o = o.with_name((path.strip("/").split("/")[0] or "home") + ".jpg")   # a page under another one: its parent's picture
    img = f"{SITE}/og/{o.name}" if o.exists() else f"{SITE}/og-image.png"
    return ('<!doctype html>\n<html lang="en-AU">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f"<title>{t}</title>\n<meta name=\"description\" content=\"{d}\">\n"
            f'<script id="th">{HEAD_JS}</script>\n'
            '<meta name="theme-color" content="#07394C" media="(prefers-color-scheme: light)">\n<meta name="theme-color" content="#081E28" media="(prefers-color-scheme: dark)">\n'
            f'<link rel="canonical" href="{url}">\n<link rel="icon" href="/favicon.ico" sizes="any">\n<link rel="icon" href="/logo.svg" type="image/svg+xml">\n<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n<link rel="mask-icon" href="/mask-icon.svg" color="#0B5D7A">\n'
            '<link rel="alternate" type="application/rss+xml" title="GAMSA shortage alerts" href="/feed.xml">\n'
            '<meta property="og:type" content="website">\n<meta property="og:site_name" content="GAMSA — Gender-Affirming Medicines South Australia">\n'
            f'<meta property="og:title" content="{t}">\n<meta property="og:description" content="{d}">\n<meta property="og:url" content="{url}">\n<meta property="og:image" content="{img}">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n<meta property="og:locale" content="en_AU">\n<meta name="twitter:card" content="summary_large_image">\n'
            + "".join(ld(s) for s in schemas) + ('<meta name="robots" content="noindex">\n' if noindex else "")
            + f'<link rel="stylesheet" href="{CSS_URL}">\n'
            # fonts early on wide screens only: on a slow phone that held the first words back by 0.4 s, and the stand-in fonts (10-base.css) are as wide
            + "".join(f'<link rel="preload" href="/fonts/{f}-latin-wght-normal.woff2" as="font" type="font/woff2" media="(min-width:48em)" crossorigin>\n' for f in ("public-sans", "plus-jakarta-sans")))


def _table_names(body):
    """A table without its own caption is named after the heading above it ("Hormone levels: table", then "table 2"), for screen readers."""
    seen, now = {}, ["Table"]

    def f(m):
        if m[2] is not None: now[0] = parts.plain(re.sub(r'<sup class="cite">.*?</sup>|<span class="sr">.*?</span>|<svg.*?</svg>', "", m[2], flags=re.S)).strip(" :"); return m[0]
        n = seen[now[0]] = seen.get(now[0], 0) + 1
        return esc(now[0]) + (f": table {n}" if n > 1 else ": table")
    return re.sub(r"<(h[1-4]|summary)\b[^>]*>(.*?)</\1>|%TABLE%", f, body, flags=re.S)


def page(path, title, desc, body, *, view, area="", schemas=(), noindex=False, full=None, extra="", scripts=(), data=None, year=None, cls=""):
    """A whole HTML page. `body` goes inside <div class="view on"> (the marker the saved-copies worker and the live check look for)."""
    head = (plain_head(full or full_title(title), desc, path, schemas, noindex) + extra
            + f'<script src="{JS["site.js"]}" defer></script>\n' + "".join(f'<script src="{JS[x]}" defer></script>\n' for x in scripts) + "</head>\n")
    if path in D.content["splits"]: data = {**(data or {}), "fwd": {a: f"{b[0]}#{b[1]}" for a, b in D.content["splits"][path]["fwd"].items()}}   # sections that now have their own page: site.js sends old links there
    dd = "".join(f'<script type="application/json" id="{k}">{json.dumps(v, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>' for k, v in (data or {}).items())
    body = _table_names(body)
    return (head + f'<body class="a-{area or "meds"}{" " + cls if cls else ""}">\n{header(path)}\n{preview_bar()}{notices()}'
            f'<main id="main" tabindex="-1">\n<div class="view on" id="{view}">{body}</div>\n</main>\n{footer(year or datetime.date.today().year)}\n{windows()}\n{dd}</body>\n</html>\n')


JS = {}   # name -> served address, filled by build.py before any page is written
