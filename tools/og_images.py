#!/usr/bin/env python3
"""Brand images: share images from the logo (static/logo.svg); favicon.ico and the home-screen icon from the tab icon masters.

  python3 tools/og_images.py        # the share images (run python3 build.py first); needs Pillow and Playwright's Chromium (CHROME=/path if not bundled)
  python3 tools/og_images.py icons  # favicon.ico and apple-touch-icon.png
Writes static/og-image.png (the home page's share image), static/og/*.jpg (every main page and medicine),
static/favicon.ico and static/apple-touch-icon.png. Tab icon N8 "Adaptive 5b cross" (v18.1.1, 15 Oct 2026), no tile:
  static/favicon-master.svg = the tab icon (sitegen/layout.py has this file as a data address): teal keyline, bar teal in light
    tabs (.L) and white in dark tabs (.D); favicon.ico (no media query there) takes the white-bar art (.D): 16 and 32 px from this 16 grid,
  static/apple-touch-icon-master.svg = the 64 master on the teal tile (iOS shows a transparent icon on black): apple-touch-icon.png (180),
    and its inner 64 art, without the tile, is favicon.ico's 48 px. static/mask-icon.svg is Safari's pinned-tab silhouette (hand-drawn).
Icons are drawn at 4-16x and box-filtered down (same as the design round's ship.py, so the files come out byte-identical).
Run after adding or renaming a medicine or hub, or after any logo, icon or palette change.
"""
import base64, html, io, os, pathlib, re, sys
from PIL import Image
R = pathlib.Path(__file__).resolve().parents[1]
S = R / "static"; OUT = S / "og"

def render(svg, px, transparent=True, ss=1):
    """svg at px x px; ss > 1 draws it ss times larger and box-filters it down (crisper small icons)"""
    from playwright.sync_api import sync_playwright
    n = px * ss
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {}
        b = p.chromium.launch(**kw); pg = b.new_page(viewport={"width": n, "height": n})
        pg.set_content(f"<style>html,body{{margin:0;background:transparent}}svg{{width:{n}px;height:{n}px;display:block}}</style>{svg}")
        img = Image.open(io.BytesIO(pg.screenshot(omit_background=transparent))).convert("RGBA"); b.close()
    return img if ss == 1 else img.resize((px, px), Image.BOX)

def icons():
    """favicon.ico (16/32/48, white-bar art) and apple-touch-icon.png (180, teal tile) from the N8 masters"""
    fav, tile = (S / "favicon-master.svg").read_text(), (S / "apple-touch-icon-master.svg").read_text()
    dark = re.search(r'<g class="D">(.*?)</g></svg>', fav, re.S).group(1)
    a16 = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">{dark}</svg>'
    a64 = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">' + re.search(r'<g transform="translate\(6\.4 6\.4\) scale\(\.8\)">(.*)</g></svg>', tile, re.S).group(1) + "</svg>"
    f16, f32, f48 = render(a16, 16, ss=16), render(a16, 32, ss=8), render(a64, 48, ss=4)
    f48.save(S / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)], append_images=[f16, f32])
    render(re.sub(r' width="64" height="64"', "", tile, count=1), 180, ss=4).convert("RGB").save(S / "apple-touch-icon.png")

