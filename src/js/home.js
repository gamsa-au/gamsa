/* Home page only: the ribbon that pours from the gel pump in the drawing and runs down to the guide cards.
   One decorative SVG (.rb, hidden from screen readers) behind the page, measured from the real layout, so it fits every screen size.
   A strand leaves the pump, runs down the right margin and peels off into the top-right corner of each card, taking that card's colour.
   It draws as you read, down and up. It stands still (fully drawn) when the reader or the device asks for less motion, and is not drawn
   in high contrast, dyslexia-friendly text or Easy Read. Without it each card simply has its own coloured line. */
(function(){
  "use strict";
  var H = document.documentElement, NS = "http://www.w3.org/2000/svg", mq = matchMedia("(prefers-reduced-motion: reduce)");
  var $ = function(s){ return document.querySelector(s); }, box = $(".paths"), head = $("#guides-h"), hero = $(".hero"), art = $(".art");
  if (!box || !head || !hero) return;
  var cards = [].slice.call(box.children), K = .5523;   /* K: how far a curve's handles reach for a quarter circle */
  var LINE = .85, RISE = .15, TOP = 1100, EASE = .2, FADE = 88;   /* reading line at 85 % of the window; slowest rise per px; top speed px/s; seconds to ease; px over which a strand turns into its card's colour */
  var R = null, raf = 0, last = 0, pos = 0, vel = 0, hold = false, first = true, probe = null;

  function still(){ return mq.matches || H.classList.contains("rm"); }
  function off(){ return ["hc", "dys", "easy"].some(function(c){ return H.classList.contains(c); }); }
  function rect(e){ var r = e.getBoundingClientRect(); return {x: r.left, y: r.top + scrollY, r: r.right, b: r.bottom + scrollY, w: r.width}; }
  function n2(n){ return Math.round(n * 100) / 100; }
  function pt(x, y){ return n2(x) + "," + n2(y); }
  function line(x, y){ return "L" + pt(x, y); }
  function downLeft(x, y, r){ return "C" + pt(x, y + K * r) + " " + pt(x - r + K * r, y + r) + " " + pt(x - r, y + r); }   /* going down, turns left */
  function leftDown(x, y, r){ return "C" + pt(x - K * r, y) + " " + pt(x - r, y + r - K * r) + " " + pt(x - r, y + r); }    /* going left, turns down */
  function path(d){ if (!probe) { probe = document.createElementNS(NS, "path"); } probe.setAttribute("d", d); return probe; }
  function len(d){ return path(d).getTotalLength(); }
  function samples(d){ var t = path(d), L = t.getTotalLength(), o = [], s, q; for (s = 0; s < L; s += 6) { q = t.getPointAtLength(s); o.push([q.x, q.y, s]); } q = t.getPointAtLength(L); o.push([q.x, q.y, L]); return o; }

  /* where every strand goes, from the boxes on the page */
  function plan(){
    var W = H.clientWidth, P = rect(box), C = cards.map(rect), margin = W - P.r; if (margin < 14 || C.length < 2) return null;
    var hr = rect(head), rg = document.createRange(); rg.selectNodeContents(head); var hb = rg.getBoundingClientRect(), headTop = hb.top + scrollY + .22 * hb.height;
    var gap = C[1].x - C[0].r, colGap = gap > 2 && gap < 80 ? gap : 60, w = Math.max(4, Math.min(6, Math.floor(Math.min(margin, colGap) * .45))), half = w / 2 + 1, odd = half % 1;
    var snap = function(n){ return Math.round(n - odd) + odd; };                       /* straight runs sit on whole pixels */
    var trunk = snap(Math.min(P.r + margin / 2, W - w / 2 - 3)), rowTop = Math.min.apply(null, C.map(function(c){ return c.y; }));
    var T = C.map(function(c, k){
      var next = null; C.forEach(function(o){ if (Math.abs(o.y - c.y) < 4 && o.x > c.r - 1 && (!next || o.x < next.x)) next = o; });
      var down = next ? (c.r + next.x) / 2 : trunk; if (next && Math.abs(c.y - rowTop) < 4) down = Math.max(down, hb.right + 32 + w / 2);   /* clear of the heading's words */
      return {k: k, c: c, own: !next, x: snap(down), end: Math.ceil(c.y + half + .5 - odd) + odd};
    });
    var inner = T.filter(function(t){ return !t.own; }), bus = inner.length ? snap(headTop + half) : 0;
    var r = Math.max(10, Math.min(36, Math.floor((Math.min.apply(null, T.filter(function(t){ return !inner.length || t.c.y - rowTop < 4; }).map(function(t){ return t.end; })) - (bus || hr.y)) / 2) - 2));
    var far = Math.max.apply(null, inner.map(function(t){ return t.x; }).concat([0])), big = Math.max(12, Math.min(56, trunk - far - r - 8));
    T.forEach(function(t){ t.bend = t.end - r; t.land = t.x - r; t.edge = Math.min(t.land, t.c.r); t.meet = Math.max(t.c.x + 40, t.edge - FADE); t.leave = t.own ? t.bend : bus - big; t.from = t.x + r; });
    /* the start: the pump's nozzle, or the right edge of the page where the drawing is hidden */
    var A = art && art.getBoundingClientRect().width ? rect(art) : null, start;
    if (A && A.r < trunk - w) {
      var z = A.w / 400, sx = A.x + (293 + .88 * 96) * z, sy = A.y + (314 - art.viewBox.baseVal.y - .88 * 185) * z, dx = trunk - sx, drop = Math.max(40, Math.round(dx * 1.7));
      start = ["M" + pt(sx - 1, sy), line(sx, sy), "C" + pt(sx + dx * .62, sy) + " " + pt(trunk, sy + drop * .42) + " " + pt(trunk, sy + drop)];
    } else { var y0 = snap(rect(hero).y + 8), e = Math.min(36, W + 40 - trunk); start = ["M" + pt(W + 40, y0), line(trunk + e, y0), leftDown(trunk + e, y0, e)]; }
    /* each strand's whole route in pieces, split wherever another strand leaves, so shared runs are the same piece */
    function route(t){
      var s = start.slice(), add = function(g){ if (s[s.length - 1] !== g) s.push(g); };
      T.map(function(u){ return u.leave; }).sort(function(a, b){ return a - b; }).forEach(function(y){ if (y <= t.leave) add(line(trunk, y)); });
      if (!t.own) {
        s.push(downLeft(trunk, t.leave, big));
        inner.map(function(u){ return u.from; }).sort(function(a, b){ return b - a; }).forEach(function(x){ if (x >= t.from) add(line(x, bus)); });
        s.push(leftDown(t.from, bus, r));
        inner.filter(function(u){ return u.x === t.x; }).map(function(u){ return u.bend; }).sort(function(a, b){ return a - b; }).forEach(function(y){ if (y <= t.bend) add(line(t.x, y)); });
      }
      s.push(downLeft(t.x, t.bend, r)); return s;
    }
    T.forEach(function(t){ t.s = route(t); t.L = len(t.s.join(" ")); });
    var main = T.slice().sort(function(a, b){ return b.leave - a.leave || a.x - b.x; })[0];
    /* a strand is drawn only from where it leaves the one that carries straight on, and slides out from under it */
    T.forEach(function(a){ a.n = 0; a.par = null; if (a === main) return;
      T.forEach(function(b){ if (b === a) return; var n = 0; while (n < a.s.length && a.s[n] === b.s[n]) n++;
        if (b.s[n] && b.s[n][0] === "L" && a.s[n][0] === "C" && (n > a.n || (n === a.n && a.par && b.L > a.par.L))) { a.n = n; a.par = b; } }); });
    return {W: W, H: Math.max.apply(null, T.map(function(t){ return t.end; })) + 40, w: w, T: T, main: main, depth: function depth(t){ return t.par ? 1 + depth(t.par) : 0; }};
  }
  function endOf(g){ var e = g.match(/(-?[\d.]+),(-?[\d.]+)$/); return [+e[1], +e[2]]; }

  function build(){
    if (R) R.svg.remove(); R = null; box.style.removeProperty("--rbw"); cards.forEach(function(c){ c.classList.remove("on"); });
    if (off()) return;
    var g = plan(); if (!g) return;
    box.style.setProperty("--rbw", (g.w + 2) + "px"); g = plan() || g;                 /* the cards grow a little with the line's width: measure again */
    var S = [], defs = "", edges = "", bands = "";
    g.T.forEach(function(t){ var c = cards[t.k]; c.style.setProperty("--rbe", Math.max(0, Math.round(t.c.r - t.meet - 2)) + "px"); c.style.setProperty("--rbt", (t.end - (g.w / 2 + 1) - t.c.y).toFixed(2) + "px"); });
    g.T.slice().sort(function(a, b){ return (a === g.main) - (b === g.main) || g.depth(b) - g.depth(a) || a.L - b.L; }).forEach(function(t){
      var a = samples(t.s.join(" ")), skip = t.n ? len(t.s.slice(0, t.n).join(" ")) : 0, Y = [a[0][1]], m = a[0][1], i, n = S.length;
      for (i = 1; i < a.length; i++) { m = Math.max(m, a[i][1]); Y.push(Math.max(m, Y[i - 1] + RISE * (a[i][2] - a[i - 1][2]))); }   /* page height at which each bit is drawn */
      var j = a.length - 1, flat = a[j][1]; while (j > 0 && a[j - 1][1] >= flat - 3) j--;
      S.push({Y: Y, D: a.map(function(q){ return q[2]; }), skip: skip, L: a[a.length - 1][2], join: (a[j][2] - skip) / Math.max(1, a[a.length - 1][2] - skip), card: cards[t.k], p: -9});
      var d = (t.n ? ["M" + pt.apply(null, endOf(t.s[t.n - 1]))].concat(t.s.slice(t.n)) : t.s).join(" ");
      ["e", "a", "b", "c"].forEach(function(l, q){
        var id = "rb" + t.k + l, col = getComputedStyle(cards[t.k]).getPropertyValue("--ac");
        defs += '<linearGradient id="' + id + '" gradientUnits="userSpaceOnUse" x1="' + n2(t.edge) + '" y1="0" x2="' + n2(t.meet + 4) + '" y2="0"><stop offset="0" class="rb-' + l + '"/><stop offset="1" stop-color="' + col + '"/></linearGradient>';
        var o = '<path class="' + l + '" data-s="' + n + '" pathLength="1" d="' + d + '"/>', f = '<path class="' + l + '" data-f="' + n + '" d="M' + pt(t.land + 1.5, t.end) + line(t.meet - 6, t.end) + '" style="stroke:url(#' + id + ')"/>';
        if (q) bands += o + f; else edges += o + f;
      });
    });
    var s = document.createElementNS(NS, "svg"); s.setAttribute("class", "rb"); s.setAttribute("aria-hidden", "true"); s.setAttribute("focusable", "false"); s.setAttribute("viewBox", "0 0 " + g.W + " " + n2(g.H));
    s.style.cssText = "width:" + g.W + "px;height:" + n2(g.H) + "px;--w:" + g.w + "px"; s.innerHTML = "<defs>" + defs + "</defs>" + edges + bands;
    S.forEach(function(q, i){ q.run = s.querySelectorAll('[data-s="' + i + '"]'); q.flat = s.querySelectorAll('[data-f="' + i + '"]'); });
    var lo = Math.min.apply(null, S.map(function(q){ return q.Y[0]; })), hi = Math.max.apply(null, S.map(function(q){ return q.Y[q.Y.length - 1]; }));
    R = {svg: s, S: S, lo: lo, hi: hi}; pos = still() ? hi : first ? lo : Math.max(lo, Math.min(hi, pos));
    if (first && !still()) {
      var ar = art && art.getBoundingClientRect(), seen = ar && ar.width && ar.bottom > 0 && ar.top < H.clientHeight;
      if (seen) { hold = true; setTimeout(function(){ art.classList.add("press"); }, 1350); setTimeout(function(){ hold = false; kick(); }, 1590); }   /* the drawing finishes, the pump is pressed, then the ribbon pours */
      else if (scrollY > 0) pos = Math.max(lo, Math.min(hi, scrollY + H.clientHeight * LINE));
    }
    first = false; document.body.appendChild(s); paint(); kick();
  }
  function at(X, V, x){ var l = 0, h = X.length, m; while (l < h) { m = (l + h) >> 1; if (X[m] > x) h = m; else l = m + 1; } if (!l) return V[0]; if (l >= X.length) return V[X.length - 1]; return V[l - 1] + (V[l] - V[l - 1]) * (x - X[l - 1]) / (X[l] - X[l - 1]); }
  function paint(){
    R.S.forEach(function(q){
      var d = at(q.Y, q.D, pos) - q.skip; if (Math.abs(d - q.p) < .05) return; q.p = d;
      var p = Math.max(0, Math.min(1, d / Math.max(1, q.L - q.skip))); if (p >= q.join && p > .002) p = 1;   /* once it is down at the card's line it joins at once */
      q.run.forEach(function(e){ e.style.strokeDashoffset = (1 - p).toFixed(5); e.style.visibility = p > .002 ? "" : "hidden"; });
      q.flat.forEach(function(e){ e.style.visibility = p === 1 ? "" : "hidden"; }); q.card.classList.toggle("on", p === 1);
    });
  }
  function tick(now){
    raf = 0; if (!R) return; var dt = last ? Math.min(.034, (now - last) / 1000) : 1 / 60, to = R.hi; last = now;
    if (still()) { pos = to; vel = 0; }
    else if (hold) { pos = to = R.lo; vel = 0; }
    else { to = Math.max(R.lo, Math.min(R.hi, scrollY + H.clientHeight * LINE)); vel += (TOP * Math.tanh((to - pos) / (EASE * TOP)) - vel) * (1 - Math.exp(-4 * dt / EASE)); pos += vel * dt; if (Math.abs(to - pos) < .3 && Math.abs(vel) < 5) { pos = to; vel = 0; } }
    paint(); if (vel || pos !== to) kick(); else last = 0;
  }
  function kick(){ if (!raf && R) raf = requestAnimationFrame(tick); }

  /* build again only when something it is measured from has changed */
  var sig = "", timer = 0;
  function now(){ return [H.clientWidth, H.className.replace(/\s*navlock/, ""), mq.matches].concat([box, head, hero, art].concat(cards).map(function(e){ if (!e) return ""; var r = rect(e); return [n2(r.x), n2(r.y), n2(r.w), n2(r.b)].join(); })).join("|"); }
  function check(){ clearTimeout(timer); timer = setTimeout(function(){ var s = now(); if (s !== sig) { build(); sig = now(); } }, 120); }
  build(); sig = now();
  addEventListener("scroll", kick, {passive: true}); addEventListener("load", check); addEventListener("resize", check);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(check);
  if (mq.addEventListener) mq.addEventListener("change", check);
  if (window.ResizeObserver) new ResizeObserver(check).observe($("#main"));
  new MutationObserver(check).observe(H, {attributes: true, attributeFilter: ["class"]});
})();
