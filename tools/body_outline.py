"""Make the body outline used by figures.py (_CURVE and _GELZONE) from a real 3D human body.

Source: the MakeHuman base mesh and its default skin weights, both released as CC0 (public domain) by the MakeHuman
project, github.com/makehumancommunity/makehuman (makehuman/data/3dobjs/base.obj, makehuman/data/rigs/
default_weights.mhw). The model is a neutral average adult. This script:
  1. straightens its bent elbows, lengthens its upper arms and forearms to the standard body-measurement tables
     (Drillis and Contini 1966: shoulder joint to elbow about 0.16 H, forearm 0.146 H; the model's are 0.137 H and
     0.136 H), lowers the arms to hang 8 degrees from the body, brings the feet in and turns the toes out;
  2. looks at it front-on, scaled so the head top is at y 5 and the soles at y 281 (H = 276 units);
  3. replaces the half-closed hands with plain hands of standard size (length 0.108 H), in line with the forearm;
  4. smooths the arms and legs, traces the outline and fits smooth curves to the right half (head top to crotch);
  5. traces the shoulder-and-upper-arm area (the skin moved by those bones) for the gel diagram.
Run it only to remake the outline; the site build does not use it. Needs numpy and opencv-python-headless.
    python3 tools/body_outline.py            # prints the two lists to paste into figures.py
"""
import json, math, pathlib, sys, tempfile, urllib.request
import numpy as np, cv2

SRC = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/"
# defaults = the look on the site (look C, Ted 22 Dec 2026; neutral torso, Ted 22 Dec)
UP, FORE, LEG, BEND = 8, 8, 1.5, 6          # arm, forearm and leg angles from the vertical; elbow bend left in (degrees)
BLUR, HB, TOL = 1.5, 8.5, 0.6               # edge smoothing (units), hand breadth, curve fit tolerance
LIMB = 4.0                                  # extra smoothing on the arms and legs only (units; 0 = none)
TOEOUT = 15.0                               # turn the feet out at the ankle (degrees)
NEU, CHEST, HIP = 1.0, 23.0, 28.0           # neutral torso: blend (0-1) of the side towards a straight line from
                                            # CHEST half-width at y 90 to HIP at y 150 (no waist pinch or hip flare)
FOOT, FW, YF = 0, 7.5, 262.0                # 1 = plain upright feet seen front-on: from the ankle (y YF) out to
                                            # FW half-width, flat sole (the traced feet can look tilted)
K1, K2 = 44 / 37.7, 40 / 37.5               # upper arm and forearm stretch to the standard lengths
H, TOP, R = 276, 5, 8                       # figure height, head top, raster pixels per figure unit


def fetch(name):
    p = pathlib.Path(tempfile.gettempdir()) / name.split("/")[-1]
    if not p.exists():
        urllib.request.urlretrieve(SRC + name, p)
    return p


def rot(P, c, deg):                         # turn points about c in the front (x-y) plane
    a = math.radians(deg); ca, sa = math.cos(a), math.sin(a); Q = P.copy()
    x, y = P[:, 0] - c[0], P[:, 1] - c[1]
    Q[:, 0] = c[0] + ca * x - sa * y; Q[:, 1] = c[1] + sa * x + ca * y
    return Q


def turn(P, c, k, deg):                     # turn points about the axis k through c
    a = math.radians(deg); X = P - c
    return c + X * math.cos(a) + np.cross(k, X) * math.sin(a) + np.outer(X @ k, k) * (1 - math.cos(a))


def skin(out, V, W, side, rules):           # linear blend skinning: move each vertex by its bone weights
    for b, pairs in W.items():
        if not b.endswith("." + side):
            continue
        T = next((t for pre, t in rules if b[:-2].startswith(pre)), None)
        if T:
            ix = np.array([i for i, _ in pairs]); w = np.array([w for _, w in pairs])
            out[ix] += w[:, None] * (T(V[ix]) - V[ix])


