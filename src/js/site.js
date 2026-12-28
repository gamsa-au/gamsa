/* The small script every page loads (after the page is drawn). Bigger parts (search, read aloud, forms, tools) are
   separate files, fetched only when somebody uses them. Every page works without any of this: menus and folds open,
   links go to real pages. Names of saved settings start with "gamsa." and never leave the device. */
(function(){
  "use strict";
  var W = window, Dc = document, H = Dc.documentElement, $ = function(s, r){ return (r || Dc).querySelector(s); }, $$ = function(s, r){ return [].slice.call((r || Dc).querySelectorAll(s)); };
  var LS = { get: function(k){ try { return localStorage.getItem("gamsa." + k); } catch(e){ return null; } }, set: function(k, v){ try { localStorage.setItem("gamsa." + k, v); } catch(e){} }, del: function(k){ try { localStorage.removeItem("gamsa." + k); } catch(e){} } };
  var FILES = "__FILES__";   /* filled in by the build: the addresses of the lazily loaded scripts and the search list */
  var G = W.GAMSA = { LS: LS, $: $, $$: $$, FILES: FILES, icons: {} };
  G.esc = function(s){ return String(s == null ? "" : s).replace(/[&<>"']/g, function(m){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]; }); };
  G.json = function(id){ var e = Dc.getElementById(id); try { return JSON.parse(e.textContent); } catch(_){ return null; } };
  var loaded = {};
  G.load = function(name){ return loaded[name] || (loaded[name] = new Promise(function(ok, no){ var s = Dc.createElement("script"); s.src = FILES[name]; s.onload = ok; s.onerror = function(){ delete loaded[name]; no(new Error(name)); }; Dc.head.appendChild(s); })); };
  G.say = function(t){ var l = $("#live"); if (!l) { l = Dc.createElement("p"); l.id = "live"; l.className = "sr"; l.setAttribute("aria-live", "polite"); Dc.body.appendChild(l); } l.textContent = ""; setTimeout(function(){ l.textContent = t; }, 40); };

  /* ---------- windows (search, display options, help) ---------- */
  var opener = null;
  G.open = function(id){ var d = $("#w-" + id); if (!d || d.open || !d.showModal) return false; closeMenu(); hidePop(); opener = Dc.activeElement; d.showModal(); H.classList.add("navlock"); return true; };
  function wire(d){
    d.addEventListener("close", function(){ H.classList.remove("navlock"); var o = opener && opener.getClientRects().length ? opener : mb; if (o && o.focus) o.focus({preventScroll:true}); opener = null; });
    d.addEventListener("click", function(e){ if (e.target === d) { var r = d.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) d.close(); } });
    d.addEventListener("cancel", function(){ escUsed = Date.now(); });
    d.addEventListener("keydown", function(e){ if (e.key === "Escape" && e.target.type === "search") { e.preventDefault(); d.close(); } });   /* one press closes the search, where browsers would only clear the box */
  }
  $$("dialog").forEach(wire);
  Dc.addEventListener("click", function(e){
    var t = e.target.closest("[data-open],[data-close]"); if (!t) return;
    if (t.hasAttribute("data-close")) { e.preventDefault(); t.closest("dialog").close(); return; }
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;
    var id = t.getAttribute("data-open");
    if (id === "search") { if (openSearch()) e.preventDefault(); } else if (G.open(id)) e.preventDefault();
  });
  function openSearch(){ if (!G.open("search")) return false; $("#sq").focus(); G.load("search.js").then(function(){ G.search.start(); }, function(){ $("#sr").innerHTML = '<p class="hint">The search could not load. Try the <a href="/medicines">Medicines A\u2013Z</a>.</p>'; }); return true; }
  Dc.addEventListener("keydown", function(e){
    if (e.defaultPrevented || e.metaKey || e.altKey) return;
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
    if ((e.key === "/" && !typing && !e.ctrlKey) || (e.key === "k" && e.ctrlKey)) { if (openSearch()) e.preventDefault(); }
  });

  /* ---------- menus ---------- */
  var nav = $("#nav"), mb = $("#menu"), tops = $$(".top[aria-expanded]", nav), narrow = function(){ return getComputedStyle(mb).display !== "none"; };
  function shut(b){ b.setAttribute("aria-expanded", "false"); }
  function closeMenu(){ tops.forEach(shut); if (nav.classList.contains("open")) { nav.classList.remove("open"); mb.setAttribute("aria-expanded", "false"); H.classList.remove("navlock"); $(".t", mb).textContent = "Menu"; } }
  function drop(b){ tops.forEach(shut); if (b) { b.setAttribute("aria-expanded", "true"); hidePop(); } }
  /* a menu opens on a click, and with a mouse also when the pointer rests on its name. Moving on to its panel at a slant crosses the other names,
     so another menu takes over only after the pointer has rested there for a moment, and leaving gives a third of a second to come back. A menu opened with a click stays open until it is closed */
  var over = null, rest = 0, away = 0;
  tops.forEach(function(b){
    b.addEventListener("click", function(){ clearTimeout(rest); var on = b.getAttribute("aria-expanded") === "true" && over !== b; over = null; drop(on ? null : b); });
    var li = b.parentNode, mouse = function(e){ return e.pointerType === "mouse" && !narrow(); };
    li.addEventListener("pointerenter", function(e){ if (!mouse(e)) return; clearTimeout(away); clearTimeout(rest); if (b.getAttribute("aria-expanded") === "true") return;
      rest = setTimeout(function(){ over = b; drop(b); }, tops.some(function(x){ return x.getAttribute("aria-expanded") === "true"; }) ? 220 : 120); });
    li.addEventListener("pointerleave", function(e){ if (!mouse(e)) return; clearTimeout(rest); if (over === b) away = setTimeout(function(){ over = null; if (!li.contains(Dc.activeElement)) shut(b); }, 350); });
  });
  mb.addEventListener("click", function(e){ e.preventDefault(); var on = !nav.classList.contains("open"); if (!on) { closeMenu(); return; }
    H.style.setProperty("--navtop", Math.round($("#hdr").getBoundingClientRect().bottom) + "px"); nav.classList.add("open"); mb.setAttribute("aria-expanded", "true"); $(".t", mb).textContent = "Close"; H.classList.add("navlock"); });
  mb.addEventListener("keydown", function(e){ if (e.key === " ") { e.preventDefault(); mb.click(); } });
  Dc.addEventListener("click", function(e){ if (!e.target.closest("#nav,#menu")) closeMenu(); });
  nav.addEventListener("focusout", function(e){ if (!narrow() && e.relatedTarget && !nav.contains(e.relatedTarget)) closeMenu(); });
  function fit(){ if (W.gamsaFit) gamsaFit(); if (!narrow() && nav.classList.contains("open")) closeMenu(); }
  addEventListener("resize", fit);
  // a table is a stop for the Tab key only while it scrolls sideways
  if (W.ResizeObserver) { var ro = new ResizeObserver(function(es){ es.forEach(function(e){ var t = e.target, on = t.scrollWidth > t.clientWidth + 1; t.dataset.n = t.dataset.n || t.getAttribute("aria-label");
      if (on) { t.tabIndex = 0; t.setAttribute("role", "region"); t.setAttribute("aria-label", t.dataset.n); } else ["tabindex", "role", "aria-label"].forEach(function(a){ t.removeAttribute(a); }); }); }); $$(".tblw").forEach(function(t){ ro.observe(t); }); }

  /* ---------- Quick exit: leaves nothing this site can remove, and replaces this page so Back does not return to it ---------- */
  function forget(){
    try { var w = navigator.serviceWorker && navigator.serviceWorker.controller; if (w) w.postMessage("forget"); } catch(_){}
    try { if (navigator.serviceWorker) navigator.serviceWorker.getRegistrations().then(function(rs){ rs.forEach(function(r){ r.unregister(); }); }); } catch(_){}
    try { if (W.caches) caches.keys().then(function(ks){ ks.forEach(function(k){ if (/^gamsa-/.test(k)) caches.delete(k); }); }); } catch(_){}
  }
  function leave(){
    try { Object.keys(localStorage).forEach(function(k){ if (/^gamsa\./.test(k)) localStorage.removeItem(k); }); } catch(_){}
    try { sessionStorage.clear(); } catch(_){}
    forget(); try { history.replaceState(null, "", "/"); } catch(_){}
    Dc.title = "Weather"; Dc.body.style.visibility = "hidden";
    location.replace("https://www.bom.gov.au/");
  }
  G.leave = leave;
  $("#exit").addEventListener("click", function(e){ e.preventDefault(); leave(); });
  /* Esc closes what is open first; Esc twice within a second, with nothing open, is Quick exit */
  var lastEsc = 0, escUsed = 0;
  addEventListener("keydown", function(e){
    if (e.key !== "Escape") return;
    var used = e.defaultPrevented || $("dialog[open]") || Date.now() - escUsed < 60;
    if (!used && hidePop(true)) used = true;
    if (!used) { var o = tops.filter(function(b){ return b.getAttribute("aria-expanded") === "true"; })[0]; if (nav.classList.contains("open")) { closeMenu(); mb.focus(); used = true; } else if (o) { shut(o); o.focus(); used = true; } }
    if (used) { lastEsc = 0; return; }
    var n = Date.now(); if (n - lastEsc < 1000) leave(); lastEsc = n;
  });

  /* ---------- discreet browsing: links inside the site replace this page instead of adding to the tab's history ---------- */
  var DM = false; try { DM = sessionStorage.getItem("gamsa.dm") === "1"; } catch(_){} G.discreet = function(){ return DM; };
  Dc.addEventListener("click", function(e){
    if (!DM || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey) return;
    var a = e.target.closest("a[href]"); if (!a || a.target === "_blank" || a.hasAttribute("download") || a.origin !== location.origin) return;
    e.preventDefault(); if (a.pathname === location.pathname && a.hash) { history.replaceState(null, "", a.hash); toHash(true); } else location.replace(a.href);
  });

  /* ---------- saved copies of pages, for when gamsa.au can't be reached (static/sw.js) ---------- */
  if (location.protocol === "https:" && "serviceWorker" in navigator) {
    if (FILES.saved && !DM) navigator.serviceWorker.register("/sw.js").catch(function(){}); else forget();
  }

  /* ---------- display options ---------- */
  var mq = matchMedia("(prefers-color-scheme: dark)"), CLS = {dyslexic:"dys", easyread:"easy"};
  function theme(){ var t = LS.get("theme"); H.classList.toggle("dark", t === "dark" || (t !== "light" && mq.matches)); }
  if (mq.addEventListener) mq.addEventListener("change", theme);
  function segs(){ $$("[data-seg]").forEach(function(g){ var k = g.dataset.seg, v = LS.get(k) || (k === "theme" ? "auto" : k === "ts" ? "1" : "0"); $$("button", g).forEach(function(b){ b.setAttribute("aria-pressed", b.dataset.v === v ? "true" : "false"); }); }); }
  function sws(){ $$("[data-sw]").forEach(function(b){ var k = b.dataset.sw; b.setAttribute("aria-pressed", (k === "dm" ? DM : LS.get(k) === "1") ? "true" : "false"); }); }
  segs(); sws();
  var wd = $("#w-display");
  wd.addEventListener("click", function(e){
    var b = e.target.closest("button"); if (!b) return;
    var g = b.closest("[data-seg]");
    if (g) { var k = g.dataset.seg, v = b.dataset.v;
      if (k === "theme") { if (v === "auto") LS.del("theme"); else LS.set("theme", v); theme(); }
      else { if (v === "0" || (k === "ts" && v === "1")) LS.del(k); else LS.set(k, v);
        if (k === "ts") { ["125","150","175"].forEach(function(x){ H.classList.toggle("ts" + x, String(v * 100) === x); }); } else ["1","2"].forEach(function(x){ H.classList.toggle(k + x, v === x); }); fit(); }
      segs(); return; }
    if (b.dataset.sw) { var s = b.dataset.sw;
      if (s === "dm") { DM = !DM; try { if (DM) sessionStorage.setItem("gamsa.dm", "1"); else sessionStorage.removeItem("gamsa.dm"); } catch(_){} if (DM) forget(); }
      else { var on = LS.get(s) !== "1"; if (on) LS.set(s, "1"); else LS.del(s); H.classList.toggle(CLS[s] || s, on); fit(); }
      sws(); return; }
    if (b.hasAttribute("data-reset")) { ["theme","hc","ul","rm","ts","dyslexic","easyread","lh","sp","cur","cb"].forEach(LS.del); H.className = "js" + (H.classList.contains("own") ? " own" : "") + " navlock"; theme(); segs(); sws(); G.say("Accessibility options are back to the defaults."); }
  });

  /* ---------- the meaning of a word, and what a reference number stands for, on tap ---------- */
  var pop = null, popFor = null;
  function hidePop(back){ if (!popFor) return false; pop.hidden = true; popFor.removeAttribute("aria-expanded"); if (back) popFor.focus({preventScroll:true}); popFor = null; return true; }
  function showPop(t, html){
    if (popFor === t) { hidePop(); return; } hidePop();
    if (!pop) { pop = Dc.createElement("div"); pop.className = "pop"; pop.setAttribute("role", "note"); }
    Dc.body.appendChild(pop);
    pop.innerHTML = html; pop.hidden = false; popFor = t; t.setAttribute("aria-expanded", "true");
    var r = t.getBoundingClientRect(), w = pop.offsetWidth, x = Math.max(16, Math.min(r.left + scrollX, scrollX + H.clientWidth - w - 16)), below = r.bottom + pop.offsetHeight + 16 < innerHeight;
    pop.style.left = x + "px"; pop.style.top = (below ? r.bottom + 8 : r.top - pop.offsetHeight - 8) + scrollY + "px"; G.say(pop.textContent);
  }
  Dc.addEventListener("click", function(e){
    var t = e.target.closest(".term"); if (t) { showPop(t, "<b>" + G.esc(t.textContent) + "</b>" + G.esc(t.dataset.w)); return; }
    var c = e.target.closest("sup.cite a");
    if (c && !e.metaKey && !e.ctrlKey) { var li = Dc.getElementById(c.hash.slice(1)); if (li) { e.preventDefault(); showPop(c, "<b>Reference " + G.esc(c.textContent) + (c.dataset.p ? ", " + G.esc(c.dataset.p.replace(/\bpp?(?=\d)/g, function(m){ return m === "p" ? "page " : "pages "; })) : "") + "</b>" + li.innerHTML.replace(/ ?<span class="meta">Pages cited here[^<]*<\/span>/, "")); return; } }
    if (popFor && !e.target.closest(".pop")) hidePop();
  });
  addEventListener("resize", function(){ hidePop(); });
  /* keyboard: Tab goes from the word or number into the links in its box, and back again */
  Dc.addEventListener("keydown", function(e){
    if (e.key !== "Tab" || !popFor) return; var L = $$("a", pop);
    if (Dc.activeElement === popFor && !e.shiftKey && L.length) { e.preventDefault(); L[0].focus(); }
    else if (pop.contains(Dc.activeElement)) { var i = L.indexOf(Dc.activeElement); if (e.shiftKey ? i === 0 : i === L.length - 1) { if (e.shiftKey) e.preventDefault(); hidePop(true); } }
    else hidePop();
  });

  /* ---------- folds: open the one a link points into; open all to print ---------- */
  function toHash(move){ var id = location.hash.slice(1); try { id = decodeURIComponent(id); } catch(_){} if (!id) return; var el = Dc.getElementById(id); if (!el) { var to = id.match(/^\/[a-z0-9][a-z0-9\/-]*$/) ? id.replace(/^\/med(icine)?\//, "/medicines/") : (G.json("fwd") || {})[id]; if (to) location.replace(to); return; }   /* addresses from older versions of the site */
    var d = el.closest("details"), did = false; while (d) { if (!d.open) { d.open = true; did = true; } d = d.parentElement && d.parentElement.closest("details"); }
    if (el.tagName === "DETAILS" && !el.open) { el.open = true; did = true; } if (did || move) el.scrollIntoView(); }
  addEventListener("hashchange", function(){ toHash(); }); toHash();
  var shutAfter = []; addEventListener("beforeprint", function(){ shutAfter = $$("main details:not([open])"); shutAfter.forEach(function(d){ d.open = true; }); }); addEventListener("afterprint", function(){ shutAfter.forEach(function(d){ d.open = false; }); });

  /* ---------- contents column: marks the section on screen ---------- */
  var links = $$(".toc a[href^='#']"), here = function(){}, mark;   /* here(a): told which section is on screen */
  if (links.length) {
    var by = {}, due = false; links.forEach(function(a){ by[a.hash.slice(1)] = a; });
    var secs = links.map(function(a){ return Dc.getElementById(a.hash.slice(1)); }).filter(Boolean);
    mark = function(){ var on = secs.filter(function(s){ return s.getBoundingClientRect().top < innerHeight * .35; }).pop() || secs[0]; links.forEach(function(a){ a.classList.toggle("on", on && a === by[on.id]); if (a === by[on.id]) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); }); if (on) here(by[on.id]); };
    addEventListener("scroll", function(){ if (!due) { due = true; requestAnimationFrame(function(){ due = false; mark(); }); } }, {passive: true}); mark();
  }
  $$(".toc-m a").forEach(function(a){ a.addEventListener("click", function(){ a.closest("details").open = false; }); });
  /* phones and tablets have no contents column: once the list under the heading has gone by, a button names the section on screen and opens the list again */
  var tm = $(".toc-m"), wb = null, foot = $(".foot"), up = $("#up"), tick = 0;
  if (tm && links.length > 3 && W.HTMLDialogElement && HTMLDialogElement.prototype.showModal) {
    var sh = Dc.createElement("dialog"), a0 = $(".ph");
    wb = Dc.createElement("button"); wb.type = "button"; wb.className = "where"; wb.setAttribute("aria-haspopup", "dialog");
    wb.innerHTML = '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg><span><small>On this page<span class="sr">: </span></small><b></b></span>';
    sh.className = "win sheet"; sh.id = "w-toc"; sh.setAttribute("aria-labelledby", "t-toc");
    sh.innerHTML = '<div class="win-h"><h2 id="t-toc">On this page</h2></div><div class="win-b"></div>';
    $(".win-h", sh).appendChild($("#w-help [data-close]").cloneNode(true)); $(".win-b", sh).appendChild($("ol", tm).cloneNode(true));
    if (a0) a0.className.split(" ").forEach(function(c){ if (/^a-/.test(c)) { sh.classList.add(c); wb.classList.add(c); } });
    Dc.body.appendChild(sh); up.before(wb); wire(sh);
    here = function(a){ $("b", wb).textContent = a.textContent; $$("a", sh).forEach(function(x){ if (x.hash === a.hash) x.setAttribute("aria-current", "true"); else x.removeAttribute("aria-current"); }); };
    mark();
    wb.addEventListener("click", function(){ if (G.open("toc")) { var c = $("[aria-current]", sh); if (c) c.scrollIntoView({block: "center"}); } });
    sh.addEventListener("click", function(e){ var a = e.target.closest("a"); if (!a) return; var s = Dc.getElementById(a.hash.slice(1)); H.classList.remove("navlock"); if (s && s.tabIndex === -1) opener = s; sh.close(); });
  }
  function floats(){
    tick = 0; up.classList.toggle("on", scrollY > innerHeight * 1.5); if (!wb) return;
    var on = tm.getClientRects().length > 0 && tm.getBoundingClientRect().bottom < 0 && foot.getBoundingClientRect().top > innerHeight;
    wb.classList.toggle("on", on); H.classList.toggle("has-where", on);
  }
  addEventListener("scroll", function(){ if (!tick) tick = requestAnimationFrame(floats); }, {passive:true}); floats();

  /* ---------- "supply may be out of date": the daily check has stopped for more than 2 days ---------- */
  var an = $("#autoNotice");
  if (an) { var m = /^(\d{1,2}) ([A-Za-z]{3})[a-z]* (\d{4})$/.exec(an.dataset.checked || ""), mon = m ? "janfebmaraprmayjunjulaugsepoctnovdec".indexOf(m[2].toLowerCase()) / 3 : -1;
    if (m && mon >= 0 && mon % 1 === 0) { var now = new Date(); if (Math.round((new Date(now.getFullYear(), now.getMonth(), now.getDate()) - new Date(+m[3], mon, +m[1])) / 864e5) > 2) {
      $("p", an).innerHTML = "<strong>Notice:</strong> Supply information may be out of date" + (an.dataset.why === "tga" ? " because the TGA\u2019s medicine shortage database isn\u2019t responding" : "") + ". Last updated " + G.esc(an.dataset.checked) + ". Check with your pharmacist."; an.hidden = false; } } }

  /* ---------- buttons on pages ---------- */
  Dc.addEventListener("click", function(e){
    var b = e.target.closest("[data-print]"); if (b) { print(); return; }
    b = e.target.closest("[data-listen]"); if (b) { var dl = b.closest("dialog"); if (dl) dl.close(); G.load("listen.js").then(function(){ G.listen.toggle(); }, function(){ G.say("Reading aloud could not start."); }); return; }
    b = e.target.closest("[data-zoom]"); if (b) { G.load("zoom.js").then(function(){ G.zoom(b.closest("figure")); }); return; }
    b = e.target.closest("[data-save]"); if (b) save(b);
  });
  if (!("speechSynthesis" in W)) $$("[data-listen]").forEach(function(b){ (b.closest(".opt") || b).hidden = true; });

  /* ---------- "My medicines": pages the reader keeps to hand, on this device only ---------- */
  function mine(){ try { var v = JSON.parse(LS.get("mine") || "[]"); return Array.isArray(v) ? v.filter(function(x){ return x && /^[a-z0-9-]+$/.test(x.i); }) : []; } catch(_){ return []; } }
  G.mine = mine;
  function savers(){ var L = mine().map(function(x){ return x.i; }); $$("[data-save]").forEach(function(b){ var on = L.indexOf(b.dataset.save) > -1; b.setAttribute("aria-pressed", on ? "true" : "false"); $("span", b).textContent = on ? "Saved" : "Save"; }); }
  function save(b){ if (DM) { G.say("Saving is off while discreet browsing is on."); $("span", b).textContent = "Off (discreet)"; return; } var L = mine(), i = b.dataset.save, had = L.some(function(x){ return x.i === i; }); L = L.filter(function(x){ return x.i !== i; }); if (!had) L.push({i:i, n:b.dataset.name}); if (L.length) LS.set("mine", JSON.stringify(L)); else LS.del("mine"); savers(); G.say(had ? "Removed from your saved medicines." : "Saved on this device. You will find it on the home page."); }
  savers();
  function mineBox(){ var box = $("#mine"); if (!box) return; var L = mine(), now = {}; try { now = JSON.parse(box.dataset.now); } catch(_){}
    box.hidden = !L.length; $("ul", box).innerHTML = L.map(function(x){ var s = now[x.i]; return s ? '<li><a href="/medicines/' + x.i + '#supply"><span>' + G.esc(x.n) + '</span><span class="st st-' + s[0] + '">' + G.esc(s[1]) + '</span></a></li>' : ""; }).join(""); }
  mineBox();
  Dc.addEventListener("click", function(e){ if (!e.target.closest("[data-unsave]")) return; LS.del("mine"); mineBox(); var h = $("#tasks a"); if (h) h.focus(); G.say("Your saved medicines are cleared."); });

  /* ---------- fetch a page a moment early when the pointer rests on its link ---------- */
  if (!(navigator.connection && navigator.connection.saveData) && !DM && Dc.createElement("link").relList.supports("prefetch")) {
    var got = {}, timer = 0;
    Dc.addEventListener("pointerover", function(e){ var a = e.pointerType === "mouse" && e.target.closest("a[href]"); clearTimeout(timer); if (!a || a.origin !== location.origin || a.pathname === location.pathname || got[a.pathname] || /\.\w+$|^\/(admin|api)/.test(a.pathname) || a.target === "_blank") return;
      timer = setTimeout(function(){ got[a.pathname] = 1; var l = Dc.createElement("link"); l.rel = "prefetch"; l.href = a.pathname; Dc.head.appendChild(l); }, 80); }, {passive:true});
  }

  /* ---------- a real press on a file link is marked for a moment, so the download counter can tell a person from a robot (functions/_lib/download.js) ---------- */
  ["click", "auxclick"].forEach(function(t){ Dc.addEventListener(t, function(e){
    var a = e.isTrusted && e.target.closest && e.target.closest("a[href]"), h = a && a.getAttribute("href");
    if (!a || a.origin !== location.origin || !/\.(pdf|zip)$/i.test(a.pathname) || /[?&](own|press)=/.test(a.search)) return;
    a.search += (a.search ? "&" : "?") + "press=1"; setTimeout(function(){ a.setAttribute("href", h); }, 0); }, true); });
  Dc.dispatchEvent(new Event("gamsa:ready"));
})();
