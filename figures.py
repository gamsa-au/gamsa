#!/usr/bin/env python3
"""GAMSA figure component: infographics as HTML + inline SVG, built from definitions in content/*.json.

Style A "Clear line" (picked by Ted, 16 Oct 2026). A content section carries a "figure" definition (words, numbers
and a small geometry block) instead of a hand-drawn "svg". build.py calls render_content(content); each definition
becomes section["fig"] = {"id", "type", "cap", "html", "er"} in the page payload (cap = raw caption, which the page
script runs through its citation linker; medicine pages show it without the guide's citation numbers):
  html  the page view: <figure class="gf">, title, art (shapes only), every word in HTML, key, steps, notes, caption
  er    the Easy Read panel view of the same figure (one idea per panel), shown inside the Easy Read guides
Art carries role classes only (k-*): no colours, no words. src/css/40-figures.css gives weight and colour per
mode (light, dark, high contrast, colour-blind, print). Words are sized with the site's Text size (var(--fs)).
IDs inside a figure start with "gfU"; the page script swaps that for a unique prefix wherever the figure is shown.

Definition (one per figure; see content/administration.json sections 1-6):
  id       unique slug, e.g. "patch-sites"
  type     anatomy | steps | body-map | comparison | table | chart-bar | chart-timeline | list
  title    short title shown on the figure (and read first by Read aloud: "Diagram: title")
  sub      optional line under the title
  alt      text alternative for the drawing, 100 characters or fewer
  long     the long description, shown on the page (what the drawing shows, in words)
  caption  what it is and where it comes from, with the page's citation numbers, e.g. "... [3][1]."
  easy     Easy Read panels: [{"pic": pictogram name, "text": one short sentence}], 3 to 5 of them
  geom     optional geometry for anatomy and body-map art (positions in the art's own units, never colours)
  key      [{"n": pin number, or "sym": spot|site|here|v|next|band|not, "lead": bold words, "term": medical term, "text"}]
  steps, note, views, seq   words for the other parts of the figure (see each renderer below)
Phase 2 (17 Oct 2026) added comparison, table, list, chart-bar and chart-timeline (costs.json, dosing.json). Phase 3 removed
the old hand-drawn "svg" path (and gen_svgs.py): every diagram is a figure definition; extra_checks fails an old "svg".
  rows, axis, legend, items, cols, table, events, curve   words and numbers for the data figures (see the renderers)
"""
import html as _h, json, math, re

TYPES = ("anatomy", "steps", "body-map", "comparison", "table", "chart-bar", "chart-timeline", "list")
LIMIT = 8192          # bytes per figure view (page view and Easy Read view each)
ALT_MAX = 100

E = lambda s: _h.escape(str(s), quote=False)
A = lambda s: _h.escape(str(s), quote=True)


