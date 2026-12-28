"""Everything the build writes besides the pages: sitemap, shortage feed, headers, redirects, the saved-copies worker, and the
small modules the Cloudflare Functions read. Called by build.py after pages.build()."""
import datetime, email.utils, html, json, os, re, shutil
from . import data as D, layout as L, parts as X
from .data import R

SITE = L.SITE


def _keep(path, text):
    """Write a generated file only when its contents changed, so the daily robots do not make empty commits."""
    if not path.exists() or path.read_text(encoding="utf-8") != text: path.write_text(text, encoding="utf-8")


def sitemap(out, urls, lastmod):
    (out/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                   + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{lastmod(u)}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    (out/"robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")


def _when(text):
    """"2026-12-28..." or "16 Jun 2023" as a date, or None."""
    for part, form in ((str(text)[:10], "%Y-%m-%d"), (str(text), "%d %b %Y"), (str(text), "%d %B %Y")):
        try: return datetime.datetime.strptime(part, form).replace(tzinfo=datetime.timezone.utc)
        except ValueError: pass


def feed(out):
    """feed.xml: every product under a current TGA notice. functions/feed.js filters it by the medicine named in <category>."""
    items = ""
    for r in D.meds["medicines"]:
        if r.get("status") in (None, "in_supply", "unverified"): continue
        name = X.product(r); st = r.get("statusLabel") or str(r["status"]).replace("_", " ").title()
        dt = _when(r.get("lastVerified")) or _when(r.get("since")) or _when(D.meds.get("generatedAt")) or datetime.datetime.now(datetime.timezone.utc)
        slug = X.MED_OF.get(r["id"], ""); back = str(r.get("expectedReturn") or "—")
        text = (r.get("note") or st).rstrip(". ") + ". " + ("Not returning" if "not returning" in back.lower() else "Expected return: " + back) + f". TGA status as checked {X.CHECKED}."
        items += (f"<item><title>{html.escape(st + ': ' + name)}</title><link>{SITE}{'/medicines/' + slug if slug else '/supply'}</link>" + (f'<category domain="{SITE}/medicines">{slug}</category>' if slug else "")
                  + f'<guid isPermaLink="false">{html.escape("gamsa-" + r["id"] + "-" + r["status"])}</guid><pubDate>{email.utils.format_datetime(dt)}</pubDate><description>{html.escape(text)}</description></item>')
    (out/"feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>GAMSA shortage alerts</title><link>{SITE}/supply</link>'
                                "<description>Gender-affirming medicines in Australia under a current TGA shortage notice. Rebuilt daily.</description><language>en-au</language>" + items + "</channel></rss>\n")


# ---------- small modules for functions/ ----------
# the medicine and brand words a community sighting may use and still show straight away (functions/_lib/sighting_check.js).
# Forms, strengths and small words are left out: they are not a medicine's name.
_FORMS = set("""and with for the of or in to from day days week weeks month months hour hours year years per used
 patch patches gel tablet tablets capsule capsules cream injection injections implant implants pump sachet sachets pessary
 pessaries device intrauterine topical vaginal sequential oral depot blockers puberty analogues esters low sequi conti forte
 continuous men women extra strength mixed""".split())


def modules(out):
    lib = R/"functions/_lib"; M = D.medinfo["medicines"]; by = "// Written by build.py from {}. Do not edit by hand.\n"
    _keep(lib/"feed_names.js", by.format("content/medicines.json") + "export const FEED_NAMES = " + json.dumps({m["id"]: m["name"] for m in M}, indent=1, sort_keys=True, ensure_ascii=False) + ";\n")
    words = set("oestradiol estradiol oestrogen estrogen testosterone progesterone hrt triptorelin diphereline estramon bicalutamide cosudex".split())
    for m in M:
        for s in [m["name"], m.get("generic") or "", *(m.get("brands") or [])]: words |= {w for w in re.findall(r"[a-z]{2,}", s.lower()) if w not in _FORMS}
    _keep(lib/"medicine_words.js", by.format("content/medicines.json") + "export const MEDICINE_WORDS = " + json.dumps(sorted(words), indent=1, ensure_ascii=False) + ";\n")
    # the download counter (functions/_lib/download.js) answers /guides|clinicians|allies/<file>, where _redirects does not reach
    rows = [l.split() for l in (R/"static/_redirects").read_text().splitlines()]
    fr = {p[0]: p[1] for p in rows if len(p) >= 2 and re.match(r"^/(guides|clinicians|allies)/[^/]+\.(pdf|zip)$", p[0], re.I)}
    _keep(lib/"file_redirects.js", by.format("static/_redirects") + "export const FILE_REDIRECTS = " + json.dumps(fr, indent=1, sort_keys=True) + ";\n")
    # the handover guide, shown behind the admin sign-in at /admin/guide (functions/admin/guide.js). Always written: the admin pages need it.
    g = R/"docs/handover-guide.md"
    md = g.read_text(encoding="utf-8") if g.exists() else "# GAMSA handover guide\n\nThe file docs/handover-guide.md is missing from the repository.\n"
    pics = {f.name: x for f in sorted((R/"docs/handover-pictures").glob("*.svg")) if (x := _guide_pic(f.name, f.read_text(encoding="utf-8")))}
    _keep(lib/"guide_md.js", by.format("docs/handover-guide.md and docs/handover-pictures/") + "export const GUIDE_MD = " + json.dumps(md, ensure_ascii=False) + ";\nexport const GUIDE_PICS = " + json.dumps(pics, ensure_ascii=False) + ";\n")


# The guide's pictures are drawn inside the page, so they use the site's fonts. Each picture's ids get their own prefix (several share one
# page), and a picture with anything that could run or fetch something is left out.
def _guide_pic(name, svg):
    if re.search(r"<script|<foreignObject|<iframe|<image\b|<use\b|\son[a-z]+\s*=|javascript:|xlink:href|href\s*=\s*\"(?!#)|url\(\s*['\"]?(?!#)|@import", svg, re.I):
        print("guide picture left out (unsafe content):", name); return None
    svg = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<metadata\b.*?</metadata>\s*", "", svg, flags=re.S)   # content-credential data: not drawn
    p = "p" + re.sub(r"[^a-z0-9]", "", name.lower()) + "-"
    svg = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{p}{m.group(1)}"', svg)
    svg = re.sub(r"url\(#([^)\s]+)\)", lambda m: f"url(#{p}{m.group(1)})", svg)
    svg = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{p}{m.group(1)}"', svg)
    svg = re.sub(r'aria-(labelledby|describedby)="([^"]+)"', lambda m: f'aria-{m.group(1)}="' + " ".join(p + t for t in m.group(2).split()) + '"', svg)
    svg = re.sub(r"<svg\b([^>]*)>", lambda m: "<svg" + re.sub(r'\s(width|height|xmlns:[a-z0-9]+)="[^"]*"', "", m.group(1)) + ' focusable="false">', svg, count=1)
    return svg.strip()


# ---------- the offline switch ----------
# site-config.json "offline": true makes every page show one short maintenance page. The admin area, forms and downloads are Functions,
# which _redirects never touches, so they keep working. Set it back to false to bring the site back.
MAINTENANCE_PAGE = """<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>GAMSA is offline for now</title>
<style>
  body{margin:0;background:#F6F8FA;color:#10181F;font:17px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;}
  main{max-width:560px;margin:8vh auto;padding:32px 28px;background:#fff;border:1px solid #DCE3E8;border-radius:18px;}
  .logo{display:flex;align-items:center;gap:12px;margin-bottom:20px;font-weight:700;color:#0B5D7A;font-size:15px;}
  .logo svg{width:44px;height:44px;}
  h1{font-size:26px;line-height:1.25;margin:0 0 12px;color:#0B5D7A;}
  p{margin:0 0 14px;} ul{margin:0 0 14px;padding-left:22px;} li{margin-bottom:6px;}
  a{color:#0B5D7A;} .small{font-size:15px;color:#4A5966;margin-top:20px;}
  @media (prefers-color-scheme:dark){body{background:#0E161C;color:#E8EEF2;} main{background:#15212A;border-color:#2A3A46;}
    h1,.logo,a{color:#7CC8E4;} .small{color:#B3C0CA;}}
</style></head>
<body><main>
<div class="logo">{{LOGO}}<span>Gender-Affirming Medicines<br>South Australia</span></div>
<h1>GAMSA is offline for now</h1>
<p>This site is closed for maintenance. Please try again later.</p>
<p>While it is offline:</p>
<ul>
<li>For questions about your medicines, talk to your pharmacist or prescriber.</li>
<li>For current medicine shortages, see the <a href="https://apps.tga.gov.au/shortages/search">TGA medicine shortage reports database</a>.</li>
<li>In an emergency, call 000.</li>
</ul>
<p class="small">GAMSA: <a href="mailto:enquiries@gamsa.au">enquiries@gamsa.au</a></p>
</main></body></html>
"""


def static(out):
    shutil.copytree(R/"static", out, dirs_exist_ok=True)
    if not D.SAVED_COPY: (out/"sw.js").write_text(D.SW_OFF)
    if D.CFG.get("offline") is True:
        (out/"maintenance.html").write_text(MAINTENANCE_PAGE.replace("{{LOGO}}", (R/"static/logo.svg").read_text()))
        (out/"_redirects").write_text("# offline switch (site-config.json): every page shows the maintenance page\n/*  /maintenance  200\n" + (out/"_redirects").read_text())
    (out/"version.txt").write_text((os.environ.get("CF_PAGES_COMMIT_SHA") or "local") + "\n")   # tools/live_check.py reads it: is the new version live yet?


# ---------- security headers ----------
# Browsers report anything this policy blocks to /api/csp-report; the totals are on /admin. 'unsafe-inline' stays in style-src because
# drawings and a few pages use style="" attributes. The one inline script is allowed by its hash, worked out from the script itself.
def headers(out, script_hash):
    csp = "; ".join(["default-src 'self'", f"script-src 'self' {script_hash} https://static.cloudflareinsights.com https://challenges.cloudflare.com", "frame-src https://challenges.cloudflare.com",
                     "style-src 'self' 'unsafe-inline'", "font-src 'self'", "img-src 'self' data:", "connect-src 'self' https://cloudflareinsights.com", "frame-ancestors 'none'", "base-uri 'self'",
                     "form-action 'self'", "object-src 'none'", "upgrade-insecure-requests", "report-uri /api/csp-report"])
    (out/"_headers").write_text("\n".join(["/*", "  Content-Security-Policy: " + csp, "  Strict-Transport-Security: max-age=31536000; includeSubDomains", "  X-Content-Type-Options: nosniff",
        "  X-Frame-Options: DENY", "  Referrer-Policy: strict-origin-when-cross-origin", "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()", "  Cross-Origin-Opener-Policy: same-origin",
        # scripts and styles have their contents' hash in their names, so a browser may keep them for a year; the fonts keep their names, so a reload still checks them
        "/js/*", "  Cache-Control: public, max-age=31536000, immutable", "/css/*", "  Cache-Control: public, max-age=31536000, immutable", "/fonts/*", "  Cache-Control: public, max-age=31536000",
        # test copies and Cloudflare's own address for the site stay out of search engines
        "https://:project.pages.dev/*", "  X-Robots-Tag: noindex", "https://:version.:project.pages.dev/*", "  X-Robots-Tag: noindex", ""]))
