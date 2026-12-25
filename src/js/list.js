/* Lists you can narrow: Medicines A-Z, Supply today, and "Make your own feed" on the alerts page. */
(function(){
  "use strict";
  var G = window.GAMSA, $ = G.$, $$ = G.$$, q = $("#mq");
  if (q) {
    var items = $$("[data-s]"), K = "all", chips = $("#mchips"), none = $("#mnone");
    var draw = function(){
      var ws = q.value.toLowerCase().replace(/oestradiol/g, "estradiol").trim().split(/\s+/).filter(Boolean), n = 0;
      items.forEach(function(li){ var on = (K === "all" || li.dataset.c === K) && ws.every(function(w){ return li.dataset.s.indexOf(w) > -1; }); li.hidden = !on; if (on) n++; });
      $$("[data-g]").forEach(function(g){ g.hidden = !$("[data-s]:not([hidden])", g); $$("ul.az", g).forEach(function(u){ var e = !$("li:not([hidden])", u); u.hidden = e; var h = u.previousElementSibling; while (h && !/^(H2|UL)$/.test(h.tagName)) { h.hidden = e; h = h.previousElementSibling; } }); });
      if (none) none.hidden = $("#aff") ? !!$("#aff li:not([hidden])") : n > 0;
      $("#mc").textContent = ws.length || K !== "all" ? n + (n === 1 ? " match" : " matches") : "";
      if (chips) $$("button", chips).forEach(function(b){ b.setAttribute("aria-pressed", b.dataset.f === K ? "true" : "false"); });
    };
    q.addEventListener("input", draw);
    if (chips) chips.addEventListener("click", function(e){ var b = e.target.closest("button"); if (b) { K = b.dataset.f; draw(); } });
    if (q.value) draw();
  }
  $$("[data-finder]").forEach(function(f){   // a table you can narrow by typing and by the medicines you take
    var box = f.nextElementSibling, rows = $$("tbody tr", box), inp = $("input", f), on = {}, chips = $(".chips", f), all = $("[data-all]", f), open = false;
    var show = function(){
      var ws = inp.value.toLowerCase().replace(/oestradiol/g, "estradiol").replace(/'/g, "\u2019").trim().split(/\s+/).filter(Boolean), ks = Object.keys(on).filter(function(k){ return on[k]; }), n = 0, few = !open && !ks.length && !ws.length;   // nothing chosen yet: the first few rows and a button
      rows.forEach(function(tr){ var ok = !(few && n > 5) && (!ks.length || ks.some(function(k){ return (" " + tr.dataset.k + " ").indexOf(" " + k + " ") > -1; })) && ws.every(function(w){ return tr.dataset.s.indexOf(w) > -1; }); tr.hidden = !ok; if (ok) n++; });
      box.hidden = !n; $("[data-none]", f).hidden = n > 0;
      $("[data-count]", f).textContent = n ? (n === rows.length ? "Showing all " + n + "." : few ? "Showing the first " + n + " of " + rows.length + "." : "Showing " + n + " of " + rows.length + ".") : "";
      all.hidden = !few;
    };
    all.addEventListener("click", function(){ open = true; show(); inp.focus({preventScroll:true}); });
    f.hidden = false; inp.addEventListener("input", show);
    chips.addEventListener("click", function(e){ var b = e.target.closest("button"); if (!b) return; on[b.dataset.f] = !on[b.dataset.f]; b.setAttribute("aria-pressed", on[b.dataset.f] ? "true" : "false"); show(); });
    var h = /^#take-(\w)$/.exec(location.hash), c = h && $("#take-" + h[1], f); if (c) { c.click(); f.closest("section").scrollIntoView(); } else show();   // from a medicine's page: that medicine is already picked
  });
  var fm = $("#feedMake");
  if (fm) {
    var url = $("#feedUrl"), cb = $("#feedCopy"), upd = function(){ var ids = $$("input:checked", fm).map(function(i){ return i.value; }); url.textContent = "https://gamsa.au/feed" + (ids.length ? "?m=" + ids.join(",") : ".xml"); $("#feedLbl").textContent = "Your feed (" + (ids.length ? ids.length + (ids.length === 1 ? " medicine" : " medicines") : "all medicines") + ")"; };
    fm.addEventListener("change", upd); upd();
    cb.addEventListener("click", function(){ var s = $("span", cb), done = function(t){ s.textContent = t; setTimeout(function(){ s.textContent = "Copy address"; }, 2500); };
      if (navigator.clipboard) navigator.clipboard.writeText(url.textContent).then(function(){ done("Copied"); G.say("Address copied"); }, sel); else sel();
      function sel(){ var r = document.createRange(); r.selectNodeContents(url); var g = getSelection(); g.removeAllRanges(); g.addRange(r); done("Selected: copy it now"); } });
  }
})();