def main():
    V, F, G, g = [], [], {}, None
    for ln in open(fetch("3dobjs/base.obj")):
        if ln.startswith("v "):
            V.append([float(t) for t in ln.split()[1:4]])
        elif ln.startswith("g "):
            g = ln.split()[1]
        elif ln.startswith("f "):
            idx = [int(t.split("/")[0]) - 1 for t in ln.split()[1:]]
            G.setdefault(g, set()).update(idx)
            if g == "body":
                F.append(idx)
    V = np.array(V); W = json.load(open(fetch("rigs/default_weights.mhw")))["weights"]
    jc = lambda k: V[sorted(G[k])].mean(0)
    out, ankles = V.copy(), {}
    for side, sg in (("L", 1), ("R", -1)):  # feet in
        Hj, Aj = jc(f"joint-{side.lower()}-upper-leg"), jc(f"joint-{side.lower()}-ankle")
        a = math.degrees(math.atan2(abs(Aj[0] - Hj[0]), Hj[1] - Aj[1]))
        skin(out, V, W, side, [(("upperleg", "lowerleg", "foot", "toe"), lambda P, Hj=Hj, r=-sg * (a - LEG): rot(P, Hj, r))])
        ankles[side] = rot(Aj[None], Hj, -sg * (a - LEG))[0]
    V1 = out.copy()
    for side, sg in (("L", 1), ("R", -1)):  # toes out: turn the feet about the ankle around the up-down axis
        def toe(P, c=ankles[side], a=math.radians(sg * TOEOUT)):
            Q = P.copy(); x, z = P[:, 0] - c[0], P[:, 2] - c[2]
            Q[:, 0] = c[0] + x * math.cos(a) + z * math.sin(a); Q[:, 2] = c[2] - x * math.sin(a) + z * math.cos(a)
            return Q
        skin(out, V1, W, side, [(("foot", "toe"), toe)])
    V0, wrists = out.copy(), []                 # (after the feet)
    for side, sg in (("L", 1), ("R", -1)):  # arms
        S, E, Wr = (jc(f"joint-{side.lower()}-{j}") for j in ("shoulder", "elbow", "hand"))
        au, bf = (E - S) / np.linalg.norm(E - S), (Wr - E) / np.linalg.norm(Wr - E)
        E2 = S + (E - S) * K1; W2 = E2 + (Wr - E) * K2
        u, v = E2 - S, W2 - E2
        k = np.cross(u, v); k /= np.linalg.norm(k)
        bend = math.degrees(math.acos(u @ v / np.linalg.norm(u) / np.linalg.norm(v)))
        st = lambda P, E2=E2, k=k, bend=bend: turn(P, E2, k, -(bend - BEND))
        Wr2 = st(W2[None])[0]
        a_up = math.degrees(math.atan2(abs(E2[0] - S[0]), S[1] - E2[1]))
        a_fo = math.degrees(math.atan2(abs(Wr2[0] - E2[0]), E2[1] - Wr2[1]))
        r1 = -sg * (a_up - UP); E3 = rot(E2[None], S, r1)[0]; r2 = -sg * (a_fo - FORE - (a_up - UP))
        upper = lambda P, S=S, au=au, r1=r1: rot(P + np.outer((P - S) @ au, au) * (K1 - 1), S, r1)
        def fore(P, E=E, E2=E2, bf=bf, st=st, S=S, r1=r1, E3=E3, r2=r2):
            Q = P + (E2 - E); Q = Q + np.outer((Q - E2) @ bf, bf) * (K2 - 1)
            return rot(rot(st(Q), S, r1), E3, r2)
        hand = lambda P, d=W2 - Wr, st=st, S=S, r1=r1, E3=E3, r2=r2: rot(rot(st(P + d), S, r1), E3, r2)
        skin(out, V0, W, side, [(("upperarm",), upper), (("shoulder01",), lambda P, S=S, r1=r1: rot(P, S, r1 * .5)),
                                (("lowerarm",), fore), (("wrist", "metacarpal", "finger"), hand)])
        wrists.append((rot(rot(Wr2[None], S, r1), E3, r2)[0][:2], E3[:2]))
    body = out[sorted(G["body"])]; y1 = body[:, 1].max(); s = H / (y1 - body[:, 1].min())
    P2 = lambda p: ((p[0] * s + 80) * R, (TOP + (y1 - p[1]) * s) * R)
    hw = np.zeros(len(V))
    for b, pairs in W.items():
        if b[:-2].startswith(("wrist", "metacarpal", "finger")):
            for i, w in pairs:
                hw[i] += w
    img = np.zeros((290 * R, 160 * R), np.uint8)
    for f in F:                             # everything but the model's own hands
        if np.mean(hw[f]) <= .5:
            cv2.fillPoly(img, [np.array([P2(out[i]) for i in f], np.int32)], 255)
    HL = 0.108 * H                          # plain hands: standard length, breadth (HB) as seen a little turned
    prof = [(-14, 2.5), (-4, 4.2), (2, 4.7), (8, HB / 2), (15, HB / 2), (21, HB / 2 * .92), (26, HB / 2 * .74),
            (29, HB / 2 * .42), (30, 0)]
    for (wx, wy), (ex, ey) in wrists:
        Wp = np.array([wx * s + 80, TOP + (y1 - wy) * s]); Ep = np.array([ex * s + 80, TOP + (y1 - ey) * s])
        dv = (Wp - Ep) / np.linalg.norm(Wp - Ep); nv = np.array([-dv[1], dv[0]])
        pts = [Wp - dv * 2 + dv * t * HL / 30 + nv * w for t, w in prof] + [Wp - dv * 2 + dv * t * HL / 30 - nv * w for t, w in reversed(prof)]
        cv2.fillPoly(img, [np.array([p * R for p in pts], np.int32)], 255)
    img = cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    wm = np.zeros_like(img)                 # fill the step where hand meets forearm
    for (wx, wy), _ in wrists:
        cv2.circle(wm, (int((wx * s + 80) * R), int((TOP + (y1 - wy) * s) * R)), 11 * R, 255, -1)
    cl = cv2.morphologyEx(img, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5 * R | 1,) * 2))
    img = np.where(wm > 0, cl, img).astype(np.uint8)
    soft = cv2.GaussianBlur(img, (0, 0), BLUR * R).astype(float)
    if LIMB:                                # limbs: smooth tapers (knee and calf bumps read as wobbles at this size)
        yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]] / R
        legs = np.clip((yy - 150) / 12, 0, 1) * np.clip((268 - yy) / 8, 0, 1); arms = np.clip((np.abs(xx - 80) - 30) / 6, 0, 1) * np.clip((yy - 75) / 10, 0, 1) * np.clip((138 - yy) / 8, 0, 1)
        m = np.maximum(legs, arms)
        soft = soft * (1 - m) + cv2.GaussianBlur(img, (0, 0), LIMB * R).astype(float) * m
    img = (soft > 127).astype(np.uint8) * 255   # soften tiny bumps
    c = max(cv2.findContours(img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    Q = [(x / R - 80, y / R) for x, y in c[:, 0, :].astype(float)]
    t = min(range(len(Q)), key=lambda i: (Q[i][1], abs(Q[i][0]))); Q = Q[t:] + Q[:t]
    if Q[5][0] < Q[0][0]:
        Q = [Q[0]] + Q[1:][::-1]            # down the right side first
    cq = next(i for i in range(50, len(Q)) if Q[i][0] <= 0 and Q[i][1] > 140)
    Q = np.array(Q[:cq + 1]); Q[0, 0] = Q[-1, 0] = 0
    if NEU:                                 # neutral torso side: armpit down to the outer thigh
        ih = max((i for i in range(len(Q)) if Q[i, 0] > 32 and Q[i, 1] < 200), key=lambda i: Q[i, 1])
        ia = min((i for i in range(ih, len(Q)) if Q[i, 1] < 110), key=lambda i: Q[i, 1])
        for i in range(ia, len(Q)):
            y = Q[i, 1]
            if y > 178:
                break
            w = NEU * np.clip((y - 86) / 8, 0, 1) * np.clip((178 - y) / 28, 0, 1)
            Q[i, 0] += w * (CHEST + (HIP - CHEST) * (y - 90) / 60 - Q[i, 0])
    Q = Q[np.r_[True, np.linalg.norm(np.diff(Q, axis=0), axis=1) > 0.05]]
    if FOOT:                                # upright feet, centred under the ankle
        ft = [i for i in range(len(Q)) if Q[i, 1] >= YF and Q[i, 0] > 4]
        i0, i1 = ft[0], ft[-1]; xo, xi = Q[i0, 0], Q[i1, 0]; cx, h0, r = (xo + xi) / 2, (xo - xi) / 2, 2.5
        ys = np.linspace(YF, 281 - r, 60); e = (ys - YF) / (281 - r - YF); hw = h0 + (FW - h0) * e * e * (3 - 2 * e)
        a = np.linspace(0, np.pi / 2, 12); sole = np.linspace(cx + FW - r, cx - FW + r, 40)
        out_ = np.c_[cx + hw, ys]; c1 = np.c_[cx + FW - r + r * np.cos(a), 281 - r + r * np.sin(a)]
        c2 = np.c_[cx - FW + r - r * np.sin(a), 281 - r + r * np.cos(a)]
        Q = np.r_[Q[:i0], out_, c1[1:], np.c_[sole, np.full(40, 281.0)][1:-1], c2, np.c_[cx - hw, ys][::-1][1:], Q[i1 + 1:]]
    k = 13; pad = np.r_[Q[k - 1:0:-1] * [-1, 1], Q, Q[-2:-k - 1:-1] * [-1, 1]]   # mirror at the centre line
    Q = np.stack([np.convolve(pad[:, i], np.ones(k) / k, "valid") for i in (0, 1)], 1)[:len(Q)]
    Q[:, 0] = np.maximum(Q[:, 0], 0); Q[0, 0] = Q[-1, 0] = 0
    Q = Q[np.r_[True, np.linalg.norm(np.diff(Q, axis=0), axis=1) > 0.05]]
    curves = [[round(float(v), 1) + 0.0 for v in np.r_[sg[1], sg[2], sg[3]]] for sg in fit(Q, np.array([1.0, 0]), np.array([1.0, 0]), TOL)]
    zw = np.zeros(len(V))                   # gel area: skin moved by the shoulder cap and upper arm bones
    for b in ("shoulder01.L", "upperarm01.L", "upperarm02.L"):
        for i, w in W[b]:
            zw[i] += w
    z = np.zeros_like(img)
    for f in F:
        if np.mean(zw[f]) > .5:
            cv2.fillPoly(z, [np.array([P2(out[i]) for i in f], np.int32)], 255)
    z = cv2.morphologyEx(z, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    z = (cv2.GaussianBlur(z, (0, 0), 1.5 * R) > 127).astype(np.uint8) * 255
    e = lambda im, r: cv2.erode(im, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(r * R) | 1,) * 2))
    z = e(z, 1.6) & e(img, 2.4)             # sit just inside the outline
    zc = max(cv2.findContours(z, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    zone = [(round(float(x) / R - 80, 1), round(float(y) / R, 1)) for x, y in cv2.approxPolyDP(zc, 0.8 * R, True)[:, 0, :].astype(float)]
    print("_CURVE = " + repr([tuple(c) for c in curves]))
    print("_GELZONE = " + repr(zone))


# ---- least-squares cubic Bezier fitting of a point run (Schneider, Graphics Gems 1990), with fixed end tangents
def _bez(c, t):
    t = t[:, None]; m = 1 - t
    return m**3 * c[0] + 3 * m**2 * t * c[1] + 3 * m * t**2 * c[2] + t**3 * c[3]


def _gen(P, u, t1, t2):
    A1 = np.outer(3 * (1 - u)**2 * u, t1); A2 = np.outer(3 * (1 - u) * u**2, t2)
    C = np.array([[np.sum(A1 * A1), np.sum(A1 * A2)], [np.sum(A1 * A2), np.sum(A2 * A2)]])
    base = _bez(np.array([P[0], P[0], P[-1], P[-1]]), u)
    X = np.array([np.sum(A1 * (P - base)), np.sum(A2 * (P - base))])
    det = C[0, 0] * C[1, 1] - C[0, 1] * C[1, 0]; seg = np.linalg.norm(P[-1] - P[0])
    a1, a2 = (seg / 3, seg / 3) if abs(det) < 1e-9 else ((X[0] * C[1, 1] - X[1] * C[0, 1]) / det, (C[0, 0] * X[1] - C[1, 0] * X[0]) / det)
    if a1 < seg * 1e-3 or a2 < seg * 1e-3:
        a1 = a2 = seg / 3
    return np.array([P[0], P[0] + t1 * a1, P[-1] + t2 * a2, P[-1]])


def _repar(P, c, u):
    t = u[:, None]; m = 1 - t
    d1 = 3 * m**2 * (c[1] - c[0]) + 6 * m * t * (c[2] - c[1]) + 3 * t**2 * (c[3] - c[2])
    d2 = 6 * m * (c[2] - 2 * c[1] + c[0]) + 6 * t * (c[3] - 2 * c[2] + c[1])
    q = _bez(c, u) - P; num = np.sum(q * d1, 1); den = np.sum(d1 * d1, 1) + np.sum(q * d2, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.clip(np.where(np.abs(den) > 1e-12, u - num / den, u), 0, 1)


def fit(P, t1, t2, tol):
    if len(P) == 2:
        d = np.linalg.norm(P[1] - P[0]) / 3
        return [np.array([P[0], P[0] + t1 * d, P[1] + t2 * d, P[1]])]
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; u /= u[-1]
    for i in range(21):
        c = _gen(P, u, t1, t2); d = np.linalg.norm(_bez(c, u) - P, axis=1); split = int(np.argmax(d))
        if d[split] < tol:
            return [c]
        if d[split] >= tol * 4 or i == 20:
            break
        u = _repar(P, c, u)
    split = min(max(split, 1), len(P) - 2); w = max(1, min(8, split, len(P) - 1 - split))
    tc = P[split - w] - P[split + w]; tc /= np.linalg.norm(tc)
    return fit(P[:split + 1], t1, tc, tol) + fit(P[split:], -tc, t2, tol)


if __name__ == "__main__":
    for a in sys.argv[1:]:                  # optional overrides, e.g. UP=10 BLUR=2
        k, v = a.split("="); globals()[k] = float(v)
    main()