CARD = """<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:H;font-weight:200 800;src:url(data:font/woff2;base64,%HEAD%)} @font-face{font-family:B;font-weight:100 900;src:url(data:font/woff2;base64,%BODY%)}
*{box-sizing:border-box;margin:0} body{width:1200px;height:630px;background:#07394C;color:#fff;font-family:B;position:relative;overflow:hidden;padding:64px 80px}
body::before{content:"";position:absolute;inset:0;background:radial-gradient(900px 480px at 92% -8%,rgba(127,216,251,.34),transparent 62%),radial-gradient(700px 460px at 104% 96%,rgba(247,182,195,.30),transparent 60%),radial-gradient(760px 520px at -10% 112%,rgba(11,93,122,.95),transparent 65%)}
body::after{content:"";position:absolute;left:0;right:0;bottom:0;height:14px;background:linear-gradient(90deg,#7FD8FB,#fff 50%,#F7B6C3)} body>:not(.u,.art){position:relative}
.l{display:flex;align-items:center;gap:20px;font:800 40px H;letter-spacing:-.01em} .l svg{width:76px;height:76px} .art{position:absolute;right:-150px;top:150px;width:470px;height:470px;opacity:.13}
.t{height:350px;margin-top:4px;display:flex;flex-direction:column;justify-content:center} h1{font:800 84px/1.06 H;letter-spacing:-.03em;max-width:960px;text-wrap:balance} p{font-size:32px;line-height:1.35;color:#CFE6EF;max-width:900px;margin-top:22px;text-wrap:balance} body>.u{position:absolute;left:80px;bottom:52px;font:700 28px B;color:#7FD8FB}
</style><div class="l">%LOGO%<span>GAMSA</span></div><div class="art">%ART%</div><div class="t"><h1></h1><p></p></div><div class="u">gamsa.au</div>"""


def cards():
    """[(file, title, line)]: the home page, every main page and every medicine, read from the built pages. Pages one level down use their parent's picture."""
    sys.path.insert(0, str(R)); from sitegen.layout import PAGES
    txt = lambda h: html.unescape(re.sub(r"<[^>]+>", "", h)).strip(); o = [(S / "og-image.png", "Your medicines, clearly explained.", "Gender-affirming medicines in South Australia: supply, cost and how to use them")]
    for f in sorted([*(R / "dist").glob("*.html"), *(R / "dist/medicines").glob("*.html")]):
        path = "/" + str(f.relative_to(R / "dist"))[:-5]; h = f.read_text()
        if path in ("/index", "/404", "/search", "/explore") or 'name="robots" content="noindex' in h: continue
        med = path.startswith("/medicines/"); line = "What it does, how to use it, what it costs and whether it is in stock" if med else (PAGES.get(path) or {}).get("line") or ""
        o.append((OUT / (path.strip("/").replace("/", "-") + ".jpg"), txt(re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)[1]), line))
    return o


def main():
    """Draws the cards with the site's own typefaces and colours (run python3 build.py first)."""
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True); logo = (S / "logo.svg").read_text(); b64 = lambda n: base64.b64encode((S / "fonts" / n).read_bytes()).decode()
    page = CARD.replace("%HEAD%", b64("plus-jakarta-sans-latin-wght-normal.woff2")).replace("%BODY%", b64("public-sans-latin-wght-normal.woff2")).replace("%LOGO%", logo).replace("%ART%", re.sub(r'<rect x="1.5"[^>]*/>', "", logo).replace("<svg", '<svg width="470" height="470"', 1))
    todo = cards()
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {})); pg = b.new_page(viewport={"width": 1200, "height": 630}); pg.set_content(page); pg.evaluate("document.fonts.ready")
        for f, title, line in todo:
            pg.evaluate("""([t, l]) => { const h = document.querySelector('h1'), p = document.querySelector('p'); h.textContent = t; p.textContent = l; p.hidden = !l; let z = 84; do h.style.fontSize = z + 'px'; while ((h.scrollWidth > 960 || h.offsetHeight + p.offsetHeight > 300) && (z -= 4) > 40); }""", [title, line])
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
            im.save(f, **({"quality": 82, "progressive": True, "optimize": True} if f.suffix == ".jpg" else {"optimize": True}))
        b.close()
    keep = {f.name for f, *_ in todo}
    for f in OUT.glob("*.jpg"):
        if f.name not in keep: f.unlink()   # a page that no longer exists
    print(f"{len(todo)} share images written")


if __name__ == "__main__":
    if "icons" in sys.argv[1:]: icons(); print("favicon.ico, apple-touch-icon.png written")
    else: main()
