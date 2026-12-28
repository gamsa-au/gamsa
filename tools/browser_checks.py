#!/usr/bin/env python3
"""Checks that need a browser (run by tools/site_check.py; needs the local server: python3 tools/pages_gz.py &).

  python3 tools/browser_checks.py                all of them
  python3 tools/browser_checks.py pages sizes    only these: pages sizes words panels diagrams behaviour search forms keyboard print nojs speed engines
  python3 tools/browser_checks.py pages /costs   only these pages

Prints one line per check: "PASS name — detail", "FAIL name — detail" or "SKIP name — why".
  pages      every page: accessibility (axe: WCAG 2.0 to 2.2 A and AA, and best practice) with every fold open, script errors and
             sideways scrolling, in light and dark on a computer and light on a phone; colours again in high contrast, light and dark
  sizes      key pages from a 280 px phone to a 3440 px monitor: no sideways scrolling, buttons and links at least 24 px, menu
  words      every page from a small phone to a wide monitor: no words on other words or under a button, none split in the middle, nothing cut off
  panels     open windows, menus and pop-ups: accessibility and contrast in four colour settings
  diagrams   lines and marks in the diagrams stand out (3 to 1) in six colour settings
  behaviour  menus, windows, folds, old addresses, display options, saved medicines, tools, Quick exit, discreet browsing
  search     everyday questions find the right page first (including misspellings)
  forms      the three forms say what is wrong, and send the right things
  keyboard   everything in the header can be reached and seen with Tab; Esc closes what is open
  print      A4: nothing cut off, no menus, folds open
  nojs       with scripts off, pages and menus still work
  speed      how fast key pages show on a slow phone, and that nothing jumps (LCP under 2.5 s, CLS under 0.1)
  engines    Safari's engine (WebKit) and Firefox (skipped if not installed: python3 -m playwright install webkit firefox)
CHROME=/path uses a particular Chromium. BASE=http://127.0.0.1:8767 is the address checked.
"""
import json, multiprocessing as mp, os, pathlib, re, sys
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT); D = ROOT / "dist"
B = os.environ.get("BASE", "http://127.0.0.1:8767"); CHROME = os.environ.get("CHROME")
SHOTS = os.environ.get("SHOTS")   # a folder: the engines check also saves a picture of every page there
AXE = ROOT / "node_modules/axe-core/axe.min.js"
ONLY = [a for a in sys.argv[1:] if a.startswith("/")]
KEY = ["/", "/medicines", "/medicines/testosterone-undecanoate", "/supply", "/costs", "/costs/brands", "/doses/oestrogen", "/using", "/using/injecting-at-home", "/where-to-start", "/monitoring/estradiol", "/clinicians",
       "/clinician-guide", "/easy", "/easy/helping", "/resources", "/feedback", "/pharmacy-reports", "/search#q=patches", "/alerts", "/health-checks", "/about", "/explore"]


def out(ok, name, detail=""):
    print(("PASS " if ok is True else "FAIL " if ok is False else "SKIP ") + name + (f" — {detail}" if detail else ""), flush=True)


def many(bad, n=8): return "; ".join(bad[:n]) + (f" (+{len(bad) - n} more)" if len(bad) > n else "")


def routes():
    if ONLY: return ONLY
    return ["/" if r == "/index" else r for r in ("/" + str(f.relative_to(D))[:-5] for f in sorted(D.rglob("*.html"))) if r != "/404"]


def browser(p): return p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))


def context(b, w=1280, h=900, store=None, session=None, **kw):
    """A fresh visitor. Only the local copy is reachable; saved choices (gamsa.*) can be set first.
    bar=False: the page gets the whole width, as on phones and tablets, where the scroll bar takes no room. (Chrome without a window
    hides the bar but still keeps 15 px free for it.)"""
    bar = kw.pop("bar", w > 1180)
    c = b.new_context(viewport={"width": w, "height": h}, reduced_motion=kw.pop("reduced_motion", "reduce"), **kw); c.set_default_timeout(8000); c.set_default_navigation_timeout(40000)
    c.route("**/*", lambda r: r.continue_() if r.request.url.startswith((B, "data:", "blob:")) else r.abort())
    if not bar:  # before the first paint, so it is not counted as the page jumping
        c.add_init_script("(() => { const set = () => { const e = document.documentElement; if (e) e.style.scrollbarWidth = 'none'; return !!e; }; if (!set()) new MutationObserver((_, o) => { if (set()) o.disconnect(); }).observe(document, {childList: true}); })()")
    if store or session:
        c.add_init_script("try{if(!sessionStorage.getItem('t.set')){" + "".join(f"localStorage.setItem('gamsa.{k}',{json.dumps(v)});" for k, v in (store or {}).items())
                          + "".join(f"sessionStorage.setItem('gamsa.{k}',{json.dumps(v)});" for k, v in (session or {}).items()) + "sessionStorage.setItem('t.set','1')}}catch(e){}")
    return c


# ---------- every page ----------
MODES = {"light": (1280, {"theme": "light"}, None), "dark": (1280, {"theme": "dark"}, None), "phone": (390, {"theme": "light"}, None),
         "high contrast": (1280, {"theme": "light", "hc": "1"}, "color-contrast"), "high contrast, dark": (390, {"theme": "dark", "hc": "1"}, "color-contrast"),
         "big text": (390, {"theme": "light", "ts": "1.75", "sp": "2", "lh": "2"}, ""), "easy on the eyes": (1280, {"theme": "light", "easyread": "1", "dyslexic": "1", "cb": "1"}, "color-contrast")}
RUN = """async (only) => { document.querySelectorAll('main details').forEach(d => d.open = true); await new Promise(r => requestAnimationFrame(() => setTimeout(r, 30)));
  const o = only ? {runOnly: [only]} : {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}};
  const r = await axe.run(document, o); return r.violations.map(v => v.id + ' x' + v.nodes.length + ' ' + v.nodes[0].html.slice(0, 90) + (v.id === 'color-contrast' ? ' ' + ((v.nodes[0].any[0] || {}).message || '').slice(0, 110) : '')); }"""
WIDE = """() => { const W = document.documentElement.clientWidth; if (document.documentElement.scrollWidth <= W + 1) return ''; const o = [];
  for (const e of document.querySelectorAll('body *')) { const b = e.getBoundingClientRect(); if (b.width && b.right > W + 1 && !(e.parentElement && e.parentElement.getBoundingClientRect().right > W + 1)) o.push(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + '.' + String(e.className && e.className.baseVal === undefined ? e.className : '').trim().split(/\\s+/).slice(0, 2).join('.')); if (o.length > 2) break; } return o.join(', ') || 'page'; }"""


def sweep(job):
    mode, rs = job; w, store, only = MODES[mode]; bad = []; ax = AXE.read_text()
    with sync_playwright() as p:
        b = browser(p); c = context(b, w, 900, store, bypass_csp=True, **({"has_touch": True, "is_mobile": True} if w < 800 else {})); pg = c.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:100])); pg.on("console", lambda m: errs.append(m.text[:140]) if m.type == "error" and "Failed to load" not in m.text and "ERR_" not in m.text else None)
        for r in rs:
            errs.clear()
            try:
                pg.goto(B + r, wait_until="load"); pg.wait_for_timeout(60)
                if only != "":
                    pg.evaluate(ax + ";0"); bad += [f"{mode} {r}: {x}" for x in pg.evaluate(RUN, only)]
                else: pg.evaluate("document.querySelectorAll('main details').forEach(d => d.open = true)")
                if (x := pg.evaluate(WIDE)): bad.append(f"{mode} {r}: wider than the screen: {x}")
            except Exception as e: bad.append(f"{mode} {r}: {str(e)[:120]}")
            bad += [f"{mode} {r}: script error: {e}" for e in errs]
        b.close()
    return len(rs), bad


def pages():
    if not AXE.exists(): return out(None, "every page", "axe-core not installed: npm i --no-save axe-core")
    rs = routes(); n = 24; jobs = [(m, rs[i:i + n]) for m in MODES for i in range(0, len(rs), n)]; bad, k = [], 0
    with mp.Pool(min(4, os.cpu_count() or 2)) as pool:
        for c, x in pool.imap(sweep, jobs): k += c; bad += x
    if os.environ.get("ALL"): print("\n".join("  " + x for x in bad))
    out(not bad, "every page", many(bad) or f"{len(rs)} pages, {k} loads in {len(MODES)} settings: no accessibility, script or width problems")


# ---------- screen sizes ----------
SIZES = [(280, 653), (320, 640), (360, 780), (390, 844), (430, 932), (600, 960), (667, 375), (744, 1133), (820, 1180), (960, 1080), (1024, 1366), (1100, 800), (1180, 820), (1280, 600), (1440, 900), (1920, 1080), (2560, 1440), (3440, 1440)]
BIG = ["/", "/supply", "/medicines", "/medicines/estradiol-patches", "/costs/at-the-counter", "/using", "/easy", "/easy/hospital"]
SMALL = """() => { const bad = []; document.querySelectorAll('.hdr a, .hdr button, main button, main .card, main .chip, main .btn, main summary, main input:not([type=hidden]), main select, .foot li a').forEach(e => { if (e.closest('.hp') || !e.checkVisibility()) return; const s = getComputedStyle(e); if (s.visibility === 'hidden') return;
  const l = e.closest('label') || e, r = l.getBoundingClientRect(); if (r.width && r.height && (r.width < 24 || r.height < 24) && !(e.matches('.term'))) bad.push((e.id || e.className || e.tagName) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)); }); return [...new Set(bad)].slice(0, 3); }"""
