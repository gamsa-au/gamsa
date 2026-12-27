"""Build GAMSA: content/ + data/ + src/ -> dist/ (what Cloudflare Pages serves). Run: python build.py

  content/*.json   every word on the site (docs/handover-guide.md explains how to edit it)
  data/*.json      supply and PBS prices, refreshed by the robots in .github/workflows
  src/css, src/js  the look, and the few scripts
  sitegen/         turns those into pages: data.py (loads), text.py (links, references), parts.py (boxes, tables, cards),
                   layout.py (header, menus, footer), pages.py (each kind of page), tools.py, search.py, outputs.py (feed, headers, ...)
  figures.py       the diagrams, levels.py the blood test tables, explore_page.py the 3D map

Every page is a complete HTML file, readable with no script at all. dist/ is made fresh each time and is not kept in the repository.
"""
import base64, datetime, hashlib, html as H, json, os, re, shutil, time
os.environ["TZ"] = "ACST-9:30ACDT,M10.1.0,M4.1.0/3"   # dates on the pages are Adelaide dates (Cloudflare builds in UTC); written out so no time-zone files are needed
if hasattr(time, "tzset"): time.tzset()
from sitegen import assets, data as D, layout as L, outputs, pages, search, tools  # noqa: F401  (tools registers itself)

R, OUT = D.R, D.R/"dist"
if OUT.exists(): shutil.rmtree(OUT)
for d in ("js", "css"): (OUT/d).mkdir(parents=True)


def script(name, **fill):
    """One file of src/js -> dist/js/<name>.<hash>.js; returns its address."""
    js = assets.build_js(name)
    for k, v in fill.items(): js = js.replace(f'"__{k}__"', v).replace(f"__{k}__", v)
    url, text = assets.hashed("js", name.rsplit(".", 1)[0], "js", js)
    (OUT/url[1:]).write_text(text); return url


(OUT/L.CSS_URL[1:]).write_text(L.CSS)

# The search list is made from the finished pages, and the pages name the site script, which names the search list. So the
# search list keeps one plain address with a version made from the content files, which is known before the pages are written.
stamp = hashlib.sha256(b"".join(f.read_bytes() for f in sorted([*(R/"content").glob("*.json"), *(R/"data").glob("*.json"), *(R/"sitegen").glob("*.py")]))).hexdigest()[:12]
INDEX = f"/js/search-list.{stamp}.json"
icons = json.dumps({k: assets.ICONS[k] for k in ("pill", "book", "smile", "box", "info", "steth")})
lazy = {"search.js": script("search.js", ICONS=icons), "listen.js": script("listen.js"), "zoom.js": script("zoom.js"), "index": INDEX,
        "saved": D.SAVED_COPY, "site": D.CFG.get("turnstileSiteKey", "")}
L.JS.update({n: script(n) for n in ("list.js", "forms.js", "tools.js", "home.js")}, **{"search.js": lazy["search.js"], "site.js": script("site.js", FILES=json.dumps(lazy))})

pages.build()
# A draft (content "draft": true) is clinical or legal wording nobody has checked yet. It shows on a test copy, never on gamsa.au.
if pages.DRAFTS and "main" in (os.environ.get("CF_PAGES_BRANCH"), os.environ.get("GITHUB_BASE_REF")):   # the live site, and the checks of a pull request into it
    raise SystemExit("FAIL: still marked as a draft, so it can't go live: " + ", ".join(sorted(set(pages.DRAFTS))) + '. Once a person has checked the wording, take "draft": true out of its content file.')
(OUT/INDEX[1:]).write_text(search.index(pages.OUT))
DOWN = {H.escape(u): when for u, when in D.DOWNLINKS.items()}   # outside links the link check found broken: say so next to each one


def down_note(m):
    return m[0] + (f' <span class="meta down">(This link isn’t working right now. Checked {DOWN[m[1]]}.)</span>' if m[1] in DOWN else "")


for path, html in pages.OUT.items():
    if DOWN: html = re.sub(r'<a\b[^>]*?href="(https://[^"]+)"[^>]*>.*?</a>', down_note, html, flags=re.S)
    f = OUT/("index.html" if path == "/" else path.strip("/") + ".html"); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(html)

outputs.static(OUT)
import explore_page  # noqa: E402  the 3D map (/explore); it reads the finished pages
pages.URLS.append(explore_page.build(OUT, pages.URLS))
today = datetime.date.today().isoformat()
outputs.sitemap(OUT, pages.URLS, lambda u: today if u in ("/", "/supply", "/alerts") or u.startswith("/medicines") else pages.CHANGED.get(u, L.REVIEWED_ISO))
outputs.feed(OUT); outputs.modules(OUT)
outputs.headers(OUT, "'sha256-" + base64.b64encode(hashlib.sha256(L.HEAD_JS.encode()).digest()).decode() + "'")

# nothing like {{NAME}} or {{PBS:field}} may reach the published files
left = [str(f) for f in sorted(OUT.rglob("*")) if f.suffix in (".html", ".js", ".xml", ".json", ".txt", ".css") and re.search(r"\{\{[A-Za-z_][A-Za-z0-9_:]*\}\}", f.read_text(errors="ignore"))]
if left: raise SystemExit("FAIL: unreplaced {{...}} placeholder in: " + ", ".join(left[:10]))
print(f"Built dist/: {len(pages.OUT)} pages and the 3D map, sitemap with {len(pages.URLS)} addresses, {len(D._FIGS)} figures"
      + ("" if assets.cssmin and assets.jsmin else ". WARNING: rcssmin and rjsmin are not installed, so styles and scripts are not made smaller (pip install -r requirements.txt)"))