def f(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def n(v, nd=1):
    """compact number: 1 decimal (or nd), no leading zero, no trailing .0"""
    t = f"{v:.{nd}f}"
    t = t.rstrip("0").rstrip(".") if "." in t else t
    t = "0" if t in ("-0", "") else t
    return t.replace("0.", ".", 1) if t.startswith(("0.", "-0.")) else t


def nums(*vs, nd=1):
    out = ""
    for v in vs:
        t = n(v, nd)
        out += t if (not out or t.startswith("-") or (t.startswith(".") and "." in out.split(" ")[-1].split("-")[-1])) else " " + t
    return out


def smooth(pts, close=True, nd=1):
    """Catmull-Rom through pts -> cubic Bezier path (no kinks), written with relative commands to keep figures small."""
    p = ([pts[-1]] + pts + [pts[0], pts[1]]) if close else ([pts[0]] + pts + [pts[-1]])
    d = ["M" + nums(p[1][0], p[1][1], nd=nd)]
    cx, cy = p[1]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        # relative to the rounded current point, so rounding errors never add up
        d.append("c" + nums(c1[0] - cx, c1[1] - cy, c2[0] - cx, c2[1] - cy, p2[0] - cx, p2[1] - cy, nd=nd))
        cx, cy = cx + float(n(p2[0] - cx, nd)), cy + float(n(p2[1] - cy, nd))
    if close:
        d.append("z")
    return "".join(d)


def hatch(pid, gap=6):
    """45 degree hatching for "not here" (texture, so the meaning never rests on colour)."""
    return (f'<pattern id="{pid}" width="{gap}" height="{gap}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<path class="k-hp" d="M0 0V{gap}"/></pattern>')


def pos(x, y, w, h):
    return f"left:{100 * x / w:.1f}%;top:{100 * y / h:.1f}%"


def svg(vb, inner, cls="", label=None, desc=None, uid=""):
    """Art SVG. With a label it is role=img (title = alt, described by the visible long description)."""
    if label is None:
        return f'<svg viewBox="{vb}" class="{cls}" aria-hidden="true" focusable="false">{inner}</svg>'
    return (f'<svg viewBox="{vb}" class="{cls}" role="img" aria-labelledby="{uid}-a"'
            + (f' aria-describedby="{desc}"' if desc else "") + f'><title id="{uid}-a">{E(label)}</title>{inner}</svg>')


# =====================================================================================================  body (front/back)
# One neutral standing figure, drawn from the centre line (x = 0); y runs down from the top of the head.
# v21.6 (Dec 2026): traced from a real 3D human body, the MakeHuman base mesh (CC0, github.com/makehumancommunity),
# a neutral average adult build. Arms straightened and lowered to hang 8 degrees from the body, upper arm and forearm
# lengthened to the standard tables (the model's are short), plain hands, feet in and toes turned out 15 degrees;
# seen front-on, arms and legs smoothed (Ted chose look C, 22 Dec 2026), torso sides straightened (no waist pinch or
# hip flare) so the body reads as neither male nor female (Ted, 22 Dec), then traced as smooth curves:
#   tools/body_outline.py   (its defaults: UP=8 FORE=8 LEG=1.5 BLUR=1.5 HB=8.5 TOL=0.6 LIMB=4 TOEOUT=15 NEU=1
#                            CHEST=23 HIP=28) prints _CURVE and _GELZONE below.
# H = 276 units, head top y 5, soles 281; the proportions match the standard body-measurement tables (Drillis and
# Contini 1966): hands reach the thigh, crotch at 0.47 H, knee at 0.27 H. One outline includes the head.
# Landmarks: shoulders 58, armpit 85, waist band 100, navel 115, hip joint 137, crotch 152, fingertips about 168,
# knee 206.
BODY_W, BODY_H, BODY_GAP = 124, 286, 16
LM = {"navel": (0, 115), "crotch": (0, 152), "waist": 100}
# the right half as cubic curves from the top of the head (0, 5) down to the crotch: (c1x, c1y, c2x, c2y, x, y)
_CURVE = [(11.2, 5.1, 11.1, 13.5, 12.3, 21.8), (12.6, 24.2, 14.5, 25.3, 13.6, 28),
          (11.8, 33.7, 5.2, 38.8, 8.6, 45.2), (12.9, 53.6, 27.7, 44.6, 33.5, 54.6),
          (38, 62.6, 35.6, 72.6, 36.4, 81.2), (37.1, 90.1, 39, 98.8, 40, 107.6),
          (41.3, 117.9, 40.9, 127.7, 43.3, 137.8), (44.3, 142.2, 47.2, 161, 43.1, 163.5),
          (38.2, 166.4, 36.6, 153.4, 36.2, 150.9), (34, 134.6, 29.7, 118.7, 27.7, 102.4),
          (27.5, 100.7, 23.8, 78, 21.5, 85.4), (20.3, 89.1, 23.3, 93.4, 23.6, 97.1),
          (24.5, 108.4, 25.5, 119.7, 26.4, 131), (27.4, 143.1, 29.8, 155.6, 29.3, 167.7),
          (28.8, 178.4, 25.5, 188.9, 25.6, 199.6), (25.8, 216.5, 31.3, 219.2, 28.7, 239.6),
          (27.4, 249.8, 27.1, 259.3, 28, 269.5), (28.3, 273, 35.7, 279, 32, 280.5),
          (29.5, 281.6, 17.1, 280.7, 15.9, 278.1), (15.8, 278.1, 15.8, 278, 15.8, 278),
          (15, 276, 16, 273.8, 16.6, 271.9), (18.4, 265.8, 17.7, 258.7, 17, 252.5),
          (16.2, 244.6, 13.7, 237.1, 12.6, 229.2), (10.3, 214, 9, 198.5, 7.2, 183.1),
          (6.2, 175.2, 5.3, 167.3, 3.6, 159.5), (3.1, 157.4, 2.9, 152.5, 0, 152.5)]


def _sample(curves, n=3):
    """points along the half outline (for the small icons)"""
    pts, p0 = [(0.0, 5.0)], (0.0, 5.0)
    for c in curves:
        P = [p0, c[0:2], c[2:4], c[4:6]]
        for k in range(1, n + 1):
            t = k / n; m = 1 - t
            pts.append(tuple(m**3 * P[0][i] + 3 * m * m * t * P[1][i] + 3 * m * t * t * P[2][i] + t**3 * P[3][i] for i in (0, 1)))
        p0 = tuple(c[4:6])
    return pts


_HALF = _sample(_CURVE, 2)
_GELZONE = [(21.8, 50.4), (18.8, 58.4), (21.8, 62.5), (22.9, 74), (28.5, 100.2), (34.9, 100.8), (37.4, 97.4),
            (35.2, 82.4), (34.1, 59.5), (32.4, 54.9), (26.9, 50.6)]   # shoulder cap and upper arm, viewer's right


def body_path(cx):
    """the whole outline: the right half's curves, then the same curves mirrored and run backwards for the left half"""
    segs = [((0, 5),) + tuple(zip(c[0::2], c[1::2])) for c in _CURVE]
    segs = [(s[0] if i == 0 else segs[i - 1][3], s[1], s[2], s[3]) for i, s in enumerate(segs)]
    left = [tuple((-x, y) for x, y in reversed(s)) for s in reversed(segs)]
    d, cur = [f"M{nums(cx, 5)}"], (cx, 5.0)
    for _, c1, c2, p3 in segs + left:
        a = [(cx + x, y) for x, y in (c1, c2, p3)]
        d.append("c" + nums(*[v for q in a for v in (q[0] - cur[0], q[1] - cur[1])]))
        cur = (cur[0] + float(n(a[2][0] - cur[0])), cur[1] + float(n(a[2][1] - cur[1])))
    return "".join(d) + "z"


# named regions on the body (front view unless said); x is from the centre line
REGION = {
    "chest": lambda cx: f'<rect x="{f(cx - 18)}" y="66" width="36" height="26" rx="9"/>',
    "upper-chest": lambda cx: f'<rect x="{f(cx - 17)}" y="66" width="34" height="21" rx="9"/>',
    "groin": lambda cx: f'<rect x="{f(cx - 11)}" y="138" width="22" height="13" rx="6"/>',
    "belly": lambda cx: f'<rect x="{f(cx - 17)}" y="98" width="34" height="37" rx="13"/>',
    "shoulders": lambda cx: "".join(f'<path d="{smooth([(cx + s * x, y) for x, y in _GELZONE])}"/>' for s in (-1, 1)),
}


def body_view(view, cx, uid, g):
    """One body (front or back) with its marks. g = geometry block of the figure definition."""
    o = []
    if g.get("arch", True):
        o.append(f'<path class="k-soft" d="M{f(cx - 58)} 281V96A58 58 0 0 1 {f(cx + 58)} 96V281Z"/>')
    o.append(f'<g class="k-body"><path d="{body_path(cx)}"/></g>')
    if view == "front":
        o.append(f'<circle class="k-mark" cx="{f(cx)}" cy="{LM["navel"][1]}" r="2.4"/>')
    else:
        o.append(f'<path class="k-bone" d="M{f(cx)} 130V151"/>')
    for z in g.get("zones", []):
        if z.get("view", "front") != view:
            continue
        shape = REGION[z["region"]](cx)
        if z["kind"] == "here":
            o.append(f'<g class="k-zone">{shape}</g>')
        else:
            hp = f"{uid}-h{view[0]}"
            if f'id="{hp}"' not in "".join(o):
                o.insert(0, f"<defs>{hatch(hp)}</defs>")
            m = re.search(r'x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"', shape)
            x, y, w, h = (float(v) for v in m.groups())
            mx, my, r = x + w / 2, y + h / 2, min(7.0, h / 2 - 3)
            filled = shape.replace("<rect ", '<rect fill="url(#' + hp + ')" ')
            o.append(f'<g class="k-not">{filled}'
                     f'<path class="k-x" d="M{f(mx - r)} {f(my - r)}l{f(2 * r)} {f(2 * r)}m0-{f(2 * r)}-{f(2 * r)} {f(2 * r)}"/></g>')
    for b in g.get("bands", []):
        if b.get("view", "front") == view:
            y = b.get("y", LM["waist"])
            o.append(f'<path class="k-band" d="M{f(cx - 21)} {f(y)}h42"/>')
    for s in g.get("spots", []):
        if s.get("view", "front") == view:
            o.append(f'<circle class="k-spot" cx="{f(cx + s["x"])}" cy="{f(s["y"])}" r="9"/>')
    return "".join(o)


def bodies_art(d, uid, U):
    g = d["geom"]
    views = [v["side"] for v in d["views"]]
    W = BODY_W * len(views) + BODY_GAP * (len(views) - 1)
    inner, pins = [], []
    for i, v in enumerate(views):
        cx = BODY_W / 2 + i * (BODY_W + BODY_GAP)
        inner.append(body_view(v, cx, uid, g))
        for s in g.get("spots", []):
            if s.get("view", "front") == v:
                pins.append(f'<span class="gf-pin" aria-hidden="true" style="{pos(cx + s["x"], s["y"], W, BODY_H)}">{E(s["n"])}</span>')
    art = svg(f"0 0 {W} {BODY_H}", "".join(inner), "", d["alt"], f"{U}-d", U)
    return art, "".join(pins), len(views)


# =====================================================================================================  hip, side view
# Right hip seen from the side, back of the body to the left, front to the right (SA Health brochure view):
# palm on the greater trochanter (1), index finger on the ASIS (2), middle finger back along the iliac crest (3).
HIP_W, HIP_H = 300, 340
HIP = {"troch": (148, 212), "asis": (228, 92), "crest": (138, 62)}
# v21.6 (Dec 2026): skin outline redrawn to adult proportions around the approved bones: the low back curves in above the
# pelvis, the buttock rounds out behind the sitting bone and folds in to the back of the thigh, the belly sits just in
# front of the front point of the hip bone (ASIS).
_BACK = [(94, -20), (92, 20), (86, 60), (76, 100), (63, 140), (53, 180), (48, 220), (51, 256), (62, 284), (76, 300), (84, 330),
         (90, 370)]
_FRONT = [(206, 370), (212, 320), (219, 270), (226, 225), (233, 185), (240, 140), (242, 100), (240, 60), (236, 20), (234, -20)]
# v19.7 (15 Nov 2026, Ted approved "version A"): shaded hip bone (wing with crest and ASIS, socket, ischium, pubis, obturator
# foramen) and top of the thigh bone (head, neck, trochanters, shaft), fitted to the landmark points above.
_HIPBONE = [(232, 93), (226, 74), (210, 59), (188, 51), (163, 50), (140, 56), (118, 66), (101, 81), (91, 99), (90, 113),
            (98, 126), (110, 146), (111, 166), (104, 178), (108, 194), (112, 222), (120, 240), (134, 247), (152, 244),
            (176, 248), (198, 246), (210, 238), (213, 226), (207, 214), (204, 202), (210, 170), (222, 140), (219, 122), (222, 108)]
_OBT = [(158, 231), (170, 219), (190, 217), (201, 226), (196, 238), (178, 241), (163, 240)]
_FEMUR = [(162, 176), (174, 169), (190, 171), (199, 184), (196, 200), (184, 209), (174, 216), (171, 236), (174, 290), (178, 350),
          (144, 350), (141, 292), (137, 262), (129, 252), (134, 240), (130, 220), (129, 200), (135, 186), (147, 182)]


def hip_art(d, uid, U):
    g = d.get("geom", {})
    t, a, c = HIP["troch"], HIP["asis"], HIP["crest"]
    s = g.get("site", {"x": 171, "y": 122}); s = (s["x"], s["y"])
    o = [f'<circle class="k-soft" cx="160" cy="166" r="140"/>',
         f'<path class="k-body" d="{smooth(_BACK + _FRONT)}"/>',
         f'<path class="k-bonef" fill-rule="evenodd" d="{smooth(_HIPBONE)}{smooth(_OBT)}"/>',
         '<circle class="k-boneln" cx="180" cy="190" r="25"/>',
         f'<path class="k-bonef" d="{smooth(_FEMUR)}"/>',
         '<path class="k-boneln" d="M161 200A21 21 0 1 1 192 207M137 228C150 232 162 230 172 222"/>',
         '<path class="k-arrow" d="M232 300V250M226 258 232 248 238 258"/>',
         f'<path class="k-zone" d="M{t[0]} {t[1]}L{a[0]} {a[1]}L{c[0]} {c[1]}Z"/>',
         f'<path class="k-v" d="M{a[0]} {a[1]}L{t[0]} {t[1]}L{c[0]} {c[1]}"/>']
    for k in ("troch", "asis", "crest"):
        x, y = HIP[k]
        o.append(f'<circle class="k-mark" cx="{x}" cy="{y}" r="4.5"/>')
    o.append(f'<circle class="k-site" cx="{s[0]}" cy="{s[1]}" r="7"/>')
    pins = []
    off = {"troch": (-30, 8), "asis": (22, -16), "crest": (-21, -15)}
    for m in d["key"]:
        if m.get("at") in HIP:
            x, y = HIP[m["at"]]; dx, dy = off[m["at"]]
            pins.append(f'<span class="gf-pin" aria-hidden="true" style="{pos(x + dx, y + dy, HIP_W, HIP_H)}">{E(m["n"])}</span>')
    pins.append(f'<span class="gf-lab" aria-hidden="true" style="{pos(213, 316, HIP_W, HIP_H)}">head</span>')   # direction arrow label (approved 15 Nov)
    return svg(f"0 0 {HIP_W} {HIP_H}", "".join(o), "", d["alt"], f"{U}-d", U), "".join(pins)


# =====================================================================================================  skin layers
# A slice through skin, fat and muscle, to scale: 5 units = 1 mm, surface at y = 36.
LAY_W, LAY_H, MM, SURF = 320, 196, 5, 36


def layers_art(d, uid, U):
    g = d["geom"]
    lay = g["layers"]               # [{"kind", "name", "to": mm}]
    sc = g["scale"]                 # {"to": mm, "step": mm} (an object: a bare [0, 10, 20] list would read as citations)
    ticks = list(range(0, sc["to"] + 1, sc["step"]))
    y = lambda mm: SURF + MM * mm
    flat = d.get("look") == "b"   # v19.7 look b: flat cream fat and pale pink muscle, no texture
    o = [] if flat else [f'<defs><pattern id="{uid}-fat" width="28" height="20" patternUnits="userSpaceOnUse">'
         '<circle class="k-tex" cx="7" cy="6" r="2.8"/><circle class="k-tex" cx="21" cy="15" r="2.8"/></pattern>'
         f'<pattern id="{uid}-mus" width="26" height="9" patternUnits="userSpaceOnUse"><path class="k-tex" d="M2 4.5h18"/></pattern></defs>']
    top = 0
    for i, L in enumerate(lay):
        fill = "" if flat else {"skin": "", "fat": f' fill="url(#{uid}-fat)"', "muscle": f' fill="url(#{uid}-mus)"'}[L["kind"]]
        cls = "k-skin" if L["kind"] == "skin" else "k-layer" + (f" b-{L['kind']}" if flat else "")
        o.append(f'<rect class="{cls}"{fill} x="0" y="{f(y(top))}" width="{LAY_W - 40}" height="{f(MM * (L["to"] - top))}"/>')
        top = L["to"]
    for mm in [0] + [L["to"] for L in lay[:-1]]:
        o.append(f'<path class="{"k-edge" if mm == 0 else "k-edge2"}" d="M0 {f(y(mm))}H{LAY_W - 40}"/>')
    # depth ruler
    R = LAY_W - 18
    o.append(f'<path class="k-axis" d="M{R} {f(y(0))}V{f(y(ticks[-1]))}"/>')
    for mm in ticks:
        o.append(f'<path class="k-axis" d="M{R - 6} {f(y(mm))}H{R}"/>')
    pins, labels = [], []
    for n in g["needles"]:
        ang = n["angle"]
        tip = (n["x"], y(n["depth"]))
        if ang == 90:
            start = (tip[0], 6)
        else:
            dy = tip[1] - 8
            start = (tip[0] - dy / math.tan(math.radians(ang)), 8)
        ux, uy = tip[0] - start[0], tip[1] - start[1]
        ln = (ux * ux + uy * uy) ** .5
        hub = (start[0] + ux / ln * 12, start[1] + uy / ln * 12)
        o.append(f'<path class="k-needle" d="M{f(start[0])} {f(start[1])}L{f(tip[0])} {f(tip[1])}"/>'
                 f'<path class="k-hub" d="M{f(start[0])} {f(start[1])}L{f(hub[0])} {f(hub[1])}"/>'
                 f'<ellipse class="k-site" cx="{f(tip[0])}" cy="{f(tip[1] + 1)}" rx="6" ry="4.5"/>')
        pins.append(f'<span class="gf-pin" aria-hidden="true" style="{pos(start[0] - 17, start[1] + 6, LAY_W, LAY_H)}">{E(n["n"])}</span>')
        if flat:   # the depth at the needle tip
            L90 = ang == 90
            labels.append(f'<span class="gf-lab b-dep{" b-depl" if L90 else ""}" style="{pos(tip[0] - 12 if L90 else tip[0] + 12, tip[1], LAY_W, LAY_H)}">about {round(n["depth"])} mm</span>')
    top = 0
    for L in lay:
        mid = (top + min(L["to"], ticks[-1])) / 2
        labels.append(f'<span class="gf-lab" style="{pos(6, y(mid), LAY_W, LAY_H)}">{E(L["name"])}</span>')
        top = L["to"]
    for mm in ticks:
        labels.append(f'<span class="gf-tick" style="right:{100 * (LAY_W - R + 9) / LAY_W:.1f}%;top:{100 * y(mm) / LAY_H:.1f}%">{mm} mm</span>')
    return svg(f"0 0 {LAY_W} {LAY_H}", "".join(o), "", d["alt"], f"{U}-d", U), "".join(pins) + "".join(labels)


# =====================================================================================================  pictograms
# Line pictograms for steps and Easy Read panels (same line as the diagrams). 64 x 64 unless the body crops (64 x 70).
# v21.6 (Dec 2026): the small body is the big figure above, scaled down and cut at mid-thigh. Marks are placed in
# the big figure's units, so the icons and the diagrams always agree.
PIC_K, PIC_TOP, PIC_CUT = 0.38, 2.0, 180.0     # scale, head top in the icon, where the legs are cut (big-figure y)


def _pt(x, y, side=1):
    """big-figure point -> icon point (icon centre line x = 32)"""
    return (32 + side * x * PIC_K, PIC_TOP + (y - 5) * PIC_K)


def _cutat(p, q, y):
    t = (y - p[1]) / (q[1] - p[1])
    return (p[0] + t * (q[0] - p[0]), y)


def _pic_body():
    h, legs = _HALF, [i for i in range(1, len(_HALF)) if (_HALF[i - 1][1] - PIC_CUT) * (_HALF[i][1] - PIC_CUT) < 0 and _HALF[i][0] < 32]
    io, ii = legs[0], legs[-1]                 # outer and inner edge of the leg cross the cut line
    outer = h[:io] + [_cutat(h[io - 1], h[io], PIC_CUT)]
    inner = [_cutat(h[ii - 1], h[ii], PIC_CUT)] + h[ii:]
    a = [_pt(x, y, -1) for x, y in reversed(outer[1:])] + [_pt(x, y) for x, y in outer]
    b = [_pt(x, y) for x, y in inner] + [_pt(x, y, -1) for x, y in reversed(inner[:-1])]
    return smooth(a, False, 0) + "L" + smooth(b, False, 0)[1:] + "Z"


_PIC_BODY = _pic_body()


def _pic_rect(x0, y0, x1, y1, r):
    (ax, ay), (bx, by) = _pt(x0, y0), _pt(x1, y1)
    return f'x="{f(ax)}" y="{f(ay)}" width="{f(bx - ax)}" height="{f(by - ay)}" rx="{r}"'


PICS = {
    "lie": '<circle class="k-p" cx="13" cy="30" r="6"/><rect class="k-p" x="21" y="25" width="35" height="12" rx="6"/>'
           '<path class="k-pl" d="M4 44h56M4 34v18M60 38v14"/>',
    "hip": '<path class="k-pl" d="M18 2C13 22 12 42 16 62M48 2C53 22 52 44 47 62"/><path class="k-za" d="M28 50L46 22L24 14Z"/>'
           '<path class="k-pa" d="M46 22L28 50L24 14"/><circle class="k-pf" cx="33" cy="29" r="4"/>',
    "find": '<path class="k-pl" d="M18 2C13 22 12 42 16 62M48 2C53 22 52 44 47 62"/><path class="k-pa" d="M46 22L28 50L24 14"/>'
            '<circle class="k-pm" cx="28" cy="50" r="3"/><circle class="k-pm" cx="46" cy="22" r="3"/><circle class="k-pm" cx="24" cy="14" r="3"/>',
    "clock": '<circle class="k-p" cx="32" cy="34" r="24"/><path class="k-za" d="M32 34V10A24 24 0 0 1 44 13.2Z"/><path class="k-pl" d="M32 34V18M32 34l10 6M26 4h12"/>',
    "timer": '<circle class="k-p" cx="32" cy="34" r="24"/><path class="k-za" d="M32 34V10A24 24 0 0 1 56 34Z"/><path class="k-pl" d="M32 34V14M32 34h16M26 4h12"/>',
    "plaster": '<g transform="rotate(-30 32 32)"><rect class="k-p" x="6" y="22" width="52" height="20" rx="10"/><rect class="k-pl" x="24" y="25" width="16" height="14" rx="3"/></g>',
    "alert": '<path class="k-p" d="M8 10h48v32H30L18 54V42H8Z"/><path class="k-pa" d="M32 17v12"/><circle class="k-pf" cx="32" cy="35" r="2.6"/>',
    "calendar": '<rect class="k-p" x="8" y="12" width="48" height="44" rx="6"/><path class="k-pl" d="M8 24h48M20 6v12M44 6v12"/><path class="k-pa" d="M22 39l7 7 13-13"/>',
    "cycle": '<path class="k-pl" d="M50 26A20 20 0 0 0 14 22M14 38A20 20 0 0 0 50 42"/><path class="k-pl" d="M14 12v10h10M50 52V42H40"/>'
             '<circle class="k-pf" cx="32" cy="32" r="4"/>',
    "wash": '<path class="k-pl" d="M8 10h22a6 6 0 0 1 6 6v4"/><path class="k-za" d="M36 26c-2 3-3 5-3 6a3 3 0 0 0 6 0c0-1-1-3-3-6z"/>'
            '<path class="k-za" d="M28 36c-2 3-3 5-3 6a3 3 0 0 0 6 0c0-1-1-3-3-6z"/><path class="k-za" d="M44 36c-2 3-3 5-3 6a3 3 0 0 0 6 0c0-1-1-3-3-6z"/>'
            '<path class="k-pl" d="M6 52c6 0 10-6 16-6h10c3 0 3 4 0 4h-6M58 52c-6 0-10-6-16-6h-8M6 58h52"/>',
    "shirt": '<path class="k-p" d="M24 8l-14 8-6 14 9 4 4-8v34h30V26l4 8 9-4-6-14-14-8c-2 5-5 7-8 7s-6-2-8-7z"/>',
    "people": '<circle class="k-p" cx="21" cy="20" r="8"/><path class="k-p" d="M6 54c0-12 7-20 15-20s15 8 15 20z"/>'
              '<circle class="k-p" cx="45" cy="24" r="7"/><path class="k-p" d="M32 56c0-10 6-17 13-17s13 7 13 17z"/>',
    "gel": '<rect class="k-p" x="20" y="22" width="24" height="36" rx="5"/><path class="k-pl" d="M26 22v-8h12v8M38 14h10"/>'
           '<path class="k-za" d="M50 26c-2 3-3 5-3 6a3 3 0 0 0 6 0c0-1-1-3-3-6z"/>',
    "sc": '<path class="k-edge" d="M4 24h56"/><path class="k-edge2" d="M4 30h56M4 46h56"/><path class="k-pl" d="M14 6l18 18 12 12"/><circle class="k-pf" cx="44" cy="36" r="3.5"/>',
    "im": '<path class="k-edge" d="M4 24h56"/><path class="k-edge2" d="M4 30h56M4 46h56"/><path class="k-pl" d="M32 4v50"/><circle class="k-pf" cx="32" cy="54" r="3.5"/>',
}


_ONE = {"head": (0, 20), "chest": (0, 74), "tummy": (0, 104)}


def _legspic():
    """the lower legs of the big figure, one calf marked (a clot in one leg)"""
    return (f'<svg viewBox="-43 180 86 106" aria-hidden="true" focusable="false"><path class="k-p" d="{body_path(0)}"/>'
            '<circle class="k-pf" cx="21" cy="224" r="8"/></svg>')


def _bodypic(view, mode):
    """small body (head to mid-thigh) for Easy Read panels and step icons"""
    dot = lambda x, y, c="k-pf", r=3: f'<circle class="{c}" cx="{f(_pt(x, y)[0])}" cy="{f(_pt(x, y)[1])}" r="{r}"/>'
    o = [f'<path class="k-p" d="{_PIC_BODY}"/>']
    if view == "front":
        o.append(dot(*LM["navel"], "k-pm", 1.6))
    else:
        o.append(f'<path class="k-pl" d="M32 {f(_pt(0, 131)[1])}V{f(_pt(0, 150)[1])}" stroke-dasharray="1 3"/>')
    if mode in ("patch", "patch-nc"):   # lower belly / buttocks: the same spots as the patch diagram
        o += [dot(x, 128 if view == "front" else 143) for x in ((-13, 13) if view == "front" else (-16, 16))]
    if mode in ("not-chest", "patch-nc"):
        o.append(f'<g class="k-pn"><rect {_pic_rect(-18, 65, 18, 92, 4)}/><path d="M28 {f(_pt(0, 77.5)[1] - 4)}l8 8m0-8-8 8"/></g>')
    elif mode == "not-gel":
        o.append(f'<g class="k-pn"><rect {_pic_rect(-17, 65, 17, 87, 4)}/><path d="M29 {f(_pt(0, 75)[1] - 3)}l6 6m0-6-6 6"/>'
                 f'<rect {_pic_rect(-13, 136, 13, 154, 3)}/></g>')
    elif mode == "gel":
        o += [f'<path class="k-za" d="{smooth([_pt(x, y, s_) for x, y in _GELZONE], nd=0)}"/>' for s_ in (-1, 1)]
        o.append(f'<rect class="k-za" {_pic_rect(-17, 98, 17, 135, 5)}/>')
    elif mode == "belly":
        o += [dot(x, y) for x, y in ((-12, 105), (12, 105), (-13, 128), (13, 128))]
    elif mode == "thigh":
        o += [dot(x, 172) for x in (-19, 19)]
    elif mode in _ONE:                      # one place on the body (warning signs)
        o.append(dot(*_ONE[mode], r=6))
    return '<svg viewBox="0 0 64 70" aria-hidden="true" focusable="false">' + "".join(o) + "</svg>"


def picto(name):
    if name == "legs:calf": return _legspic()
    if ":" in name:
        view, mode = name.split(":")
        return _bodypic(view, mode)
    return '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">' + PICS[name] + "</svg>"


# =====================================================================================================  key swatches
def swatch(sym, uid):
    S = {"spot": '<circle class="k-spot k-on" cx="14" cy="14" r="10"/>',
         "site": '<circle class="k-site" cx="14" cy="14" r="7"/>',
         "here": '<rect class="k-zone k-zb" x="3" y="5" width="22" height="18" rx="6"/>',
         "v": '<path class="k-v" d="M6 6l8 17 8-17"/>',
         "next": '<path class="k-arrow" d="M4 14h18m-6-6 6 6-6 6"/>',
         "band": '<path class="k-band" d="M2 14h24"/>',
         "not": f'<defs>{hatch(uid + "-sn", 5)}</defs><g class="k-not"><rect x="3" y="3" width="22" height="22" rx="6" fill="url(#{uid}-sn)"/>'
                '<path class="k-x" d="M9 9l10 10m0-10-10 10"/></g>'}
    return f'<svg viewBox="0 0 28 28" class="gf-sw" aria-hidden="true" focusable="false">{S[sym]}</svg>'


# =====================================================================================================  shared parts
def head(d, U, sub=None):
    s = d.get("sub") if sub is None else sub
    return (f'<div class="gf-hd"><p class="gf-t" id="{U}-t">{E(d["title"])}</p>'
            + (f'<p class="gf-s">{E(s)}</p>' if s else "") + "</div>")


def term(t):
    return f' <span class="gf-term">({E(t)})</span>' if t else ""


def key_list(d, uid):
    items = []
    for i, k in enumerate(d.get("key", [])):
        if k.get("n"):
            mark = f'<span class="gf-pin gf-pin-s{" gf-pa" if k.get("here") else ""}">{E(k["n"])}</span>'
        else:
            mark = swatch(k["sym"], f"{uid}-k{i}")
        lead = k.get("lead", "")
        join = (" " if lead.endswith(":") else ": ") if lead else ""
        body = ((f'<b>{E(lead)}</b>' if lead else "") + term(k.get("term"))
                + (join + E(k["text"]) if k.get("text") else ""))
        items.append(f"<li>{mark}<span>{body}</span></li>")
    return f'<ul class="gf-key" role="list">{"".join(items)}</ul>' if items else ""


def notes(d):
    o = ""
    for n in ([d["note"]] if isinstance(d.get("note"), str) else d.get("note", [])):
        o += f'<p class="gf-note">{E(n)}</p>'
    return o


def wrap(d, U, inner, extra=""):
    if d["type"] in ("steps", "list", "table", "comparison") or ("gf-art" not in inner and "gf-chart" not in inner):   # words only: no Enlarge
        extra += " gf-plain"
    return (f'<figure class="gf gf-{d["type"]}{extra}" data-fig="{A(d["id"])}" aria-labelledby="{U}-t">'
            + inner + f'<figcaption>{E(d["caption"])}</figcaption></figure>')


def long_p(d, U):
    return f'<p class="gf-long" id="{U}-d">{E(d["long"])}</p>'


# =====================================================================================================  renderers (page view)
def r_body_map(d, U):
    art, pins, n = bodies_art(d, U, U)
    sides = "".join(f'<p class="gf-side"><b>{E(v["label"])}</b>' + (f'<span>{E(v["note"])}</span>' if v.get("note") else "") + "</p>"
                    for v in d["views"])
    seq = ""
    # seq: one order, or a list of orders (v21.0: under the skin and into the muscle); "join" swaps the arrow for a word
    for s in (d["seq"] if isinstance(d.get("seq"), list) else [d["seq"]] if d.get("seq") else []):
        # inline chips (so Read aloud hears "Order: 1 2 3 ..."), each arrow kept with the number after it
        ch = [f'<b class="gf-chip">{E(x)}</b>' for x in s["order"]]
        if s.get("join"):
            chips = f' {E(s["join"])} '.join(ch)
        else:
            chips = ch[0] + "".join(f' <span class="gf-nw"><span class="gf-arr" aria-hidden="true">→</span> {c}</span>' for c in ch[1:])
        th = s.get("then", "")
        seq += f'<p class="gf-seq"><b>{E(s["label"])}</b> {chips}{"" if th[:1] in ",." else " "}{E(th)}</p>'
    words = key_list(d, U) + seq + notes(d)
    pic = f'<div class="gf-art gf-bod">{art}{pins}</div><div class="gf-sides">{sides}</div>' + long_p(d, U)
    if n == 1:
        return wrap(d, U, head(d, U) + f'<div class="gf-bd gf-v1 gf-2c"><div class="gf-ac">{pic}</div><div class="gf-tx">{words}</div></div>')
    return wrap(d, U, head(d, U) + f'<div class="gf-bd gf-v{n}">{pic}{words}</div>')


def r_anatomy(d, U):
    if d["art"] == "hip":
        art, pins = hip_art(d, U, U)
        st = d.get("steps", [])   # v19.7: the 90-degree step shows a small needle-at-right-angle picture (approved version A)
        n90 = ('<svg class="gf-n90" viewBox="0 0 96 64" aria-hidden="true" focusable="false"><path class="k-edge" d="M4 44H92"/>'
               '<path class="k-ra" d="M48 44V34H58V44"/><path class="k-needle" d="M48 44V8"/><path class="k-hub" d="M48 8V2"/></svg>')
        steps = "".join(f"<li>{E(s)}{n90 if '90°' in s else ''}</li>" for s in st)
        tx = (key_list(d, U) + (f'<p class="gf-h">{E(d["stepsTitle"])}</p><ol class="gf-steps">{steps}</ol>' if steps else "")
              + notes(d))
        return wrap(d, U, head(d, U) + f'<div class="gf-bd gf-2c"><div class="gf-ac"><div class="gf-art gf-hip">{art}{pins}</div>'
                    + long_p(d, U) + f'</div><div class="gf-tx">{tx}</div></div>')
    if d["art"] == "skin-layers":
        art, over = layers_art(d, U, U)
        return wrap(d, U, head(d, U) + f'<div class="gf-bd"><div class="gf-art gf-lay">{art}{over}</div>'
                    + long_p(d, U) + key_list(d, U) + notes(d) + "</div>", " gfB b-lay" if d.get("look") == "b" else "")
    raise ValueError(f"figure {d['id']}: no art called {d['art']!r}")


def r_steps(d, U):
    items = []
    for s in d["steps"]:
        ic = f'<span class="gf-ic">{picto(s["pic"])}</span>' if s.get("pic") else ""
        lead = f'<b class="gf-warnw">{E(s["warn"])}</b> ' if s.get("warn") else ""
        cls = ' class="gf-warn"' if s.get("warn") else ""
        items.append(f'<li{cls}>{ic}<span>{lead}{E(s["text"])}</span></li>')
    return wrap(d, U, head(d, U, d["long"]).replace('class="gf-s"', f'class="gf-s" id="{U}-d"')
                + f'<div class="gf-bd"><ol class="gf-sl" aria-label="{A(d["alt"])}">{"".join(items)}</ol>' + notes(d) + "</div>")


# =====================================================================================================  phase 2: data figures
# Charts follow C's rules (dataviz): one axis with ticks and units only where they add meaning, proportional scales,
# solid teal marks with 4 px rounded data ends square at the baseline, a 2 px surface gap between touching marks,
# hatching as the backup to colour for "after / not counted", the accent only for "here" (a threshold, a due window,
# the moment to test), direct labels, no chart junk. Marks are HTML (sized in px, so they stay crisp at any width) or
# a small SVG for a curve; they are aria-hidden. Every value is also in the words: each chart row is a list item whose
# text carries its numbers, and a key explains each kind of mark. Lists, comparisons and tables are plain HTML.
PICS.update({
    "tablet": '<path class="k-p" d="M6 26v11c0 6.6 11.7 12 26 12s26 -5.4 26 -12v-11"/><ellipse class="k-p" cx="32" cy="26" rx="26" ry="12"/><path class="k-pl" d="M20.3 21.8L43.7 30.2"/>',
    "same": '<path class="k-p" d="M2 28v7c0 3.9 6.3 7 14 7s14 -3.1 14 -7v-7"/><ellipse class="k-p" cx="16" cy="28" rx="14" ry="7"/><path class="k-pl" d="M9.7 25.6L22.3 30.4"/><path class="k-p" d="M34 28v7c0 3.9 6.3 7 14 7s14 -3.1 14 -7v-7"/><ellipse class="k-p" cx="48" cy="28" rx="14" ry="7"/><path class="k-pl" d="M41.7 25.6L54.3 30.4"/>',
    "differ": '<path class="k-p" d="M3 28v7c0 3.9 6.3 7 14 7s14 -3.1 14 -7v-7"/><ellipse class="k-p" cx="17" cy="28" rx="14" ry="7"/><path class="k-pl" d="M10.7 25.6L23.3 30.4"/><g transform="rotate(-25 47 31)"><rect class="k-p" x="33" y="23" width="28" height="16" rx="8"/><path class="k-pl" d="M47 23v16"/></g>',
    "patch": '<rect class="k-p" x="9" y="14" width="46" height="36" rx="10"/><rect class="k-pl" x="21" y="24" width="22" height="16" rx="4"/>',
    "syringe": '<g transform="rotate(-40 32 32)"><rect class="k-p" x="16" y="25" width="28" height="14" rx="2"/><path class="k-pl" d="M44 32h14M4 32h12M4 26v12M24 25v6M32 25v6"/></g>',
    "tube": '<path class="k-p" d="M24 6h16v42a8 8 0 0 1-16 0z"/><path class="k-za" d="M27 30h10v18a5 5 0 0 1-10 0z"/><path class="k-pl" d="M20 6h24"/>',
    "card": '<rect class="k-p" x="6" y="14" width="52" height="36" rx="6"/><path class="k-pl" d="M6 24h52M14 40h16"/><circle class="k-pf" cx="47" cy="39" r="4"/>',
    "money": '<rect class="k-p" x="6" y="16" width="52" height="32" rx="5"/><circle class="k-pl" cx="32" cy="32" r="8"/><path class="k-pl" d="M15 25v14M49 25v14"/>',
    "tag": '<path class="k-p" d="M8 31V10h21l27 27-19 19z"/><circle class="k-pf" cx="18" cy="20" r="4"/><path class="k-pl" d="M28 38l9-9"/>',
    "shield": '<path class="k-p" d="M32 6l21 8v16c0 13-9 23-21 28C20 53 11 43 11 30V14z"/><path class="k-pa" d="M22 31l7 7 13-13"/>',
    "speak": '<path class="k-p" d="M8 10h48v32H30L18 54V42H8Z"/><path class="k-pl" d="M18 22h28M18 31h18"/>',
    "doc": '<path class="k-p" d="M14 6h25l11 11v41H14z"/><path class="k-pl" d="M39 6v11h11M21 29h22M21 38h22M21 47h13"/>',
    "curve": '<path class="k-pl" d="M8 6v48h50"/><path class="k-pl" d="M12 46C15 20 19 12 24 14S38 38 47 44"/><circle class="k-pf" cx="47" cy="44" r="4.5"/>',
    "pills": '<g transform="rotate(-35 22 22)"><rect class="k-p" x="6" y="14" width="32" height="16" rx="8"/><path class="k-pl" d="M22 14v16"/></g><path class="k-p" d="M25 42v7c0 4.4 7.7 8 17 8s17 -3.6 17 -8v-7"/><ellipse class="k-p" cx="42" cy="42" rx="17" ry="8"/><path class="k-pl" d="M34.4 39.2L49.6 44.8"/>',
})
# v21 (Ted, 26 Nov 2026, look B): step pictures beside the How-to-use lists (content "listpics"); each shows only its step's words
PICS.update({
    "days2": '<rect class="k-p" x="8" y="12" width="48" height="44" rx="6"/><path class="k-pl" d="M8 24h48M20 6v12M44 6v12M13 34h4M33 34h4M43 34h4M23 46h4M33 46h4"/>'
             '<circle class="k-pf" cx="25" cy="34" r="4.5"/><circle class="k-pf" cx="15" cy="46" r="4.5"/>',
    "press": '<path class="k-pl" d="M4 56h56M20 6v24M13 23l7 7 7-7M44 6v24M37 23l7 7 7-7"/><rect class="k-p" x="10" y="38" width="44" height="14" rx="5"/>'
             '<rect class="k-za" x="21" y="42" width="22" height="6" rx="2"/>',
    "rotate": '<circle class="k-pf" cx="16" cy="16" r="7"/><circle class="k-p" cx="48" cy="16" r="7"/><circle class="k-p" cx="48" cy="48" r="7"/><circle class="k-p" cx="16" cy="48" r="7"/>'
              '<path class="k-pl" d="M26 16h12M34 12l4 4-4 4M48 26v12M44 34l4 4 4-4M38 48H26M30 44l-4 4 4 4"/>',
    "foldbin": '<rect class="k-p" x="4" y="30" width="28" height="24" rx="4"/><path class="k-pl" d="M18 30v24" stroke-dasharray="3 3"/>'
               '<path class="k-pl" d="M27 25c-2-9-16-9-18 0M5 21l4 4 4-3"/>'
               '<path class="k-p" d="M39 26h20l-3 30H42z"/><path class="k-pl" d="M36 22h26M45 18h8M46 32v18M52 32v18"/>',
    "clock0": '<circle class="k-p" cx="32" cy="32" r="25"/><path class="k-pl" d="M32 32V15M32 32l11 7M32 9v4M55 32h-4M32 55v-4M9 32h4"/>',
    "drycover": '<circle class="k-p" cx="15" cy="18" r="11"/><path class="k-za" d="M15 18V7A11 11 0 0 1 26 18Z"/><path class="k-pl" d="M15 18V10M12 3h6"/>'
                '<path class="k-p" d="M33 20l-9 5-4 9 6 3 3-5v22h20V32l3 5 6-3-4-9-9-5c-1.5 3-3.5 4.5-6 4.5s-4.5-1.5-6-4.5z"/>',
    "washnear": '<path class="k-za" d="M14 6c-3 4-4 6.5-4 8a4 4 0 0 0 8 0c0-1.5-1-4-4-8z"/><path class="k-za" d="M26 14c-3 4-4 6.5-4 8a4 4 0 0 0 8 0c0-1.5-1-4-4-8z"/>'
                '<circle class="k-p" cx="44" cy="20" r="8"/><path class="k-p" d="M29 58c0-12 7-20 15-20s15 8 15 20z"/>'
                '<circle class="k-p" cx="18" cy="38" r="6"/><path class="k-p" d="M6 58c0-9 5-14 12-14s12 5 12 14z"/>',
    "syrnote": '<path class="k-p" d="M6 22h22l8 8v28H6z"/><path class="k-pl" d="M12 36h16M12 44h16M12 52h10"/>'
               '<g transform="rotate(-45 44 22)"><rect class="k-p" x="30" y="16" width="24" height="12" rx="2"/><path class="k-pl" d="M54 22h10M22 22h8M22 16v12M38 16v5M45 16v5"/></g>',
    "sharps": '<path class="k-p" d="M16 24h32l-3 34H19z"/><rect class="k-p" x="12" y="14" width="40" height="10" rx="3"/><path class="k-pl" d="M25 19h14"/>'
              '<rect class="k-za" x="20" y="34" width="24" height="12" rx="2"/>',
    "getkit": '<g transform="rotate(-45 18 22)"><rect class="k-p" x="6" y="17" width="22" height="10" rx="2"/><path class="k-pl" d="M28 22h9M0 22h6M0 17v10M14 17v4"/></g>'
              '<path class="k-p" d="M34 34h24l-2 24H36z"/><rect class="k-p" x="31" y="27" width="30" height="7" rx="2.5"/><rect class="k-za" x="39" y="41" width="14" height="8" rx="2"/>',
    "swabs": '<rect class="k-p" x="6" y="8" width="28" height="28" rx="4"/><path class="k-pl" d="M6 16h28" stroke-dasharray="3 3"/><circle class="k-za" cx="20" cy="26" r="5"/>'
             '<g transform="rotate(-30 44 46)"><rect class="k-p" x="24" y="38" width="40" height="16" rx="8"/><rect class="k-pl" x="38" y="41" width="12" height="10" rx="2"/></g>',
})


def num(v):
    """a number from 7.7, "$1,748.20" or {"total": "$277.20", "per": "$7.70"} (how many scripts reach the total)"""
    if isinstance(v, dict):
        return round(num(v["total"]) / num(v["per"]))
    if isinstance(v, str):
        return float(re.sub(r"[^\d.]", "", v))
    return float(v)


def money(v):
    return f"${v:,.2f}"


def rich(s):
    """escape, then **bold** for the numbers that matter"""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", E(s))


def pct(v, lo, hi):
    return f"{100 * (v - lo) / (hi - lo):.2f}".rstrip("0").rstrip(".") + "%"


def axis(ax, extra=""):
    """tick labels under a chart (aria-hidden: the values are in the words) and the axis title"""
    lo, hi, st = ax.get("from", 0), ax["to"], ax["step"]
    ticks, v = [], lo
    while v <= hi + 1e-9:
        t = (ax.get("pre", "") + n(v) + ax.get("post", "")) if not ax.get("names", {}).get(n(v)) else ax["names"][n(v)]
        ticks.append(f'<span style="left:{pct(v, lo, hi)}">{E(t)}</span>')
        v += st
    many = " gf-many" if len(ticks) > 6 else ""        # big text on a phone: every other tick label
    return (f'<div class="gf-ax" aria-hidden="true"><div class="gf-axt{many}">{"".join(ticks)}{extra}</div>'
            + (f'<p class="gf-axl">{E(ax["label"])}</p>' if ax.get("label") else "") + "</div>")


def grid(ax):
    lo, hi, st = ax.get("from", 0), ax["to"], ax["step"]
    out, v = [], lo + st
    while v < hi - 1e-9:
        out.append(f'<i class="gf-g" style="left:{pct(v, lo, hi)}"></i>')
        v += st
    return "".join(out)


def legend(items):
    """key for the kinds of mark (identity never rests on colour: each swatch has a shape or texture as well)"""
    sw = {"bar": '<i class="gf-mk gf-bar"></i>', "hatch": '<i class="gf-mk gf-hat"></i>', "tint": '<i class="gf-mk gf-tint"></i>', "acc": '<i class="gf-mk gf-acch"></i>',
          "thr": '<i class="gf-mk gf-thr"></i>', "dot": '<i class="gf-mk gf-dot"></i>', "ring": '<i class="gf-mk gf-dot gf-ring"></i>',
          "win": '<i class="gf-mk gf-win"></i>', "daily": '<i class="gf-mk gf-daily"></i>', "cont": '<i class="gf-mk gf-cont"></i>'}
    li = "".join(f'<li><span class="gf-lg" aria-hidden="true">{sw[k["mark"]]}</span><span>{rich(k["text"])}</span></li>' for k in items)
    return f'<ul class="gf-key gf-lgd" role="list">{li}</ul>'


def bar_values(d):
    """per chart-bar row: {r1} its first value, {t1} its total in dollars (placeholders for alt, long and the Easy Read words)"""
    out = {}
    for i, r in enumerate(d.get("rows", [])):
        v = [num(s["v"]) for s in r["segs"] if s["k"] != "rest"]
        out[f"{{r{i + 1}}}"], out[f"{{t{i + 1}}}"] = n(v[0]), money(sum(v))
    return out


def fill(d):
    if d.get("type") != "chart-bar":
        return d
    vals = bar_values(d)
    s = json.dumps(d, ensure_ascii=False)
    for k, v in vals.items():
        s = s.replace(k, v)
    return json.loads(s)


def bars_b(d, U):
    """v19.7 look b (approved 16 Nov 2026): taller bars, the count and total over each threshold, totals at the bar ends,
    the parts of a split bar named under it"""
    ax = d["axis"]; hi = ax["to"]; rows = []; sn = any(r.get("thr") for r in d["rows"])
    for r in d["rows"]:
        if sn:
            v = r["segs"][0]["v"]; c = num(v); p = 100 * c / hi
            side = f"left:{p:.2f}%" if p < 60 else f"right:{100 - p:.2f}%"
            rows.append(f'<li><p class="gf-rl"><b>{E(r["label"])}</b> <span>{rich(r["text"].replace("{n}", n(c)))}</span>'
                        + (f' <span class="gf-then">{rich(r["then"])}</span>' if r.get("then") else "") + '</p>'
                        f'<div class="b-bar" aria-hidden="true"><i class="b-on" style="width:{p:.2f}%"></i><i class="b-off" style="left:{p:.2f}%"></i>'
                        f'<i class="b-thr" style="left:{p:.2f}%"></i><b class="b-flag{"" if p < 60 else " b-r"}" style="{side}">{n(c)} scripts · {E(v["total"])}</b></div></li>')
        else:
            vs = [(s["k"], num(s["v"])) for s in r["segs"]]; tot = sum(v for _, v in vs); x = 0; seg = lab = ""
            for k, v in vs:
                at = f"left:{100 * x / hi:.2f}%;width:{100 * v / hi:.2f}%"
                seg += f'<i class="{"b-on" if k == "bar" else "b-acc"}" style="{at}"></i>'
                if len(vs) > 1:
                    lab += f'<span class="b-sl b-sl-{k}" style="{at}">{"co-payment" if k == "bar" else "brand premium"}</span>'
                x += v
            rows.append(f'<li><p class="gf-rl"><b>{E(r["label"])}</b> <span>{rich(r["text"].replace("{total}", money(tot)))}</span></p>'
                        f'<div class="b-bar b-br" aria-hidden="true">{seg}<b class="b-tot" style="left:calc({100 * tot / hi:.2f}% + 10px)">{money(tot)}</b></div>'
                        + (f'<div class="b-sls" aria-hidden="true">{lab}</div>' if lab else "") + '</li>')
    unit = "" if sn else "$"
    ticks = "".join(f'<span>{unit}{t}</span>' for t in range(ax.get("from", 0), hi + 1, ax["step"]))
    inner = (f'<div class="gf-bd"><ul class="b-rows" role="list" aria-label="{A(d["alt"])}">{"".join(rows)}</ul>'
             f'<div class="b-ax" aria-hidden="true">{ticks}</div>'
             + (f'<p class="gf-axl b-axl" aria-hidden="true">{E(ax["label"])}</p>' if ax.get("label") else "")
             + long_p(d, U) + legend(d.get("legend", [])) + notes(d) + '</div>')
    return wrap(d, U, head(d, U) + inner, f' gfB b-{"sn" if sn else "bp"}')


def r_chart_bar(d, U):
    """horizontal bars on one proportional axis. rows: [{"label", "text" ({n} = first value), "segs": [{"k": bar|acc|rest,
    "v": number, money or {"total","per"}}], "thr": true (accent threshold at the end of the first segment), "then"}]"""
    if d.get("look") == "b":
        return bars_b(d, U)
    ax = d["axis"]; lo, hi = ax.get("from", 0), ax["to"]
    rows = []
    for r in d["rows"]:
        segs, x, first, k = [], lo, None, r["segs"]
        for i, s in enumerate(k):
            if s["k"] == "rest":
                segs.append(f'<i class="gf-mk gf-hat gf-rest" style="left:calc({pct(x, lo, hi)} + 2px)"></i>')
                continue
            v = num(s["v"])
            sq = " gf-sq" if i + 1 < len(k) and k[i + 1]["k"] != "rest" else ""    # only the data end is rounded
            left = "0" if x == lo else f"calc({pct(x, lo, hi)} + 2px)"
            width = pct(v + lo, lo, hi) if x == lo else f"calc({pct(v + lo, lo, hi)} - 2px)"
            segs.append(f'<i class="gf-mk {"gf-bar" if s["k"] == "bar" else "gf-acch"}{sq}" style="left:{left};width:{width}"></i>')
            first = v if first is None else first
            x += v
        if r.get("thr"):
            segs.append(f'<i class="gf-mk gf-thr" style="left:{pct(lo + first, lo, hi)}"></i>')
        total = x - lo
        text = r["text"].replace("{n}", n(first)).replace("{total}", money(total))
        then = f' <span class="gf-then">{rich(r["then"])}</span>' if r.get("then") else ""
        rows.append(f'<li><p class="gf-rl"><b>{E(r["label"])}</b> <span>{rich(text)}</span>{then}</p>'
                    f'<div class="gf-tr" aria-hidden="true">{"".join(segs)}</div></li>')
    body = (f'<div class="gf-chart"><ul class="gf-rows" role="list" aria-label="{A(d["alt"])}">{"".join(rows)}</ul>{axis(ax)}</div>'
            + long_p(d, U) + legend(d.get("legend", [])) + notes(d))
    return wrap(d, U, head(d, U) + f'<div class="gf-bd">{body}</div>')


def r_chart_timeline(d, U):
    """time on one proportional axis. form "rows": one track per row with dose dots, due windows or a daily line;
    form "milestones": one track with events and a dotted carry-on, words in an ordered list; form "curve": a level
    over time (SVG) with numbered pins and a key"""
    if d["form"] == "stages":   # v21 (Ted, 26 Nov 2026, look A): per lane, boxes in time order joined by arrows, a bar underneath; all words, no Enlarge
        lanes = []
        for i, ln in enumerate(d["lanes"]):
            st = "".join(f'<li><p class="gf-when">{E(s["when"])}</p><ul class="gf-sti" role="list">'
                         + "".join(f"<li>{E(x)}</li>" for x in s["items"]) + "</ul></li>" for s in ln["stages"])
            lanes.append(f'<div class="gf-lane"><p class="gf-ln" id="{U}-l{i}">{E(ln["head"])}</p>'
                         f'<ol class="gf-stg" aria-labelledby="{U}-l{i}">{st}</ol><div class="gf-kb"><span>{E(ln["bar"])}</span></div></div>')
        return wrap(d, U, head(d, U, d["long"]).replace('class="gf-s"', f'class="gf-s" id="{U}-d"')
                    + f'<div class="gf-bd" role="group" aria-label="{A(d["alt"])}">{"".join(lanes)}</div>')
    ax = d.get("axis", {})
    lo, hi = ax.get("from", 0), ax.get("to", 1)
    if d["form"] == "rows":
        rows = []
        lab = d.get("labels")   # v19.7: legend words written under each injection row ("A dose" line, then the window line), no key
        lg = {k["mark"]: k["text"] for k in d.get("legend", [])}
        for r in d["rows"]:
            m, t = [grid(ax)], []
            for e in r["marks"]:
                if e["k"] == "daily":
                    m.append('<i class="gf-mk gf-daily"></i>')
                elif e["k"] == "win":
                    m.append(f'<i class="gf-mk gf-win" style="left:{pct(e["from"], lo, hi)};width:{pct(e["to"] - e["from"] + lo, lo, hi)}"></i>')
                    t.append(f'<span class="b-tw" style="{"text-align:right" if e["to"] >= hi else "padding-left:" + pct(e["from"], lo, hi)}">{E(lg["win"])}</span>')
                else:
                    m.append(f'<i class="gf-mk gf-dot" style="left:{pct(e["at"], lo, hi)}"></i>')
                    t.insert(0, f'<span>{E(lg["dot"])}</span>')
            t = f'<p class="b-tl" aria-hidden="true">{"".join(t)}</p>' if lab and t else ""
            rows.append(f'<li><p class="gf-rl"><b>{E(r["label"])}</b> <span>{rich(r["text"])}</span></p>'
                        f'<div class="gf-tr gf-tt" aria-hidden="true">{"".join(m)}</div>{t}</li>')
        chart = f'<div class="gf-chart"><ul class="gf-rows" role="list" aria-label="{A(d["alt"])}">{"".join(rows)}</ul>{axis(ax)}</div>'
        body = chart + long_p(d, U) + ("" if lab else legend(d.get("legend", []))) + notes(d)
        if lab:
            return wrap(d, U, head(d, U) + f'<div class="gf-bd">{body}</div>').replace('class="gf ', 'class="gf b-ti ', 1)
    elif d["form"] == "milestones":
        span = ax["to"] - lo
        end = 100 * span / (span + ax.get("more", 0))          # the carry-on part sits after the last tick
        X = lambda v: f"{end * (v - lo) / span:.2f}".rstrip("0").rstrip(".") + "%"
        m = [f'<i class="gf-mk gf-line" style="width:{X(ax["to"])}"></i>', f'<i class="gf-mk gf-cont" style="left:{X(ax["to"])}"></i>']
        for e in d["events"]:
            m.append(f'<i class="gf-mk gf-dot{" gf-ring" if e.get("ring") else ""}" style="left:{X(e["at"])}"></i>')
        named = [e for e in d["events"] if e.get("tick")]
        near = lambda i: i and end * (named[i]["at"] - named[i - 1]["at"]) / span < 14 and not (i > 1 and near(i - 1))
        ticks = "".join(f'<span{" class=gf-lo" if near(i) else ""} style="left:{X(e["at"])}">{E(e["tick"])}</span>' for i, e in enumerate(named))
        more = f'<p class="gf-msl" aria-hidden="true">{E(ax["moreLabel"])}</p>' if ax.get("moreLabel") else ""
        items = "".join(f'<li><b>{E(i["lead"])}</b> {rich(i["text"])}</li>' for i in d["items"])
        body = (f'<div class="gf-chart">{more}<div class="gf-tr gf-ms" aria-hidden="true">{"".join(m)}</div>'
                f'<div class="gf-ax" aria-hidden="true"><div class="gf-axt">{ticks}</div>'
                + (f'<p class="gf-axl">{E(ax["label"])}</p>' if ax.get("label") else "") + '</div></div>'
                + long_p(d, U) + f'<ol class="gf-mi" aria-label="{A(d["alt"])}">{items}</ol>'
                + legend(d.get("legend", [])) + notes(d))
    else:  # curve
        c = d["curve"]; W, H = 600, 200
        pts = [(p["x"] * W / 100, p["y"] * H / 100) for p in c["points"]]
        path = smooth(pts, close=False)
        base = c.get("base", 92) * H / 100
        o = [f'<path class="k-axis" d="M6 4V{n(base)}H{W - 4}"/>', f'<path class="k-line" d="{path}"/>']
        if d.get("look") == "b":   # v19.7 look b: pale fill under the curve, pale pink band where the sample is taken
            w = c.get("window")
            o[1:1] = ([f'<rect class="b-win" x="{n(w["from"] * W / 100)}" y="8" width="{n((w["to"] - w["from"]) * W / 100)}" height="{n(base - 8)}"/>'] if w else []) + [
                f'<path class="b-area" d="{path}L{n(pts[-1][0])} {n(base)}L{n(pts[0][0])} {n(base)}Z"/>']
        for g in c.get("guides", []):
            o.append(f'<path class="k-guide" d="M{n(g["x"] * W / 100)} 8V{n(base)}"/>')
        art = svg(f"0 0 {W} {H}", "".join(o), "", d["alt"], f"{U}-d", U).replace("<svg ", '<svg preserveAspectRatio="none" ', 1)
        pins = []
        for k in d["key"]:
            if k.get("at"):
                p = k["at"]
                pins.append(f'<i class="gf-mk gf-dot{" gf-acd" if k.get("here") else " gf-ring"}" style="left:{p["x"]}%;top:{p["y"]}%"></i>'
                            f'<span class="gf-pin{" gf-pa" if k.get("here") else ""}" aria-hidden="true" '
                            f'style="left:calc({p["x"]}% + {p.get("dx", 0)}px);top:calc({p["y"]}% + {p.get("dy", -24)}px)">{E(k["n"])}</span>')
        labs = "".join(f'<span class="gf-lab gf-cl" style="left:{l["x"]}%;top:{l["y"]}%">{E(l["text"])}</span>' for l in c.get("labels", []))
        ticks = "".join(f'<span style="left:{t["x"]}%">{E(t["text"])}</span>' for t in c.get("ticks", []))
        body = ((f'<p class="gf-axl gf-axy" aria-hidden="true">{E(c["ylabel"])}</p>' if c.get("ylabel") else "")
                + f'<div class="gf-art gf-cv">{art}{"".join(pins)}{labs}</div>'
                + f'<div class="gf-ax gf-axc" aria-hidden="true"><div class="gf-axt">{ticks}</div>'
                + (f'<p class="gf-axl">{E(c["xlabel"])}</p>' if c.get("xlabel") else "") + "</div>"
                + long_p(d, U) + key_list(d, U) + notes(d))
    return wrap(d, U, head(d, U) + f'<div class="gf-bd">{body}</div>')


def r_comparison(d, U):
    """side-by-side columns (2 or 3), each with a line pictogram, a head, an optional big line and a list"""
    cols = []
    for c in d["cols"]:
        cols.append(f'<li><div class="gf-chd">' + (f'<span class="gf-ic">{picto(c["pic"])}</span>' if c.get("pic") else "")
                    + f'<p class="gf-cn">{E(c["head"])}</p></div>'
                    + (f'<p class="gf-hero">{E(c["hero"])}</p>' if c.get("hero") else "")
                    + '<ul class="gf-cli">' + "".join(f"<li>{rich(i)}</li>" for i in c["items"]) + "</ul></li>")
    body = (f'<ul class="gf-cmp gf-c{len(cols)}" role="list" aria-label="{A(d["alt"])}">{"".join(cols)}</ul>'
            + notes(d))
    return wrap(d, U, head(d, U, d["long"]).replace('class="gf-s"', f'class="gf-s" id="{U}-d"') + f'<div class="gf-bd">{body}</div>')


def r_table(d, U):
    t = d["table"]
    row = lambda r: "<tr>" + "".join((f'<th scope="row">{rich(c)}</th>' if j == 0 else f"<td>{rich(c)}</td>") for j, c in enumerate(r)) + "</tr>"
    gb = t.get("groupBy")   # v19.7: rows grouped under heading rows by this column (the column itself is then left out)
    if gb is not None:
        cols = [h for j, h in enumerate(t["head"]) if j != gb]; g = {}
        for r in t["rows"]:
            g.setdefault(r[gb], []).append([c for j, c in enumerate(r) if j != gb])
        th = "".join(f'<th scope="col">{E(h)}</th>' for h in cols)
        tr = "".join(f'<tr class="gf-grp"><th scope="colgroup" colspan="{len(cols)}">{E(k)}</th></tr>' + "".join(row(r) for r in v) for k, v in g.items())
    else:
        th = "".join(f'<th scope="col">{E(h)}</th>' for h in t["head"])
        tr = "".join(row(r) for r in t["rows"])
    body = (f'<div class="gf-tw"><table class="gf-tb" aria-label="{A(d["alt"])}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'
            + notes(d))
    return wrap(d, U, head(d, U, d["long"]).replace('class="gf-s"', f'class="gf-s" id="{U}-d"') + f'<div class="gf-bd">{body}</div>')


def r_list(d, U):
    """an ordered list of questions (or points), each with its answers: [{"q", "opts": [{"a": "Yes", "text"}]}]"""
    items = []
    for it in d["items"]:
        opts = "".join(f'<li><b class="gf-a">{E(o["a"])}</b> <span>{rich(o["text"])}</span></li>' for o in it.get("opts", []))
        items.append(f'<li><p class="gf-qq">{rich(it["q"])}</p>' + (f'<ul class="gf-opt" role="list">{opts}</ul>' if opts else "") + "</li>")
    body = f'<ol class="gf-ql" aria-label="{A(d["alt"])}">{"".join(items)}</ol>' + notes(d)
    return wrap(d, U, head(d, U, d["long"]).replace('class="gf-s"', f'class="gf-s" id="{U}-d"') + f'<div class="gf-bd">{body}</div>')


RENDER = {"body-map": r_body_map, "anatomy": r_anatomy, "steps": r_steps, "comparison": r_comparison, "table": r_table,
          "chart-bar": r_chart_bar, "chart-timeline": r_chart_timeline, "list": r_list}


# =====================================================================================================  Easy Read view
def easy(d, U):
    items = "".join(f'<li><span class="gf-pic">{picto(p["pic"])}</span><p>{E(p["text"])}</p></li>' for p in d["easy"])
    title = d.get("easyTitle") or d["title"]
    cap = re.sub(r"\s*\[[0-9][^\]]*\]", "", d["caption"])   # Easy Read guides have no reference list
    return (f'<figure class="gf gf-er gf-plain" data-fig="{A(d["id"])}" aria-labelledby="{U}-et">'
            f'<div class="gf-hd"><p class="gf-t" id="{U}-et">{E(title)}</p></div>'
            f'<ul class="gf-pn" role="list">{items}</ul><figcaption>{E(cap)}</figcaption></figure>')


# =====================================================================================================  checks + entry points
def problems(d):
    """schema problems for one definition (build fails on these; size and alt length are checked by extra_checks.py)"""
    p = []
    for k in ("id", "type", "title", "alt", "long", "caption", "easy"):
        if not d.get(k):
            p.append(f"missing {k}")
    if d.get("type") not in TYPES:
        p.append(f"type {d.get('type')!r} not one of {TYPES}")
    elif d["type"] not in RENDER:
        p.append(f"type {d['type']!r} has no renderer yet")
    for k in ("geom", "views", "key", "seq", "rows", "axis", "events", "curve", "legend"):   # bracketed numbers read as citations
        if re.search(r"\[\d+(?:,\s*\d+)*\]", json.dumps(d.get(k, ""))):
            p.append(f"{k} has a bare list of numbers (use an object, e.g. {{\"x\": 1, \"y\": 2}}): it would read as a citation")
    for c in d.get("cols", []) + [s for s in d.get("steps", []) if isinstance(s, dict)]:
        if c.get("pic") and c["pic"] not in PICS and ":" not in c["pic"]:
            p.append(f"unknown pictogram {c['pic']!r}")
    need = {"chart-bar": ("axis", "rows"), "comparison": ("cols",), "table": ("table",), "list": ("items",)}
    for k in need.get(d.get("type"), ()):
        if not d.get(k):
            p.append(f"missing {k}")
    if d.get("type") == "chart-timeline" and d.get("form") not in ("rows", "milestones", "curve", "stages"):
        p.append("chart-timeline needs form rows, milestones, curve or stages")
    if d.get("form") == "stages" and not d.get("lanes"):
        p.append("missing lanes")
    for e in d.get("easy", []):
        if e.get("pic") not in PICS and ":" not in e.get("pic", ""):
            p.append(f"unknown pictogram {e.get('pic')!r}")
    return p


def render(d):
    d = fill(d)
    bad = problems(d)
    if bad:
        raise ValueError(f"figure {d.get('id')}: " + "; ".join(bad))
    U = "gfU-" + d["id"]
    return {"id": d["id"], "type": d["type"], "cap": d["caption"], "html": RENDER[d["type"]](d, U), "er": easy(d, U)}


def render_content(content):
    """Replace every section "figure" definition with its rendered "fig". Returns [(id, page bytes, er bytes)]."""
    done, seen = [], set()
    for page in content.values():
        if not isinstance(page, dict):
            continue
        for s in page.get("sections", []):
            d = s.get("figure")
            if not d:
                continue
            if d["id"] in seen:
                raise ValueError(f"figure id {d['id']} used twice")
            seen.add(d["id"])
            r = render(d)
            keep = [("fig", r) if k == "figure" else (k, v) for k, v in s.items() if k != "fig"]   # same place in the section
            s.clear(); s.update(keep)
            done.append((r["id"], len(r["html"].encode()), len(r["er"].encode())))
    return done


if __name__ == "__main__":   # python3 figures.py  -> sizes of every figure in content/
    import pathlib
    R = pathlib.Path(__file__).parent
    c = {p.stem: json.loads(p.read_text()) for p in (R / "content").glob("*.json")}
    for i, a, b in render_content(c):
        print(f"{i:24s} page {a:5d} B  easy {b:5d} B" + ("  OVER 8 KB" if max(a, b) > LIMIT else ""))