OVER = """() => { const els = [...document.querySelectorAll('main h1, main h2, main h3, main p, main li, .foot p, .foot h2, .foot li')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 4 && r.height > 4 && e.checkVisibility() && getComputedStyle(e).position !== 'absolute' && !e.closest('.sr,.pop,dialog'); }).slice(0, 400); const rs = els.map(e => e.getBoundingClientRect()), bad = [];
  for (let i = 0; i < els.length; i++) for (let j = i + 1; j < Math.min(els.length, i + 60); j++) { if (els[i].contains(els[j]) || els[j].contains(els[i])) continue; const a = rs[i], b = rs[j], w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top); if (w > 6 && h > 6) bad.push(els[i].textContent.trim().slice(0, 24) + ' / ' + els[j].textContent.trim().slice(0, 24)); } return [...new Set(bad)].slice(0, 2); }"""
LONG = """() => [...document.querySelectorAll('main p')].filter(p => p.offsetWidth && p.textContent.trim().length > 200 && !p.closest('table')).slice(0, 30).map(p => { const c = p.cloneNode(true); c.querySelectorAll('.sr,.cite').forEach(x => x.remove()); return Math.round(c.textContent.trim().length / Math.max(1, Math.round(p.getBoundingClientRect().height / parseFloat(getComputedStyle(p).lineHeight)))); }).filter(c => c > 90).slice(0, 2)"""


# Ted's rule: a reference number, and the full stop after it, stay on the line of the word they follow
CITE = """() => { const bad = [], mid = r => (r.top + r.bottom) / 2, at = (n, i) => { const g = document.createRange(); g.setStart(n, i); g.setEnd(n, i + 1); const c = g.getClientRects(); return c[c.length - 1]; };
  for (const s of document.querySelectorAll('main sup.cite')) { if (!s.checkVisibility()) continue; const a = s.getClientRects()[0], z = [...s.getClientRects()].pop(), p = s.previousSibling, n = s.nextSibling, H = parseFloat(getComputedStyle(s.parentElement).lineHeight) * .7; if (!a) continue;
    if (p && p.nodeType === 3 && p.data.trim()) { const r = at(p, p.data.trimEnd().length - 1); if (r && Math.abs(mid(r) - mid(a)) > H) bad.push('number alone after "' + p.data.trim().slice(-18) + '"'); }
    if (n && n.nodeType === 3 && /^[.,;:)]/.test(n.data)) { const r = at(n, 0); if (r && Math.abs(mid(r) - mid(z)) > H) bad.push('"' + n.data[0] + '" alone after "' + (p && p.data || '').slice(-18) + '"'); } } return bad.slice(0, 2); }"""


def size(job):
    w, h = job; bad = []
    with sync_playwright() as p:
        b = browser(p); c = context(b, w, h, **({"has_touch": True, "is_mobile": True} if w < 1100 else {})); pg = c.new_page()
        for r in ONLY or KEY:
            pg.goto(B + r, wait_until="load"); pg.wait_for_timeout(120); t = f"{w}x{h} {r}"
            if (x := pg.evaluate(WIDE)): bad.append(f"{t}: wider than the screen: {x}")
            if r == "/explore": continue
            bad += [f"{t}: small target {x}" for x in pg.evaluate(SMALL)] + [f"{t}: text on text: {x}" for x in pg.evaluate(OVER)] + [f"{t}: lines of {x} letters" for x in pg.evaluate(LONG)] + [f"{t}: {x}" for x in pg.evaluate(CITE)]
        pg.goto(B + "/"); m = pg.locator("#menu")
        if m.is_visible():
            m.click(); pg.wait_for_timeout(80)
            if not pg.evaluate("document.querySelector('#nav').classList.contains('open')"): bad.append(f"{w}: the menu does not open")
            b1 = pg.locator("#nav .top[aria-expanded]").first; b1.click(); pg.wait_for_timeout(50)
            if (x := pg.evaluate(WIDE)): bad.append(f"{w}: open menu wider than the screen: {x}")
            if not m.is_visible(): bad.append(f"{w}: the menu cannot be closed")
            show = pg.locator("#nav [data-open=display]")
        else:
            for i in range(pg.locator("#nav .top[aria-expanded]").count()):
                pg.locator("#nav .top[aria-expanded]").nth(i).click(); pg.wait_for_timeout(50); r = pg.evaluate("(() => { const e = document.querySelector('.top[aria-expanded=true] + .mega'); if (!e) return null; const b = e.getBoundingClientRect(); return [b.left, b.right, b.bottom]; })()")
                if not r or r[0] < -1 or r[1] > w + 1: bad.append(f"{w}: menu {i + 1} does not fit")
            pg.keyboard.press("Escape"); show = pg.locator(".disp")
        show.click(); pg.wait_for_timeout(80)
        d = pg.evaluate("(() => { const d = document.querySelector('#w-display'), b = d.getBoundingClientRect(); return d.open && b.left >= -1 && b.right <= innerWidth + 1 && b.top >= -1 && b.bottom <= innerHeight + 1; })()")
        if not d: bad.append(f"{w}: display options do not fit the screen")
        for ts in ("1.25", "1.5", "1.75") if 320 <= w <= 1440 else ():   # the reader's own text sizes, on the pages with the most going on
            c = context(b, w, h, {"ts": ts}); pg = c.new_page()
            for r in ONLY or BIG:
                pg.goto(B + r, wait_until="load"); pg.wait_for_timeout(80); t = f"{w} {r}, text at {float(ts):.0%}"
                if (x := pg.evaluate(WIDE)): bad.append(f"{t}: wider than the screen: {x}")
                bad += [f"{t}: text on text: {x}" for x in pg.evaluate(OVER)]
            c.close()
        b.close()
    return bad


def sizes():
    bad = []
    with mp.Pool(min(4, os.cpu_count() or 2)) as pool:
        for x in pool.imap(size, SIZES): bad += x
    out(not bad, "screen sizes", many(bad) or f"{len(SIZES)} sizes from 280 to 3440 px, {len(KEY)} pages: fits (also with text at 125, 150 and 175%), no small targets, no overlaps, readable line length, reference numbers stay with their words")


# ---------- words on words ----------
WORDS = r"""() => {
 // is this text really shown? (not a hidden table head, a closed fold, or words for screen readers only)
 const vis = e => { if (!e.checkVisibility({contentVisibilityAuto: true, opacityProperty: true, visibilityProperty: true})) return false;
  const h = e.closest('thead,caption'); if (h && h.getBoundingClientRect().height <= 4) return false;
  for (let c = e; c && c !== document.body; c = c.parentElement) { const s = getComputedStyle(c), w = c.getBoundingClientRect().width; if ((s.clipPath !== 'none' && w < 4) || (s.position === 'absolute' && w <= 2)) return false;
   if (c.tagName === 'DETAILS' && !c.open && !e.closest('summary')) return false; if (/sr\b|skip/.test(typeof c.className === 'string' ? c.className : '')) return false; } return true; };
 const T = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
 while (n = w.nextNode()) { const p = n.parentElement; if (!n.data.trim() || !p || p.closest('script,style,noscript,template,dialog,svg,header,.rb') || !vis(p)) continue;
  const r = document.createRange(); r.selectNodeContents(n);
  for (const q of r.getClientRects()) if (q.width >= 4 && q.height >= 4) T.push({e: p, t: n.data.trim().slice(0, 30), l: q.left, r: q.right, y: q.top + scrollY + q.height * .18, b: q.bottom + scrollY - q.height * .18}); }
 // a word split over two lines without a hyphen (a column too narrow for it). Addresses and long codes may break.
 const split = new Set(), rg = document.createRange();
 for (const p of document.querySelectorAll('main h1, main h2, main h3, main h4, main p, main li, main td, main th, main dt, main dd, main summary, main button, main .btn, main label')) { const r0 = p.getBoundingClientRect(); if (r0.height < 30 || !vis(p)) continue;
  const tw = document.createTreeWalker(p, NodeFilter.SHOW_TEXT); let m; while (m = tw.nextNode()) for (const g of m.data.matchAll(/(?<!\u00AD)[A-Za-z\u00C0-\u024F]{3,}/g)) { rg.setStart(m, g.index); rg.setEnd(m, g.index + g[0].length); const q = [...rg.getClientRects()].filter(x => x.width > 1);
   if (q.length > 1 && q[q.length - 1].top - q[0].top > q[0].height * .6 && !/@|https?:|www\\./.test(m.data) && vis(m.parentElement)) split.add('word split: ' + g[0]); } }
 const X = [...document.querySelectorAll('main button, main a.btn, main .st')].filter(vis).map(e => { const q = e.getBoundingClientRect(); return {e, t: '[' + e.textContent.trim().slice(0, 20) + ']', l: q.left, r: q.right, y: q.top + scrollY, b: q.bottom + scrollY}; }).filter(x => x.r - x.l > 4);
 const out = new Set(), hit = (a, b) => Math.min(a.r, b.r) - Math.max(a.l, b.l) > 3 && Math.min(a.b, b.b) - Math.max(a.y, b.y) > 2; T.sort((a, b) => a.y - b.y);
 for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length && T[j].y < T[i].b; j++) if (T[i].e !== T[j].e && hit(T[i], T[j])) out.add('"' + T[i].t + '" on "' + T[j].t + '"');
 for (const x of X) for (const a of T) if (!x.e.contains(a.e) && hit(x, a)) out.add(x.t + ' covers "' + a.t + '"');
 for (const e of document.querySelectorAll('main *')) { const s = getComputedStyle(e); if (/hidden|clip/.test(s.overflowX) && e.scrollWidth > e.clientWidth + 2 && e.clientWidth > 8 && s.textOverflow !== 'ellipsis' && !e.closest('svg') && vis(e)) out.add('cut off: ' + e.tagName + '.' + e.className); }
 return [...split, ...out].slice(0, 6); }"""
