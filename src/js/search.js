/* Search: loaded the first time somebody opens it. Everything happens on the device; what is typed is never sent. */
(function(){
  "use strict";
  var G = window.GAMSA, $ = G.$, esc = G.esc, IX = null, LOW = null, VOC = null;
  var STOP = " a an and are am at be but by can cant cannot could do does dont for from get got have how i if im in is it its me much my of on or our should so tell the their them there this to want was we what whats when where which who why will with would you your find need ";
  var ICON = {m:"pill", g:"book", e:"smile", s:"box", x:"info", c:"steth"};
  var SVG = __ICONS__;
  function ic(k){ return '<span class="ic"><svg class="i" viewBox="0 0 24 24" aria-hidden="true">' + SVG[ICON[k]] + "</svg></span>"; }
  var ready = null;
  function get(){ return ready || (ready = fetch(G.FILES.index).then(function(r){ if (!r.ok) throw 0; return r.json(); }).then(function(j){ IX = j;
    LOW = j.p.map(function(p){ return {t:" " + p[1].toLowerCase() + " ", d:p[3].toLowerCase(), a:p[5], s:p[4].map(function(s){ return {h:s[1].toLowerCase(), x:(s[2] + " " + s[3]).toLowerCase()}; })}; }); }).catch(function(e){ ready = null; throw e; })); }
  function norm(q){ return q.toLowerCase().replace(/[\u2018\u2019']/g, "").replace(/[?!.,;:"\u201c\u201d()\/]/g, " ").replace(/\s+/g, " ").trim(); }
  function near(a, b){   /* one or two letters out, for longer words */
    var m = a.length, n = b.length, lim = m > 7 ? 2 : 1; if (Math.abs(m - n) > lim || a[0] !== b[0]) return false;
    var prev = [], i, j; for (j = 0; j <= n; j++) prev[j] = j;
    for (i = 1; i <= m; i++) { var cur = [i], best = i; for (j = 1; j <= n; j++) { cur[j] = Math.min(prev[j] + 1, cur[j-1] + 1, prev[j-1] + (a[i-1] === b[j-1] ? 0 : 1)); if (cur[j] < best) best = cur[j]; } if (best > lim) return false; prev = cur; }
    return prev[n] <= lim; }
  function vocab(){ if (VOC) return VOC; var o = {}; LOW.forEach(function(p){ (p.t + " " + p.a.join(" ") + " " + p.s.map(function(s){ return s.h; }).join(" ")).split(/[^a-z0-9]+/).forEach(function(w){ if (w.length > 4) o[w] = 1; }); }); return (VOC = Object.keys(o)); }
  function stem(w){ return w.length > 4 ? w.replace(/(ies|es|s)$/, function(m){ return m === "ies" ? "" : m === "es" && /(ch|sh|x|ss)es$/.test(w) ? "" : m === "es" ? "e" : ""; }) : w; }
  /* words that may mean somebody needs a person, not a page: the numbers come first, copied from the "Need help now?" window */
  var SOS = /\b(suicid\w*|self ?-?harm\w*|kill(ing)? (my|him|her|them)sel\w*|(hurt|cut)(ing|ting)? myself|want to die|end (my life|it all)|crisis|depress\w*|hopeless|in danger|unsafe at home)\b/, TOX = /\b(overdos\w*|(took|taken|had|used) too (much|many)|double dos\w*|poison\w*|swallowed)\b/;
  function lines(q){
    var n = norm(q), want = SOS.test(n) ? ["000", "131114", "1800184527", "139276"] : TOX.test(n) ? ["000", "131126"] : null; if (!want) return "";
    return '<section class="sos" aria-label="Talk to someone now"><p>' + (want.length > 2 ? "<b>You can talk to someone now.</b>" : "<b>Taken too much, or the wrong medicine?</b>") + '</p><ul class="hl">' + want.map(function(t){ var a = $('#w-help .tel[href="tel:' + t + '"]'); return a ? a.closest("li").outerHTML : ""; }).join("") + "</ul></section>"; }
  G.search = {
    find: function(q){
      var nq = norm(q); if (nq.length < 2 && !IX.a[nq]) return {rows:[], words:[]};
      if (IX.a[nq]) nq = IX.a[nq];
      var raw = nq.split(" "), all = raw.map(function(w){ return IX.w[w] || w; }), qq = " " + nq + " " + all.join(" ") + " ";
      var words = all.filter(function(w){ return STOP.indexOf(" " + w + " ") < 0 && w.length > 1; }); if (!words.length) words = all;
      words = words.map(stem);
      /* a word no page has: use the closest one a heading has */
      words = words.map(function(w){ if (w.length < 5 || LOW.some(function(p){ return p.t.indexOf(w) > -1 || p.s.some(function(s){ return s.x.indexOf(w) > -1 || s.h.indexOf(w) > -1; }); })) return w; var c = vocab().filter(function(v){ return near(w, v); })[0]; return c || w; });
      function run(every){
        var out = [];
        LOW.forEach(function(p, i){
          var P = IX.p[i], score = 0, hit = {}, secs = [];
          words.forEach(function(w){ if (p.t.indexOf(" " + w) > -1) { score += 40; hit[w] = 1; } else if (p.t.indexOf(w) > -1) { score += 12; hit[w] = 1; } if (p.d.indexOf(w) > -1) { score += 6; hit[w] = 1; } });
          p.a.forEach(function(a){ if (qq.indexOf(" " + a + " ") > -1) { score += 60 + a.length * 2 + (a.indexOf(" ") > 0 ? 40 : 0); words.forEach(function(w){ hit[w] = 1; }); } else if (raw.length === 1 && nq.length > 2 && a.indexOf(nq) === 0) { score += 30; hit[words[0]] = 1; } });
          p.s.forEach(function(s, j){ var v = 0, n = 0; words.forEach(function(w){ var h = s.h.indexOf(w) > -1, x = s.x.indexOf(w) > -1; if (h || x) { n++; hit[w] = 1; } v += (h ? 9 : 0) + (x ? 1.5 : 0); }); if (n) secs.push({j:j, v:v + n * n}); });
          secs.sort(function(a, b){ return b.v - a.v; });
          var n = Object.keys(hit).length; if (!n || (every && n < words.length)) return;
          if (secs.length) score += Math.min(secs[0].v, 26) + Math.min(secs.length, 8) * .8;
          score += n * 8; if (P[0] === "e") score *= .72; if (P[0] === "x") score *= .8; if (P[0] === "c") score *= .85; if (P[2].split("/").length === 2 && P[0] === "g") score += 3; if (/\bwith\b| and /.test(p.t) && P[0] === "m") score *= .75;
          out.push({p:P, score:score, s:secs.slice(0, 3).filter(function(x){ return x.v > 9; }).map(function(x){ return P[4][x.j]; }), top:secs[0] && P[4][secs[0].j]});
        });
        return out.sort(function(a, b){ return b.score - a.score; });
      }
      var r = run(true); if (!r.length && words.length > 1) r = run(false);
      return {rows:r, words:words};
    },
    rx: function(ws){ return new RegExp("(" + ws.map(function(w){ return w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")", "ig"); },
    /* the window: results as you type, arrow keys to move, Enter to open */
    start: function(){
      var inp = $("#sq"), box = $("#sr"), n = $("#sq-n");
      if (inp.dataset.on) { inp.select(); return; } inp.dataset.on = 1;
      var sel = -1;
      function draw(){
        var q = inp.value.trim(); sel = -1;
        if (!q) { box.innerHTML = '<p class="hint">Try a medicine, a brand, or a question like \u201chow much does it cost\u201d.</p>'; n.textContent = ""; return; }
        get().then(function(){ if (inp.value.trim() !== q) return;
          var r = G.search.find(q), rx = r.words.length && G.search.rx(r.words), rows = r.rows.slice(0, 8);
          box.innerHTML = lines(q) + (rows.length ? '<ul class="sr-l">' + rows.map(function(x){ var p = x.p, s = x.s[0];   /* straight to the part of the page that matches, unless the page's own name does */
            return '<li><a href="' + p[2] + (s && s[0] && !r.words.some(function(w){ return p[1].toLowerCase().indexOf(w) > -1; }) ? "#" + s[0] : "") + '">' + ic(p[0]) + "<b>" + esc(p[1]).replace(rx, "<mark>$1</mark>") + '</b><span class="d">' + esc(IX.k[p[0]]) + (x.s[0] ? " \u00b7 " + esc(x.s[0][1]) : " \u00b7 " + esc(p[3].length > 90 ? p[3].slice(0, 90).replace(/\s\S*$/, "") + "\u2026" : p[3])) + "</span></a></li>"; }).join("") + "</ul>"
            : '<p class="hint">Nothing found for \u201c' + esc(q) + '\u201d. Try the generic name, like estradiol or testosterone, or a word like cost, patch or shortage.</p>');
          n.textContent = r.rows.length ? r.rows.length + (r.rows.length === 1 ? " page" : " pages") + " found" : "Nothing found";
        }, function(){ box.innerHTML = '<p class="hint">The search could not load. Check your connection, or try the <a href="/medicines">Medicines A\u2013Z</a>.</p>'; });
      }
      var t = 0; inp.addEventListener("input", function(){ clearTimeout(t); t = setTimeout(draw, 60); });
      inp.addEventListener("keydown", function(e){
        var li = [].slice.call(box.querySelectorAll("li"));
        if (e.key === "ArrowDown" || e.key === "ArrowUp") { if (!li.length) return; e.preventDefault(); if (sel > -1) li[sel].removeAttribute("aria-selected"); sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + li.length) % li.length; li[sel].setAttribute("aria-selected", "true"); li[sel].scrollIntoView({block:"nearest"}); G.say(li[sel].textContent); }
        else if (e.key === "Enter") { e.preventDefault(); if (sel > -1) li[sel].querySelector("a").click(); else if (inp.value.trim()) go("/search#q=" + encodeURIComponent(inp.value.trim())); }
      });
      draw(); get().catch(function(){});
    }
  };
  function go(u){ if (location.pathname === "/search") { var d = $("#w-search"); if (d.open) d.close(); location.hash = u.split("#")[1]; page(); } else if (G.discreet()) location.replace(u); else location.href = u; }
  /* the /search page. The words stay in the part of the address after #, which browsers never send to a website. */
  function page(){
    var inp = $("#srq"), out = $("#srout"), n = $("#srn"); if (!inp) return;
    var m = /(?:^|[#&?])q=([^&]*)/.exec(location.hash) || /[?&]q=([^&]*)/.exec(location.search), q = ""; try { q = m ? decodeURIComponent(m[1].replace(/\+/g, " ")) : ""; } catch(_){}
    if (location.search) history.replaceState(null, "", "/search" + (q ? "#q=" + encodeURIComponent(q) : ""));
    if (document.activeElement !== inp) inp.value = q;
    var K = "";
    function draw(){
      var q = inp.value.trim(); if (!q) { out.innerHTML = ""; n.textContent = ""; return; }
      get().then(function(){
        var r = G.search.find(q), rx = r.words.length && G.search.rx(r.words), have = {}; r.rows.forEach(function(x){ have[x.p[0]] = (have[x.p[0]] || 0) + 1; });
        var rows = r.rows.filter(function(x){ return !K || x.p[0] === K; }), mk = function(t){ return esc(t).replace(rx, "<mark>$1</mark>"); };
        n.textContent = r.rows.length + " pages found";
        out.innerHTML = lines(q) + (r.rows.length ? '<ul class="chips"><li><button type="button" class="chip" data-k="" aria-pressed="' + !K + '">All (' + r.rows.length + ")</button></li>" + Object.keys(IX.k).filter(function(k){ return have[k]; }).map(function(k){ return '<li><button type="button" class="chip" data-k="' + k + '" aria-pressed="' + (K === k) + '">' + esc(IX.k[k]) + " (" + have[k] + ")</button></li>"; }).join("") + "</ul>"
          + '<ol class="srp">' + rows.slice(0, 40).map(function(x){ var p = x.p; return '<li><p class="k">' + esc(IX.k[p[0]]) + '</p><h2><a href="' + p[2] + '">' + mk(p[1]) + "</a></h2><p>" + mk(x.top && x.top[2] ? x.top[2] + (x.top[2].length > 150 ? "\u2026" : "") : p[3]) + "</p>" + (x.s.length ? "<ul>" + x.s.filter(function(s){ return s[0]; }).map(function(s){ return '<li><a href="' + p[2] + "#" + s[0] + '">' + mk(s[1]) + "</a></li>"; }).join("") + "</ul>" : "") + "</li>"; }).join("") + "</ol>"
          : "<p>Nothing found for \u201c" + esc(q) + "\u201d. Try the generic name, like estradiol or testosterone, or a word like cost, patch or shortage. You can also <a href=\"/feedback\">tell us what is missing</a>.</p>");
      }, function(){ out.innerHTML = '<p>The search could not load. Check your connection and try again, or use the <a href="/medicines">Medicines A\u2013Z</a>.</p>'; });
    }
    if (!inp.dataset.on) { inp.dataset.on = 1; var t = 0;
      inp.addEventListener("input", function(){ clearTimeout(t); K = ""; t = setTimeout(function(){ history.replaceState(null, "", "/search" + (inp.value.trim() ? "#q=" + encodeURIComponent(inp.value.trim()) : "")); draw(); }, 90); });
      out.addEventListener("click", function(e){ var b = e.target.closest("[data-k]"); if (b) { K = b.dataset.k; draw(); } });
      addEventListener("hashchange", page); }
    draw();
  }
  page();
})();