WIDTHS = ((320, 640), (390, 844), (600, 960), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080), (2560, 1440))


def word(rs):
    bad = []
    with sync_playwright() as p:
        b = browser(p)
        for w, h in WIDTHS:
            pg = context(b, w, h).new_page()
            for r in rs: pg.goto(B + r, wait_until="load"); pg.evaluate("document.fonts.ready.then(() => 0)"); bad += [f"{w}px {r}: {x}" for x in pg.evaluate(WORDS)]
            pg.context.close()
        b.close()
    return bad


def words():
    """No words on top of other words or under a button, and nothing cut off: every page, small phone to wide monitor."""
    rs = [r for r in routes() if r != "/explore"]; k = min(4, os.cpu_count() or 2)
    with mp.Pool(k) as pool: bad = sum(pool.map(word, [rs[i::k] for i in range(k)]), [])
    out(not bad, "words on words", many(bad) or f"{len(rs)} pages at {len(WIDTHS)} widths: nothing overlaps or is cut off")


# ---------- phones and tablets, by touch ----------
PHONES = ((280, 653, "folding phone, outside"), (322, 668, "phone at a bigger zoom"), (375, 667, "small iPhone"), (393, 852, "iPhone"), (412, 915, "Android"), (484, 1112, "wide folding phone"), (852, 393, "iPhone on its side"),
          (768, 1024, "tablet"), (1024, 768, "tablet on its side"))


def touched(job):
    """What people do on a phone, with a finger only: the menu, search, lists, tools, folds, windows and a form."""
    w, h, name = job; bad = []
    def t(what, ok, got=""):
        if not ok: bad.append(f"{name} ({w}x{h}): {what}" + (f" ({got})" if got else ""))
    with sync_playwright() as p:
        b = browser(p); c = context(b, w, h, is_mobile=True, has_touch=True, bar=False); pg = c.new_page(); js = pg.evaluate; errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
        tap = lambda q: pg.locator(q).first.tap()
        inside = lambda q: js("q => { const r = document.querySelector(q).getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1 && r.top >= -1 && r.bottom <= innerHeight + 1; }", q)
        def step(what, f):
            try: f()
            except Exception as e: t(what, False, str(e).splitlines()[0][:110])
        def menu():
            pg.goto(B + "/")
            if pg.locator("#menu").is_visible(): tap("#menu"); t("the menu opens", js("document.querySelector('#nav').classList.contains('open')"))
            tap("#nav .top[aria-expanded]"); t("a menu group opens", js("!!document.querySelector('.top[aria-expanded=true] + .mega')?.checkVisibility()"))
            q = ".top[aria-expanded=true] + .mega .mega-cols a"; u = pg.locator(q).first.get_attribute("href"); tap(q); pg.wait_for_url("**" + u); t("a link in the menu goes there", True)
        def search():
            pg.goto(B + "/"); tap(".acts [data-open=search]"); t("the search window fits", inside("#w-search")); pg.locator("#w-search input").first.fill("estrogel"); pg.wait_for_timeout(500)
            tap("#sr a"); pg.wait_for_url("**/medicines/estradiol-gel"); t("a search result opens", True)
        def lists():
            for r in ("/medicines", "/supply"):
                pg.goto(B + r); n = js("document.querySelectorAll('main li[data-s]').length"); pg.locator("#mq").tap(); pg.keyboard.type("patch"); pg.wait_for_timeout(200); m = js("document.querySelectorAll('main li[data-s]:not([hidden])').length"); t(f"{r} narrows as you type", 0 < m < n, f"{m} of {n}")
        def windows():
            pg.goto(B + "/medicines/estradiol-patches")
            for k in ("help", "display"):
                if k == "display" and not pg.locator(".disp").is_visible(): tap(".strip-a")
                else: tap(f".acts [data-open={k}]")
                t(f"the {k} window fits", inside(f"#w-{k}")); tap(f"#w-{k} [data-close], #w-{k} .x"); t(f"the {k} window closes", not js(f"document.querySelector('#w-{k}').open"))
            tap("sup.cite a"); t("a reference number shows its source on the screen", js("!!document.querySelector('.pop')?.checkVisibility()") and inside(".pop")); pg.keyboard.press("Escape")
            d = pg.locator("main details:not([open]) > summary:visible").first.element_handle(); d.tap(); t("a fold opens", d.evaluate("e => e.parentElement.open"))
            if pg.locator("[data-zoom]").first.is_visible(): tap("[data-zoom]"); pg.wait_for_timeout(100); t("a picture opens larger, and fits", js("(() => { const d = [...document.querySelectorAll('dialog')].find(x => x.open); if (!d) return false; const r = d.getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1; })()")); pg.keyboard.press("Escape")
        def tools():
            pg.goto(B + "/costs/at-the-counter"); a = js("document.querySelector('#ca-out').innerText"); pg.select_option("#ca-card", "c"); t("the cost tool answers", js("document.querySelector('#ca-out').innerText") != a)
            t("no box makes an iPhone zoom in", js("[...document.querySelectorAll('input:not([type=hidden],[type=checkbox],[type=radio],[type=range]),select,textarea')].every(e => !e.checkVisibility() || parseFloat(getComputedStyle(e).fontSize) >= 16)"))
            pg.goto(B + "/feedback"); pg.locator("main textarea").first.tap(); pg.keyboard.type("A test, not sent"); t("the feedback box takes words", js("document.querySelector('main textarea').value") == "A test, not sent"); t("the page does not slide sideways", js("document.documentElement.scrollWidth <= innerWidth"))
        def tables():
            for r in ("/starting-hormones", "/monitoring/testosterone", "/doses/oestrogen"):
                pg.goto(B + r); x = js("[...document.querySelectorAll('main table')].filter(e => e.checkVisibility()).map(e => { const r = e.getBoundingClientRect(), s = e.closest('.scroll,[tabindex]'); return r.right > innerWidth + 1 && !s ? Math.round(r.right) : 0; }).filter(Boolean)"); t(f"tables fit on {r}", not x, x)
        for f in (menu, search, lists, windows, tools, tables): step(f.__name__, f)
        t("no script error", not errs, errs[:1]); b.close()
    return bad


def touch():
    with mp.Pool(min(4, os.cpu_count() or 2)) as pool: bad = sum(pool.imap(touched, PHONES), [])
    out(not bad, "by touch", many(bad) or f"{len(PHONES)} phones and tablets, upright and on their side: menu, search, lists, windows, folds, tools and the form work with a finger")


def header():
    """The top bar at every width, not only at the sizes above: it once ran off the side between two of them (Dec 2026)."""
    with sync_playwright() as p:
        b = browser(p); pg = context(b, 1600, 700, bar=False, bypass_csp=True).new_page()
        # the page sits in a frame here, so its width can change without a new window each time; the site itself refuses to be framed
        pg.route(B + "/", lambda r: (lambda a: r.fulfill(response=a, headers={k: v for k, v in a.headers.items() if k.lower() not in ("x-frame-options", "content-security-policy")}))(r.fetch()))
        pg.goto(B + "/robots.txt")
        bad = pg.evaluate("""async () => { const f = document.createElement('iframe'); f.style.cssText = 'position:fixed;left:0;top:0;border:0;height:700px;width:280px'; f.src = '/'; document.body.append(f); await new Promise(r => f.onload = r);
          const d = f.contentDocument, out = []; await d.fonts.ready;
          for (let w = 280; w < 1500; w++) { f.style.width = w + 'px'; const at = Math.max(...[...d.querySelectorAll('.hdr-in > *, .acts > *')].filter(e => e.id !== 'nav' && e.getBoundingClientRect().width).map(e => e.getBoundingClientRect().right));
            if (at > w - 8 || d.documentElement.scrollWidth > w) out.push(w + 'px: ends at ' + Math.round(at)); }
          return out.concat(d.querySelectorAll('.acts > *').length ? [] : ['no top bar found']); }""")
        b.close()
    out(not bad, "top bar", many(bad) or "fits at every width from 280 to 1499 px, with room at the side")


# ---------- windows, menus and diagrams, in every colour setting ----------
COLOURS = {"light": {"theme": "light"}, "dark": {"theme": "dark"}, "high contrast": {"theme": "light", "hc": "1"}, "high contrast, dark": {"theme": "dark", "hc": "1"}, "colour-blind": {"theme": "light", "cb": "1"}, "colour-blind, dark": {"theme": "dark", "cb": "1"}}


def panels():
    """What the every-page run cannot see: open windows, menus, pop-ups and the read-aloud bar."""
    bad, n = [], 0; ax = AXE.read_text()
    with sync_playwright() as p:
        b = browser(p)
        for mode, st in list(COLOURS.items())[:4]:
            for w in (1280, 390):
                pg = context(b, w, 900, st, bypass_csp=True).new_page()

                def see(what):
                    nonlocal n; n += 1; pg.wait_for_timeout(60); pg.evaluate(ax + ";0"); bad.extend(f"{mode} {w}px {what}: {x}" for x in pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}}); return r.violations.map(v => v.id + ' x' + v.nodes.length + ' ' + v.nodes[0].html.slice(0, 110) + ' ' + ((v.nodes[0].any[0] || {}).message || '').slice(0, 110)); }""") if not (what == "reference pop-up" and x.startswith("target-size")))   # it lies over the page for a moment
                pg.goto(B + "/medicines/spironolactone")
                if w > 800:
                    for i in range(pg.locator("#nav .top[aria-expanded]").count()): pg.locator("#nav .top[aria-expanded]").nth(i).click(); see(f"menu {i + 1}")
                else: pg.locator("#menu").click(); pg.locator("#nav .top[aria-expanded]").first.click(); see("menu"); pg.locator("#menu").click()
                if w < 800:
                    pg.evaluate("document.querySelector('main section:nth-of-type(4)').scrollIntoView()"); pg.wait_for_timeout(250)
                    if pg.locator(".where").is_visible(): see("section button"); pg.locator(".where").click(); see("list of sections"); pg.keyboard.press("Escape"); pg.evaluate("scrollTo(0, 0)")
                pg.keyboard.press("Escape"); display(pg); see("display options"); pg.keyboard.press("Escape")
                if w < 800 and pg.evaluate("document.querySelector('#nav').classList.contains('open')"): pg.locator("#menu").click()
                pg.locator(".act.help").click(); see("help window"); pg.keyboard.press("Escape")
                pg.locator(".act.search").click(); pg.fill("#sq", "patch"); pg.wait_for_selector("#sr a"); see("search window"); pg.keyboard.press("Escape")
                c1 = pg.locator("main sup.cite a").first; c1.evaluate("e => e.scrollIntoView({block: 'center'})"); c1.click(); see("reference pop-up"); pg.keyboard.press("Escape")
                pg.goto(B + "/using/patches"); z = pg.locator("[data-zoom]").first
                if z.count(): z.click(); pg.wait_for_timeout(300); see("large diagram"); pg.keyboard.press("Escape")
                pg.goto(B + "/feedback"); pg.locator("form button[type=submit]").click(); see("form with mistakes")
        b.close()
    if os.environ.get("ALL"): print("\n".join("  " + x for x in bad))
    out(not bad, "windows and menus", many(bad) or f"{n} open windows, menus and pop-ups checked in 4 colour settings, computer and phone")


FIG_JS = """() => { const out=[]; const lum=c=>{const m=c.match(/[\\d.]+/g);if(!m)return null;const [r,g,b]=m.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return {L:.2126*r+.7152*g+.0722*b,a:m.length>3?+m[3]:1}};
  const ratio=(a,b)=>{const x=lum(a),y=lum(b);if(!x||!y)return 99;return (Math.max(x.L,y.L)+.05)/(Math.min(x.L,y.L)+.05)};
  for(const f of document.querySelectorAll('main figure.gf')){ const bg=getComputedStyle(f).backgroundColor;
    for(const e of f.querySelectorAll('svg :is(.k-body,.k-body *,.k-bone,.k-bonef,.k-boneln,.k-ra,.k-v,.k-mark,.k-site,.k-not rect,.k-x,.k-band,.k-edge,.k-edge2,.k-needle,.k-hub,.k-axis,.k-line,.k-p,.k-pl,.k-pa,.k-za,.k-pf,.k-pm,.k-arrow,.gf-sw .k-spot,.k-zb,.gf-bod .k-zone *,.k-pn rect)')){
      const s=getComputedStyle(e); if(s.display==='none'||!e.getBoundingClientRect().width) continue;
      const paint=(s.stroke&&s.stroke!=='none'&&parseFloat(s.strokeWidth)>0&&!e.matches('.k-site'))?s.stroke:s.fill;
      if(!paint||paint==='none'||/url/.test(paint)) continue;
      const r=ratio(paint,bg); if(r<3) out.push(f.dataset.fig+' '+e.getAttribute('class')+' '+paint+' on '+bg+' '+r.toFixed(2)); }
    for(const e of f.querySelectorAll('.gf-mk')){ const s=getComputedStyle(e), b=e.getBoundingClientRect(); if(s.display==='none'||!(b.width||b.height)) continue;
      let paint=(s.backgroundImage==='none'&&!e.matches('.gf-win,.gf-ring')&&s.backgroundColor!=='rgba(0, 0, 0, 0)')?s.backgroundColor:null;
      if(!paint&&parseFloat(s.borderTopWidth)>0) paint=s.borderTopColor; if(!paint) continue;   /* hatching is texture: its stripes are checked by eye */
      const r=ratio(paint,bg); if(r<3) out.push(f.dataset.fig+' '+e.className+' '+paint+' on '+bg+' '+r.toFixed(2)); }
    for(const sv of f.querySelectorAll('svg')){ const b=getComputedStyle(sv).backgroundColor; if(b!=='rgba(0, 0, 0, 0)') out.push(f.dataset.fig+' plate '+b); }
    if(document.documentElement.classList.contains('dark') && lum(bg) && lum(bg).L>.5) out.push(f.dataset.fig+' light figure in dark mode');
  } return out; }"""


def diagrams():
    bad, n = [], 0; rs = [r for r in routes() if 'class="gf' in (D / ((r.strip("/") or "index") + ".html")).read_text()]
    with sync_playwright() as p:
        b = browser(p)
        for mode, st in COLOURS.items():
            pg = context(b, 1280, 900, st).new_page()
            for r in rs: pg.goto(B + r); pg.evaluate("document.querySelectorAll('main details').forEach(d => d.open = true)"); n += pg.locator("main figure.gf").count(); bad += [f"{mode} {r}: {x}" for x in pg.evaluate(FIG_JS)[:3]]
        b.close()
    out(not bad, "diagrams", many(bad) or f"lines and marks at least 3 to 1 in {len(COLOURS)} colour settings ({n} diagrams on {len(rs)} pages)")


# ---------- how things behave ----------
class T:
    def __init__(s, name): s.name, s.ok, s.bad = name, 0, []
    def __call__(s, what, ok, got=""):
        if ok: s.ok += 1
        else: s.bad.append(what + (f" (got {str(got)[:90]!r})" if got != "" else ""))
    def end(s): out(not s.bad, s.name, many(s.bad) or f"{s.ok} checks")


READS = """(() => { const w = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT), h = document.documentElement.classList, c = '%s', k = '%s', e = []; let n;
  while (n = w.nextNode()) { const p = n.parentElement, l = n.data.trim().length; if (l > 11 && p.checkVisibility() && !p.closest('svg,.sr')) e.push([p, l, getComputedStyle(p)[k]]); }
  h.add(c); const all = e.reduce((s, x) => s + x[1], 0), hit = e.reduce((s, x) => s + (getComputedStyle(x[0])[k] !== x[2] ? x[1] : 0), 0); h.remove(c); return Math.round(100 * hit / all); })()"""


def display(pg):
    """Open the display options, wherever the button is at this width."""
    if not pg.locator(".disp").is_visible(): pg.locator("#menu").click(); return pg.locator("#nav [data-open=display]").click()
    pg.locator(".disp").click()


def press_file(pg):
    """Press the first file link on the page and return the address the browser asked for (functions/_lib/download.js counts it)."""
    try:
        with pg.expect_download(timeout=8000) as d: pg.locator("main a[href*='.pdf']:visible").first.click()
        return d.value.url
    except Exception as e: return f"no download: {str(e).splitlines()[0][:90]}"


def behaviour():
    t = T("behaviour")
    with sync_playwright() as p:
        b = browser(p); c = context(b); pg = c.new_page(); ev = pg.evaluate; js = lambda s: ev(s)
        pg.goto(B + "/"); LEFT = []
        c.route("https://www.bom.gov.au/**", lambda r: (LEFT.append(1), r.fulfill(status=200, content_type="text/html", body="<title>Weather</title>weather"))[-1])
        # menus
        tops = pg.locator("#nav .top[aria-expanded]"); tops.nth(0).click(); t("a menu opens", js("!!document.querySelector('.top[aria-expanded=true] + .mega')?.checkVisibility()"))
        tops.nth(1).click(); t("only one menu open", js("document.querySelectorAll('.top[aria-expanded=true]').length") == 1)
        pg.keyboard.press("Escape"); t("Esc closes the menu", js("document.querySelectorAll('.top[aria-expanded=true]').length") == 0); t("Esc puts the focus back", js("document.activeElement.classList.contains('top')"))
        tops.nth(0).click(); pg.locator(".strip p").click(position={"x": 3, "y": 3}); t("a click elsewhere closes the menu", js("document.querySelectorAll('.top[aria-expanded=true]').length") == 0)
        # a file link: a person's press is marked for the download counter, a script's is not, and the link itself stays as it was
        pg.goto(B + "/downloads"); a = pg.locator("main a[href*='.pdf']:visible").first; h = a.get_attribute("href"); url = press_file(pg); t("a pressed file link is marked", url.endswith(h + "?press=1"), url); pg.wait_for_timeout(100)
        t("the mark is gone from the link", a.get_attribute("href") == h, a.get_attribute("href"))
        with pg.expect_download() as d: a.evaluate("x => x.click()")
        t("a link pressed by a script is not marked", d.value.url.endswith(h), d.value.url)
        pg.goto(B + "/")
        # the same menus with a mouse, without a click
        seen = lambda: js("[...document.querySelectorAll('.top[aria-expanded=true]')].map(e => e.textContent.trim()).join()")
        def rest(x, y, ms): pg.mouse.move(x, y, steps=6); pg.wait_for_timeout(ms)
        at = lambda i: (lambda r: (r["x"] + r["width"] / 2, r["y"] + r["height"] / 2))(tops.nth(i).bounding_box())
        rest(*at(0), 300); one = seen(); t("a menu opens when the mouse rests on it", one != "")
        r = pg.locator(".top[aria-expanded=true] + .mega").bounding_box(); rest(r["x"] + r["width"] - 80, r["y"] + 60, 500); t("it stays open on the way to its links", seen() == one, seen())
        rest(*at(1), 400); two = seen(); t("resting on another name changes the menu", two not in ("", one), two)
        rest(640, 700, 600); t("it closes when the mouse leaves", seen() == "", seen())
        tops.nth(1).click(); rest(640, 700, 600); t("a menu opened with a click stays", seen() == two, seen()); pg.keyboard.press("Escape")
        # the full bar stays as the window gets narrower; the Menu button is for tablets held upright and phones
        for w, bar in ((1366, True), (1100, True), (1024, True), (960, True), (820, False), (390, False)):
            pg.set_viewport_size({"width": w, "height": 768}); pg.goto(B + "/")
            t(f"{'the full menu bar' if bar else 'the Menu button'} at {w}", js("document.querySelector('#nav .top').checkVisibility()") == bar and js("document.querySelector('#menu').checkVisibility()") != bar)
            if bar: t(f"nothing in the bar touches at {w}", js("(() => { const r = [...document.querySelectorAll('.hdr-in .logo, .nav .top, .acts > *')].map(e => e.getBoundingClientRect()).filter(b => b.width).sort((a, b) => a.left - b.left); return r.every((b, i) => !i || b.left >= r[i - 1].right - 1) && r[r.length - 1].right <= innerWidth; })()"))
        pg.set_viewport_size({"width": 1280, "height": 900})
        # windows
        for k in ("help", "display", "search"):
            pg.goto(B + "/"); pg.locator(f'.acts [data-open={k}]').click(); t(f"{k} window opens", js(f"document.querySelector('#w-{k}').open")); pg.keyboard.press("Escape"); t(f"Esc closes the {k} window", not js(f"document.querySelector('#w-{k}').open")); t(f"focus returns after {k}", js("document.activeElement.dataset.open") == k, js("document.activeElement.outerHTML.slice(0,60)"))
        t("Esc in a window is not Quick exit", not LEFT)
        pg.goto(B + "/"); pg.keyboard.press("/"); t("/ opens the search", js("document.querySelector('#w-search').open")); pg.keyboard.type("estrogel"); pg.wait_for_timeout(500); t("results as you type", js("document.querySelector('#sr a')?.getAttribute('href')") == "/medicines/estradiol-gel", js("document.querySelector('#sr')?.innerText.slice(0,80)"))
        pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); pg.wait_for_url("**/medicines/estradiol-gel"); t("arrow and Enter open a result", True)
        # display options stay from page to page, and reset
        display(pg); pg.locator('[data-seg=theme] [data-v=dark]').click(); pg.locator('[data-seg=ts] [data-v="1.5"]').click(); pg.locator('[data-sw=hc]').click()
        t("display options apply", js("['dark','ts150','hc'].every(c => document.documentElement.classList.contains(c))")); pg.goto(B + "/costs"); t("and stay on the next page", js("['dark','ts150','hc'].every(c => document.documentElement.classList.contains(c))"))
        display(pg); t("and the window shows them", js("document.querySelector('[data-sw=hc]').getAttribute('aria-pressed')") == "true"); pg.locator("[data-reset]").click(); t("back to the defaults", not js("['dark','ts150','hc'].some(c => document.documentElement.classList.contains(c))") and js("!localStorage.getItem('gamsa.hc')")); pg.keyboard.press("Escape")
        # every accessibility option of the first design is there, and changes nearly all the words on the page, not only the paragraphs
        t("no accessibility option is missing", js("""['[data-seg=ts]','[data-seg=lh]','[data-seg=sp]','[data-seg=cur]','[data-seg=theme]','[data-sw=dyslexic]','[data-sw=easyread]','[data-sw=hc]','[data-sw=cb]','[data-sw=ul]','[data-sw=rm]','[data-sw=dm]','[data-listen]','a[href="/easy"]','[data-reset]'].filter(q => !document.querySelector('#w-display ' + q)).join()""") == "")
        for r in ("/", "/medicines/estradiol-patches", "/supply"):
            pg.goto(B + r)
            for cls, prop, least in (("ts125", "fontSize", 98), ("easy", "fontSize", 98), ("dys", "fontFamily", 98), ("sp1", "letterSpacing", 95), ("lh1", "lineHeight", 75)):
                n = js(READS % (cls, prop)); t(f"{cls} reaches the words on {r}", n >= least, f"{n}%")
        # links into folds and old addresses
        pg.goto(B + "/medicines/estradiol-patches"); sid = js("(() => { const d = [...document.querySelectorAll('main details:not(.refs) [id]')].find(e => !e.closest('details').open); return d ? d.id : ''; })()")
        if sid: pg.goto(B + "/costs"); pg.goto(B + f"/medicines/estradiol-patches#{sid}"); pg.wait_for_timeout(100); t("a link into a closed fold opens it", js(f"document.getElementById('{sid}').checkVisibility()"), sid)
        for a, z in (("/monitoring#sec-monitoring-4", "/monitoring/estradiol"), ("/costs#sec-costs-2", "/costs/paying-less"), ("/using#sec-using-1", "/using/patches"), ("/#/supply", "/supply"), ("/#/medicine/spironolactone", "/medicines/spironolactone")):
            pg.goto("about:blank"); pg.goto(B + a, wait_until="commit")
            try: pg.wait_for_url(re.compile(re.escape(B + z) + r"(#.*)?$"), timeout=3000); t(f"old address {a}", True)
            except Exception: t(f"old address {a}", False, pg.url)
        # reference numbers and words
        pg.goto(B + "/medicines/spironolactone"); pg.locator("sup.cite a").first.click(); t("a reference number shows its source", js("!!document.querySelector('.pop')?.checkVisibility()")); pg.keyboard.press("Escape"); t("Esc closes it", not js("document.querySelector('.pop')?.checkVisibility()"))
        if pg.locator(".term").count(): pg.locator(".term").first.click(); t("a word shows its meaning", len(js("document.querySelector('.pop').innerText")) > 20); pg.keyboard.press("Escape")
        # saved medicines
        pg.locator("[data-save]").first.click(); t("Save turns to Saved", js("document.querySelector('[data-save] span').textContent") == "Saved"); pg.goto(B + "/"); t("saved medicine on the home page", "Spironolactone" in js("document.querySelector('#mine').innerText")); pg.locator("[data-unsave]").click(); t("and cleared", js("document.querySelector('#mine').hidden") and not js("localStorage.getItem('gamsa.mine')"))
        # lists
        pg.goto(B + "/medicines"); n = js("document.querySelectorAll('main li[data-s]').length"); pg.fill("#mq", "testogel"); t("A to Z narrows", js("document.querySelectorAll('main li[data-s]:not([hidden])').length") < n and "estosterone" in js("document.querySelector('main li[data-s]:not([hidden])').innerText")); pg.fill("#mq", "zzzz"); t("says when nothing matches", not js("document.querySelector('#mnone').hidden"))
        pg.goto(B + "/supply"); pg.fill("#mq", "patch"); t("supply list narrows", 0 < js("document.querySelectorAll('main li[data-s]:not([hidden])').length") < js("document.querySelectorAll('main li[data-s]').length"))
        pg.goto(B + "/alerts"); boxes = pg.locator("#feedMake input"); boxes.nth(0).check(); boxes.nth(1).check(); ids = js("[...document.querySelectorAll('#feedMake input:checked')].map(i => i.value).join(',')"); t("own feed address follows the ticks", js("document.querySelector('#feedUrl').textContent").endswith("/feed?m=" + ids)); t("every medicine can be ticked", boxes.count() == len(json.loads((ROOT / "content/medicines.json").read_text())["medicines"]), boxes.count())
        # tools
        for r, f, o in (("/costs/paying-less", "#calc", "#ca-out"), ("/costs", "#calc", "#ca-out"), ("/costs/at-the-counter", "#calc", "#ca-out")):
            pg.goto(B + r)
            if pg.locator(f).count(): break
        if pg.locator("#calc").count():
            a = js("document.querySelector('#ca-out').innerText"); pg.select_option("#ca-card", "c"); z = js("document.querySelector('#ca-out').innerText"); t("cost tool follows the concession card", a != z and "$" in z, z[:60])
        else: t("cost tool found", False)
        r = next((x for x in routes() if 'id="plan"' in (D / ((x.strip("/") or "index") + ".html")).read_text()), "")
        if r:
            pg.goto(B + r); pg.select_option("#pl-k", "3.5"); pg.fill("#pl-d", "2026-12-28"); x = js("[...document.querySelectorAll('#pl-out li')].slice(0,3).map(l => l.textContent)"); t("dose dates: twice a week is Monday and Thursday", [y[:3] for y in x] == ["Thu", "Mon", "Thu"], x)
            pg.select_option("#pl-k", "m"); pg.fill("#pl-n", "1"); pg.fill("#pl-d", "2027-01-31"); x = js("[...document.querySelectorAll('#pl-out li')].slice(0,2).map(l => l.textContent)"); t("dose dates: a month after 31 January is 28 February", "28 Feb" in x[0] and "31 Mar" in x[1], x)
        r = next((x for x in routes() if 'id="scr"' in (D / ((x.strip("/") or "index") + ".html")).read_text()), "")
        if r: pg.goto(B + r); pg.fill("#sc-a", "52"); [pg.locator("#scr input[type=checkbox]").nth(i).check() for i in range(pg.locator("#scr input[type=checkbox]").count())]; x = js("document.querySelector('#sc-out').innerText"); t("health check tool lists checks", "Cervical" in x and "Bowel" in x and "Breast" in x, x[:80])
        # signs to act on are one press away on every medicine page that has them
        pg.goto(B + "/medicines/estradiol-patches"); pg.locator(".act-now").click(); pg.wait_for_timeout(150); t("When to get help goes to the signs to act on", 0 <= js("document.getElementById('side-effects-that-need-attention').getBoundingClientRect().top") < 400)
        pg.goto(B + "/changes"); m = pg.locator("main details.rest").first; m.locator("summary").click(); t("More in What's changed opens", js("document.querySelector('main details.rest').open"))
        # phone: accessibility options in the top strip, and a button that names the section on screen and lists them all
        cp = context(b, 390, 844, is_mobile=True, has_touch=True, reduced_motion="reduce"); q = cp.new_page(); q.goto(B + "/medicines/estradiol-patches"); jq = q.evaluate
        q.locator(".strip-a").click(); t("phone: accessibility options open from the top strip", jq("document.querySelector('#w-display').open")); q.keyboard.press("Escape")
        t("phone: no section button at the top", not q.locator(".where").is_visible()); q.evaluate("document.getElementById('doses-used-in-australia').scrollIntoView()"); q.wait_for_timeout(300)
        t("phone: section button names the section", q.locator(".where").is_visible() and jq("document.querySelector('.where b').textContent") == jq("document.querySelector('.toc-m a[href=\"#doses-used-in-australia\"]').textContent"))
        q.locator(".where").click(); t("phone: it opens the list of sections", jq("document.querySelector('#w-toc').open")); q.keyboard.press("Escape"); t("phone: Esc closes it, focus goes back", not jq("document.querySelector('#w-toc').open") and jq("document.activeElement.classList.contains('where')"))
        q.locator(".where").click(); q.locator('#w-toc a[href="#supply"]').click(); q.wait_for_timeout(300); t("phone: a section in the list goes there", not jq("document.querySelector('#w-toc').open") and -5 <= jq("document.getElementById('supply').getBoundingClientRect().top") < 300)
        q.evaluate("scrollTo(0, 1e6)"); q.wait_for_timeout(300); t("phone: section button stays clear of the footer", not q.locator(".where").is_visible()); cp.close()
        # 404
        r = pg.goto(B + "/no-such-page"); t("unknown address answers 404", r.status == 404); t("and helps", pg.locator("main a").count() > 2)
        # discreet browsing: nothing left in the tab's history
        c2 = context(b, session={"dm": "1"}); q = c2.new_page(); q.goto(B + "/"); n0 = q.evaluate("history.length"); q.locator("main a[href^='/medicines']").first.click(); q.wait_for_url("**/medicines**"); q.locator("main a[href^='/medicines/']").first.click(); q.wait_for_url("**/medicines/**"); t("discreet browsing keeps no trail", q.evaluate("history.length") == n0, q.evaluate("history.length"))
        # Quick exit
        for how in ("button", "Esc twice"):
            c3 = context(b, store={"mine": '[{"i":"spironolactone","n":"Spironolactone"}]', "hc": "1"}); q = c3.new_page(); gone = []
            c3.route("https://www.bom.gov.au/**", lambda r: (gone.append(1), r.fulfill(status=200, content_type="text/html", body="<title>Weather</title>weather"))[-1])
            q.goto(B + "/"); q.goto(B + "/medicines/spironolactone")
            if how == "button": q.locator("#exit").click()
            else: q.keyboard.press("Escape"); q.keyboard.press("Escape")
            q.wait_for_url("https://www.bom.gov.au/**", timeout=5000); q.go_back(); q.wait_for_timeout(200)
            t(f"Quick exit ({how}) opens the weather", bool(gone)); t(f"Quick exit ({how}): Back does not return to the page", q.evaluate("location.pathname") == "/", q.url); c3.close()
        # read aloud needs a voice, which a test browser may not have: only that it loads without error
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(B + "/costs"); lb = pg.locator("main [data-listen]").first
        if lb.count() and lb.is_visible(): lb.click(); pg.wait_for_timeout(300)
        t("read aloud starts without an error", not errs, errs)
        b.close()
    t.end()


CASES = {"patches": "patch", "Reandron": "testosterone undecanoate", "safety net": "less|safety", "injection": "inject", "Closing the Gap": "less", "Estradot": "estradiol patches", "how much does testosterone cost": "cost|pay|pbs", "cant find my medicine": "supply|shortage",
         "start hormones": "start", "HRT": "start", "first appointment": "start", "informed consent": "start", "pronouns": "words", "injection at home": "injecting", "pap smear": "health checks", "mammogram": "health checks", "airport": "travel", "microdose": "low-dose", "enby": "low-dose",
         "coming off": "stopping", "detransition": "stopping", "testostrone": "testosterone", "spiro": "spironolactone", "estrodial": "estradiol", "jab": "inject", "morning after pill": "contraception|related|emergency", "bicalutamide": "bicalutamide", "change my name": "pharmacy", "sport": "sport",
         "my health record": "questions", "blood test": "blood test", "needles": "inject|needle", "shortage": "supply|shortage", "under 18": "parents", "wpath": "guide", "concession card": "pay|cost|less", "hair loss": "finasteride|minoxidil|add-on", "acne": "doxy|acne|isotret|retinoid|add",
         # the pages added in Dec 2026
         "can i drink alcohol": "/interactions", "drug interactions": "/interactions", "st john's wort": "/interactions", "smoking": "/interactions", "chest pain": "/warning-signs", "warning signs": "/warning-signs",
         "blood clot": "/warning-signs|/travel", "top surgery": "/related-care|/resources", "vaginoplasty": "/related-care", "chest binder": "/resources", "tucking": "/resources", "voice training": "/resources",
         "laser hair removal": "/add-on", "going to hospital": "/hospital", "make a complaint": "/hospital", "conversion therapy": "/hospital", "can i give blood": "/questions",
         "missed dose": "/using", "patch fell off": "/using/patches", "gp near me": "/where-to-start", "find a doctor": "/where-to-start", "my son is trans": "/parents", "depressed": "/resources", "suicide": "/resources",
         "sublingual": "/using/tablets", "injection estrogen": "/doses/oestrogen", "haematocrit": "/monitoring/testosterone", "potassium": "/monitoring/blockers", "weight gain": "/warning-signs", "natural alternatives": "/interactions", "blood donation": "/questions"}
# searches that must show phone numbers above the results
SOS = {"suicide": "131114", "i want to kill myself": "131114", "self harm": "131114", "depressed": "131114", "overdose": "131126", "i took too much": "131126"}


def search():
    bad = []
    with sync_playwright() as p:
        b = browser(p); pg = context(b).new_page()
        for q, want in CASES.items():
            pg.goto("about:blank"); pg.goto(f"{B}/search#q={q}")
            try: pg.wait_for_selector("#srout li h2", timeout=4000)
            except Exception: bad.append(f"'{q}' finds nothing"); continue
            a = pg.evaluate("[...document.querySelectorAll('#srout h2 a')].slice(0,1).map(a => a.textContent + ' ' + a.getAttribute('href'))[0]")
            if not re.search(want, a, re.I): bad.append(f"'{q}' finds {a!r} first")
        for q, tel in SOS.items():
            pg.goto("about:blank"); pg.goto(f"{B}/search#q={q}"); pg.wait_for_timeout(350)
            if not pg.evaluate(f"!!document.querySelector('#srout .sos a[href=\"tel:{tel}\"]') && !!document.querySelector('#srout .sos a[href=\"tel:000\"]')"): bad.append(f"'{q}' does not show the help lines")
        pg.goto("about:blank"); pg.goto(f"{B}/search#q=patches"); pg.wait_for_selector("#srout li h2")
        if pg.evaluate("!!document.querySelector('.sos')"): bad.append("'patches' shows the help lines")
        t = pg.evaluate("document.querySelectorAll('script[src*=\"search\"]').length"); b.close()
    out(not bad, "search", many(bad) or f"{len(CASES)} everyday searches find the right page first")


def forms():
    t = T("forms")
    with sync_playwright() as p:
        b = browser(p); c = context(b); sent = []
        c.route("https://challenges.cloudflare.com/**", lambda r: r.fulfill(status=200, content_type="text/javascript", body="window.turnstile={render:()=>1,getResponse:()=>'tok',reset:()=>{}};window.gamsaTurnstile();"))
        def api(r):
            if r.request.method == "POST": sent.append((r.request.url, r.request.post_data_json)); return r.fulfill(status=200, content_type="application/json", body='{"ok":true,"published":true}')
            r.fulfill(status=200, content_type="application/json", body='{"ok":true,"reports":[{"medicine":"Estradot 50","status":"in_stock","pharmacy":"<b>Test</b>","suburb":"Norwood 5067","createdAt":"2026-12-24T01:00:00Z"}]}')
        c.route(B + "/api/**", api); pg = c.new_page(); js = pg.evaluate
        for r, form in (("/feedback", "feedback"), ("/supply", "reports"), ("/pharmacy-reports", "pharmacy")):
            pg.goto(B + r); f = pg.locator(f"form[data-form={form}]"); f.scroll_into_view_if_needed(); f.locator("button[type=submit]").click(); pg.wait_for_timeout(100)
            n = f.locator("[aria-invalid=true]").count(); t(f"{form}: empty form says what is missing", n > 0 and f.locator(".err").count() == n, n); t(f"{form}: the focus goes to the first problem", js("document.activeElement.getAttribute('aria-invalid')") == "true"); t(f"{form}: the message is tied to its box", js("(() => { const e = document.querySelector('[aria-invalid=true]'); return (e.getAttribute('aria-describedby') || '').split(' ').some(i => document.getElementById(i)?.className === 'err'); })()")); t(f"{form}: nothing sent", not sent)
            for i in range(f.locator("input[required], textarea[required]").count()):
                e = f.locator("input[required], textarea[required]").nth(i); nm = e.get_attribute("name")
                e.fill({"message": "A test message", "ahpra": "PHA0001234567", "medicine": "Estradot 50", "region": "Norwood 5067", "location": "Norwood 5067", "pharmacy": "Test Pharmacy"}.get(nm, "Test words"))
            pg.wait_for_timeout(150); f.locator("button[type=submit]").click(); pg.wait_for_timeout(300)
            t(f"{form}: sends once it is filled in", len(sent) == 1 and sent[0][0].endswith("/api/" + form) and sent[0][1].get("token") == "tok", sent or f.locator("[data-say]").inner_text()); t(f"{form}: says thank you", "Thank you" in f.locator("[data-say]").inner_text(), f.locator("[data-say]").inner_text()); sent.clear()
        pg.goto(B + "/sightings"); pg.wait_for_timeout(300); t("reports show, and their words can't change the page", "<b>Test</b>" in js("document.querySelector('[data-feed]').innerText"), js("document.querySelector('[data-feed]').innerText")[:80])
        pg.goto(B + "/feedback#page=/costs"); t("spam check loads only when a form is used", js("!document.querySelector('script[src*=challenges]')")); b.close()
    t.end()


def keyboard():
    t = T("keyboard")
    with sync_playwright() as p:
        b = browser(p); c = context(b); pg = c.new_page(); js = pg.evaluate; pg.goto(B + "/"); seen, dim = [], []
        for _ in range(60):
            pg.keyboard.press("Tab"); r = js("""(() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e), b = e.getBoundingClientRect(); return [e.id || e.className || e.tagName, (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== 'none', b.width > 0 && b.bottom > 0 && b.top < innerHeight]; })()""")
            if r: seen.append(str(r[0])); (None if r[1] and r[2] else dim.append(str(r[0])))
        for n, k in (("skip link", "skip"), ("menus", "top"), ("search", "search"), ("display options", "disp"), ("help", "help"), ("Quick exit", "exit")): t(f"Tab reaches {n}", any(k in s for s in seen))
        t("the focus can always be seen", not dim, dim[:4])
        pg.goto(B + "/"); pg.keyboard.press("Tab"); pg.keyboard.press("Enter"); pg.wait_for_timeout(60); t("the skip link goes to the content", js("document.activeElement.id") == "main", js("document.activeElement.id"))
        pg.focus("#nav .top[aria-expanded]"); pg.keyboard.press("Enter"); t("Enter opens a menu", js("!!document.querySelector('.top[aria-expanded=true]')")); pg.keyboard.press("Tab"); t("Tab goes into it", js("!!document.activeElement.closest('.mega')"))
        for _ in range(60):
            pg.keyboard.press("Tab")
            if not js("!!document.activeElement.closest('.mega')"): break
        t("and leaving it closes it", not js("!!document.querySelector('#nav .mega:popover-open, .top[aria-expanded=true]:not(:focus)')") or js("document.activeElement.classList.contains('top')"))
        c2 = context(b, 390, 844); q = c2.new_page(); q.goto(B + "/"); q.focus("#menu"); q.keyboard.press("Enter"); t("phone menu opens with Enter", q.evaluate("document.querySelector('#nav').classList.contains('open')")); q.keyboard.press("Escape"); t("and closes with Esc, focus on Menu", q.evaluate("document.activeElement.id") == "menu")
        b.close()
    t.end()


def printing():
    bad = []
    with sync_playwright() as p:
        b = browser(p); pg = context(b, 794, 1123, {"theme": "dark"}).new_page()
        for r in ("/costs/brands", "/easy/helping", "/clinician-guide", "/medicines/testosterone-undecanoate", "/using/injecting-at-home", "/monitoring/estradiol", "/supply"):
            pg.goto(B + r); pg.emulate_media(media="print"); pg.evaluate("dispatchEvent(new Event('beforeprint'))"); pg.wait_for_timeout(80)
            if (x := pg.evaluate(WIDE)): bad.append(f"{r}: cut off at the edge: {x}")
            if pg.evaluate("[...document.querySelectorAll('.hdr,.nav,dialog,.where,.up,.strip-a')].some(e => e.checkVisibility())"): bad.append(f"{r}: menus print")
            if pg.evaluate("[...document.querySelectorAll('main details')].some(d => !d.open)"): bad.append(f"{r}: closed folds")
            if pg.evaluate("(() => { const m = getComputedStyle(document.body).backgroundColor.match(/[\\d.]+/g).map(Number); return m[3] !== 0 && m[0] + m[1] + m[2] < 600; })()"): bad.append(f"{r}: prints on a dark page")
            pg.emulate_media(media="screen")
        b.close()
    out(not bad, "print", many(bad) or "A4: nothing cut off, no menus, folds open, light page")


def nojs():
    bad = []
    with sync_playwright() as p:
        b = browser(p); pg = context(b, 390, 844, java_script_enabled=False).new_page()
        for r in ONLY or KEY:
            if r.startswith(("/search", "/explore")): continue
            pg.goto(B + r)
            if len(pg.locator("main").inner_text()) < 300: bad.append(f"{r}: hardly any words")
            if not pg.locator("main h1").is_visible(): bad.append(f"{r}: no heading")
        pg.goto(B + "/")
        if pg.locator(".strip-a").is_visible(): bad.append("the accessibility button shows but cannot work")
        pg.locator("#menu").click()
        if not pg.locator("#site-map a[href='/costs']").first.is_visible(): bad.append("the menu link does not reach the list of pages")
        pg.goto(B + "/medicines/spironolactone"); d = pg.locator("main details summary").first; d.click()
        if not pg.locator("main details[open]").count(): bad.append("folds do not open")
        b.close()
    out(not bad, "scripts off", many(bad) or "pages, menu link and folds work without scripts")


WATCH = """(() => { window.__v = {lcp: 0, sh: []}; new PerformanceObserver(l => { for (const e of l.getEntries()) __v.lcp = e.startTime; }).observe({type: 'largest-contentful-paint', buffered: true});
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) __v.sh.push([e.startTime, e.value, (e.sources || []).slice(0, 2).map(s => s.node && s.node.nodeType === 1 ? s.node.tagName + '.' + String(s.node.className).slice(0, 30) : '?').join(' ')]); }).observe({type: 'layout-shift', buffered: true}); })();"""
CLS = """() => { let best = 0, cur = 0, st = 0, last = -1e9, who = ''; for (const [t, v, s] of __v.sh) { if (t - last > 1000 || t - st > 5000) { cur = 0; st = t; } cur += v; last = t; if (cur > best) { best = cur; who = s; } } return [__v.lcp / 1000, best, who, performance.getEntriesByType('resource').concat(performance.getEntriesByType('navigation')).reduce((a, e) => a + (e.transferSize || 0), 0) / 1024]; }"""


def speed():
    rows = []
    with sync_playwright() as p:
        b = browser(p)
        for w, h, cpu in ((390, 844, 4), (1280, 800, 1)):
            for r in ONLY or KEY:
                c = context(b, w, h, reduced_motion="no-preference"); c.add_init_script(WATCH); pg = c.new_page(); s = c.new_cdp_session(pg); s.send("Emulation.setCPUThrottlingRate", {"rate": cpu}); s.send("Network.enable")
                if cpu > 1: s.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 200000, "uploadThroughput": 90000})   # Lighthouse's slow phone
                pg.goto(B + r, wait_until="load"); pg.wait_for_timeout(500); pg.evaluate("async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * .8) { scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } }"); pg.wait_for_timeout(200)
                rows.append((w, r, *pg.evaluate(CLS))); c.close()
        b.close()
    bad = [f"{w}px {r}: main content after {l:.1f} s" for w, r, l, *_ in rows if l > 2.5] + [f"{w}px {r}: jumps ({c:.2f}, {who})" for w, r, l, c, who, k in rows if c > .1]
    ph = [x for x in rows if x[0] == 390]
    if os.environ.get("ALL"): print("\n".join(f"  {w:5} {r:40} LCP {l:.2f}s CLS {c:.3f} {k:.0f} KB {who if c > .02 else ''}" for w, r, l, c, who, k in rows))
    out(not bad, "speed", many(bad) or f"slow phone: main content after {sum(x[2] for x in ph) / len(ph):.1f} s on average, {max(x[2] for x in ph):.1f} s at worst; {sum(x[5] for x in ph) / len(ph):.0f} KB on average; biggest jump {max(x[3] for x in rows):.3f}")


def _local(r):
    """WebKit obeys "upgrade-insecure-requests" even on 127.0.0.1, so that one rule is taken out for the test (the live site is https)."""
    if not r.request.url.startswith(B): return r.abort()
    a = r.fetch(); h = {k: re.sub(r"\s*upgrade-insecure-requests;?", "", v) if k.lower() == "content-security-policy" else v for k, v in a.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
    r.fulfill(status=a.status, headers=h, body=a.body())


# where things sit on the page: headings, cards, pictures, tables, buttons, columns
PLACES = """() => { const o = []; for (const e of document.querySelectorAll('.hdr, .hdr .logo, #nav, .hdr button, main h1, main h2, main h3, main .card, main figure, main figure svg, main table, main .btn, main .hub > *, main .paths > *, main input, main select, main .st, .foot, .foot h2')) {
  if (!e.checkVisibility({visibilityProperty: true, contentVisibilityAuto: true})) continue; const r = e.getBoundingClientRect(); if (r.width < 3 || r.height < 3 || r.right < 0) continue;
  o.push([e.tagName + (e.id ? '#' + e.id : '') + (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ')[0] : '') + ' ' + e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 24), Math.round(r.left), Math.round(r.width), Math.round(r.height)]); } return [document.documentElement.scrollHeight, o]; }"""
ENGINE_PAGES = KEY + ["/trans", "/allies", "/interactions", "/warning-signs", "/hospital", "/questions", "/sport", "/medicines/bicalutamide", "/medicines/estradiol-patches", "/using/patches", "/using/gel",
                      "/costs/at-the-counter", "/easy/hospital", "/terminology", "/changes"]
ENGINE_SIZES = ((320, 640), (390, 844), (484, 1112), (844, 390), (768, 1024), (1024, 768), (1440, 900), (1920, 1080))


def engine(job):
    """One browser at one size: problems found, and where everything sits (to compare with Chrome)."""
    name, (w, h) = job; bad, at = [], {}
    with sync_playwright() as p:
        try: b = browser(p) if name == "chromium" else getattr(p, name).launch()
        except Exception: return name, w, None, at
        for theme in ("light", "dark"):
            c = context(b, w, h, {"theme": theme}, bar=False); c.route("**/*", _local); pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:90]))
            for r in ONLY or ENGINE_PAGES:
                pg.goto(B + r, wait_until="load"); pg.evaluate("document.fonts.ready.then(() => 0)"); pg.wait_for_timeout(150); t = f"{w}px {r}"
                if SHOTS and r != "/explore": pathlib.Path(SHOTS).mkdir(parents=True, exist_ok=True); pg.screenshot(path=f"{SHOTS}/{name}-{theme}-{w}{r.replace('/', '_')}.jpg", type="jpeg", quality=70, full_page=True, animations="disabled")
                if theme == "dark": continue
                if (x := pg.evaluate(WIDE)): bad.append(f"{t}: wider than the screen: {x}")
                if not pg.evaluate("!!document.querySelector('.view.on h1, h1')"): bad.append(f"{t}: no heading")
                if r != "/explore": bad += [f"{t}: {x}" for x in pg.evaluate(WORDS)]; at[r] = pg.evaluate(PLACES)
            if theme == "light":
                pg.goto(B + "/"); display(pg); pg.wait_for_timeout(200)
                if not pg.evaluate("document.querySelector('#w-display').open"): bad.append(f"{w}px: display options do not open")
                pg.goto(B + "/downloads"); url = press_file(pg)
                if "press=1" not in url: bad.append(f"{w}px /downloads: a pressed file link is not marked for the download counter ({url})")
            bad += [f"{w}px script error: {e}" for e in errs[:3]]; c.close()
        b.close()
    return name, w, bad, at


def engines():
    """Safari's engine (WebKit) and Firefox: the same checks as Chrome, and everything in the same place as in Chrome."""
    names = ("chromium", "webkit", "firefox"); got = {}
    with mp.Pool(min(4, os.cpu_count() or 2)) as pool:
        for name, w, bad, at in pool.imap_unordered(engine, [(n, s) for n in names for s in ENGINE_SIZES]): got[name, w] = bad, at
    for name in names[1:]:
        if got[name, 390][0] is None: out(None, f"engine {name}", "not installed"); continue
        bad = []
        for w, _ in ENGINE_SIZES:
            x, at = got[name, w]; bad += x
            for r, (tall, els) in (got["chromium", w][1] or {}).items():
                t2, e2 = at.get(r, (0, []))
                if abs(tall - t2) > max(150, tall * .06): bad.append(f"{w}px {r}: page {t2} px tall, {tall} in Chrome")
                if [e[0] for e in els] != [e[0] for e in e2]: bad.append(f"{w}px {r}: shows {len(e2)} parts, {len(els)} in Chrome: " + "; ".join(sorted({e[0] for e in els} ^ {e[0] for e in e2})[:3])); continue
                # a button or label at the end of a row may move to the next line (letters are a hair wider or narrower): its size still has to match
                off = [f"{a[0]} is {b[1:]}, {a[1:]} in Chrome" for a, b in zip(els, e2) if (abs(a[1] - b[1]) > 16 and not re.search(r"\.(btn|st) ", a[0])) or abs(a[2] - b[2]) > 24 or abs(a[3] - b[3]) > max(64, a[3] * .2)]
                if off: bad.append(f"{w}px {r}: {off[0]}" + (f" (+{len(off) - 1})" if len(off) > 1 else ""))
        out(not bad, f"engine {name}", many(bad, 40) or f"{len(ONLY or ENGINE_PAGES)} pages at {len(ENGINE_SIZES)} widths, {ENGINE_SIZES[0][0]} to {ENGINE_SIZES[-1][0]} px: works, and looks the same as in Chrome")


ALL = {"pages": pages, "sizes": sizes, "words": words, "touch": touch, "header": header, "panels": panels, "diagrams": diagrams, "behaviour": behaviour, "search": search, "forms": forms, "keyboard": keyboard, "print": printing, "nojs": nojs, "speed": speed, "engines": engines}
if __name__ == "__main__":
    for k in [a.lstrip("-").replace("engines-only", "engines") for a in sys.argv[1:] if not a.startswith("/")] or ALL:
        try: ALL[k]()
        except Exception as e: out(False, k, f"the check itself stopped: {type(e).__name__} {str(e)[:300]}")
